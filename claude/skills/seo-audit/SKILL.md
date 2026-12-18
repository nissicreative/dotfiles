---
name: seo-audit
description: >
  Audits and fixes SEO and answer-engine readiness (AEO/GEO: ChatGPT, Perplexity, Claude, Google AI answers) on any
  website: Laravel/Blade/Livewire apps, WordPress and Bricks sites, static sites, or just a URL. Crawls the live pages,
  reads every one, and covers titles, meta descriptions, headings, canonicals, sitemap, robots and AI crawler access,
  structured data, Open Graph, images and alt text, internal links, typos, and facts that contradict each other.
  Publishes a report with a fix-first list and a per-page ledger, applies approved fixes in code or through the
  WordPress MCP, and keeps a list of accuracy questions for the site owner. Use whenever the user asks to audit, review
  or improve SEO, AEO, GEO, AI search visibility, metadata, schema, sitemaps, alt text, blog posts or content quality,
  asks "why aren't we ranking" or "is this site ready for AI search", wants to apply fixes from an earlier audit, or
  has the owner's answers to audit questions, even if they don't say "audit".
---

# SEO / AEO audit

An audit has two halves that need different tools. Scripts handle what is countable: lengths, duplicates, missing tags,
broken links. Reading handles the rest: wrong facts, pages that contradict each other, openings that never answer the
question, safety advice that is out of date. Do both. On every audit so far the most serious content problems were
found only by reading every page.

Everything stays read-only until the user asks for fixes. Anything that depends on facts (law, tax, health, safety,
prices, rates) goes to the site owner as a question instead of being edited.

SEO and AEO are one audit because they share the crawl, the pages and most of the fixes. If the user wants only one
(`/seo-audit aeo`), run the same crawl and reading, then report only the areas marked for it in
`references/standards.md`. Measuring whether AI tools actually cite the site is a different job (repeated prompts over
time); say so if asked, and don't imply this audit measures it.

## Pick the platform

| Site | Read | Page list comes from | Fixes go through |
|---|---|---|---|
| Laravel (`artisan` in the project) | `references/laravel.md` | crawl + `route:list` | Blade, routes, config, with tests |
| WordPress / Bricks (WordPress MCP) | `references/wordpress.md` | MCP export for posts, crawl for everything else | MCP, verified batches |
| Anything else, or only a URL | nothing more | crawl | a list of recommendations, or the code if it's here |

Shared files (paths relative to this skill):

- `scripts/crawl.py` fetches rendered pages and checks the site as a whole. Its docstring lists every option.
- `scripts/checks.py` writes per-page flags, typo candidates and the numeric-claims index.
- `scripts/build_report.py` and `assets/report-template.html` build the report page with the ledger.
- `references/standards.md` says what good looks like, by page type, and has the accuracy checklist. Read it before
  judging anything.
- `references/report.md` covers how to write the report body.

## 0. Before starting

- Read the project CLAUDE.md and project memory. There may be an existing SEO plan, owner-approval rules, known quirks
  or open owner questions.
- Read the platform reference.
- Work in a folder in the scratchpad (`seo-audit/`), not in the project. Exports can contain unpublished content.
- Audit the production site, since that is what search engines see. Use a local or staging copy to verify fixes.

## 1. Crawl and check

```
python3 scripts/crawl.py site https://example.com <workdir> --external
python3 scripts/checks.py <workdir>/export.json <workdir>/checks.json --crawl <workdir>/crawl.json --brand "Site Name"
```

The crawl finds pages from the sitemap, internal links and `--urls`. Compare its page list with the platform's own list
of routes or posts: a page missing from the crawl is an orphan, and a page you didn't expect is a finding too. Add
`--bot-ua` on sites the user owns to see whether a firewall turns AI crawlers away. Use `--exclude` for areas that
shouldn't be audited, and `--post-pattern` if articles live under an unusual path.

Flags are hints. Before reporting one, decide whether it matters for that page: `low-html` on an order form is normal,
on an article it means the text is in an image or rendered by JavaScript.

## 2. Read every page

Read each `read-NN.txt` in full, in pieces small enough that the output isn't truncated (about 22,000 characters per
command). Text repeated across pages is listed once at the top. While reading, write `notes.json` (format in
`scripts/build_report.py`'s docstring):

- **typos**: `[as written on the page, correction]`. Copy the wrong text exactly, with enough words to be unique,
  because the same strings drive the fixes. Confirm the `typo_candidates` from checks.json in context: most dictionary
  misses are names and jargon.
- **grammar**: wording problems that need judgment.
- **accuracy**: anything for the owner to verify. Use `checks.json` → `claims`, and compare facts between pages, the
  business rules in the code or CLAUDE.md, and structured data. Contradictions are where answer engines lose trust.
- **other**: broken things (text inside images, placeholder text, dead offers, unfinished sentences, duplicates).
- **cluster**: a merge-plan or topic group, if any.

Check safety, legal and health advice against the primary source itself before flagging it, and state it only as strongly
as that source does. Search summaries overstate: on one audit they implied an EPA ban that EPA's own page doesn't make.
Look at an image before describing it or claiming it contains text.

For more than about 250 pages, and only if the user agrees to subagents, split the chunks and merge the notes files.

## 3. Report

Write `body.html` following `references/report.md`, then:

```
python3 scripts/build_report.py checks.json notes.json body.html report.html --title "<Site> SEO Audit" --noun page --footer "<span>method…</span>"
```

Recount every number you quote from the script outputs, then publish the page privately with whichever artifact tool the
session has (or give the file path if there is none). In the reply, give the verdict for each area in a few lines, the
link, and a note that the page is private until shared. Offer to apply the mechanical fixes.

## 4. Fix (only when asked)

**Settle scope first**, in one AskUserQuestion, covering only what is really open:

- Which copy edits in the owner's voice: titles and descriptions, answer-first openings, boilerplate.
- Whether to include pages that are about to be merged or retired.
- How to standardize names, numbers or figures of speech that vary between pages.
- Platform choices listed in the platform reference.

Never edit an accuracy-flagged statement, and never repeat one in a new title, description or schema. New copy may only
use facts already on the site. Then follow the platform reference, which covers how to apply changes and undo them.

**Verify** on rendered pages, not settings:

- Re-run the crawl and checks, and compare flag counts with the first run.
- Run `crawl.py redirects <home> <old-path>…` for retired or renamed URLs and expect one 301 each.
- Update the report: add a status line, correct anything the fixes proved wrong, and republish to the same artifact.

## 5. Owner questions

Accuracy items become a short list for the site owner, which the user will send by text or email. Write it for the
owner:

- Safety and legal items first, then numbers that differ between pages, claims to confirm, quick checks.
- Use page titles, not IDs or paths.
- One line per question, answerable in a few words.
- Hand it over starting with "Written for: [owner]".

Save a project memory file with one row per question: the question, the pages, and the exact fix for each answer. When
answers arrive, apply them through the same fix and verify steps, and mark the rows done.

## Gotchas

- **Line breaks.** Extracted text turns `<br>` into line breaks. Look at the raw HTML before calling something a missing
  space.
- **Empty versus missing alt.** `alt=""` is correct for decorative images. Only a missing attribute is an error.
- **Background images.** CSS backgrounds aren't `<img>` tags, so the image checks don't see them and neither does image
  search. Check templates when a visual page reports few images.
- **Page caches** hide changes. Use `--bust` or purge.
- **Approval rules.** Some projects require owner approval for content drafts. Mechanical fixes (typos, alt text, broken
  links) need only the user's go-ahead.
