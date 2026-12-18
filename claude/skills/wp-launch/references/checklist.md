# Pre-launch checklist

Every check, how it's verified, and the fix that worked. **Source**: `crawl` = `scripts/crawl.py`, `dns` =
`scripts/dns_check.py`, `browser` = `scripts/browser-checks.js`, `mcp` = an ability call, `ask` = only the user can
confirm. **Fix** names who does it: Claude through the MCP, a snippet, or the user in an admin UI.

Severity in the report: **Fix before cutover** (breaks something or loses data at launch), **Worth fixing**
(quality, speed, security hardening), **Nit**.

## Content and client

| Check | Source | Fix |
|---|---|---|
| Client approved the preview; prices, hours and other facts confirmed | ask, memory, email thread | Gate. Note what's still unconfirmed and what the user told the client ("launching Monday unless…"). |
| No placeholder text, unrendered dynamic tags (`{contact_phone}`) or shortcodes (`[year]`) | crawl | Fix the element; usually a disabled snippet or a tag typo. |
| Every old URL exists or redirects | crawl `--old` | Redirect leftovers (often `/sample-page/`) to the closest page, using the site's redirect mechanism. |
| Contact details come from site options/dynamic tags, not typed in | mcp spot check of header/footer/contact elements | Replace with the project's dynamic tags. |
| Privacy policy page, linked in the footer, when there's a form or analytics | crawl (`legal`) | Short page from WordPress's privacy template: what the form collects and where it goes, GA4, contact. Analytics' terms require disclosure. |

## SEO and sharing

| Check | Source | Fix |
|---|---|---|
| Title and meta description on every page, unique, ≤ 60 / ≤ 155 chars | crawl | SEO plugin ability (Yoast: `yoast-seo/update-post-seo-data`). Write from the page's own copy; no prices or phone numbers in meta. |
| Old site's titles/descriptions worth keeping | crawl `--old` → `old_seo_plugin`, fetch old pages | If they're just the plugin default (`Page - Site Name`) there's nothing to copy; say so and write new ones. |
| One H1 per page | crawl | Change the heading tag in Bricks. |
| Only one set of OG/meta tags | crawl (`og:title` count) | Bricks `disableSeo` + `disableOpenGraph` = true when an SEO plugin is active (`bricks/set-global-settings`). |
| `og:image` on every page | crawl (`social`) | User: SEO plugin's default social image (Yoast: Settings > Site basics > Site image; Rank Math: Titles & Meta > Global > OpenGraph thumbnail; TSF: Social > default image). 1200×630. |
| Sitemap lists only real content | crawl (`sitemap`) | Bricks templates leak in: user turns off the Templates content type in the SEO plugin (Yoast: Settings > Content types > Templates > Show in search results). Noindexing the template posts empties the sub-sitemap but leaves it listed. |
| About/Contact schema page types | mcp | Yoast: `schema_page_type` AboutPage / ContactPage. |
| Staging is noindex now; robots.txt and sitemap reachable | crawl | robots.txt 404 with content → nginx gotcha (SKILL.md). |

## Speed

| Check | Source | Fix |
|---|---|---|
| Images over 300 KB | crawl | `assets/recompress-images.php` (quality 70, in place, keeps IDs). Look at the result before and after; carpet/grass textures compress least. |
| Hero/LCP image not lazy-loaded | crawl, browser | Bricks image element `loading: "eager"` via `bricks/batch-update-elements`, plus the header logo in the header template. Bricks' JS lazy loader (`bricks-lazy-hidden`) defeats `fetchpriority=high`. |
| TTFB under ~0.6 s | crawl | Page cache (Forge: FastCGI cache or a cache plugin) if slow. |
| PageSpeed after launch | post-cutover | Optional: `https://www.googleapis.com/pagespeedonline/v5/runPagespeed?url=<url>&strategy=mobile` (public site only). |

## Accessibility and layout

| Check | Source | Fix |
|---|---|---|
| Alt text on content images | crawl | Bricks `altText` or the attachment's alt. Look at an image before describing it. |
| Text contrast ≥ 4.5:1 (3:1 large) | browser | Adjust the palette variable, not single elements. |
| No horizontal overflow at 375 px; mobile menu toggle shows on phones and hides on desktop | browser | Find the offender the script names. |
| Click through: nav and submenus, buttons, `tel:` links, form validation messages | browser, by hand | |
| Skip link present | mcp `bricks/get-global-settings` (`disableSkipLinks` false) | |

## Forms and email

| Check | Source | Fix |
|---|---|---|
| Recipient isn't the default `admin_email` (the developer) | crawl lists forms → `bricks/get-form-config` (postId + elementId; a form in a template needs the template ID) | `bricks/update-form-actions` → `emailTo: custom`, `emailToCustom`, and `replyToEmail: "{{<email field id>}}"` so the client can just hit Reply. Confirm the address with the user; it's usually in the client's email signature. |
| Spam protection | mcp form fields (`isHoneypot`) | Honeypot is enough for low traffic; Turnstile if spam shows up. |
| SMTP plugin active and its log clean | mcp `bricks/get-system-information` plugins; `wp-mail-smtp/get-debug-events` | Compare error timestamps with later successful tests before calling it broken. |
| Sending domain authenticated | dns | DKIM for the mail service, DMARC `p=none` with `rua`. Apex SPF only matters if mail is sent as @domain from the mailbox host. |
| A real submission arrives | mcp `bricks/list-form-submissions` (if saving) + user confirms the inbox | Do it right after cutover at the latest. |

## Security

| Check | Source | Fix |
|---|---|---|
| `.git`, `.env`, config backups, `debug.log` not public | crawl | Host config. |
| Username exposed by `/wp-json/wp/v2/users` or `?author=1` | crawl | `assets/hide-user-enumeration.php` (WPCodeBox, always on) + author archives noindex in the SEO plugin. |
| HSTS, Referrer-Policy | crawl | Cloudflare: SSL/TLS > Edge Certificates > HSTS; Rules > Transform Rules for Referrer-Policy (`strict-origin-when-cross-origin`). Or Forge nginx `add_header`. |
| XML-RPC and login brute force | crawl | Cloudflare WAF custom rule blocking `/xmlrpc.php` (unless Jetpack/app), rate-limiting rule on `/wp-login.php`. |
| Admin accounts: 2FA, strong passwords, no stale users | ask | |
| `DISALLOW_FILE_EDIT` true, Bricks code execution off, unused plugins/themes deleted | ask / `wp config get DISALLOW_FILE_EDIT` | |
| MCP Adapter on production | ask | Keep it only if Claude maintains the site; application passwords scoped to one admin. |
| Plugin/core auto-updates | ask | |

## Tracking

| Check | Source | Fix |
|---|---|---|
| Analytics and verification tags carried over | crawl `--old` (`tracking`) | `assets/ga4.html` as a WPCodeBox HTML snippet (frontend header, logged-out only). A `google-site-verification` meta only matters if Search Console was verified that way; a DNS-verified domain property is unaffected. |

## Ops

| Check | Source | Fix |
|---|---|---|
| Database backups scheduled on the new server | ask | Forge: Server > Backups. |
| Uptime monitoring | ask | UptimeRobot or similar, alerting the user. |
| DNS snapshot and old origin IP recorded (rollback target) | dns + ask (Cloudflare hides origin IPs) | Save `dns-before.json` in the scratchpad and the old IP in memory. |
| Old site backed up and kept running a week after cutover | ask | |

## Doesn't apply to a typical brochure site

Terms of service, cookie consent banners (US small businesses are under state privacy-law thresholds; EU-targeted
sites are different), signup/login/password-reset flows (unless it's a membership or WooCommerce site). Say so
briefly rather than leaving them off silently.
