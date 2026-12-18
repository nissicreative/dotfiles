# SEO plugin adapters

`scripts/wordpress/export.php` detects the plugin and reads the fields below; `scripts/wordpress/build_push.py` writes them. Settings and
rendered output differ between plugins in ways the meta keys don't show, so **always confirm a setting on the live
page** (`crawl.py`) before reporting it. (On the first audit, a wrong option key made indexable-looking tag archives
that were in fact noindexed.)

| | Yoast | Rank Math | The SEO Framework | None (Bricks) |
|---|---|---|---|---|
| SEO title | `_yoast_wpseo_title` | `rank_math_title` | `_genesis_title` | `_bricks_page_settings[documentTitle]`* |
| Meta description | `_yoast_wpseo_metadesc` | `rank_math_description` | `_genesis_description` | `_bricks_page_settings[metaDescription]`* |
| Focus keyphrase | `_yoast_wpseo_focuskw` | `rank_math_focus_keyword` (comma list, first is primary) | none in core | none |
| Noindex | `_yoast_wpseo_meta-robots-noindex` = `1` | `rank_math_robots` array contains `noindex` | `_genesis_noindex` = `1` | n/a |
| Title variables | `%%title%% %%sep%% %%sitename%%` | `%title% %sep% %sitename%` | none (built from settings) | none |

\* Bricks page-settings key names: verify with `bricks/get-page-settings` on one post before writing, and check the live
`<title>`. If the keys differ, adjust the `$setmeta` fallback in the push payload.

## Yoast

- Abilities exposed through the MCP adapter: `yoast-seo/get-post-seo-data`, `yoast-seo/update-post-seo-data` (title and
  description only, one post per call), llms.txt / schema / sitemap toggles. For bulk work, write meta with execute-php;
  `wp_update_post` afterwards makes Yoast rebuild the post's indexable, so the new values render.
- The focus keyphrase can't be set through the ability; use `_yoast_wpseo_focuskw`.
- SEO and readability scores are computed in the editor (JavaScript). They only refresh when someone re-saves the post in
  the editor. Changing SEO titles can turn lights orange when the keyphrase is no longer in the title; say so in the report.
- Search-appearance settings live in `wpseo_titles`. Taxonomy keys have a `tax` infix: `noindex-tax-post_tag`,
  `noindex-tax-category`, `title-tax-post_tag`.
- llms.txt: option `wpseo_llmstxt` (`llms_txt_selection_mode` auto/manual, `about_us_page`, `contact_page`,
  `other_included_pages` = page IDs). Manual mode still appends the five newest posts on its own. Regenerate with
  `do_action('wpseo_llms_txt_population')`.
- Author Person schema comes from the WP user: `description` (bio), `user_url`, social meta (`linkedin`, `facebook`,
  `twitter`, `instagram`, … become `sameAs`). An empty bio means a bare Person node. `wpseo_user_schema['jobTitle']`
  is not printed in page schema by free Yoast (only Premium's profile fields, or the schema aggregator, use it); to show
  a job title on pages, add a `wpseo_schema_person` filter in the site's code snippets.
- Redirects need Yoast Premium. Use the site's own mechanism (on these sites, a WPCodeBox "SEO Redirects" snippet
  reading an option map).

## Rank Math

- More free features (redirect manager, 404 monitor, more schema types). Its settings live in options such as
  `rank-math-options-titles`; key names: verify on the site before reporting. Robots per post are an array, not a flag.
- If the site uses Rank Math's redirect module, add redirects there rather than adding a second mechanism.
- Whether the installed version registers WordPress Abilities: check `mcp-adapter-discover-abilities` for `rank-math`.

## The SEO Framework

- Generates titles and descriptions automatically when the fields are empty, so an empty `_genesis_description` is not a
  missing description. Judge from the crawl.
- No focus keyphrase in core. Skip keyphrase checks.
- Lightest of the three. Fewer author/schema options, which matters for YMYL sites.

## No plugin

- WordPress core gives a `wp-sitemap.xml` and a title; Bricks page settings can add a description per page. There is no
  schema graph, no author entity and no llms.txt. Recommend installing a plugin rather than auditing field by field.

## All in One SEO

- Stores data in its own `wp_aioseo_posts` table, so the export's SEO fields come back empty. Audit from the crawl, and
  treat writes as out of scope unless migrating.

## Choosing or migrating

Default recommendation for these sites: **Yoast**, mainly because its Abilities work through the MCP and it handles
author schema and llms.txt well. To migrate, copy the title/description/keyphrase meta with execute-php (translate the
title variables), deactivate the old plugin, then re-crawl and compare every post's rendered title and description
with the pre-migration crawl. Don't rely on a plugin's own importer without that comparison.
