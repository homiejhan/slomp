# Sources that answer a location with deals (retailer APIs, flyer platforms, coupon sites, platform-held offers, gas, events, second-hand sales)

Research notes, gathered 2026-12-25 and 26 for Slomp (a Texas deals website). This is the researcher's own final report; lines about the research session's own files and network settings are left out. Read its first lines for how far each fact can be trusted: most facts marked as search extracts were not read on the page itself, because the session's network could not open those hosts. The coordinator's cross-checks and corrections are in slomp_context_and_measurements.md, which wins where the two disagree.

---

I had web search but no working page reader. WebFetch failed for every host outside this session's network allowlist (developer.kroger.com and bestbuyapis.github.io would need allowing in the session's network settings; I did not request that). Everything below comes from search excerpts of the official domains, not pages read in full, and no robots.txt was read. One robots signal: Anthropic's search tool refused retailmenot.com as "not accessible to our user agent" and accepted every other domain I tried.

## 1. Retailer APIs

**Kroger** (free client ID, OAuth2 client credentials, scope `product.compact`)
- Locations: ZIP or lat/long, radius 1–100 mi (default 10), 1,600 calls/day per endpoint. Result limit is 200 in the reference, 9,999 in the overview (https://developer.kroger.com/reference/api/location-api-public, https://developer.kroger.com/documentation/api-products/public/locations/overview).
- Products: needs a search term or product ID plus `filter.locationId`; returns regular and promo price; 50 per page, skip ≤1,000; 10,000 calls/day (https://developer.kroger.com/documentation/api-products/public/products/overview, https://developer.kroger.com/support/faq). There is no "all promotions at this store" call.
- Terms bar building databases, caching beyond the cache header, and public display (https://developer.kroger.com/terms).
- Texas: Dallas and Houston divisions (https://www.thekrogerco.com/contact-us/our-divisions/).
- Verdict: key-gated, and the terms rule out store-and-republish without permission.

**Best Buy** (free key; none for free-email accounts since 29 Mar 2016: https://medium.com/best-buy-developers/announcing-a-change-to-best-buy-s-api-access-b09afc4bc27a)
- Stores by `area(lat,lng,miles)` or ZIP, default 10 mi, square box, max 100 per page (https://bestbuyapis.github.io/api-documentation/).
- Products carry `onSale`, `salePrice`, `regularPrice`, `percentSavings`; open-box prices come through Buying Options.
- 50,000 calls/day, 5/sec; cache ≤72 hours; attribution required; licence covers sites tied to selling Best Buy products; terms dated 23 Feb 2021 (https://developer.bestbuy.com/legal). No 2026 shutdown notice found.
- Verdict: best fit if a key is accepted.

**Walmart.io Affiliate**: `/stores` by lat, lon or ZIP; `/items` real-time price; catalog filter `specialOffer` (rollback, clearance, specialBuy) (https://walmart.io/apidocs/affiliates/stores, https://walmart.io/docs/affiliates/v1/catalog-product). It needs an RSA key pair, signed headers and an Impact affiliate account, approval not guaranteed (https://walmart.io/apidocs/affiliates/quickstart, https://affiliates.walmart.com/terms). Verdict: more than a free key.

**Walgreens**: Store Locator and Store Inventory need an `apiKey` plus affiliate ID on request; the Digital Offers API carries a deprecation alert (https://developer.walgreens.com/apis). No deals.

**Instacart Developer Platform**: `GET /idp/v1/retailers?postal_code=&country_code=` returns retailer key, name and logo only, no prices or deals; production keys take a 30–40 day review (https://docs.instacart.com/developer_platform_api/api/retailers/get_nearby_retailers, https://docs.instacart.com/developer_platform_api/guide/concepts/launch_activities/approval_process). No.

**No public deals or price API found**: H-E-B; Target (portal limited to trusted third parties, 2014 source: https://apievangelist.com/2014/10/09/the-publicly-available-private-target-apis/); Home Depot; Lowe's (invitation-only portal.apim.lowes.com); Albertsons/Tom Thumb/Randalls (advertiser API only: https://businesswire.com/news/home/20250107889665/en); Costco, CVS, Dollar General, ALDI, Whole Foods (nothing found; unverified).

## 2. Circular platforms

**Flipp FlyerKit**, documented at https://api.flipp.com/flyerkit/v4.0/documentation: publications by merchant plus store code or ZIP, closest stores to a ZIP, products across publications. Tokens are issued per retailer by Flipp, not self-service. Albertsons-family sites (Tom Thumb, Randalls) expose theirs in page JavaScript (https://github.com/javapoet55/Harbour/pull/10). Verdict: a retailer's credential, so unofficial; treat as closed.

**Red Pepper Digital** (https://www.redpepperdigital.net/grocery/) and **ShopLocal** (sold to Liquidus, Dec 2016: https://mergr.com/transaction/tegna-acquires-shoplocal): no public API found. Swiftly SmartCircular and AppCard (2026) are retailer-side tools.

**Tiendeo (ShopFully)**: city pages such as https://www.tiendeo.us/houston list H-E-B, Kroger, Fiesta and Randalls flyers; no API; no bot clause in the excerpt seen (https://business.tiendeo.com/en/legal-notice/). Verdict: the one keyless candidate, pending its robots.txt and full terms.

## 3. Marketplaces and coupon publishers

- **Groupon**: terms ban robots and scrapers without written permission (https://www.groupon.com/legal/termsofservice). Partner docs say "don't capture information from the API for later use" (https://partner-int-api.groupon.com/help/branding-requirements). Affiliates now go through CJ (https://www.groupon.com/hubs/influencer-affiliates). No.
- **Valpak**: pages by city or ZIP; terms ban manual or automated scraping without written consent (https://www.valpak.com/terms-of-use); no API found. No.
- **RetailMeNot**: closed to Anthropic's agent per the search tool. Not read.
- **Restaurant.com**: search by city, ZIP or address with a distance filter; terms ban deep-links, page-scraping and robots (https://www.restaurant.com/terms). No.
- **Entertainment.com** bans bots (https://entertainment.com/rulesofuse). **Money Mailer** has ZIP pages but bars storing its content on other sites (https://moneymailer.com/terms-and-conditions). **LocalFlavor**: terms unverified.
- **Yelp**: Deals, Gift Certificates and Check-In Offers ended; offers removed 15 Nov 2024 (https://biz.yelp.com/support-center/article?articleNumber=000087389&l=en-US).
- **Card-linked**: Rewards Network dining sites have a public "City, state or ZIP" search, but pay miles, not discounts, and ban scraping (https://www.rewardsnetwork.com/terms-of-use/). Dosh closed 28 Feb 2025 (https://www.doctorofcredit.com/dosh-app-shutting-down/). Upside offers are personalised to an account (https://www.upside.com/find-offers).

## 4. Platform-held offers: closed to third parties

- Google Business Profile `localPosts` needs OAuth as that location's owner or manager (https://developers.google.com/my-business/reference/rest/v4/accounts.locations.localPosts/list).
- Apple Showcases need a registered partner plus delegation (https://support.apple.com/guide/apple-business-connect/abcb4226f877/web).
- Nextdoor grants API access case by case (https://developer.nextdoor.com/reference/applying-for-access).
- Facebook offer ads were deprecated 11 Oct 2021 (https://www.facebook.com/business/help/374943579189527).

## 5. Non-retail

- **GasBuddy**: terms (latest version effective 22 Jun 2026: https://help.gasbuddy.com/hc/en-us/articles/40439396627991-Updated-Terms-of-Service-Effective-June-22nd-2026) ban scraping fuel prices and building databases (https://www.gasbuddy.com/disclaimer). No.
- **EIA**: weekly Texas and Houston regular-gasoline averages ($2.887 and $2.873, week of 21 Dec 2026), public domain (https://www.eia.gov/dnav/pet/pet_pri_gnd_dcus_stx_w.htm, https://www.eia.gov/dnav/pet/pet_pri_gnd_a_epmr_pte_dpgal_w.htm, https://www.eia.gov/about/copyrights_reuse.php). The tables are public pages; the API needs a free emailed key (https://www.eia.gov/opendata/). Usable; averages, not stations.
- **Too Good To Go** bans bots; its developer API is for partner stores (https://www.toogoodtogo.com/en-us/legal/terms-and-conditions-using-the-app). **Flashfood** bans robots, scrapers and deep-linking; terms effective 26 Apr 2024 (https://flashfood.com/en/terms). No.
- **Ticketmaster Discovery** (free instant key): `geoPoint` geohash with `radius` and `unit`; 5,000 calls/day; 5/sec in the docs, 2/sec in the FAQ; size × page < 1,000, so split large areas (https://developer.ticketmaster.com/products-and-docs/apis/discovery-api/v2/, https://developer.ticketmaster.com/support/faq/). `priceRanges` is documented but was removed from the Discovery Feed on 11 Mar 2025 (https://developer.ticketmaster.com/products-and-docs/apis/discovery-feed/release-notes/). Storage only for "reasonable periods" (https://developer.ticketmaster.com/support/terms-of-use/). Usable with a key; prices may be missing.
- **SeatGeek**: `client_id` required; `lat`, `lon`, `range`; event stats include `lowest_price`; listing-level data is partner-only (third-party guide: https://dataimpulse.com/blog/seatgeek-api/). Logo attribution required (https://seatgeek.com/api-terms). Key issuance in 2026 unclear.
- **Bandsintown**: artist-keyed; `app_id` needs written consent (https://help.artists.bandsintown.com/en/articles/7053475-api-and-app-id). No.
- **Cinema**: no free price API found. MovieGlu offers 75 evaluation requests, quote pricing, no ticket prices (https://developer.movieglu.com/v2/api-index/quick-start-guide/).

## 6. Second-hand and one-off sales

- **estatesales.org**: terms ban scraping and unauthorised API use, cap access at 1,000 pages per 24 hours and set per-page fees (https://estatesales.org/terms).
- **estatesales.net**: terms not retrieved; a search excerpt says it uses reCAPTCHA v3 (https://www.estatesales.net/advertise/sale).
- **GarageSaleFinder**: by-ZIP pages, but $0.25 per automated page and $3,000 per day of aggregation (https://garagesalefinder.com/terms).
- **GovDeals**: ZIP plus radius search (https://blog.govdeals.com/new-govdeals); no official API or bot clause found.
- **PublicSurplus**: no robots or copying without written permission (https://www.publicsurplus.com/sms/help/public/useragree.html).

## Could not verify

- Any robots.txt, including Valpak's stance on AI agents.
- Walmart.io rate limits; whether Walmart and SeatGeek still approve new developers.
- Whether Ticketmaster's API, unlike its feed, still returns prices.
- The dam.flippenterprise.net host and its parameters.
- Terms for estatesales.net, GovDeals, LocalFlavor and Tiendeo US.
- That Costco, CVS, Dollar General, ALDI and Whole Foods have no API; that Texas has no station-level government gas data.
- Current wording of the Kroger and Best Buy terms (indexed copies are old).

## Three findings that matter most

1. **Nothing keyless beside Flipp.** Under today's rules this slice adds no keyless, location-addressable deal feed. Every coupon, surplus-food and resale site whose terms I could see bans automated reading or republishing. The exceptions are EIA's gasoline averages and, pending robots.txt, Tiendeo.
2. **A free key would open three.** Best Buy (radius store search, sale and open-box prices, 72-hour storage), Ticketmaster (events by radius, 5,000/day) and EIA's API. Kroger has the richest store-level promo prices, but its terms forbid databases and public display. A key alone does not open Walmart, Walgreens, Instacart, SeatGeek or Bandsintown.
3. **Several expected sources are gone or owner-only.** Yelp offers (Nov 2024), Dosh (Feb 2025), Facebook offer ads (2021), Groupon's API for stored use, and Google, Apple and Nextdoor posts.
