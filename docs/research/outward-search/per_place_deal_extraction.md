# Reading a place's own website (shop platforms, structured data, restaurant platforms, finding the page, archives, extraction)

Research notes, gathered 2026-12-25 and 26 for Slomp (a Texas deals website). This is the researcher's own final report; lines about the research session's own files and network settings are left out. Read its first lines for how far each fact can be trusted: most facts marked as search extracts were not read on the page itself, because the session's network could not open those hosts. The coordinator's cross-checks and corrections are in slomp_context_and_measurements.md, which wins where the two disagree.

---

**Access.** WebSearch worked; WebFetch was refused for all five documentation hosts I tried (this session's network allows only Slomp's sources and restaurant sites), so developers.google.com, developers.squarespace.com, docs.bigcommerce.com, commoncrawl.org, archive.org and milled.com would need allowing. Marks: **[R]** read at source (vendor's GitHub copy through the allowed cdn.jsdelivr.net); **[S]** search extract of the named page, page not opened; **[M]** measured 26 Dec 2026 through Slomp's PoliteClient in assistant mode on 53 registry restaurant sites (244 requests, none refused) and 20 other allowed restaurant hosts.

## 1. Other shop platforms
- **Size.** Store Leads, US live stores [S]: Shopify 1,419,438, Wix 552,740, WooCommerce 530,792, Squarespace 305,543, Square Online 242,201, Ecwid 42,130, BigCommerce 25,492, Magento 15,501 (https://storeleads.app/reports/shopify/US/top-stores; the others likewise). Scaled to Slomp's 340 Shopify shops: about 130 Wix, 75 Squarespace, 60 Square Online, 20 others, near a quarter of the unread 1,200 (my arithmetic; it runs high, predicting 127 WooCommerce where Slomp found 100). Global cross-check [R]: Wix is 11.1% and Squarespace 9.9% of mobile ecommerce sites against Shopify's 25.3% (https://almanac.httparchive.org/en/2025/ecommerce).
- **Squarespace.** `?format=json` is documented (https://developers.squarespace.com/url-queries) but "should not be used as an alternative to our APIs" (https://developers.squarespace.com/view-json-data) [S], and Squarespace's stock robots.txt disallows it on 15 of 15 sites [M]. Ordinary pages carry the data anyway: the store page embeds a `ProductList` `data-context` JSON (title, price, `onSale`), and the product page `price`, `salePrice` and `onSale` per variant [M: 2 stores, nothing on sale]. Cost: 1 request per store page, 1 per on-sale product. **Verdict: build, from HTML only.**
- **Wix.** The API needs a key (https://dev.wix.com/docs/rest/api-reference/wix-stores/catalog/query-products) [S]. But `/store-products-sitemap.xml` lists products, the shop page embeds `price` and `comparePrice` for each (24 in one page), and the product page adds `discountedPrice`: one discounted product showed 100 against 95, its JSON-LD only 95 [M: 2 stores]. Cost: 1–2 requests per store, 1.4–1.9 MB each. **Verdict: build.**
- **Magento.** The `/graphql` `products` query returns `regular_price`, `final_price` and `discount` [S]; tokens are only for customer or admin actions [R] (https://developer.adobe.com/commerce/webapi/graphql/usage/authorization-tokens). 1–3 requests. **Verdict: add last; few shops.**
- **Keyed, so no** [S]: BigCommerce (https://docs.bigcommerce.com/developer/docs/storefront/guides/graphql-storefront-api/authentication), Ecwid (https://docs.ecwid.com/develop-apps/app-settings), Shift4Shop (https://apirest.3dcart.com/v1/getting-started/index.html), PrestaShop (https://devdocs.prestashop-project.org/9/webservice/tutorials/creating-access/).
- **Recognising them** [R] (https://github.com/HTTPArchive/wappalyzer/tree/main/src/technologies): `Static.SQUARESPACE_CONTEXT`; generator "Wix.com Website Builder"; `cdn*.editmysite.com` (Weebly, Square Online); `*.bigcommerce.com` assets; `/static/version…/frontend/` (Magento); `app.ecwid.com/script.js`; `X-Powered-By: 3DCART`. **Verdict: count these on the next build before building any reader.**

## 2. Structured data
- The terms exist [R] (https://schema.org/priceType): `StrikethroughPrice`, `ListPrice`, `SalePrice`, `priceValidUntil`, `validFrom`/`validThrough`, `availabilityStarts`/`Ends`, `availableAtOrFrom`, `SaleEvent`, `Menu` → `MenuItem.offers`. Google treats a second price typed `StrikethroughPrice` as the pre-sale price, and still accepts `ListPrice` [S] (https://developers.google.com/search/docs/appearance/structured-data/merchant-listing).
- Use is thin. Structured data is on 50% of home pages, and 2% add it by JavaScript [R] (https://almanac.httparchive.org/en/2025/seo). JSON-LD LocalBusiness is on 3.97% of mobile pages, Product 0.77%, Restaurant 0.19% [R] (https://almanac.httparchive.org/en/2024/structured-data; the 2025 edition has no structured-data chapter). Web Data Commons' newest release (October 2024 crawl): LocalBusiness on 1,971,988 domains, Product on 2,358,095 [S] (https://webdatacommons.org/structureddata/2024-12/stats/stats.html).
- [M]: JSON-LD on 43 of 53 home pages, opening hours on 16, a sale field on none, Menu markup on 3 of 41 deal pages (all BentoBox).
- **Verdict: parse JSON-LD on pages already fetched (0 requests); it states a deal only on BentoBox menus and store product pages.**

## 3. Restaurant platforms [M]
- Registry sites: Squarespace 11, Wix 10, WordPress 9, BentoBox 7, SpotHopper 4, Webflow 3, Spillover 3, other 6. All served plain HTML, but the sample holds only places already confirmed that way.
- **BentoBox.** `/menus/` holds a JSON-LD `Menu` per menu, for example "Happy Hour" with the description "Monday - Thursday: 4 PM- 7 PM Friday: 11 AM - 7 PM" and 13 items (https://www.harwoodarmsdallas.com/menus/); `/event/<slug>/` holds an `Event`. 2 requests. **Verdict: build a reader.**
- SpotHopper: the slug ends `-happy-hours-specials` on 3 of 5. Wix: `restaurants-menu-sitemap.xml` and `event-pages-sitemap.xml`. Squarespace: prose, or images only (https://www.unionbear.com/happy-hour).
- Of the 20 other hosts: 2 answered 403, 1 bad certificate, 1 HTTP 526; two Next.js sites keep their text in script payloads.

## 4. Finding the page [M]
- robots.txt answered on 50 of 53 (85% web-wide [R], https://almanac.httparchive.org/en/2025/seo), with a `Sitemap:` line on 47. Sitemaps had a median of 15 URLs and `lastmod` on 41 of 49.
- The deal was on the home page for 13 of 54. Of the other 41, the sitemap listed at least 31, the home page linked 27, and either found 34. "happy-hour" was in the path for 19.
- WordPress (35% of sites [R], https://almanac.httparchive.org/en/2025/cms): `/wp-json/wp/v2/pages?search=happy hour` returned the deal page on 6 of 10, with its `modified` date. The Events Calendar's REST and `?ical=1` feeds [R] (https://github.com/the-events-calendar/the-events-calendar/blob/master/src/Tribe/iCal.php): 1 of 10.
- Cost: 2–4 requests per place. **Verdict: adopt sitemap plus home links, then WordPress search; use `lastmod` and `modified` to spot stale pages (one happy-hour page found dates from 2018).**

## 5. Reading without visiting [S]
- Common Crawl is monthly: the December 2026 crawl ran 1–14 Dec, out 18 Dec, 2.36 bn pages (https://commoncrawl.org/blog/december-2026-crawl-archive-now-available). CCBot obeys robots.txt; the index API is "heavily rate limited" (https://commoncrawl.org/faq); page owners keep their rights (https://commoncrawl.org/terms-of-use). 2 requests per page.
- Wayback: availability and CDX APIs (https://archive.org/help/wayback_api.php). It stopped following robots.txt in 2017 (https://blog.archive.org/2017/04/17/robots-txt-meant-for-search-engines-dont-work-well-for-web-archives/) and has blocked heavy automated traffic since September 2026 (https://blog.archive.org/2026/09/15/an-update-on-wayback-machine-access/).
- Freshness: weeks to months, small sites captured irregularly. A second witness for a standing happy hour, useless for weekly sales. **Verdict: skip as a reader; never use an archive to read a site that refuses Slomp.**

## 6. Deals sent, not posted [S]
- Milled's terms are dated 25 May 2018 (https://milled.com/about/terms) and its robots.txt is unread; it archives retail brands, not local bars. Mailchimp gives each campaign a public page unless the sender turns it off (https://mailchimp.com/help/about-email-campaign-archives-and-pages/). SMS is opt-in only: closed. **Verdict: skip.**

## 7. Extraction
- [M]: 39 of 41 deal pages state the happy hour in plain text, 10 link a PDF, and 1 of 13 new sites had it only as an image. Order of work: JSON-LD, phrase rules, PDF text, OCR, an LLM last.
- LLM with quote-back [S]: LangExtract ties each field to character offsets and marks ungrounded ones (https://developers.googleblog.com/en/introducing-langextract-a-gemini-powered-information-extraction-library/); one 2026 evaluation found 6–8% of cited spans absent from the source (https://arxiv.org/pdf/2610.32725). OCR: olmOCR-Bench (https://arxiv.org/abs/2502.18443).
- **Verdict: rules and JSON-LD in the build ($0); an LLM only to draft registry entries, which the build's phrase re-read already checks.** No public evaluation of happy-hour extraction found.

## Could not verify
- Milled's robots.txt and current terms.
- Popmenu, Toast, Owner.com, ChowNow, Olo, Untappd, SinglePlatform: none in my samples. One blog reports Popmenu as a JavaScript shell behind Cloudflare (https://jwatte.com/blog/blog-when-the-auditor-cant-reach-your-site/).
- Square Online, Weebly, Etsy Pattern, OpenCart: no keyless endpoint found, absence not proven.
- How an on-sale item looks in Squarespace's JSON or in a Wix shop listing; Magento's query on a live shop.
- 2026 US shares from BuiltWith (its US page is from January 2023) or W3Techs (global only).
- Any count of sale-price markup in use.
- Common Crawl and Wayback coverage of Slomp's sites; the Internet Archive's terms; the December crawl's dates (one search returned them, a second did not).
- Every page marked [S].

## Three findings that matter most
1. Squarespace and Wix, an estimated 200 of the unread 1,200, carry price and sale-price fields in ordinary HTML that robots.txt allows: no key, 1–2 requests per store.
2. For restaurants the gain is discovery plus one platform reader: sitemap and home links found 34 of 41 deal pages, and BentoBox publishes happy hours as JSON-LD. Sale markup is otherwise absent, so the registry stays.
3. Two rules gaps these readers would meet. The build's Python 3.12 ignores `*` and `$` in robots.txt (tested on 3.12.13 with Squarespace's file; 3.13 obeys them). The 50 registry pages I compared are unaffected; query-string addresses are not safe. And Wix now writes `Content-Signal` lines, which Slomp does not read: registry site juelet.com says `search=no`. That is the owner's call.

