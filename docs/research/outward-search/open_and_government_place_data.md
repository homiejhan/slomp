# Open and government place data (Overture, Foursquare OS Places, AllThePlaces, OpenStreetMap, Texas and US registers)

Research notes, gathered 2026-12-25 and 26 for Slomp (a Texas deals website). This is the researcher's own final report; lines about the research session's own files and network settings are left out. Read its first lines for how far each fact can be trusted: most facts marked as search extracts were not read on the page itself, because the session's network could not open those hosts. The coordinator's cross-checks and corrections are in slomp_context_and_measurements.md, which wins where the two disagree.

---

**Tooling limit.** WebSearch worked, but this session's network allow-list blocked page reading for most hosts. "(read)": I opened the primary source on 2026-12-25/26 UTC, on an allowed host or as the GitHub doc source via cdn.jsdelivr.net. "(search)": a WebSearch summary of a page I could not open. "(measured)": an Overpass query I ran, four each on ovp.dresel.systems and overpass.private.coffee, after reading their robots.txt and terms.

## 1. Overture Maps Places
- **Gives:** 99,022,406 places in release `2026-12-16.0`, up 9.66% (read: https://docs.overturemaps.org/blog/2026/12/16/release-notes/). Monthly; the next planned is `2027-01-20.0`; a release is removed after 60 days, so look up `latest` on every run (read: https://docs.overturemaps.org/release-calendar/). Texas count and GB size are not stated.
- **Fields:** `id` (GERS, a random UUID kept across releases), `names`, `basic_category`, `taxonomy` (replaced `categories` in September 2026), `confidence`, `websites`, `socials`, `emails`, `phones`, `brand` with wikidata, `addresses`, `operating_status`. No hours or offers (read: https://docs.overturemaps.org/guides/places/).
- **By location:** there is no API. Read `s3://overturemaps-us-west-2/release/<release>/theme=places/type=place/*` anonymously, or the Azure copy. The official DuckDB examples filter `bbox.xmin BETWEEN … AND bbox.ymin BETWEEN …`, which is a rectangle, so cut the circle locally, or `addresses[1].region = 'MA'` for a state (read: https://docs.overturemaps.org/getting-data/duckdb/ and the places guide). The CLI does the same: `overturemaps download --bbox=W,S,E,N --type=place`. The latest release name is in https://stac.overturemaps.org/catalog.json. Explorer has "Download Visible"; the PMTiles are marked not for production (read: https://docs.overturemaps.org/getting-data/cloud-sources/).
- **License:** CDLA-Permissive-2.0 (Meta 62,973,408; BrightQuery 17,028,223; Microsoft 5,770,065), Apache-2.0 (Foursquare 10,301,987), CC0 (AllThePlaces 2,060,878). No OSM data, so no share-alike.
- **Caveats:** the guide says Places is "known to contain duplicates, a high junk rate, and low property completeness". Confidence is not comparable across providers, and only 29,003,526 places are marked `open`. Users report long-closed places (search: https://community.openstreetmap.org/t/autopopulating-fields-for-new-places-from-overturemaps-data/134376).
- **Verdict:** adopt as the keyless source of websites and socials around a point, filtered by confidence.

## 2. Foursquare OS Places (search)
- Apache 2.0, monthly, "100M+" places. Columns include `website`, `facebook_id`, `instagram`, `twitter`, `fsq_category_ids`, `date_refreshed` and `date_closed`; no hours or offers (https://docs.foursquare.com/data-products/docs/places-os-data-schema).
- Release notes are indexed to November 2026 (`dt=2026-11-17`). A `dt=2026-12-17` release is reported but unconfirmed (https://docs.foursquare.com/data-products/docs/fsq-os-places-release-notes).
- From the October release (2025, per a third-party note), the public S3 bucket was replaced by a Places Portal account with an access token, or a gated Hugging Face copy (https://foursquare.com/resources/blog/data/evolving-fsq-open-source-places/).
- **Verdict:** fails the keyless rule. Skip it; part of it arrives through Overture.

## 3. AllThePlaces (read)
- Data is CC0 (https://github.com/alltheplaces/alltheplaces). Runs start on Saturdays and finish 2–10 days later (https://data.alltheplaces.xyz/runs/history.json). Latest: ended 2026-12-22, 6,136 spiders, 46,680,939 features, 3.59 GB (https://data.alltheplaces.xyz/runs/latest.json); 1,348 spiders are named `_us`.
- **One brand:** `https://data.alltheplaces.xyz/runs/latest/output/{spider}.geojson` redirects to that spider's last run that returned rows. **One area:** `output.pmtiles` (6.6 GB, range requests work). The advertised `parquet_url` returned 404.
- It carries each store's page as `website`, plus `opening_hours` and `brand:wikidata`. Chains only, no offers.
- **Limits:** in the run started 2026-12-19, 857 of 6,207 spiders returned nothing, including `walmart_us`, `whataburger`, `cvs_us` and `taco_bell_us` (https://alltheplaces-data.openaddresses.io/runs/2026-12-19-13-33-01/stats/_results.json). The files for `h_e_b_us` and `target_us` declare `"spider:robots_txt":"ignored"`; `kroger_us` and `whataburger` do not.
- **Verdict:** keep for chains through the per-spider link, and decide whether robots-ignored files fit Slomp's rule.

## 4. OpenStreetMap
- **Circle and ring (measured at Austin's centre):** `nwr(around:500,30.2672,-97.7431)[…]->.a; nwr(around:1000,30.2672,-97.7431)[…]->.b; (.b; - .a;);` returned 178, 308 and 130 food places in 1 second. Statewide filters took 60–93 seconds.
- **ovp.dresel.systems (read: https://ovp.dresel.systems/faq.html):** robots.txt allows everything. Texas needs `/api-na/interpreter`; the default `/api/` is Europe and answers 200 with nothing. Four parallel queries per IP and region, 429 when busy, commercial use allowed, ask first before whole countries or sustained bulk.
- **overpass.private.coffee (read: https://overpass.private.coffee/):** no robots.txt. Terms of 10 April 2026 allow commercial use with no rate limit and ask for notice above 10 requests a second. It gave me three 504 "too busy" replies, and its data was dated 2026-12-19, six days old.
- **overpass-api.de (search: https://wiki.openstreetmap.org/wiki/Overpass_API):** under 10,000 queries and 1 GB a day, an app counts as one user, and commercial app use is "against the usage policy in pretty much all cases". **maps.mail.ru:** the wiki says no request limits. **kumi.systems** is private.coffee's old name.
- **Texas tags (measured, data of 2026-12-24):** of 37,562 restaurants, bars, pubs, cafes and fast-food places, 16,800 have `website` (45%), 14,063 `opening_hours` (37%), 16,658 `brand:wikidata`, 712 `website:menu`, 275 `contact:website` and 11 `happy_hours`. Of 59,969 `shop=*`, 15,238 have `website` (25%), 13,989 `opening_hours` (23%) and 22,395 `brand:wikidata`.
- **North America (measured):** `happy_hours` 953, `lunch` 201, `opening_hours:happy_hour` 18, `lunch:menu` 17, `lunch:specials` 7. `discount`, `offer`, `specials`, `promotion`, `coupon` and `deal` have none (exact key names). A pattern scan of Texas food places found no other deal keys.
- **Nominatim** lists systematic queries as unacceptable and allows 1 request a second (search: https://operations.osmfoundation.org/policies/nominatim/). **Photon's** demo server is for "very occasional searches" (read: https://github.com/komoot/photon).
- **Verdict:** keep as the base map, queried in rings. It holds no deals.

## 5. Texas and US government data (search)
- **Socrata:** `$where=within_circle(column, lat, lon, meters)` needs a point column (https://dev.socrata.com/docs/functions/within_circle). Tokenless calls share an IP-throttled pool (https://dev.socrata.com/docs/app-tokens.html); default `$limit` is 1,000 (https://dev.socrata.com/docs/paging). The new SODA3 API needs a token or login, so keyless means `/resource/{id}.json` (https://support.socrata.com/hc/en-us/articles/34730618169623). Find datasets for any city with `https://api.us.socrata.com/api/catalog/v1?domains=<portal>&q=<term>` (third-party docs).
- **Active Sales Tax Permit Holders** (https://data.texas.gov/Government-and-Taxes/Active-Sales-Tax-Permit-Holders/jrea-zgmq): about 888,901 rows, updated 2026-12-19; taxpayer and outlet details, outlet NAICS code, first-sales date.
- **TABC License Information** (https://data.texas.gov/dataset/TABC-License-Information/7hf9-qc9f): 129K rows, updated daily; trade name, licence type, status, address.
- **Mixed Beverage Gross Receipts** (https://data.texas.gov/dataset/Mixed-Beverage-Gross-Receipts/naix-2893): about 3.91M rows; monthly liquor, wine, beer and total receipts per location, which ranks bars by sales.
- Coordinates are unconfirmed in all three, so plan to geocode.
- **City inspections:** Austin is live (https://data.austintexas.gov/Health-and-Community-Services/Food-Establishment-Inspection-Scores/ecmv-9xxi, 20.1K rows, every two weeks). Dallas stopped at January 2024 (https://www.dallasopendata.com/Services/Restaurant-and-Food-Establishment-Inspections-Octo/dri5-wcct). Houston has old yearly XLSX, San Antonio weekly XLSX, Fort Worth a map app and El Paso a search page.
- **USDA SNAP retailers:** about 246,769 stores nationwide with coordinates and store type, updated every two weeks (https://usda-snap-retailers-usda-fns.hub.arcgis.com/). ArcGIS queries take a point plus `distance`, a true radius query, where the layer supports it.
- **Lottery:** no retailer roster found; the sales-by-retailer set appears to list addresses (https://data.texas.gov/d/beka-uwfq). **Tobacco:** https://catalog.data.gov/dataset/active-cigarette-tobacco-retailers.
- **Verdict:** add the three state sets and SNAP. None has deals or hours.

## 6. Other (search)
- **Wikidata:** CC0, `wikibase:around` with a radius in km, notable places only.
- **OpenAddresses:** addresses without business names.
- **Census CBP/ZBP:** counts only; the newest found is 2023 data.
- **SafeGraph, Data Axle:** paid, not checked.

## Could not verify
- taginfo worldwide and US counts: both taginfo hosts are blocked here and search returns no numbers. The Overpass figures are substitutes.
- Column lists, coordinate columns and robots.txt for the Socrata, ArcGIS, Overture storage and Hugging Face hosts.
- Foursquare's December release and size.
- Whether data.texas.gov answers tokenless `/resource/` calls today.
- overpass-api.de and maps.mail.ru policies and robots.txt, and Nominatim's exact wording.
- Update cadence of the Comptroller sets; SNAP field names and page size.
- Direct checks need these hosts allowed: taginfo.openstreetmap.org, data.texas.gov, dev.socrata.com, wiki.openstreetmap.org, stac.overturemaps.org.

## Three findings that matter most
1. **Open data lists places, not deals.** North America has 953 `happy_hours` tags and Texas 11. Its use is the website field: Overture, AllThePlaces store pages, and OSM for 45% of Texas food places and 25% of shops.
2. **Texas state data is the fullest list, and it can be ranked.** Sales-tax outlets show new openings by first-sales date, and alcohol receipts can order happy-hour checks outward from the centre.
3. **Rule traps.** Foursquare now needs a token. Some AllThePlaces files were gathered with robots.txt ignored. Socrata's new API needs a token. Overture paths expire after 60 days. Texas on ovp.dresel.systems needs `/api-na/`.

