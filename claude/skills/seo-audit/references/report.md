# Writing body.html

`build_report.py` wraps `body.html` in the template (styles, both themes, the post ledger). Write `body.html` as plain
HTML using only the classes below; there's no need for CSS of your own. Load the `artifact-design` guidance via the
Artifact quickstart before the first publish, as with any page.

## Order

1. `<header class="top">`: `<span class="eyebrow">site · SEO &amp; AEO audit</span>`, `<h1>`, a `.meta-line` of spans (post count,
   date, "Read-only" or "Fixes applied"), and a `<p class="lede">` stating the verdict in two or three sentences.
2. Status (after fixes are applied): `<p class="ex good" style="max-width:none"><span class="lbl">Status</span>…</p>`.
3. Scorecard: `<div class="score">` with one `<div class="score-row">` per area: `<span class="area"><a href="#id">Area</a></span>`,
   a pill (`<span class="pill crit|warn|ok">Verdict</span>`), and `<p>` with key numbers in `<b>`.
4. Fix first: `<ol class="fixes">`, each `<li><div>Action.<span class="why">Reason.</span></div><span class="effort">15 min</span></li>`,
   ordered by impact per minute. The numbers are a priority order, which is why a numbered list fits here.
5. One `<section id="…">` per area: an `<h2>`, then `<div class="finding crit|warn|ok"><h3>…</h3><ul>…</ul></div>` blocks.
   Show before/after with `<div class="pair"><div class="ex"><span class="lbl">Typical</span>…</div><div class="ex good">…</div></div>`.
   Tables go in `<div class="tbl-scroll"><table>…</table></div>`.
6. The full typo list as a collapsible: `<details class="more"><summary>All N corrections, by post</summary><div class="inner"><div class="tbl-scroll"><table><thead><tr><th>Post</th><th>Found</th><th>Should be</th></tr></thead><tbody id="typo-body"></tbody></table></div></div></details>`.
   The script fills `#typo-body` from the notes.

## Areas

Use the user's own list of what to audit as the area names. Default for a whole site: technical
foundations (sitemap, hosts, canonicals, robots, links); titles, descriptions and headings; structured data and sharing;
site structure and internal links; images and speed; content, typos and grammar; accuracy (for the owner); answer-engine
readiness. Default for a blog: titles, descriptions and slugs; typos and grammar; accuracy; images; categories and tags;
answer-engine readiness.

Score answer-engine readiness on its own row even though its fixes overlap. Clients ask about it by name.

## Rules

- Every number on the page comes from a script output. Recount after any edit to the notes; the first audit had three
  wrong counts that a recount caught.
- Quote real examples from the site; one typical and one good example beats a paragraph of description.
- Count causes, not symptoms: "one layout line leaves 26 pages without a description" beats "26 errors".
- Name the file, setting or record to change, so each finding can be fixed without repeating the audit.
- Refer to pages by title and path, and WordPress posts by title and ID.
- Link the official source for any safety, legal or search-engine claim.
- Effort labels describe the size of the change, not a promise of time.
- When a later check shows a finding was wrong, correct the report and say so to the user.
- Footer: a short method note (what was exported, what was crawled, that every post was read).
