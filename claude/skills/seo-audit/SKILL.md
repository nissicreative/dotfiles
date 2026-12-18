---
name: wp-seo-audit
description: >
  Audits and fixes blog SEO and answer-engine (AI search) readiness on WordPress Bricks Builder sites reached through
  the WordPress MCP: titles, meta descriptions, slugs, typos and grammar, factual consistency, images and alt text,
  categories and tags, author schema, llms.txt and robots. Works with Yoast, Rank Math, The SEO Framework or no SEO
  plugin. Produces a published report with a per-post ledger, applies approved fixes with verified, revision-backed
  edits, and keeps a list of accuracy questions for the site owner. Use whenever the user asks to audit, review, clean
  up or improve blog posts, SEO, AEO, GEO, metadata, alt text or content quality on a WordPress/Bricks site, wants to
  "check all the posts", apply fixes from an earlier audit, or apply the owner's answers to audit questions, even if
  they don't say "audit".
---

# WordPress SEO / AEO audit

An audit has two halves that need different tools. Scripts handle what is countable: lengths, duplicates, missing
fields, keyword-dump alt text, dictionary misses. Reading handles the rest: grammar, wrong facts, posts that contradict
each other, openings that never answer the question. Do both. The first real audit found most of its serious problems
(outdated tax law, a pasted article, a post ending mid-sentence) only by reading every post.

Everything stays read-only until the user asks for fixes. Then edits go in small, verified operations that WordPress
can roll back, and anything that depends on facts (law, tax, rates, ages, costs) goes to the site owner as a question
instead of being edited.

Bundled files (paths relative to this skill):

- `scripts/export.php` sends one execute-php call that returns every post with its SEO fields, images and taxonomy,
  for whichever SEO plugin is active.
- `scripts/decode.py` turns that output into `export.json` plus reading chunks.
- `scripts/crawl.py` fetches the rendered pages, robots.txt and llms.txt, and verifies redirects.
- `scripts/checks.py` runs the automated checks and writes per-post flags, typo candidates and the numeric-claims index.
- `scripts/build_report.py` and `assets/report-template.html` build the report page with the post ledger.
- `scripts/build_push.py` does a local dry run of `edits.json` and writes the self-verifying PHP batches.
- `references/plugins.md` has the field map and quirks per plugin. Read it before reporting any plugin setting.
- `references/standards.md` says what good looks like, plus the YMYL accuracy checklist.
- `references/report.md` covers how to write the report body.

## 0. Before starting

- Read the project CLAUDE.md (MCP server name, SEO plugin, site conventions, contact-detail helpers) and project memory. There may
  be an existing SEO plan, a merge plan, owner-approval rules or open owner questions. Group posts by any existing merge
  plan in the notes (`cluster`), so fixes to posts about to be retired can be weighed against that.
- The export and the fixes need `bricks/execute-php`. Check with `bricks/list-ability-status`. If the user's guidelines
  keep code execution off, ask them to enable it for this session, and remind them to turn it off at the end.
- Work in a folder in the scratchpad (`seo-audit/`). Exports contain unpublished content, so don't put them in the
  project.

## 1. Export

Read `scripts/export.php` and send everything after its first line (the PHP open tag) as the `code` of `bricks/execute-php`.
The ability rejects code containing a PHP open or close tag anywhere, even inside a comment, string or regex
(`\/?>` in a regex counts). Keep `<?` and `?>` out of anything you send.
Change `$POST_TYPE` / `$STATUS` at the top if auditing something other than published posts. The output is large, so
the harness saves it to a file and names it. Then run:

```
python3 scripts/decode.py <saved-result-file> <workdir>
```

It reports the plugin, the post count, how many posts are built in Bricks, and how many reading chunks it wrote. If the
output was truncated, export in parts (add a `'post__in'` to the query).

Bricks-built posts (`bricks_built: true`) keep their text in Bricks elements, not `post_content`. The export reads that
text for checking, but edits to them go through the Bricks abilities (load `bricks:bricks-agent-repository`), not
`build_push.py`.

## 2. Crawl and check

```
python3 scripts/crawl.py <workdir>/export.json <workdir>/crawl.json
python3 scripts/checks.py <workdir>/export.json <workdir>/checks.json --crawl <workdir>/crawl.json --brand "Site Name"
```

The crawl makes the audit plugin-agnostic: titles, descriptions, robots, schema and the author Person node come from
the rendered page, which is what Google and AI engines actually see. Check one live page for anything a plugin
setting claims, such as a tag archive's robots meta. Option keys are easy to misread; see `references/plugins.md`.

## 3. Read every post

Read each `read-NN.txt` chunk in full. While reading, write `notes.json` (format in `scripts/build_report.py`'s
docstring):

- **typos**: `[as written on the page, correction]`. Copy the wrong text exactly as it appears in the chunk, with
  enough words to be unique, because the same strings drive the fixes later. Confirm the `typo_candidates` from
  checks.json in context: most dictionary misses are names and jargon.
- **grammar**: wording problems that need judgment (fragments, run-ons, pronoun shifts, fake headings).
- **accuracy**: anything for the owner to verify (see `references/standards.md`). Use `checks.json` → `claims` to find
  the same fact stated differently in different posts; this is where answer engines lose trust in a site.
- **other**: broken things (unfinished sentences, wp-admin links, pasted articles, duplicates, wrong opening topic,
  stale guest posts).
- **cluster**: the merge-plan group, if any.

For sites with more than about 250 posts, split the chunks across parallel forks, each writing its own notes file, and
merge them. Each fork needs the notes format and the accuracy checklist.

## 4. Report

Write `body.html` following `references/report.md`, then:

```
python3 scripts/build_report.py checks.json notes.json body.html report.html --title "<Site> Blog Audit" --footer "<span>method…</span>"
```

Recount every number you quote from the script outputs, then publish the page with the Artifact tool (run the
quickstart first; the icon can be `checklist`). In the terminal, give the verdict for each area in a few lines, the
link, and a note that the page is private until shared. Offer to apply the mechanical fixes.

## 5. Fix (only when asked)

**Settle scope first.** Ask in one AskUserQuestion. These change what gets edited, and the user's answers last time
were not the obvious defaults:

- Which copy edits in the owner's voice: SEO titles and descriptions, answer-first opening sentences, removing
  boilerplate closers and casual punctuation, gender-neutral wording.
- Whether to also fix posts scheduled to be merged or retired.
- How to standardize repeated figures of speech or numbers that vary between posts. Offer the most common version,
  framed as a saying.
- What to do with tags.

Never edit an accuracy-flagged statement, and never repeat one in a new opening or description. Those wait for the
owner. New openings and descriptions may only use facts already in the post.

**Build and dry-run.** Write `edits.json` (format in `scripts/build_push.py`'s docstring), with content edits in
on-page text terms, then run:

```
python3 scripts/build_push.py export.json edits.json <workdir>/push
```

Resolve every miss it reports. Usually the phrase contains inline HTML (`<strong>FEELS</strong>`); use a `raw` edit
with the exact HTML instead. Spot-check a few `preview/<id>.html` files against the originals.

**Push.** Send each `push-NN.php` file's contents as the execute-php code. Each post reports `ID:ok` (content saved and
the md5 matched before and after), `ID:meta` (meta only), or an error. `OPFAIL` or `PREMD5` means the live content
changed since the export: re-export that post and rebuild. If the call returns nothing useful, the base64 was
corrupted in transit; resend it. The payload carries only find/replace operations, not whole posts, which keeps it
small enough to copy reliably. The last batch also writes alt text and purges known page caches.

**Site-level changes** go as direct execute-php calls: duplicates to draft, renamed slugs, redirects (use the site's
existing redirect mechanism), empty tags, the author bio and URL, and llms.txt selection. Before writing any option or
user meta, record its old value in an undo note, because WordPress keeps revisions only for post content and titles.

**Verify.**

- Re-crawl the changed posts and check titles, descriptions and openings on the live pages.
- Run `crawl.py --redirects <home> <old-slug>…` and expect one 301 each.
- Check the Person schema and llms.txt.
- Update the report: add a status line, correct anything the fixes proved wrong, and republish the same file path.
- Tell the user which side effects to expect. For example, Yoast lights may turn orange where new titles drop the old
  keyphrase, until the posts are re-saved in the editor.

## 6. Owner questions

Accuracy items become a short list for the site owner, which the user will send by text or email. Write it for the
owner:

- Plain language, grouped (tax/legal rules, numbers that differ between posts, claims to confirm, quick checks, other).
- Use post titles, not IDs.
- One line per question, answerable in a few words.
- Hand it over starting with "Written for: [owner]".

Save a project memory file with one row per question: the question, the post IDs, and the exact fix to apply for each
answer. Link it from the project's SEO plan memory. When answers arrive, apply them through the same `edits.json` →
dry run → push → verify flow, and mark the rows done.

## Gotchas

- **Line breaks.** Extracted text turns `<br>` into line breaks, so "sentence.A" in raw HTML is usually a `<br>`, not a
  missing space. Look at the raw HTML before calling something an error.
- **Shared images.** Alt text belongs to the attachment, and one image may be the featured image on several posts. Use
  `thumb_use` and write one neutral alt per shared image.
- **Unseen images.** Don't describe an image you haven't seen. If its only metadata is stock tags or a label like "Tax",
  download it and look at it first.
- **Captions.** A `<figcaption>` photo credit is a normal captioned image, not stray text.
- **Large results.** Results larger than about 25k tokens are saved to a file. That's expected for the export; decode
  from the file.
- **Bulk vs per-post edits.** Bulk meta writes go through execute-php. The per-post Yoast ability is fine for one or two
  posts.
- **Page caches.** Caches hide changes. The push purges known caches and the crawler adds a cache-busting query; if a
  change still doesn't show, purge from the cache plugin.
- **Approval rules.** Some projects require owner approval for content drafts; check memory. Mechanical fixes (typos,
  alt text, broken links) need only the user's go-ahead.
