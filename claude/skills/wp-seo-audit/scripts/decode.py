#!/usr/bin/env python3
"""Decode an execute-php result into export.json, and optionally split post text into reading chunks.

Usage:
  decode.py <tool-result-file-or-raw-b64> <out_dir> [--chunk-chars 60000]

The tool result is the JSON the MCP returns ({"success":..,"data":{"output":"<b64>"}}) or the bare base64.
Writes <out_dir>/export.json and <out_dir>/read-01.txt, read-02.txt, ... (post ID + slug + text) for the full read.
"""
import base64, json, sys, zlib, pathlib

src, out = sys.argv[1], pathlib.Path(sys.argv[2])
chunk = int(sys.argv[sys.argv.index('--chunk-chars') + 1]) if '--chunk-chars' in sys.argv else 60000
out.mkdir(parents=True, exist_ok=True)

raw = pathlib.Path(src).read_text() if pathlib.Path(src).exists() else src
try:
    d = json.loads(raw)
    if d.get('data', {}).get('outputTruncated'):
        sys.exit('Output was truncated: narrow the export (e.g. by post IDs) and run it in parts.')
    raw = d['data']['output']
except (json.JSONDecodeError, AttributeError, KeyError):
    pass
data = json.loads(zlib.decompress(base64.b64decode(raw.strip())))
(out / 'export.json').write_text(json.dumps(data, ensure_ascii=False, indent=1))

buf, n, part = [], 0, 1
for p in data['posts']:
    s = f"\n=== {p['id']} {p['slug']}{'  [BRICKS-BUILT]' if p['bricks_built'] else ''}\n{p['text']}\n"
    buf.append(s); n += len(s)
    if n > chunk:
        (out / f'read-{part:02d}.txt').write_text(''.join(buf)); buf, n, part = [], 0, part + 1
if buf:
    (out / f'read-{part:02d}.txt').write_text(''.join(buf))
print(f"plugin={data['plugin']} posts={len(data['posts'])} bricks_built={sum(p['bricks_built'] for p in data['posts'])} read_chunks={part if buf else part - 1}")
