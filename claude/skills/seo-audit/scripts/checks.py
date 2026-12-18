#!/usr/bin/env python3
"""Automated checks over export.json + crawl.json, for any platform. Output feeds the report ledger.

Usage: checks.py <export.json> <checks.json> [--crawl crawl.json] [--brand "Site Name"]

Records with kind "page" skip the blog-only checks (length, tags, featured image, opener); records without a kind are posts.

Produces, per page or post: flags (see FLAGS), rendered SEO title, metrics; and site-wide:
  typo_candidates   dictionary misses with posts + context (confirm by reading; many are names/jargon)
  doubled_words     "the the" etc. with context
  claims            sentences containing numbers that tend to contradict across posts (%, items, years, $)
  image_reuse       featured images shared by several posts
  tag_report        tag counts, near-duplicates, empty tags
Flags are hints for the ledger, not verdicts; the full read decides what's actually wrong.
"""
import collections, json, re, sys

FLAGS = {
    'seo-empty': 'No custom SEO title (template renders it)', 'seo-case': 'SEO title is a lowercase fragment',
    'seo-long': 'Rendered title > 60 chars', 'seo-dup': 'Rendered title duplicates another post',
    'desc-missing': 'No meta description', 'desc-formula': 'Formulaic description', 'desc-len': 'Description outside 120–158 chars',
    'title-dup': 'Post title duplicates another post', 'slug-num': 'Slug ends in -2/-3', 'slug-long': 'Slug > 60 chars',
    'kw-missing': 'No focus keyphrase', 'kw-dup': 'Keyphrase shared with another post',
    'opener': 'Opens by restating the title instead of answering', 'closer': 'Boilerplate "hope you found" closer',
    'no-h2': 'No H2s', 'no-links': 'No in-body internal links', 'thin': 'Under 300 words',
    'no-thumb': 'No featured image', 'alt-empty': 'Featured image alt empty', 'alt-stuffed': 'Alt text is a keyword dump',
    'alt-label': 'Alt text is a bare label', 'img-reused': 'Featured image shared with other posts',
    'no-tags': 'No tags', 'noindex': 'Noindexed', 'not-200': 'Live page did not return 200',
    'title-missing': 'No <title>', 'seo-short': 'Title under 30 chars', 'seo-path': 'Title looks generated from the URL',
    'desc-dup': 'Description duplicates another page', 'h1-missing': 'No H1', 'h1-multi': 'More than one H1', 'heading-skip': 'Heading levels skip',
    'canonical-missing': 'No canonical', 'canonical-other': 'Canonical points elsewhere', 'og-missing': 'No Open Graph title or image',
    'schema-none': 'No structured data', 'schema-invalid': 'Structured data does not parse', 'img-no-alt': 'Image without an alt attribute',
    'img-unsized': 'Images without width and height', 'low-html': 'Almost no text in the HTML (image-only, client-rendered or a form)', 'link-text': 'Links that say only "click here"', 'orphan': 'No internal links point here',
}
FORMULA = re.compile(r"(?i)\b(is|are) (the|a) (main )?(topic|focus|subject|discussion)\b|(topic|focus|subject) (of|for) this (blog|post|article)|"
                     r"\bthis (blog|post|article)( will)? (focus|explain|discuss)|\bis a (common |frequent )?(topic|question) (we|i)\b")
CLOSER = re.compile(r"(?i)\bi hope (you found|this|the information|i have provided)")
CLAIM = re.compile(r"(?i)[^.!?\n]*(\d+\s?%|\b\d{2,4} items\b|\b\d+\+? years\b|\$\d[\d,]*)[^.!?\n]*[.!?]?")

args = sys.argv
exp = json.load(open(args[1]))
full = json.load(open(args[args.index('--crawl') + 1])) if '--crawl' in args else {'posts': {}, 'site': {}}
crawl, site = full['posts'], full['site']
brand = args[args.index('--brand') + 1] if '--brand' in args else ''
posts = exp['posts']

try:
    WORDS = {w.strip().lower() for w in open('/usr/share/dict/words')}
except OSError:
    WORDS = set()
SUFFIX = [('s', ''), ('es', ''), ('ies', 'y'), ('ed', ''), ('ed', 'e'), ('ing', ''), ('ing', 'e'), ('ly', ''), ('er', ''), ('ers', ''),
          ("'s", ''), ('d', ''), ('ied', 'y'), ('ment', ''), ('ments', ''), ('ness', ''), ('ally', 'al'), ('ily', 'y'), ('ation', 'ate'), ('est', ''), ('est', 'e'), ('iest', 'y'), ('er', 'e'), ('ier', 'y')]


COMMON = set('blog blogs online email emails website websites internet checklist timeline roadmap upfront anytime spreadsheet '
             'paperwork buyout ballpark smartphone app apps login healthcare childcare homeowner homeowners co-parent '
             'co-parenting podcast webinar zoom'.split())


def known(w):
    l = w.lower().replace('’', "'")
    l = re.sub(r"(n't|'s|'re|'ve|'ll|'d|'m)$", '', l)
    if not WORDS or l in WORDS or l in COMMON or len(l) < 3:
        return True
    if any(l.endswith(s) and l[:-len(s)] + r in WORDS for s, r in SUFFIX):
        return True
    if "'" in l and l.split("'")[0] in WORDS:
        return True
    return '-' in l and all(known(x) for x in l.split('-') if x)


def rendered_title(p):
    c = crawl.get(str(p['id']), {})
    if c.get('title'):
        return c['title']
    t = p['seo'].get('title') or ''
    if not t:
        return f"{p['title']} - {brand}" if brand else p['title']
    return re.sub(r'\s+', ' ', t.replace('%%title%%', p['title']).replace('%%page%%', '').replace('%%sep%%', '-')
                  .replace('%%sitename%%', brand).replace('%title%', p['title']).replace('%sep%', '-').replace('%sitename%', brand)).strip()


titles = collections.Counter(p['title'].lower() for p in posts)
rts = {p['id']: rendered_title(p) for p in posts}
rtc = collections.Counter(t.lower() for t in rts.values())
kws = collections.Counter((p['seo'].get('kw') or '').lower().strip('?. ') for p in posts if p['seo'].get('kw'))
thumb_use = {int(k): v for k, v in exp.get('thumb_use', {}).items()}

descs = collections.Counter((c.get('desc') or '').strip().lower() for c in crawl.values())
rows, typo, doubled, claims = [], collections.defaultdict(list), [], []


def squash(s):
    return re.sub(r'[^a-z0-9]+', ' ', s.lower()).strip()


def rendered_flags(p, c):
    """Checks on the live HTML. Needs the fields crawl.py writes."""
    f, t, path = [], c.get('title') or '', re.sub(r'^https?://[^/]+', '', p['url']).strip('/')
    if not t: f.append('title-missing')
    elif len(t) < 30: f.append('seo-short')
    if '/' in path and squash(t.split(' | ')[0]) == squash(path): f.append('seo-path')
    if c.get('desc') and descs[c['desc'].strip().lower()] > 1: f.append('desc-dup')
    if c.get('h1') == 0: f.append('h1-missing')
    if c.get('h1', 0) > 1: f.append('h1-multi')
    levels = [int(h[1]) for h in p['heads']]
    if any(b - a > 1 for a, b in zip(levels, levels[1:])): f.append('heading-skip')
    canon = c.get('canonical')
    if not canon: f.append('canonical-missing')
    elif canon.split('?')[0].rstrip('/') != p['url'].split('?')[0].rstrip('/'): f.append('canonical-other')
    if not (c['og'].get('title') and c['og'].get('image')): f.append('og-missing')
    if c.get('schema_invalid'): f.append('schema-invalid')
    if not c.get('schema_types'): f.append('schema-none')
    if c.get('imgs_missing_alt'): f.append('img-no-alt')
    if sum(not i.get('sized', True) for i in p['body_imgs']) > 2: f.append('img-unsized')
    if c.get('inlinks') == 0 and path: f.append('orphan')
    if p['words'] < 60 and exp['plugin'] == 'crawl': f.append('low-html')
    if any(squash(l[1]) in ('here', 'click here', 'read more', 'learn more', 'more') for l in p['int']): f.append('link-text')
    return f


for p in posts:
    f, s, t = [], p['seo'], p['text']
    c = crawl.get(str(p['id']), {})
    desc = c.get('desc') if c.get('desc') is not None else (s.get('desc') or '')
    is_post, crawled = p.get('kind', 'post') == 'post', exp['plugin'] == 'crawl'
    if c.get('og') is not None: f += rendered_flags(p, c)
    if crawled: pass                     # no CMS fields to read: the rendered title is the title
    elif not s.get('title'): f.append('seo-empty')
    elif s['title'][1:] == s['title'][1:].lower() and len(s['title'].split()) > 2: f.append('seo-case')
    if len(rts[p['id']]) > 60: f.append('seo-long')
    if rtc[rts[p['id']].lower()] > 1: f.append('seo-dup')
    if not desc: f.append('desc-missing')
    else:
        if FORMULA.search(desc): f.append('desc-formula')
        if not 120 <= len(desc) <= 158: f.append('desc-len')
    if titles[p['title'].lower()] > 1 and p['title']: f.append('title-dup')
    if re.search(r'-\d$', p['slug']): f.append('slug-num')
    if len(p['slug']) > 60: f.append('slug-long')
    if exp['plugin'] in ('yoast', 'rankmath'):
        if not s.get('kw'): f.append('kw-missing')
        elif kws[s['kw'].lower().strip('?. ')] > 1: f.append('kw-dup')
    if is_post and FORMULA.search(t[:250]): f.append('opener')
    if is_post and CLOSER.search(t[-400:]): f.append('closer')
    h2 = sum(1 for h in p['heads'] if h.startswith('h2'))
    if not h2 and is_post: f.append('no-h2')
    if not p['int'] and is_post: f.append('no-links')
    if p['words'] < 300 and is_post: f.append('thin')
    th = p.get('thumb')
    if not th:
        if not crawled: f.append('no-thumb')
    else:
        alt = th.get('alt') or ''
        if not alt: f.append('alt-empty')
        elif alt.count(',') >= 4: f.append('alt-stuffed')
        elif ' - ' in alt or re.search(r'-\d+$|\.(jpe?g|png|webp)$', alt, re.I) or len(alt.split()) == 1: f.append('alt-label')
        if len(thumb_use.get(th['id'], [])) > 1: f.append('img-reused')
    if not p['tags'] and not crawled: f.append('no-tags')
    if s.get('noindex') or 'noindex' in (c.get('robots') or ''): f.append('noindex')
    if c and c.get('status') != 200: f.append('not-200')

    for w in re.findall(r"[A-Za-z][A-Za-z'’\-]*[A-Za-z]", re.sub(r'\S*(https?://|www\.)\S*|\S+\.(com|org|gov|net)\S*', ' ', t)):
        if not known(w) and not w.isupper():
            typo[w].append(p['id'])
    for m in re.finditer(r'\b(\w+)\s+\1\b', t, re.I):
        if m.group(1).lower() not in ('that', 'had', 'very'):
            doubled.append({'id': p['id'], 'context': t[max(0, m.start() - 40):m.end() + 40]})
    for m in CLAIM.finditer(t):
        claims.append({'id': p['id'], 'claim': m.group(0).strip()[:220]})

    rows.append({'id': p['id'], 'date': p['date'], 'slug': p['slug'], 'title': p['title'], 'url': p['url'],
                 'seo': rts[p['id']], 'seoRaw': s.get('title') or '', 'desc': desc, 'kw': s.get('kw') or '',
                 'cat': (p['cats'] or [''])[0], 'cats': p['cats'], 'tags': p['tags'], 'words': p['words'], 'h2': h2, 'links': len(p['int']),
                 'img': th['file'] if th else '', 'alt': th.get('alt', '') if th else '', 'imgUses': len(thumb_use.get(th['id'], [])) if th else 0,
                 'bricks_built': p['bricks_built'], 'kind': p.get('kind', 'post'), 'flags': f,
                 'live': {k: c.get(k) for k in ('h1_text', 'canonical', 'schema_types', 'inlinks', 'in_sitemap', 'robots')} | {'imgs': len(p['body_imgs']), 'no_alt': len(c.get('imgs_missing_alt') or [])} if c.get('og') is not None else None})

for w in re.findall(r"[A-Za-z][A-Za-z'’\-]*[A-Za-z]", re.sub(r'\S+\.\S+', ' ', ' \n '.join(site.get('shared_text', [])))):
    if not known(w) and not w.isupper(): typo[w].append('shared text')

tagc = {t['slug']: t['count'] for t in exp.get('tags', [])}
stems = collections.defaultdict(list)
for slug in tagc:
    stems[re.sub(r'^(divorce-and-|divorce-)|s$', '', slug)].append(slug)
out = {
    'plugin': exp['plugin'], 'site': {k: site[k] for k in ('checks', 'phones', 'sitemap', 'bots', 'heavy_images') if k in site}, 'flag_labels': FLAGS, 'rows': rows,
    'counts': dict(collections.Counter(x for r in rows for x in r['flags'])),
    'typo_candidates': sorted(({'word': w, 'n': len(ids), 'ids': sorted(set(ids), key=str)[:8]} for w, ids in typo.items()),
                              key=lambda x: (x['n'], x['word'].lower())),
    'doubled_words': doubled, 'claims': claims,
    'image_reuse': {k: v for k, v in thumb_use.items() if len(v) > 1},
    'tag_report': {'total': len(tagc), 'empty': [k for k, v in tagc.items() if v == 0], 'single_use': [k for k, v in tagc.items() if v == 1],
                   'near_duplicates': [v for v in stems.values() if len(v) > 1], 'posts_without_tags': sum(1 for r in rows if not r['tags'])},
}
json.dump(out, open(args[2], 'w'), ensure_ascii=False, indent=1)
words = sorted(r['words'] for r in rows)
print(f"records={len(rows)} posts={sum(r['kind'] == 'post' for r in rows)} median_words={words[len(words) // 2] if words else 0} typo_candidates={len(out['typo_candidates'])} "
      f"doubled={len(doubled)} claims={len(claims)}")
print('flags:', json.dumps(out['counts']))
