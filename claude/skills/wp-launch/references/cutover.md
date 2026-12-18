# Cutover runbook

Moving a staging install to the production domain on the same server, which is how these sites are built (Forge
site with an `on-forge.com` or staging hostname, DNS on Cloudflare). Each step says who does it: **[you]** is the
user (DNS, host panel, SSH), **[Claude]** is the MCP or a local script. Claude never changes DNS, certificates or
server config; walk the user through those and verify after.

Fill in before starting, and confirm with the user:

- `STAGING` staging hostname, e.g. `example.on-forge.com`
- `PROD` production hostname (apex unless the old site used www), e.g. `example.com`
- `SERVER_IP` the new server's public IP (Forge: server overview)
- `OLD_IP` the current origin's IP (Cloudflare dashboard: DNS record values; proxied records hide it from `dig`)
- `SITE_DIR` the WordPress root on the server (Forge: `/home/forge/<site>/` or its `current`/`public` folder)

## 0. Gate

All of these are true, or the user explicitly accepts the gap:

- The pre-launch report has no **Fix before cutover** items left.
- The client approved, or the user's stated launch deadline has passed with no objection.
- **[you]** The old site has a fresh full backup (files and database), and the old server stays up for a week.
- **[Claude]** `dns_check.py PROD --json dns-before.json` is saved, and `OLD_IP` is recorded in project memory as
  the rollback target.
- DNS not proxied by Cloudflare: lower the A/CNAME TTL to 300 s at least one old TTL before cutover.

## 1. Prepare the host (any time before)

1. **[you]** Forge > Site > Domains: add `PROD` and `www.PROD`, and make `PROD` the primary. Keep `STAGING`
   attached for now; the MCP connection uses it.
2. **[you]** Certificate, while DNS still points at the old site:
   - **Cloudflare proxied (preferred):** SSL/TLS > Origin Server > Create certificate for `PROD` and `*.PROD`.
     Install it in Forge as an existing certificate for the site. Set SSL/TLS mode to **Full (strict)**. Nothing
     waits on DNS propagation, and the switch is a single IP change.
   - **Not proxied:** Let's Encrypt in Forge after step 3.5, once DNS resolves to `SERVER_IP`.
3. **[you, optional]** Preview on the real domain: hosts file `SERVER_IP PROD`. The Origin certificate isn't
   publicly trusted, so expect a warning. Remove the line afterwards.

## 2. Switch (do steps 2–4 together, minutes apart)

Order matters. If DNS flips first, WordPress still thinks it lives on `STAGING` and redirects visitors there.

1. **[you]** SSH to the server, `cd SITE_DIR`, then:

   ```sh
   wp db export ~/pre-cutover-$(date +%F-%H%M).sql
   wp search-replace 'STAGING' 'PROD' --all-tables --precise --dry-run
   ```

   Read the dry-run table. Replacing the bare hostname also covers `https://` URLs and JSON-escaped ones
   (`https:\/\/STAGING`) inside Bricks data. Expect hits in `wp_options`, `wp_posts`, `wp_postmeta`, and the SEO
   plugin's tables.
2. **[you]** Run it for real, then:

   ```sh
   wp search-replace 'STAGING' 'PROD' --all-tables --precise
   wp option update blog_public 1
   wp yoast index --reindex --skip-confirmation   # Yoast only; refreshes indexable permalinks and hashes
   wp rewrite flush
   wp cache flush
   ```

3. **[you]** Cloudflare DNS: set the `PROD` and `www` A records to `SERVER_IP` (proxied, if they were). Not on
   Cloudflare: change them at the DNS host.
4. **[Claude]** `bricks/regenerate-css-files`. The external CSS files still hold the staging hostname until they're
   regenerated. The MCP still works through `STAGING`, because REST requests aren't redirected.
5. **[you]** Purge caches: Cloudflare > Caching > Purge everything, plus any page cache on the server.

## 3. Stop the staging duplicate

`STAGING` still serves the same install, and WordPress only redirects www/non-www variants. Pick one:

- **[Claude]** Add `assets/staging-redirect.php` as a WPCodeBox snippet with the hosts filled in, and enable it.
  It 301s everything except `/wp-json/`, so the MCP keeps working.
- **[you]** Remove `STAGING` from the Forge site after the MCP has been re-added with `PROD` (step 5).

Redirect `www.PROD` to `PROD` with a Cloudflare redirect rule, or the Forge domain setting.

## 4. Verify

**[Claude]**:

```sh
python3 scripts/crawl.py https://PROD --mode live --staging-host STAGING --out crawl-live.json
python3 scripts/dns_check.py PROD
```

Expect no FAIL lines: indexable pages, robots.txt without `Disallow: /`, sitemap URLs on `PROD`, no staging
hostname anywhere, http→https, www→apex, staging→prod. Then:

- Browser: load the home page and one inner page logged out, and check the console and the network panel for
  requests to `STAGING`.
- **[you]** Submit the contact form once. Confirm the email arrived, and that its links point to `PROD`.
- **[you]** Analytics real-time view shows the visit (GA4 > Reports > Realtime).
- Confirm the certificate is valid and the lock icon shows (`crawl.py` errors out on TLS failures).

## 5. Afterwards

- **[you]** Search Console: add or confirm the `PROD` domain property (a DNS TXT record in Cloudflare is the cleanest
  way), submit `https://PROD/sitemap_index.xml` (or the SEO plugin's index), and request indexing of the home page.
  Bing Webmaster Tools can import from Search Console.
- **[you]** Re-add the MCP server with the production URL and the same application password, then `/mcp` to
  reconnect. Name it after the new domain:

  ```sh
  claude mcp remove <old-server-name> -s local
  claude mcp add <prod-with-dashes> -s local \
    -e WP_API_URL=https://PROD/wp-json/mcp/mcp-adapter-default-server \
    -e WP_API_USERNAME=<user> -e WP_API_PASSWORD='<app password>' \
    -- npx -y @automattic/mcp-wordpress-remote@latest
  ```

- **[Claude]** Update the project CLAUDE.md Site section (Production, Staging, MCP server name, drop "old site until
  launch") and the project memory (launch date, rollback IP, anything left open).
- **[you]** After about a week with no issues: decommission the old server, and remove `STAGING` plus the redirect
  snippet.
- PageSpeed Insights on the live URL (optional) and an uptime monitor.

## Rollback

- **Site broken on the new server:** set the DNS records back to `OLD_IP`. When proxied, this takes effect in
  seconds. The old site never changed, so it serves as before.
- **To keep working on staging afterwards:** `wp db import ~/pre-cutover-<stamp>.sql` restores the staging URLs.
  Anything entered on the new site after cutover, such as form submissions, will be lost, so export those first.
