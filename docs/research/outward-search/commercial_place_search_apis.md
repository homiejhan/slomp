# Commercial place-search services (Google Places, Yelp, Foursquare, HERE, TomTom, Mapbox, Geoapify, Azure, Apple and others)

Research notes, gathered 2026-12-25 and 26 for Slomp (a Texas deals website). This is the researcher's own final report; lines about the research session's own files and network settings are left out. Read its first lines for how far each fact can be trusted: most facts marked as search extracts were not read on the page itself, because the session's network could not open those hosts. The coordinator's cross-checks and corrections are in slomp_context_and_measurements.md, which wins where the two disagree.

---

METHOD NOTE: web search worked; page-reading did not (WebFetch and curl refused by this session's network policy; developers.google.com and docs.developer.yelp.com must be allowed in the session's network settings). Every figure is a search-engine extract of the cited primary page, not a full read; dates are index dates.

**Google Places API (New)**
1. Nearby Search: circle only, radius ≤50,000 m, 1–20 results, no paging, ≤50 includedTypes — https://developers.google.com/maps/documentation/places/web-service/nearby-search. Text Search: 20/page, "maximum of 60 results across all pages"; restriction = rectangle, bias = circle or rectangle — https://developers.google.com/maps/documentation/places/web-service/text-search. Quota is per method per minute; number only in the console — https://developers.google.com/maps/documentation/places/web-service/usage-and-billing.
2. Key + billing account. Since 1 Mar 2025 the $200 credit became free monthly calls per SKU: 10,000 Essentials / 5,000 Pro / 1,000 Enterprise — https://developers.google.com/maps/billing-and-pricing/march-2025. Current list (indexed ≈16 Dec 2026), per 1,000: Nearby/Text Search Pro $32; Enterprise $35; Nearby Enterprise+Atmosphere $40; Place Details Enterprise $20; "Essentials (IDs Only)" Text Search and Place Details unlimited free — https://developers.google.com/maps/billing-and-pricing/pricing. The no-card Maps Demo Key is prototyping-only — https://developers.google.com/maps/demo-key.
3. Only place IDs may be kept indefinitely; lat/lng ≤30 days; nothing else cached (§15.3) — https://cloud.google.com/maps-platform/terms/maps-service-terms. ToS 3.2.3(a) bars "copy and save business names, addresses, or user reviews" — https://cloud.google.com/maps-platform/terms. On a map it must be a Google map; off-map needs Google Maps logo/text — https://developers.google.com/maps/documentation/places/web-service/policies.
4. (a) Confirmed: `regularSecondaryOpeningHours`/`currentSecondaryOpeningHours`; `secondaryHoursType` includes HAPPY_HOUR and SENIOR_HOURS; billed at the Enterprise SKU (Details, Text, Nearby) — https://developers.google.com/maps/documentation/places/web-service/data-fields. Filled only when an owner sets "More hours" (https://support.google.com/business/answer/9876800); no fill-rate figure found. (b) Confirmed: posts/offers (`localPosts`, topicType OFFER) are readable only via the Business Profile API with OAuth to profiles you own or manage — https://developers.google.com/my-business/content/faq.

**Yelp Places API (ex-Fusion)**
1. Text location or lat/lng; radius ≤40,000 m (a "suggestion"); limit ≤50; 240 results per query — https://docs.developer.yelp.com/reference/v3_business_search. 30,000 calls/month included, ≤5,000/day — https://docs.developer.yelp.com/docs/places-faq.
2. Paid only: Base $229/month, Enhanced $299, Premium $643; overage $5.91/$6.57/$14.13 per 1,000; 30-day, 5,000-call trial "strictly for evaluation" — https://business.yelp.com/data/resources/pricing/.
3. Cache ≤24 h; only business IDs kept (back-end matching); Yelp logo + link on everything (terms dated 9 Sep 2025) — https://terms.yelp.com/developers/api_terms/20250909_en_us/ , https://terms.yelp.com/developers/display_requirements/.
4. "Happy hour special" attribute and `happy_hour` search filter exist, Premium plan only — https://docs.developer.yelp.com/docs/plans. A `deals` filter is still listed, but Yelp Deals, Gift Certificates and Check-In Offers ended Oct–Dec 2024 — https://www.yelp-support.com/article/Yelp-Deals-Gift-Certificates-Check-In-Offers-FAQ-for-Business-Owners.

**Foursquare Places API**
1. ll+radius (≤100,000 m), ne/sw rectangle, or near; limit ≤50 — https://docs.foursquare.com/fsq-developers-places/reference/place-search.
2. Key. From 1 Jun 2026: 500 free Pro calls, then $15 per 1,000; Premium fields $18.75 — https://docs.foursquare.com/developer/reference/upcoming-changes , https://foursquare.com/pricing/.
3. Pay-as-you-go/sandbox: caching not permitted; attribution required — https://docs.foursquare.com/docs/usage-guidelines.
4. No specials/offers field (https://docs.foursquare.com/fsq-developers-places/reference/response-fields); only a boolean happy-hour tag (`serveshappyhour` / `meals.happy_hour`) — https://docs.foursquare.com/developer/reference/response-fields.

**HERE Discover/Browse**
1. `at`, `in=circle` or `in=bbox`; limit ≤100; offset is alpha (0–99), so 100 per query — https://docs.here.com/geocoding-and-search/reference/post_discover.
2. Key, card at sign-up; 5,000 Discover/Search free monthly, then €2.33 per 1,000 (snapshot ≈Aug 2024; +6% from 1 Apr 2026) — https://www.here.com/get-started/pricing.
3. Results stored ≤30 days (2022 terms) — https://www.here.com/en-gb/terms/here-platform-terms-january-2022.

**TomTom**
1. Legacy Nearby/Category: point+radius, limit ≤100 — https://docs.tomtom.com/search-api/documentation/search-service/category-search. New Places Search Discover (page dated 2026.07.03): circle up to 1,000,000 m, maxResults ≤100 — https://docs.tomtom.com/places-search-api/documentation/places-search/discover.
2. Key, no card; Discover 5K free monthly; Search $2.50 per 1,000 — https://docs.tomtom.com/pricing , https://developer.tomtom.com/pricing.
3. Caching only as HTTP headers allow, never to serve many users (cl. 11.4) — https://developer.tomtom.com/terms-and-conditions.

**Mapbox Search Box `/category`**
1. proximity or bbox; limit ≤25; no pagination; 10 req/s — https://docs.mapbox.com/api/search/search-box/.
2. Token; 5,000 requests/month without a card, 50,000 free with one, then $1.00 per 1,000 — https://docs.mapbox.com/accounts/guides/signup/ , https://www.mapbox.com/pricing.
3. Temporary use only, no storing; must render on a Mapbox map — https://docs.mapbox.com/mapbox-search-js/api/core/search/.

**Geoapify Places**
1. `filter=circle|rect|polygon`; limit ≤500 plus offset — https://apidocs.geoapify.com/docs/places/.
2. Free key, no card: 3,000 credits/day, 20 places = 1 credit, 5 req/s, commercial use with attribution — https://www.geoapify.com/free-maps-api/.
3. May cache, store and redistribute; OSM data — https://www.geoapify.com/places-api/.

**Azure Maps Search v1**
1. Nearby/POI Category: radius ≤50,000 m, limit ≤100, ofs ≤1,900 — https://learn.microsoft.com/en-us/rest/api/maps/search/get-search-nearby?view=rest-maps-1.0.
2. Azure subscription; 5,000 free monthly — https://azure.microsoft.com/en-us/pricing/details/azure-maps/ ($4.50 per 1,000 per Microsoft Q&A only).
3. POI results may not be stored (Microsoft Q&A) — https://learn.microsoft.com/en-us/answers/questions/1791376/can-azure-maps-api-results-be-stored-indefinitely.

**Apple Maps Server API / MapKit JS**
1. `/v1/search` with `q` plus searchLocation/searchRegion hints; 25,000 service calls/day per team — https://developer.apple.com/documentation/applemapsserverapi.
2. Needs Apple Developer Program, 99 USD/year — https://developer.apple.com/programs/enroll/.
3. Terms bar bulk downloads and "the creation of any databases based upon results" — https://www.apple.com/legal/internet-services/maps/terms-en.html.

**Others**
- Radar: radius ≤10 km, ≤100 results; "doesn't offer a free tier"; $2.00 per 1,000 — https://radar.com/pricing.
- LocationIQ Nearby: radius ≤30,000 m, limit ≤50, no pagination — https://docs.locationiq.com/docs/nearby-poi; free key 5,000/day, 2 req/s — https://locationiq.com/pricing; free-tier cache ≤48 h — https://help.locationiq.com/support/solutions/articles/36000216698-can-i-cache-the-results-.
- OpenTripMap: radius/bbox, key, ODbL, storing allowed — https://dev.opentripmap.org/product.
- SerpApi/Outscraper/Apify Google-Maps scrapers: outside Google's terms and reliant on defeating bot checks, so excluded by Slomp's rules. Google v. SerpApi (N.D. Cal., Dec 2025): DMCA claims dismissed 20 Jul and 9 Nov 2026 with leave to amend; no ruling that scraping is lawful (secondary reports) — https://blog.google/technology/safety-security/serpapi-lawsuit/ , https://caselaw.findlaw.com/court/us-dis-crt-n-d-cal/350669.html.

**5. Exhausting a capped API outward**
Query a cell; if it returns the cap, split it in four and recurse; dedupe by ID. Official guidance: Geoapify (rect grid, "split that cell again") — https://apidocs.geoapify.com/how-to/place-discovery/retrieve-places-large-area/; HERE (overlapping circles, dedupe; Dec 2025) — https://www.here.com/learn/blog/discover-restaurants-with-incremental-fetching. Write-ups: H3 child cells — https://medium.com/@hishamsajid113/using-uber-h3-spatial-indexing-to-get-city-wide-poi-data-from-google-places-api-82566373fb8f; Apify — https://blog.apify.com/google-places-api-limits/. Google publishes none; its terms bar bulk extraction.

**Slomp verdict**
None works without a key or token. Never $0: Yelp, Radar, Apple. Free tier but billing account/card: Google, HERE, Azure. Free key, confirmed no card: Geoapify, TomTom, Mapbox (5,000/month). Free key, card status unconfirmed: LocationIQ, OpenTripMap, Foursquare (500/month). Only Geoapify and OpenTripMap (both OSM-derived) allow storing results across 6-hour rebuilds; neither carries deals.

**Could not verify**
- Google: happy-hour fill rate; per-minute quota number; exact "non-Google map" ToS clause.
- Yelp: happy-hour attribute key/format; whether `deals` still returns anything.
- Foursquare: pagination (third parties say a cursor in the `Link` header); which tier carries the happy-hour tag.
- HERE and Azure current USD rates; HERE's current caching clause; whether POI search continues in Azure Search 2026-01-01.
- TomTom: free allowance (FAQ: 2,500 non-tile requests/day; pricing page: monthly per-API); offset ≤1,900 / 2,000 total appears only on its Geocode page.
- Apple: `/v1/search` pagination, radius and result caps.
- LocationIQ: a beta reference page says radius ≤500,000 m. OpenTripMap: limits and 2026 status.

**Three findings that matter most**
1. None of these APIs carries offers: Google posts/offers are owner-only, Yelp Deals and check-in offers ended in late 2024, Foursquare has no specials. Place APIs say where businesses are, not what is on sale.
2. The only happy-hour data (Google Enterprise-tier secondary hours; Yelp Premium at $643/month) sits behind keys, cards and storage bans (Google: IDs only; Yelp: 24 h) that a stored 6-hourly rebuild cannot satisfy.
3. The center-outward method is documented: tile outward, split any cell that hits the cap (20 Google Nearby, 60 Google Text, 100 HERE/TomTom, 240 Yelp, 500 Geoapify), dedupe by ID. The only store-friendly APIs are OSM-derived, so (inference) the same enumeration is available keyless from OSM itself.
