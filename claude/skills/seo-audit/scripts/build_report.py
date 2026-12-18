#!/usr/bin/env python3
"""Assemble the audit report page from checks.json + notes.json + a hand-written findings fragment.

Usage: build_report.py <checks.json> <notes.json> <body.html> <out.html> --title "Acme SEO Audit" [--footer "<span>..</span>"] [--noun page]

notes.json (written while reading; keyed by the record ID as a string: a WordPress post ID, or a URL path such as
"/about" from a site crawl; every key optional):
{"posts": {"314": {"typos": [["medaition", "mediation"]], "grammar": ["..."], "accuracy": ["..."],
                   "other": ["..."], "cluster": "Alimony"}}}
Use --noun page when the audit covers more than blog posts. Notes add the flags typos / accuracy / content to each ledger row. body.html is everything above the ledger
(header, status, scorecard, fix-first, findings) built from the classes in references/report.md.
"""
import json, pathlib, sys

checks = json.load(open(sys.argv[1]))
notes = json.load(open(sys.argv[2])).get('posts', {})
body = pathlib.Path(sys.argv[3]).read_text()
a = sys.argv
title = a[a.index('--title') + 1] if '--title' in a else 'SEO Audit'
footer = a[a.index('--footer') + 1] if '--footer' in a else ''
tpl = (pathlib.Path(__file__).resolve().parent.parent / 'assets' / 'report-template.html').read_text()

for r in checks['rows']:
    n = notes.get(str(r['id']), {})
    r['typos'] = [f'{w} → {x}' for w, x in n.get('typos', [])]
    r['grammar'], r['accuracy'], r['other'] = n.get('grammar', []), n.get('accuracy', []), n.get('other', [])
    r['cluster'] = n.get('cluster', '')
    extra = (['typos'] if r['typos'] else []) + (['accuracy'] if r['accuracy'] else []) + (['content'] if r['other'] or r['grammar'] else [])
    r['flags'] = extra + r['flags']
unknown = set(notes) - {str(r['id']) for r in checks['rows']}
if unknown:
    sys.exit(f'notes.json has IDs that were not audited: {sorted(unknown)}')
noun = a[a.index('--noun') + 1] if '--noun' in a else 'post'
data = json.dumps({'cms': checks['plugin'] != 'crawl', 'rows': checks['rows'], 'flag_labels': {**checks['flag_labels'], 'content': 'Content problems'}}, ensure_ascii=False).replace('</', '<\\/')
tpl = tpl.replace('__NOUN__', noun).replace('__NOUN_CAP__', noun.capitalize())
html = tpl.replace('__TITLE__', title).replace('__BODY__', body).replace('__FOOTER__', footer).replace('__DATA__', data)
pathlib.Path(sys.argv[4]).write_text(html)
print(f"wrote {sys.argv[4]} ({len(html)//1024} KB, {len(checks['rows'])} {noun}s, {sum(len(n.get('typos', [])) for n in notes.values())} typo fixes)")
