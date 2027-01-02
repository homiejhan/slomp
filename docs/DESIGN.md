# Slomp v1: system design

Slomp takes a **Texas city** and one or more **industries** and returns:

1. **Near you, next 7 days:** every known deal, discount or promotion at stores in the vicinity of that city that is valid at
   any point in the next 7 days, filtered to the chosen industries.
2. **Biggest discounts online:** the products in the chosen industries with the highest discounts right now, each
   checked against what other websites charge for the *same* product.

Everything is built on public, keyless sources. This document records the requirements, the research behind each source
choice (all verified live on **Oct 4, 2026**), the architecture, the trade-offs, and how accuracy is verified.

---

## 1. Requirements

### 1.1 Functional

| # | Requirement |
|---|---|
| F1 | Inputs come from fixed lists: a city from **all Texas cities** (every incorporated city, town and village, plus census-designated places with 10,000+ people), and 1+ industries from a fixed set of 13 (14 since the regular-deals addendum in section 10). |
| F2 | Output 1 lists **all** deals at stores within a radius of the city (default 25 mi) whose validity window overlaps `[now, now + 7 days]`, in the city's own time zone. |
| F3 | Output 2 lists the products with the **highest discounts** in each chosen industry, with the same product's price on other websites where it can be found. |
| F4 | Every deal says **what its discount is measured against** (the store's own regular price, other stores' prices, a list price, or nothing) and carries links to its source. |
| F5 | Results explain what was left out and why (expired, too far away, not a real discount, storewide sale, duplicate). |
| F6 | A web page, a JSON API and a CLI expose the same results. |
| F7 | A live verification harness runs 200 accuracy and quality tests per iteration against the sources themselves. |

### 1.2 Non-functional

| Property | Target | Why |
|---|---|---|
| Accuracy (source fidelity) | ≥ 98% of displayed prices, dates and merchants match the source exactly | A deal app that misquotes prices is worse than none |
| Industry precision | ≥ 90% of deals belong to the chosen industry (blind judge) | Wrong-industry results read as noise |
| Vicinity | ≥ 95% of local deals have a mapped store of that merchant within the radius | "Near you" must mean near you |
| Freshness | 0 expired deals; local ads refreshed at least daily; online feeds every 30 min | Deals expire fast |
| Latency | Warm city < 2 s; cold city < 45 s (one-time per ZIP per day); online < 3 s warm | Single user, testing phase |
| Cost | $0: no paid APIs, runs on a laptop | Constraint |
| Politeness | Per-host rate limits, caching, robots.txt respected for every request, honest User-Agent | We depend on others' goodwill |
| Degradation | A failing source removes only its own results, and the response says so | 10+ independent sources |

### 1.3 Constraints and assumptions

- **Public, keyless data only.** No API keys, logins, captcha solving, or bot-wall circumvention. A source that blocks
  automated clients is not used.
- **Texas only, for testing.** The design is state-agnostic (city list and time zones are data), so other states are a
  data build, not a code change.
- **Single process, single user.** One Python service with SQLite. Section 7 covers what changes at scale.
- **"Vicinity"** = the merchant has a mapped store within the radius of where the city's search starts (default 25 mi,
  options 10/25/50). That is the city's Census internal point, or, where the point has next to nothing of the city
  around it, the spot where the city's mapped places are (4.1).
- **"Next 7 days"** = the deal is valid at some moment in `[now, now + 7d]`. Deals starting later in the window are
  included and labelled ("starts Wed").
- **Prices can change after publication.** Weekly ads are the retailer's published claim; every deal links to the
  source so the user can confirm.

---

## 2. What the research found

Each row was checked live on Oct 4, 2026. "Honest UA" means the source answers a client that identifies itself as
`Slomp/1.0` rather than impersonating a browser.

### 2.1 Local deals and store locations

| Source | What it gives | Verdict |
|---|---|---|
| **Flipp weekly ads** (`backflipp.wishabi.com/flipp`): `/flyers?postal_code=` | Every weekly ad for a ZIP: 47 in Austin 78701, 70–72 in Houston ZIPs; merchant, validity, merchant-level category | **Use.** Backbone of Output 1 |
| Flipp `/flyers/{id}` | All items in an ad: name, price, headline % off, per-item validity | **Use** |
| Flipp `/items/search?q={merchant}` | All of that merchant's ad items (≤150) **with Google Product Taxonomy categories** (`_L1`/`_L2`) and `original_price` | **Use** for industry classification. Best Buy: 116/116 items labelled, Old Navy 51/51 |
| Flipp `/items/{id}` | Full record: sale story, $ off, % off, description, disclaimer, retailer product URL | **Use** for top items and for verification |
| OpenStreetMap, Geofabrik Texas extract (723 MB, daily) | Every mapped store: 8,871 stores of 76 registry merchants and 16,867 locations of 399 restaurant chains, extracted in 20 s | **Use.** Built into a local dataset weekly. Live Overpass was tried first: the public servers answered 406, timed out or returned 504 under load |
| AllThePlaces (weekly scrape of chains' own store locators) | Per-chain GeoJSON with addresses | **Verification only.** Independent of OSM, but uneven run to run (Target 545–1,370 US stores; Walmart in 1 of 6 runs), so it checks Slomp rather than feeding it |
| US Census Gazetteer 2026 + PEP 2025 + ACS 2024 | Every Texas place with type, internal point, population; ZCTA centroids | **Use** for the fixed city list |
| Google Product Taxonomy (2021-09-21) | The 21 top-level and ~190 second-level categories Flipp labels items with | **Use** as the industry mapping backbone |

### 2.2 Online deals

| Source | What it gives | Verdict |
|---|---|---|
| **Slickdeals RSS** (frontpage, popular, keyword search) | 25 items per feed, fresh (newest minutes old); title carries price and store; description carries code/coupon conditions. No paging | **Not used since Dec 14, 2026**: its robots.txt disallows them (`/newsearch.php?*rss=*`). Its category pages (`/deals/restaurant/`) are allowed and read for restaurant promotions |
| **dealnews category RSS** (`/c{id}/{name}/?rss=1`) | 20–50 items per category with editor comparisons: "You'd pay $65 elsewhere", "best price we could find by $2", "$419 off the $703 list price" | **Use**; categories map cleanly to industries (Electronics c142, Computers c39, Sports c211, Clothing c202, Home c196, Health c765, Beauty c759, Groceries c214, Pets c221, Baby c224, Toys c226, Automotive c238, Office c182, Restaurants c377) |
| Hip2Save category feeds | "Only $X on <Store> (Reg. $Y)": groceries, beauty, baby, kids, toys, pets, office, home | **Use**; fills industries dealnews covers thinly |
| Ben's Bargains, The Inventory, 9to5Toys, DealCatcher | General feeds; "$X at <Store>", "is now $36.27 (40% off)" | **Use**, classified by keywords |
| DealCatcher store pages (`/coupons/target`) | A big retailer's deals for weeks: a schema.org catalog of the first 30 (price, store, category, posted, end) and a card per deal (its post, the regular price). Its feed holds six hours of posts, nearly all Amazon | **Use since Dec 21, 2026** for Target, Walmart, Kohl's, Macy's, Lowe's, Walgreens, Newegg and Wayfair; a listed deal is shown for a week after it was posted (VERIFICATION.md, "Target's cheaper Beats deal") |
| Woot API, TechBargains, Brad's Deals, DealsPlus, Reddit JSON | Key required, Cloudflare, bot page, dead domain, 403 | **No** (Reddit RSS works but allows one request per 40 s) |
| Agent Reach (github.com/Panniantong/Agent-Reach, read Dec 26, 2026) | Reddit, X, Facebook, Instagram and XiaoHongShu through your own logged-in sessions (cookies taken from your Chrome into a dedicated browser); web pages through Jina Reader and Exa, third parties that fetch them for you under a browser's user agent. No robots.txt check anywhere in it | **No.** Logins and fetching around Slomp's robots.txt and bot-check rules are what its source rules rule out, and the build machine has no logged-in browser. Its no-login channels (GitHub, YouTube, V2EX, Bilibili) carry no Texas deals |
| Bluesky search (`api.bsky.app` searchPosts, no account; read Dec 27, 2026) | Its robots.txt allows everything and invites programs to its API (it asks for backing off on 429 and "a handful" of requests at once); search answers without an account on api.bsky.app (public.api.bsky.app answers 403). A week of posts naming one of the nine cities and a deal word: 1,014, of which 397 carry an offer word and 50 a price, percent or happy hour. None was a Texas business announcing its own deal; the real offers came second-hand (a San Antonio news account's zoo prices, a magazine's nightclub code), and the rest were acquisitions called "deals", travel resellers, Brazilian coupon bots ("plano" is Portuguese) and spam | **No** for local deals: Texas businesses don't post their deals there |
| Slickdeals' own Bluesky account (`@slickdeals.net`, public author feed; read Dec 27, 2026) | Its frontpage picks, about 11 a day, each with a price and a link to the thread; no store and no regular price in the post. 4 of its last 100 matched an online deal Slomp published | **Use since Dec 27, 2026**, at the owner's choice: about ten national deals a day Slomp lacked. Slickdeals' robots.txt disallows its own feeds (row above), and this is the same list it publishes openly on Bluesky. Each deal's thread gives the store, its category, the final and list prices and whether it has expired; a list price is shown as one ("List $499.99", basis `list`) |
| Mastodon (mastodon.social hashtag and account RSS) | Public, no account | **No**: mastodon.social's robots.txt names anthropic-ai and ClaudeBot under "Disallow: /" (it turns away AI assistants) |
| Reddit | | **No**: its robots.txt has blocked all crawlers since July 2024 (Google aside, under a licence), and it is ending its RSS feeds |

### 2.3 Cross-site prices (the "same product on other websites" part)

| Site | Reachable by a script? | Price data | Verdict |
|---|---|---|---|
| Amazon | Yes (search and product pages, robots-allowed) | Price, list price, ASIN in search HTML | **Use**, ≤ 1 req / 3 s |
| Best Buy | Only to clients posing as browsers; an honestly identified client's connections hang | `priceBlocks` JSON | **No.** Best Buy prices still arrive through its Flipp weekly ad |
| Newegg | Yes | `window.__initialState__`: FinalPrice, original price, **Model** | **Use** (tech) |
| Flipp search by model | Yes | This week's ad price at ~70 Texas merchants (Walmart, Best Buy, Target, Costco, Kohl's, …) | **Use** (all industries) |
| Foot Locker | Yes | Prices in search HTML | **Use** (sneakers by style code) |
| Academy | Yes | JSON-LD offers | **Use** (sports, outdoors) |
| Costco, Sam's Club | Yes (allowed paths) | Search HTML / `__NEXT_DATA__` | **Maybe** (bulk/home) |
| PetSmart, Office Depot | Product pages only; search disallowed by robots.txt | JSON-LD | **No** (can't discover products) |
| Walmart, Target, eBay, Home Depot, Lowe's, Kohl's, Macy's, Dick's, GameStop, Staples, B&H, Adorama, Micro Center, Chewy, camelcamelcamel | No: bot walls (PerimeterX, Akamai, Cloudflare) or 403 | | **No**: never circumvented |

Consequence: cross-site comparison is strongest for **Tech** (model numbers; Amazon, Best Buy, Newegg, Flipp) and
weakest for **Fashion/Beauty** (no model numbers; key retailers blocked). The design treats comparison coverage as a
measured quantity per industry rather than promising it everywhere.

### 2.4 Local promotions beyond weekly ads

Restaurant-chain promotions (dealnews Restaurants c377, Slickdeals' restaurant and freebies pages) are national
promotions honored at local branches, such as Chuy's free entrée on National Taco Day (Oct 6) or KFC's $10 Tuesday
bucket. Slomp shows one only when OSM has a branch within the radius and its dates (ranges, "through Oct 21", "every
Tuesday") overlap the window. Checked and not used: Groupon and Simon malls (bot walls); Eventbrite and DoStuff event
listings (only some metros, and events fit no industry); MLB promotions (no Texas home games Oct 4–11); Texas sales-tax
holidays (none in the window; a static table if added).

### 2.5 Lessons carried over from Slomp v0.2

The previous build (in git history) taught rules this design keeps:

- An ad's "You save $76" can be a **compare-at** price, not the store's own. Firm savings need the store's regular price.
- BOGO "50% off" is a 25% saving; "2 for $8" must keep its quantity; "up to" is a ceiling, not a promise.
- Page furniture and placeholder codes (`BESBU093025390110`) are not items.
- Per-item dates beat ad dates (one item ran a single day inside a week-long ad).
- Matching across sites must use real identifiers (model numbers, GTINs, screen sizes), never loose text similarity.
- Price aggregators with stale offers (UPCitemdb) are worse than no comparison.

---

## 3. High-level design

### 3.1 Components

```
                 ┌─────────────────────────────────────────────────────────┐
  Browser ──────►│  Web page (static)          CLI (slomp ...)               │
                 └───────────────┬────────────────────────┬────────────────┘
                                 ▼                        ▼
                 ┌─────────────────────────────────────────────────────────┐
                 │  API (FastAPI)  /api/v1/meta  /local  /online  /health  │
                 └───────────────┬─────────────────────────────────────────┘
                                 ▼
                 ┌─────────────────────────────────────────────────────────┐
                 │  SlompService: validates inputs against the fixed lists, │
                 │  fans out to both pipelines, caches results 30 min      │
                 └──────┬──────────────────────────────────────┬───────────┘
                        ▼                                      ▼
   ┌──────────────────────────────────────┐   ┌─────────────────────────────────────────┐
   │ Local pipeline (Output 1)            │   │ Online pipeline (Output 2)              │
   │ city → ZIP → ads → items → terms     │   │ feeds → single-product offers → terms   │
   │ → industry → stores/distance         │   │ → industry → product identity           │
   │ → 7-day window → rank                │   │ → cross-site prices → verified discount │
   │ + restaurant/local promotions        │   │ → dedupe → rank                         │
   └──────────────┬───────────────────────┘   └───────────────┬─────────────────────────┘
                  ▼                                           ▼
   ┌─────────────────────────────────────────────────────────────────────────────────────┐
   │ Shared domain modules: industries (taxonomy maps) · terms (price/claim parsing)      │
   │ identity (brand, model, GTIN, size) · geo (distance, time zones) · ranking          │
   └─────────────────────────────────────┬───────────────────────────────────────────────┘
                                         ▼
   ┌─────────────────────────────────────────────────────────────────────────────────────┐
   │ Source connectors: flipp · stores (Overpass, AllThePlaces) · feeds (Slickdeals,     │
   │ dealnews, …) · prices (Amazon, Best Buy, Newegg, Flipp, Foot Locker, Academy) · promos│
   └─────────────────────────────────────┬───────────────────────────────────────────────┘
                                         ▼
   ┌─────────────────────────────────────────────────────────────────────────────────────┐
   │ PoliteHTTP: per-host rate limits · retries with backoff · circuit breaker per host  │
   │ · hard deadline · robots.txt check, redirects too · honest User-Agent · cache       │
   └─────────────────────────────────────┬───────────────────────────────────────────────┘
                                         ▼
   ┌─────────────────────────────────────────────────────────────────────────────────────┐
   │ SQLite (~/.cache/slomp/slomp.db): http_cache · price_observations · verify_runs/results│
   │ Reference data (in repo): texas_cities.json · merchants.json · industries           │
   └─────────────────────────────────────────────────────────────────────────────────────┘

   Verification harness (slomp verify) ── calls SlompService like a user, then re-checks a
   sample of results against the sources through its own, independent fetch paths.
```

### 3.2 Data flow: Output 1 (near you, next 7 days)

1. **Resolve the city** from `texas_cities.json`: where its search starts, representative ZIP, county, time zone (El Paso and
   Hudspeth counties are Mountain time; the rest of Texas is Central).
2. **Ads:** `GET /flyers?postal_code={zip}`. Keep ads whose window overlaps `[now, now+7d]`. Ads starting later in the
   window are kept and labelled.
3. **Items:** for each ad, `GET /flyers/{id}` (prices, % off, per-item dates) and `GET /items/search?q={merchant}`
   (taxonomy, original price, sale story). Join on item id. Drop page furniture, placeholders and items outside the
   window, counting each reason.
4. **Terms:** parse each item into a typed claim (price, regular price, $ off, % off, multi-buy, BOGO, hedges such as
   "up to" and "starting at", conditions such as "with card"). An item with a price but no stated saving is an ad
   price, not a deal, and is excluded.
5. **Industry:** map `_L1/_L2` through the taxonomy table; fall back to the merchant's ad category and keyword rules.
   Keep items in the chosen industries.
6. **Stores:** look up the nearest mapped store of each merchant in the local Texas dataset (OSM, matched by
   `brand:wikidata` or exact name). Merchants with no store in range are excluded and counted. Merchants the map can't
   speak for (no brand id and no mapped stores, or chains OSM is known to under-map) are shown as "store not
   confirmed" rather than dropped.
7. **Detail pass:** fetch the full item record (`/items/{id}`) for the top-ranked items to get the retailer link and
   fine print. Fine print can only lower a deal's score, so reading stops once nothing unread can enter the top N.
8. **Promotions:** national restaurant promotions with dates in the window, kept when OSM has a branch in range.
9. **Rank** (§4.6) and return all deals, grouped as *deals* (firm price and saving), *promotions* (percent-off,
   BOGO, hedged) and *excluded* (counts by reason).

### 3.3 Data flow: Output 2 (biggest discounts online)

1. **Ingest** dealnews category feeds and the other deal sites' feeds (cached 30 min). Slickdeals' frontpage, popular
   and per-industry keyword feeds were read until Dec 14, 2026; its robots.txt disallows them.
2. **Single products only:** drop storewide sales ("up to 70% off"), "from $X", gift cards, memberships, travel,
   expired and stale posts (> 72 h unless an explicit end date is still in the future). Those go to an *excluded*
   count, or to a "store events" list for the promotions view.
3. **Parse** price, reference price and its **basis** from the post: the store's own price before a code or coupon,
   "you'd pay $X elsewhere" (other stores), "list price" (MSRP), "best price Amazon has charged" (history).
4. **Industry:** feed category first (dealnews categories), then keyword rules.
5. **Identity:** extract brand, model number, GTIN, and variant attributes (size, capacity, pack count, condition).
6. **Cross-site prices:** for products with a brand and model, query the price sources in §2.3 with the model number,
   keep only listings whose identity matches exactly (same model, same size/capacity, new condition, not an accessory),
   and record each as a price observation.
7. **Verified discount** = `1 − price / median(other sites' current prices)` when 2+ other sites match; otherwise the
   post's own basis, at reduced weight.
8. **Dedupe** the same product posted on several feeds (same product key; keep the lowest price, merge sources).
9. **Rank** per industry by verified discount and return the top N with their comparison tables.

### 3.4 API

All endpoints are `GET` and return JSON. Inputs must come from the fixed lists; anything else is a `422` listing the
valid values.

| Endpoint | Purpose |
|---|---|
| `/api/v1/meta` | The fixed lists: cities (id, name, county, population, ZIP) and industries (id, name, description) |
| `/api/v1/local?city=austin&industries=tech,sports&radius_mi=25` | Output 1 |
| `/api/v1/online?industries=tech,fashion&limit=25` | Output 2 |
| `/api/v1/search?city=austin&industries=tech` | Both outputs in one response |
| `...&q=lego+star+wars` on any of the four above | Keywords: only the deals that say every word (section 14). With `q`, `industries` may be left out |
| `/api/v1/health` | Per-source status: last success, error rate, circuit state |

Response shape (abridged):

```jsonc
// /api/v1/local
{
  "city": {"id": "austin", "name": "Austin", "zip": "78701", "tz": "America/Chicago"},
  "window": {"start": "2026-10-04T16:00:00-05:00", "end": "2026-10-11T16:00:00-05:00"},
  "industries": ["tech"],
  "deals": [{
    "id": "flipp:1044517149", "kind": "item",
    "title": "Samsung - 48\" Class S85H OLED 4K UHD ... TV (2026)", "merchant": "Best Buy",
    "industries": ["tech"], "category": "Electronics > Video",
    "price": 999.99, "regular_price": 1199.99, "savings": 200.00, "discount_pct": 16.7,
    "basis": "store_regular", "terms": {"multi_buy": null, "bogo": false, "hedged": false, "conditions": []},
    "valid_from": "2026-09-29", "valid_to": "2026-10-05", "ends_in_days": 1,
    "store": {"name": "Best Buy", "address": "…", "distance_mi": 4.2, "source": "osm"},
    "links": {"source": "https://flipp.com/en-us/item/1044517149", "retailer": "https://www.bestbuy.com/product/…"},
    "score": 16.7
  }],
  "promotions": [ /* percent-off, BOGO, hedged and restaurant promotions */ ],
  "excluded": {"no_saving_stated": 812, "outside_window": 14, "no_store_in_radius": 3, "other_industry": 2290},
  "sources": [{"name": "Flipp", "ok": true, "fetched_at": "…"}]
}
```

```jsonc
// /api/v1/online
{
  "industries": ["tech"],
  "deals": [{
    "id": "dealnews:22243040", "title": "Bose SoundLink Max SE Portable Bluetooth Speaker",
    "product": {"brand": "Bose", "model": "SOUNDLINKMAXSE", "gtin": null},
    "seller": "Best Buy", "price": 229.00,
    "reference": {"price": 349.00, "basis": "store_regular", "text": "That's a $120 savings"},
    "comparisons": [{"site": "Amazon", "price": 299.00, "url": "…", "observed_at": "…", "match": "model"}],
    "market_median": 299.00, "verified_discount_pct": 23.4,
    "conditions": [], "posted_at": "…", "sources": [{"name": "dealnews", "url": "…"}], "score": 23.4
  }],
  "excluded": {"storewide_sale": 31, "stale": 12, "no_price": 4}
}
```

### 3.5 Web page

One static file (`backend/slomp/static/index.html`): no framework and no build step, with light and dark themes.
Since Jan 2, 2027 it is set in its own typeface, one more small file beside it
([DESIGN-plain-look.md](DESIGN-plain-look.md) has the look).

- **Inputs:** a searchable city picker over the fixed list (most populous matches first), a three-way distance
  control, and a checklist of industries. The search lives in the URL, so results can be bookmarked.
- **Results:** two tabs, *Near you* and *Online*, each filtered by industry. Firm deals, promotions and
  store-unconfirmed deals share one list ordered by score, 24 at a time.
- **Cards** show only what a shopper scans for: picture, discount badge, store and distance, name, price, end date,
  and up to two conditions. Everything else (basis, dates, address, other stores' prices, links) is in a details
  dialog.
- **Pictures** come from the sources and are loaded by the browser, without a referrer. For weekly ads the only
  picture is the clipping from the ad itself. Ads built from a retailer's product feed put the product on top and
  the ad's own price text below, so cards crop to the product and the dialog shows the whole clipping. Deal feeds
  supply product photos. A deal with no picture says whose it is, in type, where the picture would be.
- **Honesty in the UI:** struck-through prices appear only for a store's own regular price or a list price (which is
  labelled); a failed source shows a notice; "What Slomp left out, and why" lists every exclusion count.

### 3.6 Storage

| Store | Contents | Why |
|---|---|---|
| `backend/slomp/data/*.json` (in git) | Texas cities, merchant registry | Fixed inputs must be reproducible and reviewable; rebuilt by scripts |
| SQLite `http_cache` | Raw responses keyed by URL + params, with expiry | Politeness and speed; the verification harness can read exactly what the pipeline saw |
| SQLite `price_observations` | (product key, site, price, url, observed_at) | Cross-site comparisons and later price history |
| SQLite `verify_runs`, `verify_results` | Every test with its evidence | Iteration-over-iteration tracking |

SQLite is enough for one process; nothing here needs a server database yet.

---

## 4. Deep dive

### 4.1 Reference data

**Cities.** `scripts/build_texas_cities.py` downloads, caches and joins:
- 2026 Census Gazetteer, Texas places: 978 cities, 230 towns, 22 villages, 634 CDPs, each with an internal point;
- Vintage 2025 population estimates (incorporated places, with county parts) and ACS 2024 5-year totals (CDPs);
- 2026 ZCTA Gazetteer: the representative ZIP is the Texas ZCTA whose centroid is nearest the place's internal point.

**Where a search starts.** A place's internal point is the middle of its limits, and for nearly every city that is the
middle of town. Not where the limits take in a bay or run along an island: Corpus Christi's point is in Corpus Christi
Bay and Galveston's at the island's west end. On Dec 25, 2026 neither had a mapped store within 5 miles, so a 10-mile
search there was nearly empty, and Corpus Christi's weekly ads were read at Port Aransas's ZIP code. So the script
applies one rule to every place. When fewer than 5 mapped places lie within 5 miles of the point, and the map has a
place inside the city's limits, more than 5 miles from the point, with at least ten times as many mapped places within
5 miles of it (and at least ten), the search starts at the one such place with the most around it, and that spot's ZIP
code is the city's. "Inside the city's limits" is the Census geocoder's answer for the spot, so a town beside a big
city is not moved into its neighbour, and how far the script looks depends on the city's area. The Census point stays
in the row as `census_point`. Three cities start away from their point (Dec 26, 2026): Corpus Christi (13.5 miles),
Galveston (9.6) and Port Isabel (5.1). `--recenter` runs this step alone, when the map has changed and the Census
files have not; it asks the geocoder about each small city's area, about 500 questions, and remembers the answers.

It keeps every incorporated place and CDPs with 10,000+ people (The Woodlands, Spring, Atascocita, …). Ids are slugs
(`austin`; duplicates get the county, e.g. `reno-lamar-county`). One ZIP per city is a deliberate simplification:
Houston ZIPs share ~90% of their ads, and the rest are store-specific versions of the same chains.

**Industries (13).** Each maps from the Google Product Taxonomy that Flipp uses, from dealnews categories, and from
keyword rules. A deal can belong to more than one industry.

| id | Industry | Google taxonomy (L1, or L1 > L2) | dealnews |
|---|---|---|---|
| `tech` | Tech & Electronics | Electronics; Cameras & Optics; Software | Computers c39, Electronics c142, Video Games c191 |
| `sports` | Sports & Outdoors | Sporting Goods; Mature > Weapons | Sports & Fitness c211 |
| `fashion` | Fashion & Apparel | Apparel & Accessories; Luggage & Bags | Clothing & Accessories c202 |
| `home` | Home & Garden | Home & Garden (except Household Supplies); Furniture; Hardware | Home & Garden c196 and children |
| `beauty` | Beauty & Personal Care | Health & Beauty > Personal Care | Beauty c759 |
| `health` | Health & Wellness | Health & Beauty > Health Care; Business & Industrial > Medical | Health c765 |
| `grocery` | Grocery & Household | Food, Beverages & Tobacco; Home & Garden > Household Supplies | Food & Drink c213, Cleaning c637, Laundry c804 |
| `toys` | Toys, Games & Hobbies | Toys & Games; Arts & Entertainment > Hobbies & Creative Arts, Party & Celebration | Toys & Hobbies c226, Board Games c294, Crafts c311 |
| `baby` | Baby & Kids | Baby & Toddler; Furniture > Baby & Toddler Furniture | Babies & Kids c224, Kids' Clothes c205 |
| `pets` | Pets | Animals & Pet Supplies | Pets c221 |
| `auto` | Automotive | Vehicles & Parts | Automotive c238 |
| `office` | Office & School | Office Supplies; Business & Industrial (other) | Office & School c182 |
| `dining` | Restaurants & Dining | (local promotions only) | Restaurants c377 |

**Merchants.** `merchants.json` maps each Flipp merchant name to a canonical name, Wikidata brand id (for OSM and
AllThePlaces), web domains (to confirm that an outbound link really goes to that store), and a prior industry. Unknown
merchants still work: they fall back to exact-name OSM matching and are flagged for registry review.

### 4.2 Polite HTTP layer

One client wraps every network call:
- **Rate limits per host** (token bucket): Flipp 4/s, Overpass 1 concurrent, dealnews one request every 2 s (its robots.txt asks for `Crawl-delay: 2`), Slickdeals 1/s, Amazon 0.5/s,
  other retailers 1/s.
- **Retries** on timeouts, 429 and 5xx: exponential backoff with jitter, max 3, honoring `Retry-After`.
- **Shopify's limit is across all its shops**, by address. After its first 429 in a build, every request that may
  reach it waits a minute and then goes one at a time, 2 s apart. Those are its shops' listings and the home pages of
  sites never read or that Shopify turned away; a second look at a site that answered before as no Shopify shop goes at
  the usual pace. Each further 429 doubles the pause. After four in a row, or 25 minutes, the build asks Shopify no more
  and its shops wait for the next build (`shops._Pace`, Dec 24 and 26, 2026).
- **Circuit breaker per host:** opens after 5 consecutive failures for 60 s, so one broken source cannot slow the rest
  (v0.2 had a single shared breaker; that bug is designed out).
- **Hard deadline per request** (20 s) so a stalled connection can't hang a run.
- **robots.txt** is fetched and honored for every request, a feed's and an API's as much as a page's, and for every
  redirect on the way. Until Dec 14, 2026 it was checked for HTML pages only, and Slomp read 34 Slickdeals search feeds
  that Slickdeals' robots.txt disallows (`Disallow: /newsearch.php?*rss=*`), plus a forum feed that redirects to one.
  The rules are matched by Slomp itself (`slomp/robots.py`), as RFC 9309 gives them: `*` stands for any run of
  characters and a closing `$` for the end of the address, the longest rule that matches decides (an Allow wins a
  tie), and every group that names the reader counts. Until Dec 26, 2026 Python's own parser did the matching, and
  it differs by version: on 3.12, which the build runs, `*` and `$` were plain characters and the first rule that
  matched decided, so the rule above passed its test on 3.13 and was not honored in a build, and `Allow: /` on a
  file's first line opened every page below it.
- **User-Agent:** `Mozilla/5.0 (compatible; Slomp/1.0)`, plus a contact from `SLOMP_CONTACT` if set.
- **Cache:** SQLite with TTLs per source (below). Errors are cached briefly (2 min) to avoid hammering a failing host.

### 4.3 Deal model and discount basis

Every deal states its **basis**, the reference its discount is measured against. Ranking weights encode how much each
basis can be trusted:

| Basis | Meaning | Example | Weight |
|---|---|---|---|
| `market` | Below the median current price at 2+ other sites that Slomp itself checked | Amazon $298, Best Buy $299 vs deal $229 | 1.0 |
| `store_regular` | Below the same store's own regular price | Best Buy "Was $1,199.99"; Flipp item with `original_price` | 0.9 |
| `editor_compare` | An editor's statement about other stores | dealnews "You'd pay $65 elsewhere" | 0.8 |
| `history` | A price-history claim | "the best price Amazon has charged" | 0.6 |
| `list` | List price, MSRP, compare-at | "off the $703 list price" | 0.5 |
| `none` | No reference given | ad price only | not ranked |

Hedged claims ("up to 50% off", "starting at") are kept as promotions at half weight. BOGO and multi-buy are
converted to the effective per-unit saving.

A weekly-ad item states its saving in price fields or only in words. Where no field states one, the words beside the
price are read (Nov 16, 2026; `terms.ad_terms`), by their wording and never by the store:

| The ad's words | Read as |
|---|---|
| "Save $250", "You save 25.00", "250.00 OFF REG. PRICE", "SAVE 50¢" | the saving; the regular price is the price plus the saving. `store_regular` on a retailer's own feed, else `claimed_savings` |
| "SAVE up to $2 per lb." | a ceiling: "up to", and no regular price made from it |
| "with $3 OFF coupon", "$4 DIGITAL COUPON", "Digital Coupon - $1.00" | the coupon's amount is the saving (`claimed_savings`, "coupon required"). The printed price is the price with the coupon: one ad prints "$1.25 with $3 OFF coupon" |
| "SAVE" before the price and words after it ("INSTANTLY SAVE [$1] WHEN YOU BUY 2") | the figure is the saving, not a price |
| "Depart. store value 65.00", "THEIRS $8.99" | a price compared with other stores (`list`) |
| "10% OFF When You Buy 6 or More", "-10% OFF" | a firm percent beside the price: the percent, never a regular price made from it |
| "SAVE $60 When You Buy 6", "Buy 2 Get $12.00 Off", "$6 off 3" | shared among the items it is for, with "buy multiple" |
| "INSTANTLY SAVE [$1] *", "SAVE UP TO [$5]" before the price | the figure is the saving, whatever follows it (a bare "SAVE" still needs words after it: it may be a burst over a price) |
| "SAVE ADDITIONAL $8 WHEN YOU BUY 2", "save an extra $2" | a saving, with the word between |
| "$20 OFF MSRP", "UP TO $50 OFF MSRP" | a saving measured from a list price (`list`) |

Left unread on purpose: a saving on an order of some size ("$10 off $50", "save $10 when you spend $40") or on
something else ("get $1 off tortillas", "50¢ off per gallon"), a coupon with no amount ("FINAL PRICE WITH COUPON"),
rewards, a free item whose count is not said ("BUY 2 GET FREE"), a different item that comes free, and a banner's
percent over many items ("Up to 50% Off Kitchen Appliances + Extra 10% Off with coupon").

### 4.4 Industry classification

Order of evidence, strongest first: (1) the source's own taxonomy (Flipp `_L1/_L2`, dealnews category); (2) keyword
rules on title and brand; (3) words learned from what the sources label; (4) the merchant's prior (Old Navy →
fashion). Multi-label is allowed where it reflects reality (Dick's running shoes are both fashion and sports). Each
label records which rule produced it, so the verification harness can attribute errors to a rule.

The keyword rules name kinds of goods, not brands. A brand or a product word no rule names is learned (Oct 25, 2026):
every build keeps the words of the items and posts that carry their source's own label (Flipp's taxonomy on ad items
with a search result, a specialty store's line, dealnews' category on its posts), one example per distinct product,
for 60 days (`labelled` in the cache database). A word seen in 8 or more examples, 90% of which carry one industry,
files a deal that nothing else does (`learned:<word>`), kept to what the store sells: "apple" is fruit and tablets,
but at Best Buy only tablets. What a keyword rule or a learned word decided is never an example, so the rules don't
teach themselves. A store's sale named after a department ("Sports Overstock", "Wellness Aisle") takes the
department's industry from the industry list's own names.

Where no rule names the goods, two weaker cues decide, in this order after a pet word and an apparel cue: the words
of how a gadget connects, what it runs on and what it holds ("USB-C", "Wi-Fi", "Bluetooth", "iOS", "1100mAh",
"100Ah", "5120Wh") file it under Tech (`keywords:gadget-cue`, Nov 16, 2026). A rule that names the goods always comes
first: a "USB rechargeable bike light" is sports gear. For each post still left without an industry, the build log
says what the learned words know of its title ("anbernic: 12 labelled, 75% tech"), so a threshold is changed on
evidence. The first such log (run 161) showed "slides: 8 labelled, 88% fashion" filing nothing: with few examples,
nine in ten means all of them. One example that disagrees is now taken as a stray label however few there are
(`LEARN_STRAY`), so 7 of 8 files a deal; two that disagree are still a disagreement.

### 4.5 Product identity and cross-site matching

A product key is `brand + normalized model` (for example `sony|WH1000XM5`) or a GTIN. Two listings are the same
product only if:
- their GTINs match, or their brand and normalized model match exactly (XM5 ≠ XM4);
- size-like attributes agree (screen inches, storage GB/TB, ounces, pack count);
- neither is an accessory ("case for", "compatible with", "replacement") or a different condition (renewed, open-box,
  refurbished).

When those can't be established, the deal is shown **without** a comparison. A missing comparison is better than a
wrong one.

### 4.6 Ranking

`score = discount_pct × basis_weight × confidence`, tie-broken by dollars saved. Confidence starts at 1 and drops for
conditions the user may not meet (membership, loyalty card, code that may expire, "limit 1"). A diversity cap (default
5 per merchant in each industry's top list) keeps one retailer from filling the page. Output 1 returns everything,
ordered by score; Output 2 returns the top N per industry.

### 4.7 Caching

| Data | TTL | Reason |
|---|---|---|
| Flipp ad list for a ZIP | 6 h | New ads appear mid-week |
| Ad items, merchant search | until the ad ends, max 24 h | Items change rarely within an ad |
| Item detail | 24 h | |
| Store dataset | rebuilt weekly | Stores open and close slowly |
| Online feeds | 30 min | Deals move fast |
| Cross-site prices | 6 h | Prices move daily |
| robots.txt | 24 h | |
| Final results | 30 min; online results per industry, warmed at startup | Repeat views are instant, and every industry combination reuses the same per-industry work |

### 4.8 Error handling

Each connector returns results plus a status. A failed source becomes a `sources[].ok = false` entry with the error,
never a 500. Malformed records are dropped with a counted reason, never guessed at. The service never invents data:
if a field isn't in the source, it is absent from the output.

---

## 5. Verification

Unit tests (offline, recorded fixtures) cover parsing and rules. Accuracy against the real world needs **live**
tests, which `slomp verify` runs:

**Per iteration:** draw a seeded random sample of cities stratified by size (3 large ≥ 200k, 3 mid 20k–200k, 4 small
< 20k) and industries (every industry appears at least once), run Slomp like a user, then run **200 tests** that
re-check its output against the sources through **independent fetch paths** (a different endpoint, or the retailer's
own page), never the pipeline's cached copy:

| Group | Test | Count | Passes when |
|---|---|---|---|
| Local | Source fidelity | 30 | The item's own Flipp record (`/items/{id}`) has the same merchant, title, price, regular price/saving and dates |
| Local | Retailer page | 10 | The retailer's own product page shows the ad price, or the regular price Slomp states (added in iteration 4) |
| Local | Time window | 15 | The source dates overlap `[now, now+7d]` in the city's time zone, and the labels (ends/starts) are right |
| Local | Vicinity | 20 | The claimed store exists in the map source with that brand, and its recomputed distance ≤ radius |
| Local | Industry | 20 | A blind judge, given only title and merchant, assigns an industry that Slomp also assigned |
| Local | Terms and math | 10 | Savings and % recomputed from raw source fields match; BOGO/multi-buy/hedges handled |
| Local | Recall | 15 | A random qualifying item pulled directly from Flipp for that ZIP and industry is in Slomp's output, or excluded for a valid reason |
| Online | Source fidelity | 25 | The deal's own post page shows the same price and store, and is not marked expired |
| Online | Merchant link | 15 | The outbound link lands on the claimed store's domain; if the page exposes a price, it matches (allowing for stated codes/coupons) |
| Online | Comparisons | 20 | Each comparison listing, re-fetched, is the same product (model/GTIN) at the stated price (±2% or $1) |
| Online | Industry | 10 | Blind judge agrees |
| Online | Ranking and quality | 10 | Discount recomputes; order follows score; no duplicates; no storewide sales or stale posts in the product list |

Vicinity is checked against AllThePlaces (the chains' own store locators), which is independent of the OpenStreetMap
data Slomp uses. Each test records pass, fail or **inconclusive** (for example a site that is down). Inconclusive tests are replaced
from a reserve sample so each iteration reports 200 conclusive results where possible, and the inconclusive count is
reported too. The blind judge is a separate model run given only the deal's text, never Slomp's labels.

**Iteration loop (×10):** run → triage every failure as *Slomp bug*, *source error* or *test bug* → fix with a
regression unit test → next iteration on a fresh sample, plus a re-run of every earlier failure. Results go to
`docs/VERIFICATION.md`.

---

## 6. Scale and reliability

**Load today:** one user, ~1,300 cities × 13 industries of possible inputs. A cold city costs ~1 ad list + ~45 ad
item lists + ~45 merchant searches + ~30 item details + 1 Overpass query ≈ 120 requests (~30 s at Flipp's rate limit),
then nothing for 6–24 h. Online feeds are shared by every city: ~30 feed requests per 30 min.

**Statewide precompute (if needed):** Texas has ~1,300 places but far fewer distinct ad sets. Ads are keyed by ad id,
so items are fetched once per ad, not once per city: about 3,000 distinct ads and ~3,000 merchant searches per day
statewide, ~1 h at polite rates. That makes a nightly warm job feasible.

**Path to more users:** move result computation to a scheduled job that writes per-ZIP snapshots; serve reads from
Postgres or a key-value store; put the API behind a CDN; keep the per-host rate limits global (one worker pool), since
sources, not compute, are the bottleneck.

**Monitoring:** `/api/v1/health` exposes per-source success rate, latency and circuit state; the verification harness
doubles as a canary (run a small daily sample; alert if fidelity < 98% or a source returns zero items).

---

## 7. Trade-offs

| Decision | Chosen | Alternative | Why |
|---|---|---|---|
| Local deal source | Flipp weekly ads | Scrape each retailer's weekly ad | One keyless source covers ~70 Texas merchants with structure and a product taxonomy; per-retailer scraping is brittle and often blocked |
| Industry classification | Source taxonomy first, rules second | ML classifier | Flipp already labels items with Google's taxonomy; rules are auditable and testable; no training data yet |
| Store locations | OSM Texas extract, built weekly into a local dataset | Live Overpass per request; AllThePlaces | Public Overpass servers blocked or timed out; stores change slowly; ATP is uneven run to run, so it serves as the independent check instead |
| One ZIP per city | Nearest ZCTA to the city's internal point (for a city whose search starts elsewhere, that spot's ZIP code) | Several ZIPs per large city | ~90% of ads are shared across a metro; several ZIPs would show near-duplicate store variants |
| Compute model | On demand + cache | Precompute all of Texas nightly | Testing phase; avoids ~3,000 daily requests we don't need yet |
| Cross-site matching | Exact identifiers only | Fuzzy title similarity | Wrong comparisons destroy trust; v0.2 found accessories and size variants posing as matches |
| Blocked retailers | Not used | Headless browsers or rotating proxies | Circumventing bot walls is off the table; coverage gaps are reported instead |
| Storage | SQLite | Postgres | Zero ops for one process |
| "Highest discount" | Verified against other sites when possible | Trust the post's "was" price | Inflated list prices are the most common fake discount |

## 8. What to revisit as it grows

- **Per-neighborhood ZIPs** for the big metros, once store-specific prices matter.
- **Price history** from `price_observations`, so "lowest in 30 days" can be computed rather than quoted.
- **Retailer partnerships or affiliate APIs** (Walmart, Target, eBay, Best Buy keys) to close the comparison gaps
  that bot walls create today.
- **Nightly precompute** when there is more than one user.
- **Other states:** rebuild the city list; time zones and taxonomy are already data.
- **Personalization:** saved cities and industries, alerts when a deal crosses a threshold.

## 9. Build plan

1. Reference data: city list, industries, merchant registry.
2. Polite HTTP layer and SQLite cache.
3. Connectors: Flipp, Overpass, feeds, price sources.
4. Domain modules: terms, identity, classification, ranking.
5. Pipelines, service, API, CLI, web page.
6. Offline unit tests.
7. Verification harness, then 10 iterations of 200 live tests, fixing what each finds.


## 10. Addendum: regular deals (Oct 5, 2026)

Standing offers that repeat on a schedule (BOGO Wednesdays, discount movie Tuesdays, kids eat free on Sundays) are not
in weekly ads and rarely in deal feeds, so v1 missed them. They are now a third list in Output 1, `regulars`, with
their own design document: [DESIGN-regular-deals.md](DESIGN-regular-deals.md). In short: two day-of-week roundup
pages are parsed automatically, a curated registry points at company pages and the words that must be on them, each
card names its evidence, and deals announced only on social media can be added by hand. The fourteenth industry,
Movies & Entertainment, is local like Restaurants & Dining, and since Nov 24, 2026 also lists subscriptions and tickets
bought online (DESIGN-online-stores.md 4.6). Two 200-test runs in the Austin, Houston and Dallas
areas and an audit of every regular deal are in [VERIFICATION.md](VERIFICATION.md#regular-deals).


## 11. Addendum: the published site (Oct 5, 2026)

Slomp also runs as a static site on GitHub Pages, so it opens with nothing to install:
[DESIGN-static-site.md](DESIGN-static-site.md). The pipelines are unchanged. A scheduled GitHub Actions job runs them
for the whole state (weekly ads for 302 anchor ZIPs: every city of 50,000+ people, and every Texas city within 20 mi
of one) and writes data files;
the page's `engine.js` does the per-search part (nearest store or branch, radius, the next 7 days in the city's own
time zone, duplicates, order) and returns the server's `/api/v1/search` shape. A parity check
(`python -m slomp.verify.site_check`) compares the two on the same data.


## 12. Addendum: online stores and their sales (Oct 6, 2026)

Online stores (Amazon, eBay and retailers that ship) belong to no city, and the Online tab holds only single products,
so store-wide sales, promo codes and sale events were read and dropped ("storewide sale or many products"). Two tabs
now show them, the same for every city: **Sales** (one card per sale) and **Stores** (the online stores with something
on, each opening to its sales and its product deals). Design and research:
[DESIGN-online-stores.md](DESIGN-online-stores.md). In short: dated editor posts only (dealnews with each major
store's own feed, Hip2Save, Slickdeals, 9to5Toys), a registry of about 120 stores with the spellings deal sites use,
offers and codes read from the post and checked against their own sentence, a sale shown until its stated end or 7
days after posting and never past 30 days, and the post page re-read before it is shown. The research also found that
dealnews' editor-set end dates were missed two times in three (only 11:59 PM was taken as stated); `parse_dealnews` now
treats every expiry as stated unless it is dealnews' placeholder, which also corrects the Online tab.



## 13. Addendum: every store in an area, read store by store (Nov 9, 2026)

Weekly ads come from Flipp, and only for the chains that publish there: about 80 a week, matched to the 81 chains in
`merchants.json`. A store that publishes nowhere else was simply not in Slomp. So each area's stores are now also found
on the map and read one by one (`sources/shops.py`):

1. **Every shop with a website.** One Overpass query (weekly, cached) gives every OpenStreetMap shop in Texas that
   tags a website, of a kind that sells goods (OpenStreetMap's `shop` values, each mapped to Slomp's industries:
   `bicycle` → Sports, `furniture` → Home; services such as hairdressers are left out). Shops sharing a website are
   one site with several locations. The chains whose deals come from Flipp, and the online stores in the registry,
   are read there instead. A shop that opens, or gets mapped, appears by itself. The query goes to
   ovp.dresel.systems' North America server, else Private.coffee's: public Overpass servers that let applications
   query them. overpass-api.de's robots.txt disallows its API, and its usage policy discourages apps that only read
   the map.
2. **Its own website.** The home page says which platform the site runs on. Shopify sites publish every product with
   its price and its "compare at" price (`/products.json`, basis `list`), WooCommerce sites the price and the regular
   price (the Store API, basis `store_regular`). A product on sale by 10% or more is a deal, filed by its words, then
   by what the store sells; a site keeps its 12 biggest savings. A site on neither platform is noted and left.
   robots.txt is honored, a bot check is never worked around, a build reads at most 600 sites over the network,
   and a price read is shown on that day and the next (it is read daily).
3. **Shown with the weekly ads.** Each site is one more ad (a negative id) at every anchor within 50 mi of one of its
   shops, its shops its stores; the page's engine and the server's search (`LocalDeals.run`) attach the shop nearest
   the city the same way, so the parity check still holds. The card says the price is on the store's website.

The same map also places a merchant with a Flipp ad that `merchants.json` lacks, by its name: its ad was shown as
"not on the map" before. The build log reports the map, the sites read, their platforms, why the rest weren't read,
and the sites with the most deals.

**What a site said is remembered (Nov 16, 2026).** The first week of builds never caught up: each spent all 600
reads, most of them asking again the sites behind bot checks, robots.txt, dead addresses and closed product listings,
so 250 to 1,000 sites were always waiting, and when the first week's records expired on the same day the stores'
deals fell by a third. Now:

- What Slomp knows of a site is kept in the response cache as a short note, not the page: the platform it runs on
  (30 days), or why it could not be read. A bot check, a robots.txt refusal or a page that is gone is remembered for
  14 days, a closed product listing for 7, an error or no answer for 3. The refusal robots.txt gives AI assistants is
  not remembered: it depends on who runs the build, not on the site.
- A build's reads go first to the shop platforms whose products have fallen due (the deals come from these), then to
  sites never read, then to second looks at sites that had nothing.
- A store waiting its turn keeps its last deals, and a product listing that fails today leaves yesterday's answer
  standing. Both lapse by themselves, two days after the read.
- Every lifetime is stretched by up to half, by the site's name, so sites read on one day don't all fall due on
  another.

## 14. Addendum: keyword search (Nov 26, 2026)

A search was a city and the industries chosen, and what it found could only be browsed. Keywords narrow it: "lego",
"air fryer", "nike shoes" (`slomp/search.py`).

**What it is, and is not.** The keywords are applied to what a search has already found. No source is asked anything
new, so the accuracy rules that decide what is a deal are untouched, and a deal Slomp does not carry is not found by
asking for it. That is the trade: a search stays as fast and as exact as before, and it cannot reach what the
sources' own search boxes would.

**What is searched** is what a card shows of a deal: its title, the store or seller, the brand, the category its
source files it under, a regular deal's days, an online deal's product brand and model, and for a sale its name, its
offer, its code, its conditions and its city. A discount's figures are found where the title states them.

**How words match.**

- Every word typed must be found. "a", "the", "for" and nine like them are not asked for; at most 8 words are.
- Text is compared folded: lowercase, accents off, an apostrophe dropped ("Kohl's" is "kohls", "L'Oréal" is
  "loreal"), anything else that is not a letter or a digit a break ("T-Shirt" is "t shirt").
- A word of four letters or more is found at the start of a word: "head" finds "Headphones", "lego" finds
  "LEGOLAND". A shorter one must be the whole word. Tried on a build's deals for Austin, the first version, which
  let any word start one, found a camera's "16X Zoom" for "zoo" and a wreath "with" a "fir" for "wi-fi"; three
  letters start too many words ("car": cart, card, carpet).
- A plural finds its singular and the other way round, a whole word at a time: "shoes" finds "Shoe", "battery"
  finds "Batteries", "tv" finds "TVs", and "lens" does not find "Lenovo". There is no stemming beyond that and no
  spelling help.
- A word written joined or apart is the same word: "tshirt" finds "T-Shirt" (two words of the deal, side by side,
  that spell the word asked for), and "ear buds" finds "Earbuds" (two words asked for, side by side, that start
  one of the deal's). On the same deals "tshirt" had found nothing and "t-shirt" 34.

**Where it runs.** `q` is a parameter of the four search endpoints, of the CLI's `local`, `online` and `sales`
(`-q`), and of engine.js' `search`. With words and no industry, every industry is searched. Online deals are
narrowed before the best of each industry are taken, so a search looks through all 100 kept per industry and not
the page of them a search without words returns. Counts follow the narrowed lists; what was left out and why is as
the search without words reports it. The answer says how the words were read (`query`: the text, and the words asked
for), or `null` when none were.

**Written twice.** The published site answers searches in the browser, so the rule is in engine.js as well. It is
kept small enough to be the same in both: `tests/test_search.py` runs the two on the same deals and on odd text
(accents, full-width letters, ligatures), and checks that the engine's narrowed answer is what `search.py` makes of
its own full one.

**On the page.** A box under the city, optional. The words go in the address bar (`&q=`). A search with words and
no category chosen sends every category. Over the tabs the page says what was looked for, with a button that takes
the words away; each tab opens on all its matches, with the categories that have some as chips; a tab with none
says so.

## 15. Addendum: independent places' own websites (Dec 27, 2026)

Regular deals at independent bars, cafes and restaurants were registry entries written by hand, a city's best-known
places at a time. Step 3 of `RESEARCH-outward-search.md` reads every such place the map has, by rule
(`sources/places.py`; the design is DESIGN-regular-deals.md 4.10, what it was held against is in VERIFICATION.md):

1. **The places.** One Overpass query a week: every restaurant, bar, pub, cafe and beer garden in Texas with a
   website and no brand, 4,153 on Dec 27. A site that serves several places on the map is left, and so is a place the
   registry has.
2. **Densest first.** The order is the number of places the map has around each one, so a build starts in the middle
   of the biggest cities and works outward. At most 150 sites a build, 12 at a time, none started after 10 minutes;
   what a site said is remembered as the shops' sites are (section 13).
3. **Its own pages.** The address the map gives and at most two pages it links as its happy hour, its specials or its
   menus. robots.txt on every request; a site that turns away AI assistants is not read; a bot check is never worked
   around.
4. **A deal with its days and its offer**, in the page's own words, joins the regular deals with its page as the
   evidence, read again every two days. Its card says "Read on the place's own site": on sites it had not seen, 13 of
   the reader's 17 readings were right. A page that names a deal without stating it in full goes to
   `data/places-to-check.json` with the reason, for a person.

The build log reports the map, the sites read and remembered, why no deal was read at the others, each deal a
build finds with its page and its lines, each site whose deal is gone, and each site whose deals stand as last read
because it did not answer.
