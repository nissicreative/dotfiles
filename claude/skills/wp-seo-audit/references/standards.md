# What good looks like

Use these to judge findings and to write fixes. They are targets, not Yoast traffic lights: success is measured in
Search Console impressions and clicks.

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

## Accuracy (YMYL: money, legal, health, safety)

Google and AI engines weigh accuracy and author expertise heavily on these topics. Flag, don't fix, anything that depends
on law, tax rules, rates, ages, limits or costs:

- Statements tied to a year (tax brackets, contribution limits, benefit amounts, age thresholds, fees).
- Rules that changed (on US tax: alimony deductibility after 2018, dependency exemptions, RMD ages, credit amounts).
- The same fact stated differently in different posts (percentages, counts, years in practice, thresholds). Build the
  list from `checks.json` → `claims`, then read around each.
- Claims with no source ("less than 5% of cases go to court").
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
- **llms.txt:** lists the service, about, contact and case-study pages, not just the newest posts.
- **robots.txt:** blocking AI *training* crawlers (GPTBot, ClaudeBot, CCBot, Google-Extended, Applebot-Extended, …) is a
  business choice. Blocking *search-time* bots (OAI-SearchBot, ChatGPT-User, PerplexityBot, Claude-SearchBot,
  Googlebot, Bingbot) removes the site from AI answers. Google-Extended also covers Gemini app grounding.
- **Sitemap:** no drafts, no 404s, all live posts.

## Answer-engine readiness

AI answers lift a short self-contained passage from the opening or from under a question heading, then check the source
is credible and agrees with itself. So: answer-first openings, question H2s, consistent facts across posts, a verifiable
author, and a short Q&A section on pillar posts (FAQ rich results are limited, but the format still gets extracted).
