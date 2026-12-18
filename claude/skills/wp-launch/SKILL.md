---
name: wp-launch
description: >
  Pre-launch review, cutover and post-launch verification for a WordPress/Bricks site moving from a staging hostname
  to its production domain (Forge + Cloudflare by default). Crawls every page and asset, compares against the old
  site (URLs, analytics and verification tags), checks DNS and email authentication, runs browser checks for layout,
  contrast and lazy-loaded heroes, inspects forms, SMTP, SEO plugin and Bricks settings through the WordPress MCP,
  then walks the cutover step by step and verifies the live site. Use when the user asks to launch, go live, "make
  this site live", do a pre-launch or final review, check a site before cutover, switch DNS or the domain, migrate
  staging to production, or verify a site after launch.
---

# WordPress launch

A launch has three phases with different rules:

1. **Review** is read-only. Find everything, report it, change nothing.
2. **Fix** happens only for the items the user approves. Each fix is verified on the rendered page.
3. **Cutover** is mostly the user's hands: DNS, host panel, SSH. Claude prepares the exact commands, waits for
   each block to be done, does its own MCP steps, and verifies.

Bundled files (paths relative to this skill):

- `scripts/crawl.py` crawls every page from the sitemap plus the REST API. It checks meta, H1s, OG tags, alt
  text, lazy heroes, unrendered tags and shortcodes, every link and asset, image weight, robots and sitemap, the
  404 page, https/www/staging redirects, security headers, exposed files, user enumeration, forms, the privacy link
  and analytics. With `--old`, it also compares URLs and tracking tags against the site being replaced. `--mode
  live` flips the indexing expectations and fails on any staging hostname.
- `scripts/dns_check.py` reports nameservers, A records (and whether Cloudflare proxies them), MX, SPF, DMARC,
  DKIM on common selectors, return-path subdomains and CAA.
- `scripts/browser-checks.js` runs in the Chrome `javascript_tool`. At 375 and 1280 px it checks overflow, broken
  images, lazy images above the fold, the mobile menu toggle and WCAG contrast.
- `references/checklist.md` lists every check, where its evidence comes from, and the fix that worked.
- `references/cutover.md` is the cutover runbook, including rollback.
- `assets/` holds reusable WPCodeBox snippets: `ga4.html`, `hide-user-enumeration.php`, `recompress-images.php`
  and `staging-redirect.php`.

## 0. Before starting

- Read the project CLAUDE.md and memory for the production and staging URLs, the MCP server, the SEO plugin, the
  budget and scope notes, client approvals, and open items. Ask only for what's missing, in one AskUserQuestion:
  the old site URL (if any), the host, the DNS provider, and the client's email address.
- Work in `launch/` in the scratchpad.
- Load the `bricks:` skill for an area before writing to it: `bricks-settings`, `bricks-forms`,
  `bricks-maintenance` or `bricks-media-assets`.

## 1. Review

Run these in parallel:

```
python3 scripts/crawl.py https://STAGING --old https://PROD --out launch/crawl.json
python3 scripts/dns_check.py PROD --json launch/dns-before.json
```

Drop `--old` for a brand-new domain. Then, through the MCP:

- `bricks/get-system-information` (plugins, Bricks and WordPress versions, `cssLoading`),
  `bricks/get-global-settings` (`disableSeo`, `disableOpenGraph`, `disableSkipLinks`) and
  `bricks/get-reading-settings`.
- `wpcodebox/list-errored-snippets`, and `wpcodebox/search-snippets` for the staging hostname.
- For each form in `crawl.json` → `site.forms`, call `bricks/get-form-config` and `bricks/list-form-submissions`.
- The SMTP log (`wp-mail-smtp/get-debug-events` if WP Mail SMTP is installed).
- The SEO plugin's per-page data, if crawl flags meta problems.

Browser: load the Chrome tools in one ToolSearch. Open the site in a new tab, set `PATHS` in
`browser-checks.js` to the keys of `crawl.json` → `pages`, and run it with `javascript_tool`. The `PATHS` array
is near the top of the script; drop the comment lines when pasting. Read console errors on two or three pages. Close the tab when done.

Then go through `references/checklist.md` row by row. Anything the scripts and MCP can't settle is an `ask` item.
Collect all of them for the end of the report, and don't ask them one by one.

## 2. Report

The user reads this in the terminal. Group it as **Fix before cutover**, **Worth fixing**, **Nits**,
**What passed** (one compact paragraph), **Doesn't apply** (one line), and **Need from you** (the `ask` items).
For every finding, include:

- what's wrong, with the real URL, element ID or record value as evidence,
- the fix, and who does it: Claude via the MCP, a snippet, or the user in a named admin screen.

End by saying which items Claude can do and which need the user. Change nothing yet. If the user wants a page for
the client or their team, publish it as an Artifact.

## 3. Fix (only what's approved)

- Use the recipes in `references/checklist.md`. Re-fetch the page or setting after each change and confirm the
  rendered output, not just the ability's response.
- **WPCodeBox:** `create-snippet` always creates a snippet disabled. Enable always-on snippets the user asked for
  with `enable-snippet`. One-time snippets (like `recompress-images.php`) need Run type "Manual (On Demand)", and
  the MCP can't set run type. Create them guarded by an option, then hand the user two clicks: set Manual, then
  Run. That also matches the user's rule that they run one-time snippets themselves.
- **Content:** Write meta from the page's own copy. Don't put prices or phone numbers in meta, so a later change
  only needs a page edit. Never invent facts.
- Log each change in project memory: what, where, and the snippet or element IDs.

## 4. Cutover

Follow `references/cutover.md`.

1. Fill in its variables and confirm them with the user.
2. Check the gate in step 0.
3. Give the user the next block of **[you]** steps, with exact commands, and wait for them to say it's done.
4. Do the **[Claude]** steps, then move to the next block.

Never move past the gate or the DNS switch without the user's go-ahead. The search-replace and the DNS change
belong together; tell the user to do them minutes apart, not hours.

## 5. After cutover

Run `crawl.py --mode live --staging-host STAGING` and `dns_check.py`, plus a short browser check on the live
domain, and fix or report every FAIL. Remind the user about the form test, the analytics real-time check, Search
Console, and re-adding the MCP server. Then:

- update the project CLAUDE.md Site section,
- write the launch date, rollback IP and open items to memory,
- list what's left for later (decommissioning the old server, removing the staging domain and redirect snippet,
  setting up uptime monitoring).

## Gotchas

- **Cloudflare proxy hides origins.** `dig` returns Cloudflare IPs. Get the old origin IP, which is the rollback
  target, from the Cloudflare dashboard before changing anything.
- **Old SEO meta is often just defaults.** Titles like `Page - Site Name` with no meta descriptions mean there's
  nothing to copy. Say so and write real ones.
- **robots.txt 404 with content (Forge default config).** Forge's nginx template has
  `location = /robots.txt { access_log off; log_not_found off; }` with no `try_files`, so WordPress's virtual
  robots.txt arrives through `error_page 404 /index.php` and keeps the 404 status. Behind Cloudflare's managed
  robots.txt, the result is a robots.txt that's only Cloudflare's comment block, with no Sitemap line. Fix it in
  Forge > Site > Nginx:
  `location = /robots.txt { try_files $uri /index.php?$args; access_log off; log_not_found off; }`, then purge
  Cloudflare. The same edit is a good place for
  `add_header Referrer-Policy "strict-origin-when-cross-origin";` and `location = /xmlrpc.php { deny all; }`.
- **Two sets of meta tags.** Bricks prints its own meta and OG tags alongside the SEO plugin's until `disableSeo`
  and `disableOpenGraph` are on.
- **Templates in the sitemap.** Yoast lists Bricks templates (`bricks_template-sitemap.xml`). Noindexing the two
  templates empties that sitemap but leaves it in the index; the Templates content type toggle removes it.
- **Bricks lazy loading.** Bricks' JS lazy loader (`bricks-lazy-hidden`, `data-src`) cancels `fetchpriority=high`
  on hero images. Set `loading: "eager"` on each hero image element and on the header logo.
- **Media through the MCP.** Uploading media as base64 through the MCP is very expensive. Recompress in place on
  the server instead, which also keeps the attachment IDs.
- **Old errors in SMTP logs.** Logs keep errors from before setup finished. Compare timestamps with later
  successful tests, and check DNS before calling email broken.
- **Forms in templates.** A form inside a template belongs to the template's post ID, not the page it shows on.
- **Logged-in browser.** The browser session is usually logged in, so the admin bar shows and logged-out-only
  snippets like GA4 don't load. Verify those with `curl` or the crawler.
- **Default Privacy Policy draft.** WordPress creates a "Privacy Policy" draft (usually page 3) that holds the
  `privacy-policy` slug, so a new privacy page publishes as `privacy-policy-2`. Trash page 3 before publishing the
  new one, then point Settings > Privacy at the new page.
- **Search-replace reaches snippets.** `--all-tables` also rewrites WPCodeBox snippets. Any snippet that compares
  against the literal staging host, like the staging redirect, must build that string from parts, or it turns into
  a production self-redirect loop. Run `wpcodebox/search-snippets` for the staging host before cutover.
- **No canonical while noindexed.** Yoast omits the canonical tag on noindexed pages, which is expected on staging.
- **MCP after search-replace.** The MCP keeps working through the staging hostname, because REST requests aren't
  redirected. It breaks once that domain is removed from the host, so re-add the server with the production URL
  first.
