# WordPress / Bricks

For sites reached through the WordPress MCP. Posts come from an export, which adds what the crawl can't see (SEO plugin
fields, keyphrases, tags, attachment alt text). Pages and site-wide checks come from the crawl.

- `scripts/wordpress/export.php` returns every post with its SEO fields, images and taxonomy, for whichever plugin is active.
- `scripts/wordpress/decode.py` turns that output into `export.json` plus reading chunks.
- `scripts/wordpress/build_push.py` dry-runs `edits.json` locally and writes self-verifying PHP batches.
- `references/wordpress-plugins.md` has the field map and quirks per SEO plugin. Read it before reporting any setting.

## Setup

- CLAUDE.md names the MCP server, SEO plugin, site conventions and contact-detail helpers. Group posts by any existing
  merge plan (`cluster`), so fixes to posts about to be retired can be weighed against that.
- The export and the fixes need `bricks/execute-php`. Check with `bricks/list-ability-status`. If the user's guidelines
  keep code execution off, ask them to enable it for this session, and remind them to turn it off at the end.

## Export

Read `scripts/wordpress/export.php` and send everything after its first line (the PHP open tag) as the `code` of `bricks/execute-php`.
The ability rejects code containing a PHP open or close tag anywhere, even inside a comment, string or regex
(`\/?>` in a regex counts). Keep `<?` and `?>` out of anything you send.
Change `$POST_TYPE` / `$STATUS` at the top if auditing something other than published posts. The output is large, so
the harness saves it to a file and names it. Then run:

```
python3 scripts/wordpress/decode.py <saved-result-file> <workdir>
```

It reports the plugin, the post count, how many posts are built in Bricks, and how many reading chunks it wrote. If the
output was truncated, export in parts (add a `'post__in'` to the query).

Bricks-built posts (`bricks_built: true`) keep their text in Bricks elements, not `post_content`. The export reads that
text for checking, but edits to them go through the Bricks abilities (load `bricks:bricks-agent-repository`), not
`build_push.py`.

## Crawl and check

```
python3 scripts/crawl.py posts <workdir>/export.json <workdir>/crawl.json
python3 scripts/checks.py <workdir>/export.json <workdir>/checks.json --crawl <workdir>/crawl.json --brand "Site Name"
python3 scripts/crawl.py site <home> <workdir>/site --bust
```

The last command covers pages, sitemap, links and hosts. Use a separate folder, because it writes its own `export.json`.
Run `checks.py` on it too when pages are in scope. For a blog-only audit, use `--noun post` in the report. Check one live
page for anything a plugin setting claims, such as a tag archive's robots meta: option keys are easy to misread.

## Fix

Extra scope question: what to do with tags. Write `edits.json` from the approved notes, then:

**Build and dry-run.** Write `edits.json` (format in `scripts/wordpress/build_push.py`'s docstring), with content edits in
on-page text terms, then run:

```
python3 scripts/wordpress/build_push.py export.json edits.json <workdir>/push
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

After pushing, expect side effects and tell the user: Yoast lights may turn orange where new titles drop the old
keyphrase, until the posts are re-saved in the editor.

## Gotchas

- **Shared images.** Alt text belongs to the attachment, and one image may be the featured image on several posts. Use
  `thumb_use` and write one neutral alt per shared image.
- **Unseen images.** If an image's only metadata is stock tags or a label like "Tax", download it and look at it first.
- **Captions.** A `<figcaption>` photo credit is a normal captioned image, not stray text.
- **Large results.** Results larger than about 25k tokens are saved to a file. That's expected for the export; decode
  from the file.
- **Bulk vs per-post edits.** Bulk meta writes go through execute-php. The per-post Yoast ability is fine for one or two.
- **Page caches.** The push purges known caches and the crawler can add a cache-busting query. If a change still doesn't
  show, purge from the cache plugin.
