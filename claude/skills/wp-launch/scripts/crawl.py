#!/usr/bin/env python3
"""Launch crawl for a WordPress site: what the public sees, checked page by page and site-wide.

Usage:
  crawl.py <base_url> [--mode prelaunch|live] [--old <old_site_url>] [--staging-host <host>]
           [--out crawl.json] [--max-pages 200] [--skip-external]

  --mode prelaunch  (default) the site should still be noindex; staging hostnames are expected.
  --mode live       the site should be indexable, and --staging-host must not appear anywhere.
  --old             the site being replaced: compares URL lists (pages that need redirects) and
                    tracking/verification tags the new site would lose.

Pages come from the SEO plugin's sitemap (Yoast, Rank Math, TSF or core), unioned with the REST
API's published pages and posts, so a noindexed staging site still gets fully crawled.

Prints FAIL / WARN / OK lines grouped by area and writes everything to --out as JSON.
Stdlib only. Adds a cache-busting query string so page caches don't hide fresh edits.
"""
import argparse, html, json, random, re, ssl, sys, time, urllib.error, urllib.parse, urllib.request
from html.parser import HTMLParser

UA = 'Mozilla/5.0 (compatible; wp-launch-check)'
IMG_WARN_BYTES = 300_000
results = {'fail': [], 'warn': [], 'ok': []}


def say(level, area, msg):
    results[level].append(f'[{area}] {msg}')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def fetch(url, follow=True, method='GET', body=True, timeout=25):
    """Returns (status, headers, text, final_url, ttfb). status is an int or an error string."""
    opener = urllib.request.build_opener() if follow else urllib.request.build_opener(NoRedirect)
    req = urllib.request.Request(url, headers={'User-Agent': UA}, method=method)
    t0 = time.time()
    try:
        r = opener.open(req, timeout=timeout)
        ttfb = time.time() - t0
        data = r.read() if body else b''
        return r.status, r.headers, data.decode('utf-8', 'replace'), r.geturl(), ttfb, len(data)
    except urllib.error.HTTPError as e:
        data = e.read() if (body and e.fp) else b''
        return e.code, e.headers, data.decode('utf-8', 'replace'), url, time.time() - t0, len(data)
    except Exception as e:  # DNS, TLS, timeout
        return f'ERR {type(e).__name__}: {e}', {}, '', url, time.time() - t0, 0


def bust(url):
    sep = '&' if '?' in url else '?'
    return f'{url}{sep}lc={random.randint(1, 10**9)}'


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.refs, self.imgs, self.h1 = [], [], []
        self._h1, self._buf, self._skip = False, '', 0
        self.text = []

    def handle_starttag(self, tag, a):
        a = dict(a)
        if tag in ('script', 'style', 'svg', 'noscript'):
            self._skip += 1
        for k in ('href', 'src'):
            if a.get(k) and tag in ('a', 'img', 'link', 'script', 'source', 'iframe', 'video'):
                self.refs.append((tag, a[k], a.get('rel') or ''))
        for k in ('srcset', 'data-srcset'):
            for part in (a.get(k) or '').split(','):
                u = part.strip().split(' ')[0]
                if u:
                    self.refs.append(('img', u, ''))
        if tag == 'img':
            if a.get('data-src'):
                self.refs.append(('img', a['data-src'], ''))
            self.imgs.append(a)
        if tag == 'h1':
            self._h1, self._buf = True, ''

    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'svg', 'noscript') and self._skip:
            self._skip -= 1
        if tag == 'h1' and self._h1:
            self.h1.append(re.sub(r'\s+', ' ', self._buf).strip())
            self._h1 = False

    def handle_data(self, d):
        if self._h1:
            self._buf += d
        if not self._skip:
            self.text.append(d)


def meta(h, key, attr='name'):
    m = re.search(rf'<meta\s+[^>]*{attr}=["\']{re.escape(key)}["\'][^>]*content=["\']([^"\']*)["\']', h, re.I) or \
        re.search(rf'<meta\s+[^>]*content=["\']([^"\']*)["\'][^>]*{attr}=["\']{re.escape(key)}["\']', h, re.I)
    return html.unescape(m.group(1)) if m else None


def tracking(h):
    ids = set(re.findall(r'\b(G-[A-Z0-9]{6,12}|GTM-[A-Z0-9]{4,9}|UA-\d{4,10}-\d{1,4}|AW-\d{6,12})\b', h))
    for name in ('google-site-verification', 'msvalidate.01', 'facebook-domain-verification', 'p:domain_verify'):
        v = meta(h, name)
        if v:
            ids.add(f'{name}={v}')
    if re.search(r'fbq\(\s*["\']init', h):
        ids.add('facebook-pixel')
    if 'clarity.ms' in h:
        ids.add('microsoft-clarity')
    return ids


def sitemap_urls(base):
    urls, seen = set(), set()
    for start in ('/sitemap_index.xml', '/sitemap.xml', '/wp-sitemap.xml'):
        st, _, body, final, *_ = fetch(bust(base + start))
        if st == 200 and '<loc>' in body:
            queue = [base + start]
            break
    else:
        return urls, []
    children = []
    while queue:
        u = queue.pop()
        if u in seen:
            continue
        seen.add(u)
        st, _, body, *_ = fetch(bust(u))
        locs = [html.unescape(x) for x in re.findall(r'<loc>\s*([^<\s]+)\s*</loc>', body)]
        if '<sitemapindex' in body:
            children += locs
            queue += locs
        else:
            urls.update(locs)
    return urls, children


def rest_urls(base):
    urls = set()
    for t in ('pages', 'posts'):
        st, _, body, *_ = fetch(f'{base}/wp-json/wp/v2/{t}?per_page=100&_fields=link')
        if st == 200:
            try:
                urls.update(x['link'] for x in json.loads(body))
            except (ValueError, KeyError, TypeError):
                pass
    return urls


def norm_path(u):
    p = urllib.parse.urlparse(u).path or '/'
    return p if p.endswith('/') or '.' in p.rsplit('/', 1)[-1] else p + '/'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('base')
    ap.add_argument('--mode', choices=['prelaunch', 'live'], default='prelaunch')
    ap.add_argument('--old')
    ap.add_argument('--staging-host')
    ap.add_argument('--out', default='crawl.json')
    ap.add_argument('--max-pages', type=int, default=200)
    ap.add_argument('--skip-external', action='store_true')
    args = ap.parse_args()

    base = args.base.rstrip('/')
    host = urllib.parse.urlparse(base).netloc
    out = {'base': base, 'mode': args.mode, 'pages': {}, 'site': {}}

    # ---------- discover ----------
    sm, children = sitemap_urls(base)
    rest = rest_urls(base)
    pages = sorted({u for u in sm | rest if urllib.parse.urlparse(u).netloc == host})[: args.max_pages]
    if not pages:
        pages = [base + '/']
    out['site']['sitemap_children'] = children
    out['site']['sitemap_urls'] = sorted(sm)
    for c in children:
        if re.search(r'(bricks_template|elementor_library|oxy_|ct_template|attachment|author|wp_block|-tag-|post_tag)', c):
            say('warn', 'sitemap', f'sub-sitemap probably shouldn\'t be public: {c}')
    off_host = sorted(u for u in sm if urllib.parse.urlparse(u).netloc != host)
    if off_host:
        say('fail', 'sitemap', f'{len(off_host)} sitemap URLs on another host, e.g. {off_host[0]}')
    only_rest = sorted(rest - sm)
    if sm and only_rest:
        say('warn', 'sitemap', f'{len(only_rest)} published URLs missing from the sitemap: {", ".join(only_rest[:5])}')

    # ---------- pages ----------
    refs = {}
    titles, descs = {}, {}
    new_tracking = set()
    forms, privacy_links = [], set()
    staging = (args.staging_host or '').lower()
    for url in pages:
        st, hd, h, final, ttfb, size = fetch(bust(url))
        path = norm_path(url)
        p = Page()
        try:
            p.feed(h)
        except Exception:
            pass
        text = re.sub(r'\s+', ' ', ' '.join(p.text))
        info = {
            'status': st, 'ttfb': round(ttfb, 2), 'bytes': size,
            'title': (html.unescape(m.group(1).strip()) if (m := re.search(r'<title[^>]*>(.*?)</title>', h, re.S | re.I)) else None),
            'desc': meta(h, 'description'), 'robots': meta(h, 'robots'),
            'canonical': (m.group(1) if (m := re.search(r'<link[^>]+rel=["\']canonical["\'][^>]+href=["\']([^"\']+)', h, re.I)) else None),
            'og_image': meta(h, 'og:image', 'property'),
            'og_title_count': len(re.findall(r'property=["\']og:title["\']', h)),
            'h1': p.h1,
        }
        out['pages'][path] = info
        new_tracking |= tracking(h)
        pid = (m.group(1) if (m := re.search(r'<body[^>]*class="[^"]*\b(?:page-id|postid)-(\d+)', h)) else None)
        for ftag in re.findall(r'<form\b[^>]*>', h):
            if 'brxe-form' in ftag and (m := re.search(r'data-element-id="([^"]+)"', ftag)):
                forms.append({'path': path, 'postId': pid, 'elementId': m.group(1)})
            elif re.search(r'wpforms|gform|wpcf7|fluentform|frm_form|nf-form', ftag):
                forms.append({'path': path, 'postId': pid, 'plugin_form': ftag[:120]})
        privacy_links.update(re.findall(r'href=["\']([^"\']*privacy[^"\']*)["\']', h, re.I))
        if st != 200:
            say('fail', 'pages', f'{path} returned {st}')
            continue
        if not info['title']:
            say('fail', 'meta', f'{path} has no <title>')
        else:
            titles.setdefault(info['title'], []).append(path)
            if len(info['title']) > 65:
                say('warn', 'meta', f'{path} title is {len(info["title"])} chars: {info["title"]}')
        if not info['desc']:
            say('warn', 'meta', f'{path} has no meta description')
        else:
            descs.setdefault(info['desc'], []).append(path)
            if len(info['desc']) > 165:
                say('warn', 'meta', f'{path} description is {len(info["desc"])} chars')
        if len(p.h1) != 1:
            say('warn', 'content', f'{path} has {len(p.h1)} H1s: {p.h1[:3]}')
        if info['og_title_count'] > 1:
            say('warn', 'meta', f'{path} has {info["og_title_count"]} og:title tags (builder and SEO plugin both output Open Graph)')
        if not info['og_image']:
            say('warn', 'social', f'{path} has no og:image (no preview image when shared)')
        robots = (info['robots'] or '').lower()
        if args.mode == 'live' and 'noindex' in robots:
            say('fail', 'indexing', f'{path} is noindex on the live site')
        if args.mode == 'live' and info['canonical'] and urllib.parse.urlparse(info['canonical']).netloc != host:
            say('fail', 'indexing', f'{path} canonical points to another host: {info["canonical"]}')

        for i, img in enumerate(p.imgs):
            src = img.get('data-src') or img.get('src') or ''
            if 'alt' not in img and 'avatar' not in (img.get('class') or ''):
                say('warn', 'images', f'{path} img without alt: {src[:90]}')
        first_lazy = [img for img in p.imgs[:3] if 'avatar' not in (img.get('class') or '') and
                      ('bricks-lazy-hidden' in (img.get('class') or '') or img.get('loading') == 'lazy')
                      and 'fetchpriority' in img]
        for img in first_lazy:
            say('warn', 'speed', f'{path} lazy-loads an image marked fetchpriority=high (the two cancel out; if it\'s the hero, set loading eager): {(img.get("data-src") or img.get("src") or "")[:90]}')

        for bad, label in ((r'(?:src|href)=["\']http://(?!www\.w3\.org)', 'http:// asset or link (mixed content)'),
                           (r'\blorem ipsum\b', 'lorem ipsum'), (r'\bTODO\b|\bTBD\b|\bXXX\b', 'TODO/TBD placeholder')):
            hits = re.findall(bad, h if 'href' in bad else text, re.I)
            if hits:
                say('warn', 'content', f'{path}: {len(hits)}× {label}')
        if m := re.search(r'\{(?:echo:|acf_|post_|contact_|site_|current_|wp_|url|query)[^{}\s]{0,60}\}', text):
            say('fail', 'content', f'{path} shows an unrendered dynamic tag: {m.group(0)}')
        if m := re.search(r'\[(?:tel|email|year|site_credit|contact-form|gallery|caption)[^\]]*\]', text):
            say('fail', 'content', f'{path} shows an unrendered shortcode: {m.group(0)}')
        if args.mode == 'live' and staging and staging in h.lower():
            n = h.lower().count(staging)
            say('fail', 'urls', f'{path} references the staging host {n}× (search-replace missed it)')
        if args.old:
            oldhost = urllib.parse.urlparse(args.old).netloc.lower()
            if oldhost != host.lower() and re.search(rf'(?:src|href)=["\']https?://{re.escape(oldhost)}/wp-content', h, re.I):
                say('fail', 'urls', f'{path} loads assets from the old site ({oldhost}); they vanish at cutover')

        for tag, u, rel in p.refs:
            full = urllib.parse.urljoin(url, html.unescape(u)).split('#')[0]
            if full.startswith(('http://', 'https://')):
                refs.setdefault(full, set()).add(path)

    for t, ps in titles.items():
        if len(ps) > 1:
            say('warn', 'meta', f'duplicate title on {", ".join(ps)}: {t}')
    for d, ps in descs.items():
        if len(ps) > 1:
            say('warn', 'meta', f'duplicate description on {", ".join(ps)}')

    # ---------- links and assets ----------
    big = []
    for u in sorted(refs):
        uh = urllib.parse.urlparse(u).netloc
        external = uh != host
        if uh in ('fonts.googleapis.com', 'fonts.gstatic.com') or 'gtag/js' in u or 'googletagmanager' in u:
            continue
        if external and args.skip_external:
            continue
        is_img = re.search(r'\.(jpe?g|png|webp|avif|gif|svg)(\?|$)', u, re.I)
        st, hd, _, final, _, size = fetch(u, body=bool(is_img) or not external, timeout=20)
        if not isinstance(st, int) or st >= 400:
            where = ', '.join(sorted(refs[u])[:3])
            if external and isinstance(st, int) and st in (401, 403, 405, 429, 999):
                say('warn', 'links', f'external {st} (may just block bots): {u} on {where}')
            else:
                say('fail', 'links', f'{st} {u} on {where}')
        elif is_img and size > IMG_WARN_BYTES:
            big.append((size, u))
    for size, u in sorted(big, reverse=True):
        say('warn', 'images', f'{size // 1024} KB image: {u} on {", ".join(sorted(refs[u])[:3])}')
    out['site']['refs_checked'] = len(refs)

    # ---------- site-level ----------
    st, _, robots_txt, *_ = fetch(base + '/robots.txt')  # no cache-buster: virtual robots.txt 404s with a query string
    out['site']['robots_txt'] = robots_txt
    if st == 404 and 'user-agent' in robots_txt.lower():
        say('warn', 'indexing', 'robots.txt has WordPress content but a 404 status: nginx serves the virtual robots.txt via '
            'error_page (Forge\'s `location = /robots.txt` block lacks try_files). Crawlers treat it as missing.')
    elif st != 200:
        say('warn', 'indexing', f'robots.txt returned {st}')
    elif args.mode == 'live' and re.search(r'^\s*Disallow:\s*/\s*$', robots_txt, re.M):
        say('fail', 'indexing', 'robots.txt has "Disallow: /"')
    if st == 200 and 'sitemap:' not in robots_txt.lower():
        say('warn', 'indexing', 'robots.txt has no Sitemap: line')
    home = out['pages'].get('/', {})
    if args.mode == 'prelaunch' and 'noindex' not in (home.get('robots') or '').lower():
        say('warn', 'indexing', 'home page is indexable on a pre-launch site (staging can be indexed)')
    if args.mode == 'live' and 'noindex' not in (home.get('robots') or '').lower():
        say('ok', 'indexing', 'home page is indexable')

    st, _, body404, *_ = fetch(bust(base + '/wp-launch-check-404/'))
    if st != 404:
        say('fail', 'pages', f'missing page returned {st}, not 404')
    else:
        say('ok', 'pages', '404 page returns 404')

    if base.startswith('https://'):
        st, hd, *_ = fetch('http://' + host + '/', follow=False, body=False)
        loc = hd.get('Location', '') if hd else ''
        if st in (301, 308) and loc.startswith('https://'):
            say('ok', 'https', f'http redirects to https ({st})')
        else:
            say('fail', 'https', f'http:// returned {st} {loc}')
        if args.mode == 'live':
            bare = host[4:] if host.startswith('www.') else 'www.' + host
            st, hd, *_ = fetch(f'https://{bare}/', follow=False, body=False)
            loc = hd.get('Location', '') if hd else ''
            if st in (301, 308) and urllib.parse.urlparse(loc).netloc == host:
                say('ok', 'https', f'{bare} redirects to {host}')
            else:
                say('fail' if isinstance(st, int) and st == 200 else 'warn', 'https', f'{bare} returned {st} {loc} (should 301 to {host})')
        if args.mode == 'live' and staging:
            st, hd, *_ = fetch(f'https://{staging}/', follow=False, body=False)
            loc = hd.get('Location', '') if hd else ''
            if st in (301, 308) and urllib.parse.urlparse(loc).netloc == host:
                say('ok', 'urls', f'staging host redirects to {host}')
            elif st == 200:
                say('fail', 'urls', f'staging host {staging} still serves the site (duplicate content); 301 it or remove it')
            else:
                say('warn', 'urls', f'staging host returned {st} {loc}')

    st, hd, h, final, ttfb, _ = fetch(bust(base + '/'))
    hdr = {k.lower(): v for k, v in (hd.items() if hd else [])}
    out['site']['headers'] = hdr
    out['site']['home_ttfb'] = round(ttfb, 2)
    for name, level in (('strict-transport-security', 'warn'), ('x-content-type-options', 'warn'),
                        ('referrer-policy', 'warn'), ('x-frame-options', 'warn')):
        if name not in hdr and not (name == 'x-frame-options' and 'frame-ancestors' in hdr.get('content-security-policy', '')):
            say(level, 'security', f'no {name} header')
    if ttfb > 1.0:
        say('warn', 'speed', f'home page TTFB {ttfb:.2f}s (page cache?)')
    else:
        say('ok', 'speed', f'home page TTFB {ttfb:.2f}s')
    if not re.search(r'rel=["\'](?:shortcut )?icon["\']', h):
        say('fail', 'brand', 'no favicon <link> in <head>')
    if 'apple-touch-icon' not in h:
        say('warn', 'brand', 'no apple-touch-icon')

    probes = {
        '/.git/HEAD': 'fail', '/.env': 'fail', '/wp-config.php.bak': 'fail', '/wp-config.php~': 'fail',
        '/wp-content/debug.log': 'fail', '/readme.html': 'warn', '/wp-json/wp/v2/users': 'warn',
        '/?author=1': 'warn', '/xmlrpc.php': 'warn', '/wp-content/uploads/': 'warn',
    }
    for path, level in probes.items():
        st, hd, body, final, *_ = fetch(base + path, follow=False)
        loc = (hd.get('Location', '') if hd else '')
        exposed = False
        if path == '/?author=1':
            exposed = '/author/' in loc
        elif path == '/wp-json/wp/v2/users':
            exposed = st == 200 and '"slug"' in body
        elif path == '/xmlrpc.php':
            exposed = st == 200 or (st == 405 and 'XML-RPC' in body)
        elif path == '/wp-content/uploads/':
            exposed = st == 200 and 'Index of' in body
        else:
            exposed = st == 200 and len(body) > 0
        if exposed:
            what = loc if path == '/?author=1' else f'returned {st}'
            label = 'XML-RPC enabled (brute-force target; block it unless Jetpack or an app needs it)' if path == '/xmlrpc.php' else f'{path} exposed ({what})'
            say(level, 'security', label)
    out['site']['tracking_new'] = sorted(new_tracking)
    out['site']['forms'] = forms
    if forms:
        say('ok', 'forms', 'forms found (check recipients with the MCP): ' + ', '.join(f"{f['path']} post {f['postId']} el {f.get('elementId', 'plugin')}" for f in forms))
    if not privacy_links and (forms or new_tracking):
        say('warn', 'legal', 'no link to a privacy policy, but the site collects form data or runs analytics')
    elif privacy_links:
        say('ok', 'legal', f'privacy policy linked: {sorted(privacy_links)[0]}')

    # ---------- old site comparison ----------
    if args.old:
        old = args.old.rstrip('/')
        osm, _ = sitemap_urls(old)
        orest = rest_urls(old)
        old_paths = {norm_path(u) for u in osm | orest if urllib.parse.urlparse(u).netloc == urllib.parse.urlparse(old).netloc}
        new_paths = set(out['pages']) | {norm_path(u) for u in sm | rest}
        missing = sorted(old_paths - new_paths)
        out['site']['old_paths'] = sorted(old_paths)
        for pth in missing:
            st, hd, *_ = fetch(base + pth, follow=False, body=False)
            if isinstance(st, int) and st in (301, 302, 307, 308):
                say('ok', 'redirects', f'old URL {pth} redirects ({st} -> {hd.get("Location")})')
            else:
                say('fail' if args.mode == 'live' else 'warn', 'redirects', f'old URL {pth} has no page or redirect on the new site ({st})')
        if not missing:
            say('ok', 'redirects', f'all {len(old_paths)} old URLs exist on the new site')
        st, _, oh, *_ = fetch(old + '/')
        old_tracking = tracking(oh)
        out['site']['tracking_old'] = sorted(old_tracking)
        for t in sorted(old_tracking - new_tracking):
            say('fail', 'tracking', f'old site has {t}; the new site doesn\'t')
        for t in sorted(old_tracking & new_tracking):
            say('ok', 'tracking', f'{t} carried over')
        gen = re.search(r'<!-- This site is optimized with the ([^>]+?) -|Search Engine Optimization by (Rank Math)|(The SEO Framework)', oh)
        if gen:
            out['site']['old_seo_plugin'] = next(g for g in gen.groups() if g)
    if new_tracking:
        say('ok', 'tracking', f'new site tags: {", ".join(sorted(new_tracking))}')
    else:
        say('warn', 'tracking', 'no analytics tag on the new site')

    json.dump(out, open(args.out, 'w'), indent=1, default=str)
    print(f'Crawled {len(pages)} pages, {len(refs)} unique links/assets, mode={args.mode}\n')
    for level in ('fail', 'warn', 'ok'):
        if results[level]:
            print(f'== {level.upper()} ({len(results[level])})')
            for line in results[level]:
                print('  ' + line)
            print()
    print(f'Details: {args.out}')


if __name__ == '__main__':
    main()
