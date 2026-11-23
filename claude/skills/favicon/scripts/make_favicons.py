#!/usr/bin/env python3
"""Build a RealFaviconGenerator-compatible favicon package from a logomark SVG.

Standard library only. PNGs are rasterized by headless Chrome; the ICO is packed here.

Outputs (in --out):
  favicon.svg, favicon.ico (16/32/48), favicon-96x96.png      tile with a large mark (square unless --radius)
  apple-touch-icon.png (180)                                  full-bleed square, medium mark
  web-app-manifest-192x192.png, web-app-manifest-512x512.png  full-bleed square, mark inside the maskable safe zone
  site.webmanifest, head.html
Plus a preview sheet (PNG) written next to --out unless --preview is given.
"""

import argparse
import base64
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

DEFAULT_CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def parse_mark(path):
    with open(path, encoding="utf-8") as f:
        src = f.read()

    src = re.sub(r"<\?xml[^>]*\?>", "", src)
    src = re.sub(r"<!DOCTYPE[^>]*>", "", src, flags=re.I)
    src = re.sub(r"<!--.*?-->", "", src, flags=re.S)

    root = re.search(r"<svg\b([^>]*)>", src, flags=re.S)

    if not root:
        sys.exit(f"No <svg> root found in {path}")

    attrs = root.group(1)
    inner = src[root.end():src.rfind("</svg>")]

    vb = re.search(r'viewBox\s*=\s*"([^"]+)"', attrs)

    if vb:
        x, y, w, h = [float(n) for n in re.split(r"[\s,]+", vb.group(1).strip())]
    else:
        w = float(re.search(r'width\s*=\s*"([\d.]+)', attrs).group(1))
        h = float(re.search(r'height\s*=\s*"([\d.]+)', attrs).group(1))
        x = y = 0.0

    return (x, y, w, h), inner


def recolor(content, pairs):
    for pair in pairs:
        old, new = pair.split("=", 1)
        content = re.sub(re.escape(old), new, content, flags=re.I)

    return content


def scope(content, prefix):
    classes = set()

    for attr in re.findall(r'class\s*=\s*"([^"]*)"', content):
        classes.update(attr.split())

    ids = set(re.findall(r'\bid\s*=\s*"([^"]+)"', content))

    def rename_classes(m):
        return 'class="' + " ".join(prefix + c for c in m.group(1).split()) + '"'

    content = re.sub(r'class\s*=\s*"([^"]*)"', rename_classes, content)

    for c in sorted(classes, key=len, reverse=True):
        content = re.sub(r"\." + re.escape(c) + r"(?![\w-])", "." + prefix + c, content)

    for i in ids:
        content = re.sub(r'\bid\s*=\s*"' + re.escape(i) + '"', f'id="{prefix}{i}"', content)
        content = content.replace(f"#{i})", f"#{prefix}{i})").replace(f'"#{i}"', f'"#{prefix}{i}"')

    return content


def tile_body(mark, bg, fill, box_w, box_h, radius=0):
    (x, y, w, h), inner = mark

    mx = (100 - box_w) / 2
    my = (100 - box_h) / 2
    fill_attr = f' fill="{fill}"' if fill else ""
    rx = f' rx="{radius:g}"' if radius else ""

    return (
        f'<rect width="100" height="100"{rx} fill="{bg}"/>'
        f'<svg x="{mx:.3f}" y="{my:.3f}" width="{box_w:.3f}" height="{box_h:.3f}" '
        f'viewBox="{x:g} {y:g} {w:g} {h:g}"{fill_attr}>{inner}</svg>'
    )


def wrap(body, size=None):
    dims = f' width="{size}" height="{size}"' if size else ""

    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"{dims}>{body}</svg>'


def tile(mark, bg, fill, box_w, box_h, radius=0, size=None):
    return wrap(tile_body(mark, bg, fill, box_w, box_h, radius), size)


def fit_max(mark, pct):
    _, _, w, h = mark[0]
    k = pct / max(w, h)

    return w * k, h * k


def fit_circle(mark, diameter_pct):
    _, _, w, h = mark[0]
    k = diameter_pct / math.hypot(w, h)

    return w * k, h * k


def chrome_bin(arg):
    path = arg or os.environ.get("CHROME") or DEFAULT_CHROME

    if not (os.path.exists(path) or shutil.which(path)):
        sys.exit(f"Chrome not found at {path}. Pass --chrome or set CHROME.")

    return path


def render_pngs(chrome, jobs, workdir):
    page = os.path.join(workdir, "render.html")
    payload = json.dumps(jobs)

    with open(page, "w", encoding="utf-8") as f:
        f.write(
            "<!doctype html><html><body><script>\n"
            f"const jobs = {payload};\n"
            "(async () => {\n"
            "  const out = {};\n"
            "  for (const j of jobs) {\n"
            "    const img = new Image();\n"
            "    img.src = 'data:image/svg+xml;base64,' + btoa(unescape(encodeURIComponent(j.svg)));\n"
            "    await img.decode();\n"
            "    const c = document.createElement('canvas');\n"
            "    c.width = c.height = j.size;\n"
            "    c.getContext('2d').drawImage(img, 0, 0, j.size, j.size);\n"
            "    out[j.key] = c.toDataURL('image/png');\n"
            "  }\n"
            "  document.body.textContent = '@@' + JSON.stringify(out) + '@@';\n"
            "})();\n"
            "</script></body></html>"
        )

    result = subprocess.run(
        [
            chrome, "--headless=new", "--disable-gpu", "--no-first-run",
            f"--user-data-dir={os.path.join(workdir, 'profile')}",
            "--virtual-time-budget=10000", "--dump-dom", f"file://{page}",
        ],
        capture_output=True, text=True, timeout=120,
    )

    match = re.search(r"@@(.*)@@", result.stdout, flags=re.S)

    if not match:
        sys.exit(f"Chrome render failed.\n{result.stderr[-2000:]}")

    data = json.loads(match.group(1))

    return {k: base64.b64decode(v.split(",", 1)[1]) for k, v in data.items()}


def pack_ico(pngs):
    header = struct.pack("<HHH", 0, 1, len(pngs))
    offset = 6 + 16 * len(pngs)
    entries = b""
    body = b""

    for size, data in pngs:
        dim = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset)
        body += data
        offset += len(data)

    return header + entries + body


def screenshot_preview(chrome, svgs, path, workdir):
    def img(svg, px, style=""):
        uri = "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()

        return f'<img src="{uri}" width="{px}" height="{px}" style="{style}">'

    fav, touch, mask = svgs["favicon"], svgs["touch"], svgs["maskable"]
    dark = svgs.get("dark") or fav
    cap = 'style="font:11px -apple-system,sans-serif;color:#888;margin:4px 0 0"'
    html = f"""<!doctype html><html><body style="margin:0;padding:20px;background:#fff">
<div style="display:flex;gap:28px;align-items:end">
  <div>{img(fav, 16)}<p {cap}>16</p></div><div>{img(fav, 32)}<p {cap}>32</p></div>
  <div>{img(fav, 64)}<p {cap}>favicon.svg</p></div>
  <div>{img(touch, 120, "border-radius:22%")}<p {cap}>apple-touch (iOS mask)</p></div>
  <div>{img(mask, 120, "border-radius:50%")}<p {cap}>maskable (circle)</p></div>
  <div>{img(mask, 120, "border-radius:28%")}<p {cap}>maskable (squircle)</p></div>
</div>
<div style="display:flex;gap:16px;align-items:center;background:#202124;padding:14px 20px;margin:20px -20px 0">
  {img(dark, 16)}<span style="font:12px sans-serif;color:#ddd">Dark tab bar{" (dark variant)" if svgs.get("dark") else ""}</span>
  <span style="width:30px"></span>{img(dark, 32)}
</div>
<div style="display:flex;gap:16px;align-items:center;background:#f1f3f4;padding:14px 20px;margin:0 -20px">
  {img(fav, 16)}<span style="font:12px sans-serif;color:#333">Light tab bar</span>
  <span style="width:30px"></span>{img(fav, 32)}
</div></body></html>"""

    page = os.path.join(workdir, "preview.html")

    with open(page, "w", encoding="utf-8") as f:
        f.write(html)

    subprocess.run(
        [
            chrome, "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars",
            f"--user-data-dir={os.path.join(workdir, 'profile')}",
            "--window-size=760,330", f"--screenshot={path}", f"file://{page}",
        ],
        capture_output=True, timeout=120,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("mark", help="Logomark SVG")
    p.add_argument("--out", required=True, help="Output folder (files go to the site's web root)")
    p.add_argument("--bg", required=True, help="Tile background color")
    p.add_argument("--fill", help="Default fill for mark shapes without their own fill")
    p.add_argument("--recolor", action="append", default=[], metavar="OLD=NEW", help="Replace a color in the mark (repeatable)")
    p.add_argument("--name", required=True, help="Manifest name / apple-mobile-web-app-title")
    p.add_argument("--short-name", help="Manifest short_name (defaults to --name)")
    p.add_argument("--favicon-size", type=float, default=78, help="Mark's larger side as %% of the rounded tile (default 78)")
    p.add_argument("--radius", type=float, default=0, help="Corner radius of the browser-icon tile, %% of size (default 0, square)")
    p.add_argument("--touch-size", type=float, default=66, help="Mark's larger side as %% of the apple-touch tile (default 66)")
    p.add_argument("--safe-zone", type=float, default=80, help="Maskable safe-zone circle diameter, %% (default 80)")
    p.add_argument("--dark-bg", help="Tile background in dark mode; adds a prefers-color-scheme variant to favicon.svg")
    p.add_argument("--dark-fill", help="Default mark fill in dark mode (defaults to --fill)")
    p.add_argument("--dark-recolor", action="append", default=[], metavar="OLD=NEW", help="Color replacement for the dark variant (repeatable; defaults to --recolor)")
    p.add_argument("--theme-color", help="Manifest theme_color (defaults to --bg)")
    p.add_argument("--preview", help="Preview PNG path (default: <out>-preview.png)")
    p.add_argument("--chrome", help="Chrome binary")
    args = p.parse_args()

    raw = parse_mark(args.mark)
    mark = (raw[0], recolor(raw[1], args.recolor))
    dark_mark = None

    if args.dark_bg:
        dark_mark = (raw[0], scope(recolor(raw[1], args.dark_recolor or args.recolor), "dk-"))
    chrome = chrome_bin(args.chrome)
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)

    fav_w, fav_h = fit_max(mark, args.favicon_size)
    touch_w, touch_h = fit_max(mark, args.touch_size)
    mask_w, mask_h = fit_circle(mark, args.safe_zone)

    def favicon(size=None):
        return tile(mark, args.bg, args.fill, fav_w, fav_h, args.radius, size)

    def favicon_dark(size=None):
        return tile(dark_mark, args.dark_bg, args.dark_fill or args.fill, fav_w, fav_h, args.radius, size)

    def favicon_file():
        if not dark_mark:
            return favicon()

        light = tile_body(mark, args.bg, args.fill, fav_w, fav_h, args.radius)
        dark = tile_body(dark_mark, args.dark_bg, args.dark_fill or args.fill, fav_w, fav_h, args.radius)
        css = "<style>.dk{display:none}@media (prefers-color-scheme:dark){.lt{display:none}.dk{display:inline}}</style>"

        return wrap(f'{css}<g class="lt">{light}</g><g class="dk">{dark}</g>')

    def touch(size=None):
        return tile(mark, args.bg, args.fill, touch_w, touch_h, 0, size)

    def maskable(size=None):
        return tile(mark, args.bg, args.fill, mask_w, mask_h, 0, size)

    with open(os.path.join(out, "favicon.svg"), "w", encoding="utf-8") as f:
        f.write(favicon_file() + "\n")

    jobs = [
        {"key": "ico16", "size": 16, "svg": favicon(16)},
        {"key": "ico32", "size": 32, "svg": favicon(32)},
        {"key": "ico48", "size": 48, "svg": favicon(48)},
        {"key": "favicon-96x96.png", "size": 96, "svg": favicon(96)},
        {"key": "apple-touch-icon.png", "size": 180, "svg": touch(180)},
        {"key": "web-app-manifest-192x192.png", "size": 192, "svg": maskable(192)},
        {"key": "web-app-manifest-512x512.png", "size": 512, "svg": maskable(512)},
    ]

    workdir = tempfile.mkdtemp(prefix="favicon-")

    try:
        pngs = render_pngs(chrome, jobs, workdir)

        for key, data in pngs.items():
            if key.endswith(".png"):
                with open(os.path.join(out, key), "wb") as f:
                    f.write(data)

        with open(os.path.join(out, "favicon.ico"), "wb") as f:
            f.write(pack_ico([(16, pngs["ico16"]), (32, pngs["ico32"]), (48, pngs["ico48"])]))

        preview = args.preview or out.rstrip("/") + "-preview.png"
        svgs = {"favicon": favicon(), "touch": touch(), "maskable": maskable()}
        svgs["dark"] = favicon_dark() if dark_mark else None
        screenshot_preview(chrome, svgs, preview, workdir)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)

    manifest = {
        "name": args.name,
        "short_name": args.short_name or args.name,
        "icons": [
            {"src": "/web-app-manifest-192x192.png", "sizes": "192x192", "type": "image/png", "purpose": "maskable"},
            {"src": "/web-app-manifest-512x512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
        "theme_color": args.theme_color or args.bg,
        "background_color": args.bg,
        "display": "standalone",
    }

    with open(os.path.join(out, "site.webmanifest"), "w", encoding="utf-8") as f:
        f.write(json.dumps(manifest, indent=2) + "\n")

    head = (
        '<link rel="icon" type="image/png" href="/favicon-96x96.png" sizes="96x96" />\n'
        '<link rel="icon" type="image/svg+xml" href="/favicon.svg" />\n'
        '<link rel="shortcut icon" href="/favicon.ico" />\n'
        '<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png" />\n'
        f'<meta name="apple-mobile-web-app-title" content="{args.name}" />\n'
        '<link rel="manifest" href="/site.webmanifest" />\n'
    )

    with open(os.path.join(out, "head.html"), "w", encoding="utf-8") as f:
        f.write(head)

    for name in sorted(os.listdir(out)):
        print(f"{name:32} {os.path.getsize(os.path.join(out, name)):>7} bytes")

    print(f"\nPreview: {preview}")


if __name__ == "__main__":
    main()
