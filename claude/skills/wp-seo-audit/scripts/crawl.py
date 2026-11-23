#!/usr/bin/env python3
"""Fetch the rendered pages so checks don't depend on which SEO plugin is installed.

Usage:
  crawl.py <export.json> <crawl.json> [--delay 0.5] [--limit N]
  crawl.py --redirects <base_url> <old-slug> [<old-slug> ...]     # verify 301s after retiring/renaming

Per post: <title>, meta description, robots meta, canonical, H1 count, JSON-LD types, Article author,
and the author Person node (jobTitle, sameAs, url, description). Also fetches robots.txt and llms.txt once.
Uses a cache-busting query string so page caches don't hide fresh edits.
"""
import html, json, random, re, sys, time, urllib.request, urllib.error

UA = 'Mozilla/5.0 (compatible; site-audit)'


def get(url, follow=True):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    if not follow:
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k):
                return None
        opener = urllib.request.build_opener(NoRedirect)
    else:
        opener = urllib.request.build_opener()
    try:
        r = opener.open(req, timeout=30)
        return r.status, r.headers, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read().decode('utf-8', 'replace') if e.fp else ''


def meta(h, name, attr='name'):
    # robots/description tags come with single OR double quotes depending on the plugin
    m = re.search(rf'<meta\s+{attr}=["\']{name}["\']\s+content=["\']([^"\']*)["\']', h, re.I) or \
        re.search(rf'<meta\s+content=["\']([^"\']*)["\']\s+{attr}=["\']{name}["\']', h, re.I)
    return html.unescape(m.group(1)) if m else None


def parse(h):
    t = re.search(r'<title[^>]*>(.*?)</title>', h, re.S | re.I)
    canon = re.search(r'<link[^>]+rel=["\']canonical["\'][^>]+href=["\']([^"\']+)', h, re.I)
    types, person, author = [], {}, None
    for block in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', h, re.S | re.I):
        try:
            d = json.loads(block)
        except json.JSONDecodeError:
            continue
        nodes = d.get('@graph', [d]) if isinstance(d, dict) else d
        for n in nodes if isinstance(nodes, list) else []:
            if not isinstance(n, dict):
                continue
            ty = n.get('@type'); types += ty if isinstance(ty, list) else [ty]
            if 'Article' in str(ty) or 'BlogPosting' in str(ty):
                author = n.get('author')
            if 'Person' in str(ty):
                person = {k: n.get(k) for k in ('name', 'jobTitle', 'url', 'sameAs', 'description') if n.get(k)}
    return {
        'title': html.unescape(t.group(1).strip()) if t else None,
        'desc': meta(h, 'description'), 'robots': meta(h, 'robots'),
        'canonical': canon.group(1) if canon else None, 'h1': len(re.findall(r'<h1[\s>]', h, re.I)),
        'schema_types': sorted({str(x) for x in types if x}), 'author': author, 'person': person,
    }


if sys.argv[1] == '--redirects':
    base = sys.argv[2].rstrip('/')
    for slug in sys.argv[3:]:
        code, hd, _ = get(f'{base}/{slug.strip("/")}/', follow=False)
        print(f'{slug}: {code} -> {hd.get("Location") if hd else ""}')
    sys.exit()

exp = json.load(open(sys.argv[1]))
delay = float(sys.argv[sys.argv.index('--delay') + 1]) if '--delay' in sys.argv else 0.5
limit = int(sys.argv[sys.argv.index('--limit') + 1]) if '--limit' in sys.argv else None
home = exp['home'].rstrip('/')
out = {'site': {}, 'posts': {}}
for path in ('robots.txt', 'llms.txt'):
    code, _, body = get(f'{home}/{path}?v={random.randint(1, 10**6)}')
    out['site'][path] = {'status': code, 'body': body[:20000]}
for p in exp['posts'][:limit]:
    code, _, h = get(f"{p['url']}?v={random.randint(1, 10**6)}")
    out['posts'][str(p['id'])] = {'status': code, **(parse(h) if code == 200 else {})}
    time.sleep(delay)
json.dump(out, open(sys.argv[2], 'w'), ensure_ascii=False, indent=1)
bad = [k for k, v in out['posts'].items() if v['status'] != 200]
print(f"crawled={len(out['posts'])} non200={bad} llms.txt={out['site']['llms.txt']['status']}")
