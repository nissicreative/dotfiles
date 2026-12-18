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
