# Local organisations and publishers (chambers, downtown groups, tourism bureaus, malls, frugal sites, local media, membership lists, search APIs, district lists)

Research notes, gathered 2026-12-25 and 26 for Slomp (a Texas deals website). This is the researcher's own final report; lines about the research session's own files and network settings are left out. Read its first lines for how far each fact can be trusted: most facts marked as search extracts were not read on the page itself, because the session's network could not open those hosts. The coordinator's cross-checks and corrections are in slomp_context_and_measurements.md, which wins where the two disagree.

---

**Tool limit:** web search worked; page reading did not. WebFetch and curl reach only this environment's allow-listed hosts, so I read no robots.txt and opened no page of any site below. Facts come from search-engine results unless marked **direct** (Census geocoder and Overpass, both allow-listed). Every robots.txt stance is therefore unverified.

**1. Chamber software**
- GrowthZone/ChamberMaster claims "nearly 3,000 chambers" and "more than half of all US chambers" (growthzone.com/customer-stories/chamber-success-stories, growthzone.com/who-we-serve/chambermaster-membership-management-software/chambers-of-commerce-management).
- Standard public shape: `business.<chamber>/hotdeals` (or `<name>.chambermaster.com/hotdeals`), item pages `/hotdeals/info/<slug>-MM-DD-YYYY`, `/hotdeals/printcoupons`; each offer shows "Valid: start – end". Hot Deals are meant for consumers; `/membertomember` is members-only pricing.
- Texas pages with 2026 dates: business.woodlandschamber.org/hotdeals, business.sanmarcostexas.com/hotdeals (20% off a boutique, 10% off dental crowns), business.pfchamber.com/hotdeals; also Bryan–College Station, Tomball, Corpus Christi, Terrell, Pasadena. None found for Round Rock, Plano or Frisco; Austin has a hand-built page (austinchamber.com/membership/resources/membership-discounts).
- Content still leans business-to-business (HVAC, vending, "10% off for members").
- No public feed: the API needs a chamber-issued key (integration.growthzone.com/chambermaster-memberzone-api/).
- MemberClicks (bought WebLink in 2017) claims "over 3,000 organizations", not chambers alone; Locable lists "Offers" but publishes no count.
- Verdict: fits if robots allows; one parser covers every GrowthZone chamber, but consumer deals are few. Walk: by chamber, core city then suburbs by distance.

**2. Downtown groups and tourism bureaus**
- Public bureau pages: visithoustontexas.com/travel-planning/coupons-discounts/ and /nightlife/happy-hours/; austintexas.org/plan-a-trip/insider-deals/ (dining and nightlife offers); visitsanantonio.com/save; Visit Corpus Christi's happy-hour blog category. Visit Dallas shows only CityPASS; nothing found for Visit El Paso.
- Downtown: Downtown Austin Alliance's happy-hour post, updated May 2026 (downtownaustin.com/blog/best-downtown-happy-hours-austin/); City of San Antonio "Downtown Thursday" partner specials, 35+ businesses, extended through 2026 (sa.gov/Directory/Departments/CCDO/Downtown-Thursdays/Partner-Specials). Nothing surfaced for Downtown Dallas Inc., Downtown Houston, Centro, Sundance Square, Downtown Corpus Christi or El Paso.
- Platforms: Simpleview (now Granicus, "over 500" bureaus) has a JSON API that needs a site token, per a third-party report (github.com/schmug/DooHub/issues/90), so not keyless. Bandwango runs San Antonio's passes, the Houston Museum Pass, Abilene and Waco passes; redemption needs sign-up.
- Texas Main Street: 80 programs as of March 2026 (thc.texas.gov/sites/default/files/2026-04/TMSP-Participating-Communities.pdf), no shared deals format.
- Verdict: pointers, plus two candidate direct sources (sa.gov, Visit Austin); passes are out. Walk: downtown district, then city bureau, then suburb bureaus.

**3. Malls and outlets**
- Tanger: three Texas centers found (San Marcos, Houston/Texas City, Fort Worth). `tanger.com/<center>` lists dated TangerClub deals, with store pages like tanger.com/sanmarcos/stores/express-factory-outlet/11706; the coupon book needs login.
- CBL (Mall del Norte, Post Oak, Richland, Sunrise): Post Oak has per-store deal pages, postoakmall.com/store/<store>/deal/<id>.
- Brookfield (11 Texas centers per Bisnow, 2025) uses `<mall-site>/en/…` (shopstonebriar.com/en/shopping/); no dated sales list surfaced. Macerich: no Texas mall confirmed. Kimco: leasing site only.
- Platforms: Mall Maverick ("300+ operators") auto-publishes a "National Promotions" feed to every center (mallmaverick.com/faqs); Placewise cites 1,050+ centers (older figure).
- Verdict: marginal; mostly chain promotions Slomp already has; bot walls untested. Walk: by center, nearest first.

**4. Frugal and "on the cheap" sites** (all public pages)
- Do512: dated daily happy-hour pages (do512.com/events/austin-happy-hours/2026/12/21), do512.com/p/happy-hours-by-neighborhood (refreshed this month), do512family.com/kids-eat-free-in-austin/ (updated January 2026).
- Houston on the Cheap: kids-eat-free pages per area (Houston, Heights, Galveston), by weekday. Mommy Poppins: only Houston seen.
- Macaroni KID: one subdomain per suburb (cedarpark, frisco, mckinney, denton, montgomery, swhouston) with 2026 kids-eat-free guides.
- New in 2026: independent happy-hour aggregators organised city → district, such as hhatlas.com/dallas/ ("103 deals by area"), atxweekly.com/happy-hour-austin ("114 deals by neighborhood"), houstonhappy.com, happyhourlocal.com, noshgrid.com. Provenance undisclosed.
- Living on the Cheap claims "30+ local sites"; no Texas member confirmed. Free Fun in Austin did not surface.
- Verdict: the best pointer family; keep confirming on each place's own site. Walk: by district heading or suburb subdomain.

**5. Local media**
- Current in 2026: CultureMap's happy-hour columns (dallas.culturemap.com/news/restaurants-bars/best-happy-hours-november-2026/, houston.culturemap.com/news/restaurants-bars/happy-hours-houston-fall-2026/), Dallas Observer's 2026 list (dallasobserver.com/food-drink/best-happy-hour-in-dallas-texas-19774239/), D Magazine, PaperCity, 6AM City guides. San Antonio Current's guide dates from 2019–2023. No Austin Chronicle database, Houston Press guide or Eater map surfaced.
- Storefronts: KPRC launched Houston Life Deals on 9 February 2026 (houstonlifedeals.com; sign-up, up to 50% off). Townsquare's Seize the Deal is live in 2026 (seizethedeal.com), Texas markets unconfirmed. iHeart stations use incentRev (`<station>.incentrev.com/<city>/deals`), no Texas instance found. KBTX's "Local Deal Drop" forwards to MorningSave, a national shop. No newspaper deal-of-the-day found at the four big dailies.
- Robots: studies find most large news sites disallow ClaudeBot (69% of 100, buzzstream.com/blog/publishers-block-ai-study/).
- Verdict: assume closed to an AI assistant until each robots.txt is read; voucher storefronts are out of scope. Walk: metro editions only.

**6. University and membership lists**
- Public pages: utsa.edu/hr/edp/, uh.edu/human-resources/powerup-wellness/employee-discounts/, uta.edu/maverickdiscounts/about, plus UT Tyler, UT Dallas, SMU, UH–Clear Lake. Texas A&M uses PerksConnect (login). UT Austin: no official list found.
- AAA has a ZIP-and-radius search (aaa.com/services/discounts/main/discountsSearch.html), results without login unconfirmed; AARP local offers look member-bound; Military.com has city articles only.
- Verdict: standing ID discounts, not weekly deals; an optional layer from .edu pages. Walk: by campus, nearest first.

**7. Search APIs** (all need a key, so none is "keyless")
- Brave: free tier ended February 2026; $5 per 1,000 with $5 monthly credit; terms forbid storing or caching results (api-dashboard.search.brave.com/terms-of-service).
- Google Custom Search JSON API: closed to new customers, ends 1 January 2027.
- Bing Search APIs: retired 11 August 2025 (learn.microsoft.com/en-us/lifecycle/announcements/bing-search-api-retirement).
- Mojeek: £2–£3 per 1,000, "storage rights" listed, no free tier found (mojeek.com/services/search/web-search-api/).
- Kagi: $12 per 1,000 on the current page, $25 in older docs; storage terms not found.
- SearXNG: free and self-hosted, but it scrapes other engines, which answer with CAPTCHAs.
- Keyless alternative: Common Crawl's URL index (index.commoncrawl.org), free, crawls through 2026; untested here.
- Verdict: none fits; don't use a search engine as the discovery layer.

**8. District lists**
- Census, direct: geocoding.geo.census.gov returned place, tract 11.03 and ZCTA 78701 for downtown Austin, keyless. Tracts are unnamed, so they suit rings, not search words.
- OSM, direct (Overpass, 25 km, place=neighbourhood/suburb/quarter): Austin 319 (15 within 2 km, 62 at 2–5, 65 at 5–10, 177 beyond), Houston 428 (some duplicates), San Antonio 206, Dallas only 53. overpass.private.coffee needed retries; ovp.dresel.systems returned nothing for the same query.
- City data: Austin Neighborhood Planning Areas (catalog.data.gov/dataset/boundaries-city-of-austin-neighborhoods); Houston's 88 Super Neighborhoods (geohwp.houstontx.gov/arcgis/rest/services/02_BaseData_Boundaries/COH/MapServer/1); San Antonio Neighborhood Associations (data.sanantonio.gov/organization/gis-data); no official Dallas layer found.
- Zillow: CC BY-SA 3.0; latest mirrored set is 2017 (catalog.data.gov/dataset/neighborhoods-us-2017-zillow-segs); share-alike applies.
- Verdict: fits fully. Walk: OSM names sorted by distance from the center; Dallas needs a top-up.

**Could not verify**
- Any robots.txt, or whether Tanger, Brookfield and CBL sites are bot-walled. Hosts that need allow-listing first include business.woodlandschamber.org, business.sanmarcostexas.com, business.pfchamber.com, www.sa.gov, www.austintexas.org, www.visithoustontexas.com, downtownaustin.com, www.tanger.com, www.postoakmall.com, do512.com, do512family.com, houstononthecheap.com, hhatlas.com.
- Offer dates: they come from search snapshots.
- Which Texas bureaus run Simpleview.
- Round Rock, Plano and Frisco chamber deal pages (not found is not proof of absence).
- Texas members of Living on the Cheap; Free Fun in Austin; Do210/Do214/Do713; Mommy Poppins beyond Houston.
- Townsquare and iHeart Texas storefronts; newspaper programmes.
- AAA results without login; Kagi and Mojeek storage terms; Macerich in Texas.

**Three findings that matter most**
1. GrowthZone "Hot Deals" is the one standard, dated, public shape in this slice: a single parser, walked chamber by chamber, though consumer offers are few.
2. Search engines are closed as a discovery layer under Slomp's rules. The outward walk can instead run on OSM neighbourhood names, which Slomp can already reach, pointed at district-organised roundups such as Do512's daily happy-hour pages.
3. Robots.txt is the gate and none was read. News media probably refuse ClaudeBot; government and university pages (sa.gov, .edu, Census) are the likeliest clean sources.

