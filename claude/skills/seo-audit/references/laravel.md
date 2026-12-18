# Laravel (Blade, Livewire, Alpine, Tailwind)

Most problems on a Laravel marketing site live in a few templates, so one fix often repairs every page. Find the
template behind each flag before counting work: "26 pages have no description" is usually one line in the layout.

Follow the project's CLAUDE.md, rules and skills for code style and tests. They win over anything here.

## Page list

```
php artisan route:list --except-vendor --method=GET --json
```

Write the routes without parameters to a file, drop auth, admin and API routes, and pass it with `--urls`. Use it on
the local crawl, or on production once you have checked the list, because local-only routes (`if (app()->isLocal())`)
return 404 in production. Parameterised routes
(`blog/{post:slug}`) should all be reachable by links; compare the crawl with a read-only count of published records.
A published record the crawl missed is an orphan.

## Crawl production, and local for verification

Production is the audit. Local is for checking fixes before they ship:

```
python3 scripts/crawl.py site https://project.test <workdir>/local --insecure --delay 0
```

`--insecure` is for local Herd or Valet certificates only. Local sites may return 404 for robots.txt because of the dev
server, not the app, so judge robots.txt, hosts, HTTPS and images on production. If a title differs between the two,
check what is deployed.

## Where to look

- **Layout head.** How the title and description are set and what the fallback is. Common bugs: a fallback to a config
  key that doesn't exist (renders an empty description), or a title built from `request()->path()`.
- **Who passes metadata.** Grep for the layout's props or slots in views, full-page Livewire components and
  controllers. Models often have `description` or `excerpt` columns that no view uses.
- **Detail pages.** Products, services or locations that exist only as `#anchors` on one page can't rank or be cited
  individually. Look for a slug column with no `show` route.
- **Livewire and Alpine.** The first Livewire render is in the HTML and is fine. Content behind `wire:init`,
  `lazy`, `x-if`, `<template>` or a fetch is invisible to crawlers that don't run JavaScript, which is most AI crawlers.
  Text placeholders inside `x-text` elements are crawled as written.
- **Images.** CSS `background-image` in `style` attributes, and CDN URLs (Cloudinary, imgix) without format, quality and
  width parameters. An accessor usually builds the URL, so the fix is in one place.
- **Drafts.** Check that index and show queries respect `published_at`, so drafts can't be opened by URL or listed in a
  sitemap.

## Fixes

Prefer what the project already has. Adding a package (such as `spatie/laravel-sitemap` or `spatie/schema-org`) needs the
user's approval, and small sites rarely need one.

- **Head tags.** Title, description, canonical, Open Graph and robots in the layout, or one Blade component it
  includes, driven by props with real fallbacks. Canonical: `url()->current()`, which drops the query string. Keep
  `?page=N` on paginated lists.
- **Sitemap.** A `/sitemap.xml` route and view returning `application/xml`, built from named routes and published
  models, with `lastmod` from `updated_at`. Add the absolute `Sitemap:` line to `public/robots.txt`.
- **Structured data.** Build the array in PHP and print it with `Js::from()` or
  `json_encode(..., JSON_UNESCAPED_SLASHES | JSON_HEX_TAG)`, which also avoids the Blade problem of `@context` and
  `@type` being read as directives. In literal JSON-LD, escape them as `@@context` or wrap the block in `@verbatim`. Take
  name, address, phone and hours from config, so schema and visible text can't drift.
- **New detail pages.** Add `show` routes, link the list to them, and 301 any old URL. Give each page its own copy.
- **Redirects and hosts.** www, HTTPS and certificate problems belong in Forge, nginx or DNS, not in the app. Tell the
  user what to change there.

**Content in the database** has no revisions. Before changing it, confirm which database the environment uses: a staging
site can point at production data. Export the affected rows to an undo file, show the exact changes, and get explicit
approval. Use whatever the project uses for data changes (a migration, a command, an admin panel), so the edit is
repeatable and reviewable.

## Tests

Cover what would silently regress, with Pest if the project uses it:

- Every public named route returns 200 with a non-empty title, description and canonical, and exactly one H1 (a dataset
  over routes).
- The sitemap lists published records and not drafts.
- JSON-LD on each template parses, and its phone and address match config.

Then run the local crawl and compare its flags with the production audit.
