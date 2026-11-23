---
name: bricks-init
description: >
    Initializes Claude for a Bricks Builder site reached through the WordPress
    MCP: connects the MCP server, syncs Bricks global settings to the baseline,
    seeds the utility class library, generates the WPCodeBox site-options
    snippet, and writes the project CLAUDE.md. Use when the user runs
    `/bricks-init`, adds the Bricks MCP to a new or existing site, asks to
    "set up this Bricks site", or wants to re-sync a site's Bricks settings or
    utility classes against their baseline.
---

# Bricks Init

Set up a WordPress/Bricks project so every later session starts with the
user's conventions and a site configured to their baseline. This skill holds
the user's opinions; the `bricks:` plugin skills hold the mechanics. Load the
plugin skill named in each step before calling its abilities.

The baseline lives next to this file:

- `assets/bricks-settings.json`: global settings baseline
- `assets/utility-classes.css`: starter utility classes
- `assets/theme-style.json`: settings merged into the site-wide theme style
- `assets/site-options.php`: WPCodeBox one-time options snippet

When the user changes a preference that belongs in the baseline, update these
files so future sites pick it up.

## Step 1: Connection

Check whether this session has `bricks/*` abilities (directly or through
`mcp-adapter-execute-ability`).

If not, ask for the site URL, WordPress username and application password,
then give the user this command to run in the project directory. Name the
server after the domain with dots replaced by dashes.

```sh
claude mcp add example-com -s local \
  -e WP_API_URL=https://example.com/wp-json/mcp/mcp-adapter-default-server \
  -e WP_API_USERNAME=username \
  -e WP_API_PASSWORD='app password' \
  -- npx -y @automattic/mcp-wordpress-remote@latest
```

The Abilities API setting (`abilitiesApi`) must already be on in Bricks > AI
for the server to work. Stop here and ask the user to reconnect (`/mcp`) or
restart the session, then rerun `/bricks-init`.

If the server exists but calls fail, load `bricks:bricks-ai-tab`.

## Step 2: Survey

Run in parallel:

- `bricks/get-design-context`: existing classes, variables, palettes, theme styles
- Page and template counts (whatever listing abilities are available)
- Active plugins, if an ability exposes them. If none does, fetch the homepage
  and identify the SEO plugin from its `<head>` comment: `The SEO Framework by
  Sybre Waaijer`, `This site is optimized with the Yoast SEO plugin`, or
  `Search Engine Optimization by Rank Math`

Decide whether the site is **new** (no meaningful pages, templates or classes)
or **existing**, and tell the user which you concluded. On an existing site,
nothing gets renamed or removed, and every write is shown for approval first.

Confirm WPCodeBox 2 is active. If no ability can tell, ask. If it's missing,
flag it: site-wide PHP and JS belong in WPCodeBox (CSS stays in Bricks unless
WPCodeBox is the better fit).

## Step 3: Settings

Load `bricks:bricks-settings`. Then:

1. Call `bricks/list-settings-schema` and `bricks/get-global-settings`.
2. Diff the current values against `apply` in the baseline. Ask the user to
   confirm `confirmPerSite` values (e.g. which post types Bricks is enabled for).
3. Show the differences as `key: current → baseline` and get approval.
4. Apply every approved, writable key in one `bricks/set-global-settings` call.

Keys the schema doesn't list, or that return `bricks_setting_unknown`, go on
the manual checklist, along with everything under `prerequisites` and
`manual`. Never retry `bricks_setting_excluded`.

## Step 4: Utility classes

Load `bricks:bricks-design-systems` for the write preconditions.

1. Parse `assets/utility-classes.css` into one global class per rule.
2. Compare against existing classes by name:
   - missing: create it
   - same name, same CSS: skip
   - same name, different CSS: leave it alone and report it
3. On an existing site, also report near-duplicates under a different
   convention (e.g. an existing `.u-flex` or `.d-flex`), and ask before adding
   a parallel set.
4. Create the missing classes with `batch-create-global-classes` in a
   `Utilities` category, each with its declarations as
   `_cssCustom: "%root% { ... }"`.
5. Bricks may convert simple `%root%` declarations into native controls.
   Check the returned settings, then verify a few classes (including
   `.sr-only`) with `bricks/render-elements`.

## Step 5: Theme style

Still under `bricks:bricks-design-systems`:

1. Call `bricks/get-theme-styles` and find the style with `conditions: [{ main: "any" }]`.
   If none exists, create one with that condition.
2. Fetch it by ID and diff its settings against `assets/theme-style.json`.
3. Show the differences as `path: current → baseline` and get approval. On an
   existing site, leave a differing value alone unless the user approves it.
4. Apply the approved keys with one `bricks/update-theme-style` call (settings
   deep-merge, so send only the baseline keys).

## Step 6: Regenerate CSS

CSS loading is set to external files, so load `bricks:bricks-maintenance` and
regenerate the CSS files after Steps 3 to 5 change anything.

## Step 7: Site options

Ask for the values in `assets/site-options.php`. Defaults:

- Phone numbers: digits only
- `phone_format`: `dots`
- `from_email`: `wordpress@{domain}`
- `recipient_email`: same as `contact_email`

Fill in the template. Uncomment the social URL lines that have values and
leave the rest commented. Give the user the finished snippet to run once in
WPCodeBox 2. Bricks code execution stays off, so don't try to run PHP through
Bricks.

## Step 8: Project files

Write `CLAUDE.md` in the project root (merge with any existing content):

```markdown
# {Site name}

@~/.claude/bricks-guidelines.md

## Site

- Production: {url}
- Staging: {url, if any}
- MCP server: `{server-name}`
- Built as: {new build | existing site, inherited conventions}
- SEO plugin: {The SEO Framework | Yoast | Rank Math | none} (the `wp-seo-audit` skill reads this)

## Conventions

{Naming conventions found on an existing site that differ from the guidelines,
otherwise omit this section}
```

Choose the SEO plugin this way:

- **New build:** The SEO Framework by default. Brochure sites with few pages and
  little or no blogging don't need content scoring, and TSF is lighter with no
  upsells.
- **Yoast** only if the client will blog regularly and wants writing guidance,
  or will pay for Premium features such as redirects.
- **Existing site:** keep whatever is installed. Switching means re-entering
  titles and descriptions and re-linking schema `@id`s, which is rarely worth it.

Add `ClaudeInChromeDomain({domain})` to `permissions.allow` in
`.claude/settings.json` so `bricks:bricks-browser-verify` can open the site.

## Step 9: Summary

End with three short lists: what was applied, what was skipped and why, and
the manual checklist (with where each setting lives in the Bricks admin).
