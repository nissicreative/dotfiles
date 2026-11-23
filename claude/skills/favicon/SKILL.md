---
name: favicon
description: >
  Build a complete favicon package (favicon.svg, favicon.ico, 96px PNG, apple-touch-icon,
  maskable web-app-manifest icons, site.webmanifest and head markup) from a logomark SVG,
  locally, with the same files and markup RealFaviconGenerator exports, plus an optional
  dark-mode variant in favicon.svg. Then wires it into a WordPress site through a WPCodeBox
  head snippet. Use when the user runs `/favicon`, asks to make, prep or update a favicon,
  site icon, touch icon or app icon, mentions RealFaviconGenerator, or wants a dark-mode favicon.
---

# Favicon

`scripts/make_favicons.py` (Python 3 standard library plus Google Chrome, no npm) turns a
logomark SVG into the file set RealFaviconGenerator exports, so the existing RFG head snippet
works unchanged:

| File | Shape | Notes |
| --- | --- | --- |
| `favicon.svg` | browser tile, large mark | Carries the dark variant when `--dark-bg` is given |
| `favicon.ico` | browser tile | 16, 32 and 48px PNG-in-ICO |
| `favicon-96x96.png` | browser tile | |
| `apple-touch-icon.png` | full-bleed square, medium mark | Opaque, so iOS never adds black corners |
| `web-app-manifest-192x192.png`, `-512x512.png` | full-bleed square, mark inside the maskable safe zone | Survives Android's circle and squircle crops |
| `site.webmanifest`, `head.html` | | Manifest colors come from the tile, not RFG's `#ffffff` default |

It also writes a preview sheet (`<out>-preview.png`) showing 16/32px, the iOS mask, both
maskable crops and light and dark tab bars.

## Step 1: Gather inputs

- **Mark.** Find the logomark SVG in the project (often `assets/*-mark-color.svg`). Use the
  color variant, not a `-ui` variant whose colors depend on `currentColor` or CSS variables.
  Read it, and note which shapes have no fill (they render black) and which colors are set.
- **Colors.** Tile background, mark fill and any accent recolors. Take them from the project's
  palette (CLAUDE.md, palette docs, Bricks palette) and confirm them with the user if not given.
  A dark tile with a light mark reads on both light and dark tab bars, so most sites need no
  dark variant.
- **Dark variant.** Only when the user asks or the brand calls for it (for example a
  light tile that vanishes on dark tab bars). It applies to `favicon.svg` only; PNGs and ICO
  can't switch, and Safari ignores SVG favicons.
- **Name.** `--name` becomes the manifest `name` and `apple-mobile-web-app-title`; `--short-name`
  (12 characters or fewer) is the home-screen label.

## Step 2: Generate

Write to the scratchpad first:

```bash
python3 ~/.claude/skills/favicon/scripts/make_favicons.py path/to/mark.svg \
  --out <scratchpad>/favicon \
  --bg "#24382B" --fill "#F1EFE6" --recolor "#ffd100=#D1A865" \
  --name "Awakening" --short-name "Awakening"
```

Options:

- `--recolor OLD=NEW` (repeatable) replaces a color anywhere in the mark, including `<style>` rules.
- `--fill` sets the color of shapes with no fill of their own.
- `--radius N` rounds the browser tile's corners (percent of size). Default `0`, square.
- `--favicon-size 78`, `--touch-size 66`, `--safe-zone 80` set the mark's size per tile
  (percent). Raise `--favicon-size` for thin marks that blur at 16px.
- `--dark-bg`, `--dark-fill`, `--dark-recolor` add the dark variant. The dark copy's CSS
  classes and IDs are prefixed so they can't collide with the light copy.
- `--theme-color` overrides the manifest `theme_color` (defaults to `--bg`).
- `--chrome` or `CHROME=` if Chrome isn't at the default macOS path.

## Step 3: Review

Read the preview PNG and check that the mark is legible at 16px, sits optically centered, and
isn't clipped in the circle crop. Show it to the user. Adjust sizes or colors and rerun until
they approve; don't deploy an unapproved icon.

## Step 4: Save and deploy

1. Copy the package into the project (for example `assets/favicon/`), excluding the preview.
2. The files belong in the **web root** (`/favicon.ico` is requested there by browsers even
   without a tag). The WordPress MCP can't write there; `bricks/upload-media` only writes to
   the Media Library. Ask the user to upload the files (SFTP, Forge, hosting file manager),
   leaving `head.html` out.
3. Head markup goes in a WPCodeBox HTML snippet on the Frontend Header hook. Use
   `wpcodebox/search-snippets` or `wpcodebox/list-snippets` to find an existing "Favicon"
   snippet. If one exists, compare its code with `head.html` and update it only if it differs
   (usually just `apple-mobile-web-app-title`). If none exists, create one with
   `wpcodebox/create-snippet` (type HTML, hook Frontend Header, run always) and confirm with the
   user before enabling it. Without WPCodeBox, give the user `head.html` to paste into their
   head-code location.
4. If WordPress' own Site Icon (Settings > General) is set, WordPress prints competing icon
   tags. Tell the user to clear it.

## Step 5: Verify

```bash
B=https://example.com
for f in favicon.svg favicon.ico favicon-96x96.png apple-touch-icon.png site.webmanifest \
  web-app-manifest-192x192.png web-app-manifest-512x512.png; do
  printf "%-30s " $f; curl -s -o /dev/null -w "%{http_code} %{content_type}\n" $B/$f
done
curl -s $B/ | grep -iE '<link[^>]+(icon|manifest)|apple-mobile-web-app-title'
```

Every file should return 200 with an image, SVG or manifest content type, and the head should
show one set of tags. Point the user to https://realfavicongenerator.net/checker for a final
check. Browsers cache favicons hard, so tell them to check in a private window.
