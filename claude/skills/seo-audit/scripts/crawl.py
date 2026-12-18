#!/usr/bin/env python3
"""Fetch rendered pages, which is what search and answer engines see, whatever the platform.

Usage:
  crawl.py site <base_url> <workdir> [--urls FILE] [--exclude REGEX] [--post-pattern REGEX] [--max-pages 300]
           [--delay 0.2] [--external] [--bot-ua] [--insecure] [--bust]
      Any platform. Discovers pages from the sitemap, internal links and --urls (one URL or path per line), then writes
      <workdir>/export.json (same shape as the WordPress export), crawl.json and read-NN.txt. Page IDs are URL paths.
      --external  also test outbound links      --bot-ua  fetch the home page as each AI crawler (your own sites only)
      --insecure  skip TLS checks (local .test sites)      --bust  add a cache-busting query string
  crawl.py posts <export.json> <crawl.json> [--delay 0.5] [--limit N]
      WordPress: fetch the live page of every exported post, keyed by post ID.
  crawl.py redirects <base_url> <old-path> [<old-path> ...]
      Verify 301s after retiring or renaming URLs.

Only GET and HEAD requests are made. Stdlib only.
"""
import argparse, collections, html, json, pathlib, random, re, ssl, sys, time, urllib.error, urllib.parse, urllib.request, urllib.robotparser
from html.parser import HTMLParser

UA = 'Mozilla/5.0 (compatible; site-audit)'
SEARCH_BOTS = ['Googlebot', 'Bingbot', 'OAI-SearchBot', 'ChatGPT-User', 'Claude-SearchBot', 'Claude-User', 'PerplexityBot', 'Perplexity-User', 'Applebot']
TRAINING_BOTS = ['GPTBot', 'ClaudeBot', 'CCBot', 'Google-Extended', 'Applebot-Extended', 'meta-externalagent']
FILE_EXT = re.compile(r'\.(jpe?g|png|gif|webp|avif|svg|ico|pdf|docx?|xlsx?|zip|mp[34]|webm|css|js|json|xml|txt|ics|vcf)$', re.I)
SKIP_PATH = re.compile(r'/(wp-admin|wp-login|wp-json|cdn-cgi|logout|livewire|feed)(/|$|\.)', re.I)
POST_PATH = r'^/(blog|news|posts?|articles?|newsletters?|insights|stories|guides|resources)/[^/]+'
IMG_WARN = 300_000
CTX = None


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def get(url, follow=True, method='GET', ua=UA, timeout=30):
    """(status, headers, body, final_url). Status is 'ERR ...' when the request itself fails."""
    handlers = ([] if follow else [NoRedirect]) + ([urllib.request.HTTPSHandler(context=CTX)] if CTX else [])
    parts = urllib.parse.urlsplit(url)
    url = urllib.parse.urlunsplit(parts._replace(path=urllib.parse.quote(parts.path, safe="/%:@!$&'()*+,;=~-._"),
                                                 query=urllib.parse.quote(parts.query, safe="/%:@!$&'()*+,;=~-._?")))
    try:
        r = urllib.request.build_opener(*handlers).open(urllib.request.Request(url, headers={'User-Agent': ua}, method=method), timeout=timeout)
        return r.status, r.headers, r.read().decode('utf-8', 'replace'), r.geturl()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read().decode('utf-8', 'replace') if e.fp else '', url
    except Exception as e:  # DNS, TLS, timeout, malformed URL
        return f'ERR {type(e).__name__}: {e}', {}, '', url


def bust(url):
    return f"{url}{'&' if '?' in url else '?'}v={random.randint(1, 10**6)}"


BLOCK = set('p div section article li ul ol h1 h2 h3 h4 h5 h6 br tr td th figure figcaption blockquote address header footer main nav form label option button dt dd'.split())
CHROME = {'header', 'nav', 'footer', 'aside'}
MUTE = {'style', 'template', 'noscript', 'svg', 'select'}


class Page(HTMLParser):
    """Collects head tags, JSON-LD, and text, headings, links and images with the landmark they sit in."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth = collections.Counter()
        self.metas, self.links, self.imgs, self.anchors, self.heads, self.ld, self.times, self.micro = [], [], [], [], [], [], [], []
        self.title, self.lang, self.text = None, None, []      # text: (zone, str)
        self._cap, self._ld, self._a, self._h = None, None, None, None

    def zone(self):
        d = self.depth
        if any(d[t] for t in MUTE): return 'mute'
        if d['main']: return 'nav' if d['nav'] else 'main'
        return 'chrome' if any(d[t] for t in CHROME) else 'body'

    def handle_starttag(self, tag, attrs):
        a = {k: v or '' for k, v in attrs}
        if tag == 'html': self.lang = a.get('lang')
        if tag == 'meta': self.metas.append(a)
        if tag == 'link': self.links.append(a)
        if tag == 'time' and a.get('datetime'): self.times.append(a['datetime'])
        if a.get('itemtype'): self.micro.append(a['itemtype'].rstrip('/').rsplit('/', 1)[-1])
        if tag == 'title' and self.title is None and not self.depth['svg']: self._cap = ''
        if tag == 'script': self._ld = '' if 'ld+json' in a.get('type', '') else None
        if tag in CHROME | MUTE | {'main', 'script'}: self.depth[tag] += 1
        z = self.zone()
        if tag in BLOCK: self.text.append((z, '\n- ' if tag == 'li' else '\n'))
        if tag == 'img' and z != 'mute':
            self.imgs.append({'src': a.get('data-src') or a.get('src', ''), 'alt': a.get('alt') if 'alt' in a else None,
                              'zone': z, 'loading': a.get('loading'), 'sized': 'width' in a and 'height' in a, 'linked': self._a is not None})
            if self._a is not None: self._a['text'] += a.get('alt', '')
        if tag == 'a' and 'href' in a: self._a = {'href': a['href'].strip(), 'rel': a.get('rel', ''), 'zone': z, 'text': a.get('aria-label', '')}
        if re.fullmatch(r'h[1-6]', tag): self._h = [tag, '', z]

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag in CHROME | MUTE | {'main', 'script'}: self.handle_endtag(tag)   # e.g. <svg />

    def handle_endtag(self, tag):
        if tag == 'title' and self._cap is not None: self.title, self._cap = ' '.join(self._cap.split()), None
        if tag == 'script' and self._ld is not None: self.ld.append(self._ld); self._ld = None
        if tag == 'a' and self._a: self.anchors.append({**self._a, 'text': ' '.join(self._a['text'].split())}); self._a = None
        if self._h and tag == self._h[0]: self.heads.append((tag, ' '.join(self._h[1].split()), self._h[2])); self._h = None
        if tag in BLOCK: self.text.append((self.zone(), '\n'))
        if self.depth[tag] > 0: self.depth[tag] -= 1

    def handle_data(self, d):
        if self._cap is not None: self._cap += d
        if self._ld is not None: self._ld += d
        if self.depth['script'] or self.zone() == 'mute': return
        if self._a is not None: self._a['text'] += d
        if self._h: self._h[1] += d
        self.text.append((self.zone(), re.sub(r'\s+', ' ', d)))

    def meta(self, key, attr='name'):
        return next((m.get('content', '').strip() for m in self.metas if m.get(attr, '').lower() == key), None)

    def main_text(self):
        want = 'main' if any(z == 'main' for z, _ in self.text) else 'body'
        t = ''.join(s for z, s in self.text if z == want)
        lines = (re.sub(r'[ \xa0]+', ' ', l).strip() for l in t.split('\n'))
        return '\n'.join(l for l in lines if l and l != '-'), want


def schema(blocks):
    """Walks nested JSON-LD. Returns (nodes, invalid block count)."""
    nodes, bad = [], 0

    def walk(n):
        if isinstance(n, list):
            for x in n: walk(x)
        elif isinstance(n, dict):
            if '@type' in n: nodes.append(n)
            for v in n.values():
                if isinstance(v, (dict, list)): walk(v)
    for b in blocks:
        try:
            walk(json.loads(b))
        except json.JSONDecodeError:
            bad += 1
    return nodes, bad


def types_of(n):
    t = n.get('@type')
    return [str(x) for x in (t if isinstance(t, list) else [t]) if x]


def parse(h, headers=None):
    p = Page(); p.feed(h); p.close()
    nodes, bad = schema(p.ld)
    author, person, published = None, {}, ''
    for n in nodes:
        ty = types_of(n)
        if any(x.endswith('Article') or x == 'BlogPosting' for x in ty):
            author, published = n.get('author') or author, str(n.get('datePublished') or published)
        if 'Person' in ty:
            person = {k: n[k] for k in ('name', 'jobTitle', 'url', 'sameAs', 'description') if n.get(k)} or person
    canon = [l.get('href', '') for l in p.links if 'canonical' in l.get('rel', '').lower().split()]
    robots = ', '.join(x for x in (p.meta('robots'), (headers or {}).get('X-Robots-Tag')) if x) or None
    h1 = [t for tag, t, z in p.heads if tag == 'h1' and z != 'mute']
    return p, {
        'title': p.title, 'desc': p.meta('description'), 'robots': robots, 'canonical': canon[0] if canon else None,
        'canonical_count': len(canon), 'h1': len(h1), 'h1_text': h1, 'lang': p.lang, 'viewport': p.meta('viewport') is not None,
        'og': {k: p.meta(f'og:{k}', 'property') for k in ('title', 'description', 'image', 'type')}, 'twitter': p.meta('twitter:card'),
        'schema_types': sorted({t for n in nodes for t in types_of(n)} | set(p.micro)), 'schema_invalid': bad,
        'schema_raw': [b.strip()[:4000] for b in p.ld], 'author': author, 'person': person,
        'published': (published or p.meta('article:published_time', 'property') or (p.times[0] if len(p.times) == 1 else ''))[:10],
    }


def write_chunks(out, records, shared, size=60000):
    for old in out.glob('read-*.txt'): old.unlink()
    buf, n, part = [], 0, 1
    if shared: buf.append('=== SHARED TEXT (repeated on many pages, removed from the pages below)\n' + '\n'.join(shared) + '\n')
    for r, c in records:
        heads = '\n'.join('  ' * (int(h[1]) - 1) + h for h in r['heads'])
        buf.append(f"\n=== {r['id']}\nTITLE: {c['title']}\nDESC: {c['desc'] or '(none)'}\nOUTLINE:\n{heads}\nTEXT:\n{r['text']}\n")
        n += len(buf[-1])
        if n > size:
            (out / f'read-{part:02d}.txt').write_text(''.join(buf)); buf, n, part = [], 0, part + 1
    if buf: (out / f'read-{part:02d}.txt').write_text(''.join(buf))
    return len(list(out.glob('read-*.txt')))


def crawl_site(a):
    base = a.base.rstrip('/') if '://' in a.base else 'https://' + a.base.rstrip('/')
    out = pathlib.Path(a.workdir); out.mkdir(parents=True, exist_ok=True)
    root = urllib.parse.urlsplit(base); bare = root.netloc.lower().removeprefix('www.')
    origin = f'{root.scheme}://{root.netloc}'
    checks, site = [], {'base': origin}
    say = lambda level, area, msg: checks.append({'level': level, 'area': area, 'msg': msg})
    internal = lambda u: urllib.parse.urlsplit(u).netloc.lower().removeprefix('www.') == bare
    exclude = re.compile(a.exclude) if a.exclude else None
    post_re = re.compile(a.post_pattern)

    def norm(u, rel=origin + '/'):
        """Absolute URL without fragment or query (only ?page=N is kept, to reach paginated links)."""
        s = urllib.parse.urlsplit(urllib.parse.urljoin(rel, u))
        q = re.search(r'(?:^|&)(page=\d+)', s.query)
        if internal(u if '://' in u else urllib.parse.urljoin(rel, u)): s = s._replace(scheme=root.scheme, netloc=root.netloc)
        return urllib.parse.urlunsplit(s._replace(path=s.path.rstrip('/') or '/', query=q.group(1) if q else '', fragment=''))

    path_of = lambda u: urllib.parse.unquote(urllib.parse.urlsplit(u).path) or '/'

    # ---------- robots.txt, sitemap, llms.txt ----------
    st, _, robots, _ = get(origin + '/robots.txt')
    robots = robots if st == 200 and '<html' not in robots[:500].lower() else ''
    site['robots.txt'] = {'status': st, 'body': robots[:20000]}
    if not robots: say('warn', 'indexing', f'robots.txt returned {st} or is not a robots file')
    rp = urllib.robotparser.RobotFileParser(); rp.parse(robots.splitlines())
    site['bots'] = {b: rp.can_fetch(b, origin + '/') for b in SEARCH_BOTS + TRAINING_BOTS}
    for b in SEARCH_BOTS:
        if not site['bots'][b]: say('fail', 'indexing', f'robots.txt blocks {b}, which search and AI answers rely on')
    blocked = [b for b in TRAINING_BOTS if not site['bots'][b]]
    if blocked: say('info', 'indexing', f'AI training crawlers blocked (a business choice): {", ".join(blocked)}')

    declared = re.findall(r'(?im)^\s*sitemap:\s*(\S+)', robots)
    queue, seen, in_sitemap, lastmod = list(declared), set(), set(), 0
    if not declared:
        for guess in ('/sitemap.xml', '/sitemap_index.xml', '/wp-sitemap.xml'):
            st, _, body, _ = get(origin + guess)
            if st == 200 and '<loc>' in body: queue = [origin + guess]; break
    while queue and len(seen) < 50:
        u = queue.pop()
        if u in seen: continue
        seen.add(u); st, _, body, _ = get(u)
        if st != 200 or '<loc>' not in body: say('fail', 'sitemap', f'{u} returned {st} or has no URLs'); continue
        locs = [html.unescape(x) for x in re.findall(r'<loc>\s*(?:<!\[CDATA\[)?\s*([^<\]\s]+)', body)]
        lastmod += body.count('<lastmod>')
        if '<sitemapindex' in body: queue += locs
        else:
            off = [x for x in locs if urllib.parse.urlsplit(x).netloc.lower() != root.netloc.lower()]
            if off: say('fail', 'sitemap', f'{len(off)} sitemap URLs use another host, e.g. {off[0]}')
            in_sitemap |= {norm(x) for x in locs}
    site['sitemap'] = {'files': sorted(seen), 'declared': bool(declared), 'urls': len(in_sitemap), 'lastmod': lastmod}
    if not in_sitemap: say('fail', 'sitemap', 'no XML sitemap found')
    elif not declared: say('warn', 'sitemap', 'robots.txt has no Sitemap: line')
    st, _, body, _ = get(origin + '/llms.txt')
    site['llms.txt'] = {'status': st, 'body': body[:20000] if st == 200 else ''}
    if st != 200: say('info', 'ai', 'no llms.txt (optional; Google says it has no effect)')

    # ---------- pages ----------
    extra = [l.strip() for l in open(a.urls)] if a.urls else []
    todo = collections.deque(dict.fromkeys([norm('/')] + [norm(u) for u in extra if u and not u.startswith('#')] + sorted(in_sitemap)))
    queued, pages, redirects, broken = set(todo), {}, {}, {}
    inlinks, files, externals = collections.defaultdict(set), collections.defaultdict(set), collections.defaultdict(set)
    while todo and len(pages) < a.max_pages:
        url = todo.popleft()
        st, hd, h, final = get(bust(url) if a.bust else url)
        time.sleep(a.delay)
        if norm(final) != url:
            redirects[url] = final
            if internal(final) and norm(final) not in queued: todo.append(norm(final)); queued.add(norm(final))
            continue
        if st != 200: broken[url] = st; continue
        if 'html' not in (hd.get('Content-Type') or ''): continue
        p, info = parse(h, hd)
        text, zone = p.main_text()
        paginated = 'page=' in url
        for l in p.anchors:
            href = l['href']
            if not href or re.match(r'(?i)(#|mailto:|tel:|sms:|javascript:|data:)', href): continue
            full = urllib.parse.urljoin(final, href)
            if not full.startswith('http'): continue
            if not internal(full): externals[full.split('#')[0]].add(path_of(url)); continue
            t = norm(full)
            if FILE_EXT.search(path_of(t)): files[t].add(path_of(url)); continue
            if SKIP_PATH.search(path_of(t)) or (exclude and exclude.search(path_of(t))): continue
            if t != url: inlinks[t].add(path_of(url))
            if t not in queued: todo.append(t); queued.add(t)
        if paginated: continue
        pages[url] = (p, {'status': st, 'final': final, 'bytes': len(h), 'in_sitemap': url in in_sitemap, 'zone': zone, **info}, text)
    if todo: say('warn', 'crawl', f'stopped at --max-pages {a.max_pages}; {len(todo)} URLs not fetched')

    for u, st in sorted(broken.items()):
        src = sorted(inlinks.get(u, []))
        say('fail', 'links', f'{path_of(u)} returned {st}; ' + (f'linked from {", ".join(src[:4])}' if src else 'listed in the sitemap' if u in in_sitemap else 'from --urls'))
    for u, f in sorted(redirects.items()):
        src = sorted(inlinks.get(u, []))
        if u in in_sitemap: say('warn', 'sitemap', f'{path_of(u)} is in the sitemap but redirects to {f}')
        elif src: say('warn', 'links', f'{path_of(u)} redirects to {f}; linked from {", ".join(src[:4])}')
    if in_sitemap:
        miss = sorted(path_of(u) for u, (_, c, _) in pages.items() if not c['in_sitemap'] and 'noindex' not in (c['robots'] or ''))
        if miss: say('warn', 'sitemap', f'{len(miss)} indexable pages missing from the sitemap: {", ".join(miss[:10])}')

    # ---------- shared text: lines on at least half the pages (minimum 4) are boilerplate ----------
    line_use = collections.Counter(l for _, _, t in pages.values() for l in set(t.split('\n')))
    shared = {l for l, n in line_use.items() if n >= max(4, len(pages) / 2)}
    records, crawl = [], {}
    for url, (p, c, text) in sorted(pages.items()):
        pid = path_of(url)
        lines = text.split('\n')
        own = '\n'.join(l for l in lines if l not in shared)
        z = c['zone']
        heads = [f'{tag}:{t}' for tag, t, hz in p.heads if hz == z]
        links = [l for l in p.anchors if l['zone'] == z and not re.match(r'(?i)(#|javascript:)', l['href'])]
        is_post = bool(post_re.search(pid)) or any(t.endswith('Article') or t == 'BlogPosting' for t in c['schema_types'])
        full = lambda l: urllib.parse.urljoin(url, l['href'])
        c['inlinks'] = len(inlinks.get(url, set()))
        c['imgs_missing_alt'] = [i['src'] for i in p.imgs if i['alt'] is None]
        crawl[pid] = c
        records.append({
            'id': pid, 'kind': 'post' if is_post else 'page', 'date': c['published'], 'modified': '', 'slug': pid.rsplit('/', 1)[-1] or 'home',
            'title': (c['h1_text'] or [''])[0] or c['og']['title'] or c['title'] or pid, 'url': url,
            'seo': {'title': '', 'desc': '', 'kw': '', 'noindex': False}, 'cats': ['Post' if is_post else 'Page'], 'tags': [], 'bricks_built': False,
            'words': len(re.findall(r"\b[\w'’-]+\b", own)), 'heads': heads,
            'int': [[l['href'], l['text']] for l in links if internal(full(l)) and full(l).startswith('http')],
            'ext': [[l['href'], l['text']] for l in links if full(l).startswith('http') and not internal(full(l))],
            'body_imgs': [{'file': i['src'].split('?')[0].rsplit('/', 1)[-1], **i} for i in p.imgs], 'thumb': None, 'excerpt': '', 'text': own, 'raw': None})

    # ---------- files, images, outbound links ----------
    imgs = collections.defaultdict(set)
    for url, (p, _, _) in pages.items():
        for i in p.imgs:
            if i['src'] and not i['src'].startswith('data:'): imgs[urllib.parse.urljoin(url, i['src'])].add(path_of(url))
    targets = [('image', u, s) for u, s in imgs.items()] + [('file', u, s) for u, s in files.items()]
    if a.external: targets += [('external link', u, s) for u, s in externals.items()]
    if len(targets) > 500: say('warn', 'crawl', f'checked 500 of {len(targets)} images, files and outbound links'); targets = targets[:500]
    heavy = []
    for kind, u, src in targets:
        st, hd, _, _ = get(u, method='HEAD', timeout=15)
        if st in (403, 405, 501): st, hd, _, _ = get(u, timeout=15)
        size = int(hd.get('Content-Length') or 0) if hd else 0
        if kind == 'image' and size > IMG_WARN: heavy.append((size, u))
        if st in (404, 410) or (isinstance(st, str) and not (kind == 'external link' and 'timed out' in st)) or (isinstance(st, int) and st >= 400 and kind != 'external link'):
            say('fail' if kind != 'external link' else 'warn', 'links', f'{kind} {st}: {u} on {", ".join(sorted(src)[:4])}')
    site['heavy_images'] = [{'kb': s // 1024, 'url': u, 'pages': sorted(imgs[u])} for s, u in sorted(heavy, reverse=True)]
    if heavy:
        top = '; '.join(f"{i['kb']} KB {i['url']} on {i['pages'][0]}" for i in site['heavy_images'][:5])
        say('warn', 'images', f'{len(heavy)} images over {IMG_WARN // 1000} KB, {sum(s for s, _ in heavy) / 1e6:.1f} MB in total (all in crawl.json site.heavy_images). Largest: {top}')
    site['images_checked'], site['external_links'] = len(imgs), {u: sorted(s) for u, s in externals.items()}

    # ---------- hosts and 404 ----------
    if root.scheme == 'https':
        local = bare.endswith('.test') or bare.startswith(('localhost', '127.'))
        st, hd, _, _ = get(f'http://{root.netloc}/', follow=False)
        loc = hd.get('Location', '') if hd else ''
        say(*(('ok', 'https', f'http redirects to https ({st})') if st in (301, 308) and loc.startswith('https') else ('warn' if local else 'fail', 'https', f'http:// returned {st} {loc}')))
        if bare.count('.') == 1 and not local:
            alt = bare if root.netloc.lower().startswith('www.') else 'www.' + bare
            st, hd, _, _ = get(f'https://{alt}/', follow=False)
            loc = hd.get('Location', '') if hd else ''
            if st in (301, 308) and urllib.parse.urlsplit(loc).netloc.lower() == root.netloc.lower(): say('ok', 'https', f'{alt} redirects to {root.netloc} ({st})')
            elif st == 200: say('fail', 'https', f'{alt} serves the site too, so every page exists at two addresses; redirect it with a 301')
            else: say('fail', 'https', f'https://{alt}/ returned {st} {loc}; it should 301 to {root.netloc}')
    st, *_ = get(f'{origin}/audit-missing-page-{random.randint(1, 10**6)}')
    say(*(('ok', 'pages', 'missing pages return 404') if st == 404 else ('fail', 'pages', f'a missing page returned {st}, not 404')))
    if a.bot_ua:
        for b in SEARCH_BOTS[2:] + TRAINING_BOTS[:2]:
            st, *_ = get(origin + '/', ua=f'Mozilla/5.0 (compatible; {b}/1.0)')
            if st != 200: say('warn', 'ai', f'home page returned {st} to a {b} user agent. A firewall may treat the real bot differently: check its bot settings before reporting')

    # ---------- facts that must agree ----------
    phones = collections.defaultdict(lambda: collections.defaultdict(set))
    for url, (p, _, _) in pages.items():
        everything = ''.join(s for z, s in p.text if z != 'mute') + ' ' + ' '.join(l['href'][4:] for l in p.anchors if l['href'].startswith('tel:'))
        for m in re.finditer(r'(?<![\d./-])(?:\+?1[ .-]?)?\(?([2-9]\d{2})\)?[ .-]?(\d{3})[ .-]?(\d{4})(?![\d-])', everything):
            phones['-'.join(m.groups())][m.group(0).strip()].add(path_of(url))
    site['phones'] = {n: {fmt: len(s) for fmt, s in f.items()} for n, f in phones.items()}
    site['shared_text'] = sorted(shared, key=lambda l: -line_use[l])
    site['redirects'], site['checks'] = {path_of(k): v for k, v in redirects.items()}, checks

    json.dump({'plugin': 'crawl', 'home': origin, 'posts': records}, open(out / 'export.json', 'w'), ensure_ascii=False, indent=1)
    json.dump({'site': site, 'posts': crawl}, open(out / 'crawl.json', 'w'), ensure_ascii=False, indent=1)
    n = write_chunks(out, [(r, crawl[r['id']]) for r in records], site['shared_text'])
    print(f"pages={len(pages)} posts={sum(r['kind'] == 'post' for r in records)} sitemap_urls={len(in_sitemap)} images={len(imgs)} read_chunks={n}")
    print('schema types:', ', '.join(sorted({t for c in crawl.values() for t in c['schema_types']})) or 'none')
    print('phones:', json.dumps(site['phones'], ensure_ascii=False))
    for level in ('fail', 'warn', 'info', 'ok'):
        for c in checks:
            if c['level'] == level: print(f"{level.upper():5}[{c['area']}] {c['msg']}")


def crawl_posts(a):
    exp, home = json.load(open(a.export)), None
    home = exp['home'].rstrip('/')
    out = {'site': {}, 'posts': {}}
    for path in ('robots.txt', 'llms.txt'):
        st, _, body, _ = get(bust(f'{home}/{path}'))
        out['site'][path] = {'status': st, 'body': body[:20000]}
    for p in exp['posts'][:a.limit]:
        st, hd, h, _ = get(bust(p['url']))
        out['posts'][str(p['id'])] = {'status': st, **(parse(h, hd)[1] if st == 200 else {})}
        time.sleep(a.delay)
    json.dump(out, open(a.out, 'w'), ensure_ascii=False, indent=1)
    bad = [k for k, v in out['posts'].items() if v['status'] != 200]
    print(f"crawled={len(out['posts'])} non200={bad} llms.txt={out['site']['llms.txt']['status']}")


def main():
    global CTX
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('site'); s.add_argument('base'); s.add_argument('workdir'); s.add_argument('--urls'); s.add_argument('--exclude')
    s.add_argument('--post-pattern', default=POST_PATH); s.add_argument('--max-pages', type=int, default=300); s.add_argument('--delay', type=float, default=0.2)
    for f in ('--external', '--bot-ua', '--insecure', '--bust'): s.add_argument(f, action='store_true')
    s = sub.add_parser('posts'); s.add_argument('export'); s.add_argument('out'); s.add_argument('--delay', type=float, default=0.5); s.add_argument('--limit', type=int)
    s = sub.add_parser('redirects'); s.add_argument('base'); s.add_argument('paths', nargs='+')
    a = ap.parse_args()
    if getattr(a, 'insecure', False): CTX = ssl._create_unverified_context()
    if a.cmd == 'site': crawl_site(a)
    elif a.cmd == 'posts': crawl_posts(a)
    else:
        for p in a.paths:
            st, hd, *_ = get(f"{a.base.rstrip('/')}/{p.strip('/')}", follow=False)
            print(f"{p}: {st} -> {hd.get('Location') if hd else ''}")


if __name__ == '__main__':
    main()
