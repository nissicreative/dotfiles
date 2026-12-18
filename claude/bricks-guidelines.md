# Bricks Guidelines

## Approach

- Follow Bricks conventions first: native element controls, then global classes, then custom CSS only when no native control covers it.
- Load the matching `bricks:` skill before working in its area.
- Reuse existing classes, variables and components before creating new ones. On an inherited site, match its naming convention even when it differs from mine.
- Run `/bricks-init` when a project has no CLAUDE.md importing this file.

## Project Notes

- Save durable project knowledge (client context, decisions, site quirks) in `docs/notes/<slug>.md` in the project folder, one fact per file, and list it in the project CLAUDE.md's Project Notes section. Don't use auto-memory for it: auto-memory is tied to this machine's path and doesn't sync.
- Gotchas that apply to every Bricks site go in this file under MCP Gotchas instead.
- `/wp-workspace-repo` moves an older project's auto-memory into `docs/notes/` and pushes the folder to a private GitHub repo.

## Code

- Site-wide CSS lives in Bricks by default: theme styles, global classes, or Bricks > Settings > Custom code > Custom CSS (not writable through the MCP, so hand me the snippet to paste). Use WPCodeBox 2 for CSS only where it's the better fit, e.g. conditional loading.
- Site-wide PHP and JS live in WPCodeBox 2, not the child theme and not Bricks Code elements.
- WPCodeBox 2 runs PHP snippets through `eval()` inside a method, so top-level `const`, `namespace` and `use` imports are syntax errors and the snippet gets auto-disabled. Use `define()`, local variables or function return values. Functions and inline `?>` HTML are fine. Test a snippet by eval'ing it inside a class method before handing it over.
- Bricks code execution stays off.
- One-time setup (like site options) runs as a WPCodeBox snippet I run manually.

## Utility Classes

- The starter library is Tailwind-named global classes in a `Utilities` category.
- Prefix with `u-` only when a name collides with WordPress, Bricks or common plugins (`.u-sticky`, `.u-hidden`), along with that class's variants.
- New utilities follow the same naming and go in the same category. Add them to `~/.claude/skills/bricks-init/assets/utility-classes.css` when they're worth having on every site.

## Typography

- Body text uses `text-wrap: pretty` and headings use `text-wrap: balance`. Set both once in the site-wide theme style (`typographyBody` and `typographyHeadings`), not per element. The baseline is `~/.claude/skills/bricks-init/assets/theme-style.json`.

## Site Data

- Contact details live in WordPress options (`contact_phone`, `contact_email`, `contact_address`, etc.). Never hardcode phone numbers, emails or addresses in Bricks content.

## Settings

- CSS loading is external files: regenerate CSS after style changes made outside the builder.
- `cssLoading`, `disableBricksCascadeLayer` and the rest of the baseline live in `~/.claude/skills/bricks-init/assets/bricks-settings.json`.

## MCP Gotchas

- `bricks/add-element` and `bricks/update-element` convert simple `%root% { prop: value }` in `_cssCustom` into native controls (`opacity` becomes `_opacity`). Native control CSS is more specific, so state rules like `%root%.is-loaded { opacity: 1 }` lose. Put state logic in one selector (`%root%:not(.is-loaded) { opacity: 0 }`) and check the returned settings.
- Elements inside query loops render with `.brxe-{id}` instead of an id; Bricks rewrites `%root%` to match.
- `bricks/update-element` deep-merges `query`, so remove stale keys by setting them to `null`.
- Random-order loops: the seed TTL key is `randomSeedTtl` (minutes, default 60). Use `"0"` for a fresh pick per request. `random_seed_ttl` is silently ignored.
- Nested CSS in `_cssCustom` doesn't survive MCP saves (`update-element`, `commit-agent-file`): braces get dropped and the rules silently vanish, sometimes on sibling elements of the one being edited. Write flat selectors and check the readback after any template or component write.
- If any existing loop on a page has a `query` without `objectType`, the MCP rejects every write to that page, even edits that don't touch the loop. Set `objectType: "post"` on that loop (pass the full query object), retry, then check the loop still renders.
- `style-manager.min.css` redefines palette colors and the generated `--text-*`/`--space-*` variables, and loads last, so MCP palette and variable edits don't show until it's rebuilt. The MCP's `regenerate-css-files` skips it, and a builder save doesn't always rebuild it. Ask me to run wp-admin Bricks > Settings > Performance > Regenerate CSS files, then confirm the file's `ver` changed. Never delete it: the `gap-*`, `p-*` and `text-*` utilities live only there.
- `bricks/set-template-settings` doesn't rebuild the template's `post-<id>.min.css` (sticky header scroll background, for example), so run `bricks/regenerate-css-files` after template-setting changes. Element writes do rebuild it.
- Element `_cssCustom` hoists `@media` blocks above the base rules in the generated CSS. Put conflicting rules in mutually exclusive media queries instead of relying on source order.
- Large base64 payloads (media, files) get corrupted when pasted into one MCP call; a 27 KB file broke. Send them in chunks with an md5 check per chunk, and compare the final file's md5. Prefer having me upload in wp-admin when the file is more than a few KB.
- Native global-class controls output as `.cls.brxe-<element>` (specificity 0,2,0) and beat the class's own custom CSS, and `bricks/update-global-class` folds declarations it can map (`text-decoration`, `grid-row`, `grid-template-rows`, others) into native controls anyway. Put hover and decoration styles in native controls (`_typography:hover`, `_background:hover`), using shorthand values like `text-decoration: underline 3px var(--signal)`. When modifier classes stack, give each one native hover settings so output order decides.
- A container with `_widthMax` also needs `_width: 100%`, or it overflows on mobile.
- The MCP can't write `{echo:...}` tags or iframes (`bricks_code_sensitive_write_forbidden`; the importer drops them as `code_capability_required`), and `bricks/preview-dynamic-tag` doesn't evaluate echo tags. Insert plain placeholders, hand me the tags to paste in the builder, and verify on the frontend. Use the native Video element for YouTube.
- Bricks loads a Google font only when a setting names it directly, not through a variable like `var(--font-serif)`, so a font used only via a variable silently falls back.
- Block defaults to `flex-direction: column` (Div defaults to row); set `_direction: row` on Block-based button rows.
- A global class's background beats the element's own `_background`; override with `%root%.classname` custom CSS.
- Nav Menu element defaults to fight: `margin-left: 30px` on top-level `li` (zero it with `menuMargin`), a 60px line-height on desktop and mobile sub-menu links (set it in `subMenuTypography` / `mobileSubMenuTypography`), and the mobile close X overlaps the first items (pad the drawer's top).
- Gap keys depend on the element type: layout elements (div, section) use `_gridGap`, non-layout elements such as `text-basic` use `_gap`. A class holding `_gridGap` outputs nothing on a text element.
- Bricks form honeypots: password managers autofill a honeypot labeled like a real field ("Website"), and Bricks then rejects the submission with a generic "An error occurred" message. Label honeypots "Leave this field blank".
- iOS 26 Safari clips `position: fixed` full-viewport hero images at the floating toolbar, leaving a band; making them taller doesn't help. Use `position: absolute; height: 100%` at `tablet_portrait` and below, and keep `fixed` on desktop only.
