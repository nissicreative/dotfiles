# What good looks like

Use these to judge findings and to write fixes. They are targets, not Yoast traffic lights: success is measured in
Search Console impressions and clicks. If the user has Search Console access, its queries beat any guess about what people
search for.

Sections marked **(AEO)** are the ones to report when the user asks only about AI search.

## Every page (AEO)

| Item | Standard |
|---|---|
| Title | Unique, ≤60 characters, says what the page offers and, for local businesses, where. "About \| Brand" wastes it. |
| Meta description | Unique, 120–155 characters, specific. An empty tag is the same as none. |
| H1 | Exactly one, naming the page's subject. Heading levels don't skip. |
| Canonical | Present, absolute, pointing to the page itself. |
| Open Graph | `og:title`, `og:description`, `og:image` (1200×630), `og:url`. Affects shared links, not ranking. |
| Text in HTML | The content is text in the served HTML, not inside an image and not added by JavaScript. |
| Images | `<img>` with alt, width and height, modern format, sized to how they display. Photos over 300 KB need a reason. |
| Links | Text says where it goes ("Midnight Mulch details", not "click here"). Every page has at least one internal link to it. |
| Speed | Largest image not lazy-loaded, the others lazy. Core Web Vitals if PageSpeed or Search Console data is available. |

By type:

- **Home:** who, what and where in the first sentence, matching the business name used everywhere else.
- **Product or service:** its own URL, with price or "call for price", unit, use, and what it's best and not suited for.
- **Location or service area:** one page per staffed location with address, hours and phone. Don't mass-produce city
  pages that differ only by name.
- **About:** real people, history and credentials. It feeds author and organization trust.
- **Forms, checkout, login:** title, H1 and description still matter for the entry page. Word count doesn't.

## Structured data (AEO)

Mark up only what is visible on the page, with JSON-LD. Google says no special markup is needed for its AI features, so
the case for schema is rich results and unambiguous facts, not "AI ranking".

| Page | Types |
|---|---|
| Sitewide or home | The most specific `LocalBusiness` subtype (or `Organization`) with name, url, logo, phone, address, hours, `sameAs`; `WebSite` |
| Location | `LocalBusiness` per staffed location, with its own address and hours |
| Product | `Product` + `Offer` (price, currency, availability; `UnitPriceSpecification` for per-yard or per-hour prices) |
| Service | `Service` with `provider` and `areaServed` |
| Article | `BlogPosting` with headline, image, dates and a real author |
| Deeper pages | `BreadcrumbList` |
| FAQ | `FAQPage` is valid but has no rich result: Google dropped it on May 7, 2026. Low priority, no harm in keeping it. |

Never add ratings or reviews that aren't real, visible and allowed by Google's review rules.

## Per post

| Item | Standard |
|---|---|
| Opening | The first one or two sentences answer the question the title asks. No "X is the topic of this blog post". |
| Structure | 3–6 H2s phrased the way people ask (GSC queries when available), short paragraphs. Real `<h2>`, not bold or ALL-CAPS paragraphs. |
| Length | Pillar/merged posts 700–1,200 words; standalone at least 400. Thin posts are merge candidates, not padding candidates. |
| Links | 2–4 contextual internal links (pillar, siblings, the relevant service page), plus authoritative outbound links where they help. |
| Post title | A question or answer someone would type ("How Is Alimony Calculated in Tennessee?"), not "Divorce and [topic]". No duplicates. |
| SEO title | Title Case, ≤60 characters, brand or location only where it fits. |
| Meta description | 120–155 characters, specific, says what the reader learns. No "is a topic we frequently discuss". |
| Slug | Short and readable. Change only for typos, misleading slugs, or merges, always with a 301. |
| Keyphrase | Unique site-wide, a phrase people search. |
| Featured image | On-topic. Descriptive filename on new uploads. Alt describes the image in the topic's context. Not a keyword list. |
| Closers | No "I hope you found this helpful". One clear next step to the service or contact page. |
| Contact details | No hard-coded phone numbers or emails; use the site-options helpers or shortcode. |
| Voice | Keep the owner's voice and client stories. Fix errors; don't rewrite for style unless asked. |

## Accuracy (AEO; strictest for money, legal, health, safety)

"Safety" turns up on ordinary sites too: playground surfacing, chemicals near food or children, electrical work,
ladders. Check the claim against the responsible body (CPSC, EPA, an extension service, the code itself) and cite it.

Google and AI engines weigh accuracy and author expertise heavily on these topics. Flag, don't fix, anything that depends
on law, tax rules, rates, ages, limits or costs:

- Statements tied to a year (tax brackets, contribution limits, benefit amounts, age thresholds, fees).
- Rules that changed (on US tax: alimony deductibility after 2018, dependency exemptions, RMD ages, credit amounts).
- The same fact stated differently in different posts (percentages, counts, years in practice, thresholds). Build the
  list from `checks.json` → `claims`, then read around each.
- Claims with no source ("less than 5% of cases go to court").
- Absolute claims the site itself disproves ("most affordable" next to a cheaper item, "all locally sourced" next to an
  out-of-state supplier).
- Expired offers, "coming soon" and "we're moving" notices with no date.
- The business name, address, phone, hours, delivery times and limits, compared across pages, schema, config and the Google
  Business Profile.
- Pasted third-party articles (duplicate content and copyright).
- Stale guest posts with outside contacts.
- Tone risks: criticizing named or identifiable professionals, unflattering wording about clients, gendered generalizations.

A figure of speech presented as a statistic ("divorce is 45% emotional") is a consistency problem, not an accuracy one.
Ask the user which version to standardize on and frame it as a saying.

## Site level

- **Author entity:** the author's bio, website URL, job title and profiles appear in the Person schema, and there's an
  on-page author box. Take facts only from the site's own about/founder page.
- **Categories:** one real category per post, with a description. No Uncategorized.
- **Tags:** few or none. Archives noindexed. No near-duplicates or empty tags.
- **Redirects:** retired or renamed URLs return one 301 hop to the right target.
- **Hosts:** http and the other of www/non-www return one 301 to the canonical host, with a valid certificate on both.
- **llms.txt:** optional and low priority. Google's guide says such files "neither harm nor help" visibility in Search. If
  an SEO plugin generates one, it should list the service, about and contact pages, not just the newest posts. Never
  report a missing one as a problem.
- **Search Console:** Google's AI features need the page indexed, eligible for a snippet, and the site "included in Search
  generative AI features in Search Console". Ask the user to check that setting; it can't be seen from outside.
- **Google Business Profile:** for local businesses, the biggest single lever outside the site. Ask whether it's claimed
  and matches the site.
- **robots.txt (AEO):** blocking AI *training* crawlers (GPTBot, ClaudeBot, CCBot, Google-Extended, Applebot-Extended, …) is a
  business choice. Blocking *search-time* bots (OAI-SearchBot, ChatGPT-User, PerplexityBot, Claude-SearchBot,
  Googlebot, Bingbot) removes the site from AI answers. User-triggered fetchers (ChatGPT-User, Perplexity-User)
  may ignore robots.txt. A CDN or firewall can block bots that robots.txt allows; `--bot-ua` tests for it. Google-Extended also covers Gemini app grounding.
- **Sitemap:** no drafts, no 404s, all live posts.

## Answer-engine readiness (AEO)

AI answers lift a short self-contained passage, then check that the source is credible and agrees with itself. What
helps is mostly good SEO and good writing:

- The page can be fetched and its text is in the HTML. Most AI crawlers don't run JavaScript.
- The first sentence or two under a heading answer it, with the specifics (numbers, units, place), and make sense if
  quoted alone.
- Headings are phrased the way people ask, where that reads naturally.
- Facts agree across the site, schema and Business Profile.
- Something a competitor couldn't copy: first-hand experience, real prices, local detail, original photos.
- A verifiable author or business behind it.

Don't recommend chopping pages into fragments, AI-only rewrites, special AI schema or many near-identical pages for
question variations. Google's AI guide says none of these are needed and warns against the last.

Sources to re-check if this file is more than about six months old (last verified December 2026):
`developers.google.com/search/docs/fundamentals/ai-optimization-guide`, `developers.google.com/search/updates`,
`developers.openai.com/api/docs/bots`, `support.claude.com/en/articles/8896518`,
`docs.perplexity.ai/docs/resources/perplexity-crawlers`.
