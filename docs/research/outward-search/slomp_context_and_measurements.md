# Slomp context, the coordinator's measurements, cross-checks and assessment

Notes written 2026-12-26 by the coordinator of this research. Read this file first. Where it disagrees with one of the
researchers' files, this file wins: it holds the checks made afterwards.

## 1. The question, and who asked

The owner of Slomp asked: "Do a deep search of all methods to find deals by searching from the center of a city then
working outwards." Slomp is the owner's own project: a free website that shows deals near any Texas city. The owner
runs quality checks on it every few days and decides what gets built next. They want the full set of methods, an
honest verdict on each, and a recommendation of what to build. They also said, earlier, that nothing should be
tailored to particular stores or places: the software has to keep working when new popular places appear. So a method
that needs a hand-kept list of places is worth less than one that finds places by itself.

Nothing in Slomp was changed for this research.

## 2. Slomp's rules: the test every method has to pass

From docs/DESIGN.md 1.3 and the project's CLAUDE.md:

- "Public, keyless data only. No API keys, logins, captcha solving, or bot-wall circumvention. A source that blocks
  automated clients is not used."
- Cost: $0.
- An honest User-Agent (`Slomp/1.0`), and robots.txt respected on every request.
- A site whose robots.txt turns away AI assistants by name is left out (when an assistant does the reading, and always
  as evidence for a regular deal).
- Texas only. A deal is "near" when the merchant has a mapped store within the radius (10, 25 or 50 miles, default 25)
  of the city's center.
- A regular deal (a happy hour, a discount day) enters the registry only when the place's own page states the offer
  with its days. The entry stores the page's own phrases, and every build reads the page again and drops the deal when
  the phrases are gone (docs/DESIGN-regular-deals.md 4.3). The check reads the visible text and the page's data blocks
  (JSON-LD).

A method that needs a key fails these rules as they stand, even when the key is free. The owner could change that
rule; the report should say plainly which methods a free key would open, as a separate group.

## 3. What Slomp does from the center today

A search is a city, a radius and the industries. The center is the Census Bureau's "internal point" of the city.
Nothing is read in order of distance today: each build (every six hours) reads statewide lists, and distance is
applied when the search is made.

| What | How it is found | How the center enters |
|---|---|---|
| Weekly ads | Flipp's public ad service, asked at 303 "anchor" ZIP codes (every city of 50,000 or more, plus fill-ins so every city is within 20 miles of one). A city uses the ads of its nearest anchor. | A merchant's ad shows when Slomp's map has one of its stores within the radius |
| The map | OpenStreetMap's Texas extract, matched to a brand list: 27,242 chain stores (8,871), chain restaurants (17,428) and venues (943) | Distance from the center to each store |
| Shops' own websites | Every Texas shop on OpenStreetMap that tags a website and sells goods: 4,650 shops on 2,417 sites. Sites on Shopify (400) and WooCommerce (102) are read; 270 sites have deals, 2,469 of them. At most 600 site reads per build, with a memory of what each site said. | A shop within the radius |
| Regular deals | A registry of 222 entries: chains from two national roundups and company pages, plus local places added by hand from their own pages (92 eating and drinking places statewide). 297 regular deals shown in the latest build. | A branch or place within the radius |
| Restaurant promotions | Deal sites' restaurant posts, for chains with a branch nearby: 55 | A branch within the radius |
| Sales at online stores, online deals, tickets | Deal-site feeds (5,696 posts from 120 feeds) and sellers' pages | Not tied to a place |

Numbers are from the scheduled build of 2026-12-25 (run 241), read from its log.

Why the shop sites that gave nothing gave nothing (same log): the site runs on no platform Slomp reads 1,239; could
not be read 319; answered with a bot check 153; products not found (HTTP 404) 98; disallowed by robots.txt 37; a few
other errors.

The local places are the newest part and the part done by hand. Between Dec 16 and 25, 2026, a search by hand took
places that local roundups named as having a happy hour, in nine cities (Austin, Dallas, Houston, Fort Worth, San
Antonio, El Paso, Corpus Christi, Arlington, Plano). 304 places were checked on their own websites; 72 went in (114
entries), about one in four. The other 232 had no happy hour on their own site, or one without days or prices, or could not
be read. Today the registry holds 23 Austin eating and drinking places (and 3 Austin museums).

Already closed, from earlier design work: social media (robots.txt disallows Instagram, Facebook, X, Threads, Reddit,
Nextdoor, Yelp and Google Maps), so a deal posted only there can enter only through a person. Groupon and Simon malls
(bot walls). OpenStreetMap's `happy_hours` tag (11 places in all of Texas).

## 4. How far each kind of fact can be trusted

- **Measured**: read or computed on Dec 25 or 26, 2026, through Slomp's own reader or on Slomp's own data files. Can
  be run again. Everything in section 5 is measured, and so are the parts the researchers marked "measured",
  "computed", "direct" or "[M]".
- **Read**: the researcher opened the primary page (marked "read" or "[R]").
- **Search extract**: what a search engine quoted from the official page. The page itself was not opened, because this
  session's network reaches only a short list of hosts. Most prices, limits and terms in the researchers' files are of
  this kind. No robots.txt of those sites was read. The report must not present these as verified, and anything built
  on one needs the page and its robots.txt read first.

## 5. Measurements around Austin (all measured, Dec 25 to 26, 2026)

### 5.1 The map, ring by ring

OpenStreetMap shops (`shop=*`) and places to eat and drink (`amenity` restaurant, bar, pub, cafe, fast food and
similar), counted around Austin's center point (30.298622, -97.754134) through the Overpass server Slomp uses.

| Ring from the center | Places in the ring | Per square mile | Running share of the 25 miles | Eating places with a brand tag (chains) |
|---|---|---|---|---|
| 0 to 2 miles | 521 | 41 | 6% | 19% |
| 2 to 5 | 2,165 | 33 | 31% | 16% |
| 5 to 10 | 2,144 | 9 | 55% | 38% |
| 10 to 15 | 1,675 | 4 | 74% | 40% |
| 15 to 25 | 2,242 | 2 | 100% | 46% |

- 8,747 places within 25 miles: 4,951 shops and 3,796 places to eat and drink.
- 55% are within 10 miles, which is 16% of the area. Density falls about twentyfold from the core to the outer ring.
- Within 5 miles, 83% of eating places carry no brand tag (independents). Beyond 15 miles, 46% are chains. Shops: 24
  to 25% chains inside 5 miles, 41 to 43% at 5 to 15 miles, 35% at 15 to 25.
- 54% of the eating places (2,051) and 41% of the shops (2,039) tag a website: 4,090 places.
- 3 places within 25 miles carry the `happy_hours` tag.

The inner 5 miles in detail (2,742 places: 1,468 to eat and drink, 1,210 shops, 64 theatres, nightclubs and cinemas):

- Eating and drinking: 815 tag a website; 255 are chains; 641 are independents with a website, on **546 different
  sites**. Only 5 of the 815 point at a social-media page. 188 are deep links to a branch page. `website:menu` is on
  81 places and `opening_hours` on 1,194.
- Shops: about 723 sell goods (the rest are hairdressers, car repair, storage and the like); 331 of those tag a
  website; 206 are independents with a website.

### 5.2 Where "the center" is

The Census internal point is the middle of the city limits, not of where the city's places are.

- **Austin.** The point is 2.3 miles north of Congress Avenue and 6th Street (downtown). Places on OpenStreetMap
  (shops, eating places, venues): within half a mile of the point 1, of Congress and 6th 373. Within 1 mile: 121
  against 652. Within 2 miles: 525 against 1,295.
- **Corpus Christi** (317,247 people). The point (27.754252, -97.173385) is in a Census block that is over 97% water:
  it is in Corpus Christi Bay (Census geocoder: block land 4.5 sq km, water 179.4 sq km). Slomp's map has **no store
  within 5 miles of the point and 24 within 10**. The city's ZIP code in Slomp is 78373, which is Port Aransas, so that
  is where its weekly ads are read. The densest 2-mile circle of mapped places (114 of them) is 12.7 miles from the
  point; from there, 180 places are within 5 miles.
- **Galveston** (53,636 people). The point (29.186328, -94.965758) is on land, at the island's thinly built west end
  (ZIP 77554). No mapped store within 5 miles of the point, 5 within 10. The island's densest 2-mile circle of mapped
  places (51) is 11.4 miles from the point; from there, 59 places are within 5 miles.
- No other Texas city of 20,000 people or more has fewer than 5 mapped places within 5 miles of its point. So today a
  10-mile search in Corpus Christi or Galveston is nearly empty, and these are the only two large cities where that
  happens.
- In the four largest cities the point is workable, but the densest 2-mile circle of **chain** stores is still some
  miles off: 5.9 miles in Austin (a suburban retail area to the north, not downtown), 4.6 in Dallas, 4.7 in Houston,
  10.1 in San Antonio.

Mapped chain stores, restaurants and venues by distance from the point (Slomp's own map):

| City | within 2 mi | 5 mi | 10 mi | 25 mi |
|---|---|---|---|---|
| Houston | 110 | 473 | 1,388 | 4,815 |
| San Antonio | 37 | 318 | 1,134 | 1,939 |
| Dallas | 68 | 348 | 1,131 | 4,914 |
| Austin | 74 | 365 | 887 | 1,888 |
| Corpus Christi | 0 | 0 | 24 | 294 |
| Galveston | 0 | 0 | 5 | 222 |

### 5.3 Weekly ads, ZIP by ZIP

Flipp was asked for the ads at the ZIP code of every city within 60 miles of Austin's center: 85 ZIP codes, all
answered. The reading was on Christmas Day, so the count of ads may be lower than in an ordinary week.

| ZIP codes | How many | Ads at each (mean) | Share of the center's 19 merchants found there | Share of the center's 30 ads found there | Merchants not seen nearer in |
|---|---|---|---|---|---|
| The center's own (78703) | 1 | 30 ads, 19 merchants | | | |
| In or beside Austin, under 5 miles | 4 | 30 | 100% | 95% | none |
| 5 to 10 miles | 2 | 29 | 92% | 75% | Ollie's Bargain Outlet |
| 10 to 25 | 21 | 30 | 95% | 76% | none |
| 25 to 35 | 12 | 28 | 87% | 62% | none |
| 35 to 60 | 45 | 25 | 72% | 49% | Bomgaars, El Ahorro Supermarket |

- Within 25 miles: 28 ZIP codes, 66 different ads from 20 merchants. The center's ZIP has 19 of the 20 merchants and
  30 of the 66 ads. The other 36 ads are the same merchants' ads in other versions (within 25 miles Walgreens has 17
  versions, Home Depot 12, CVS 5, Sprouts 4, Dollar General 4, JCPenney 3, H-E-B 2).
- The versions are nearly the same ad. A version further out has the same items at the same prices for 94 to 100% of
  the center's items at H-E-B, Home Depot, Dollar General and Sprouts, and 84% at Walgreens.
- **The one merchant the center's ZIP lacks, Ollie's Bargain Outlet, has no store nearby.** Flipp lists its ad at 62
  of the 85 ZIP codes, the nearest 6 miles from the center. But its nearest store is in New Braunfels, 47 miles away
  (the chain's own store list as gathered by AllThePlaces, 61 Texas stores, run of Dec 19). So within 25 miles the
  walk found no merchant with a store in range that the center's ZIP does not already have. Bomgaars' and El Ahorro's
  nearest mapped stores are 92 and 137 miles away.
- That check exposed a gap in the map instead: **Slomp's map has 19 Ollie's stores in Texas, the chain's own list has
  61**, and Slomp's nearest to Austin is 67 miles away where the real one is 47. At a 50-mile radius Austin should
  show Ollie's ad and does not, because the map lacks the store (and because the ad is not listed at the center's
  ZIP).
- The five anchors within 25 miles (Austin, Pflugerville, Cedar Park, Round Rock, Leander) together have 46 ads from
  20 merchants. A build reads all five anyway, so taking their union for Austin would cost no request.
- Slomp's own statewide measure (docs/DESIGN-static-site.md): two ZIP codes share 93% of their ads at 0 to 10 miles
  apart, 89% at 10 to 20, 84% at 20 to 30, 80% at 30 to 40.

Conclusion for weekly ads: walking ZIP by ZIP from the center buys nothing within 25 miles (27 more requests per
city for the same merchants). Ads are regional. What decides whether a chain's ad belongs in a ring is the store map.

### 5.4 Thirty places asked one by one (the test of the place-by-place method)

OpenStreetMap has 343 independent bars, pubs, cafes and restaurants with their own website (different sites) within
2 miles of Congress and 6th. Thirty were drawn at random. Each site was read as a careful reader would: robots.txt
first, then the page the map gives, then at most two pages the site itself links as happy hour, specials or menus. No
PDF or image was opened and nothing was worked around. The two "sample of 30" files hold the place-by-place results
(the second file numbers its places 1 to 15 again).

| What the site gave | Places | Which |
|---|---|---|
| A standing deal with its days and what the offer is | 6 | Café Crème ($7 cocktails, every day 4 to 6), Uchi (happy hour menu every day 4 to 6, priced), 1618 Asian Fusion (Monday to Thursday 4 to 6, priced), ALC Steaks (26 regular and happy-hour prices side by side, Monday to Friday 4 to 7), Moonshine (25% off single barrels on Wednesdays), Nasha (weekday lunch plates at $15 to $17: a special, not a discount, so a borderline case) |
| The days and hours, but not what the offer is | 3 | Half Step, Péché, and Este (its prices are in a PDF) |
| Nothing of the kind on the pages read | 10 | |
| Could not be read | 10 | 3 bot checks, 2 pages that are empty until a script runs, 3 broken certificates or connections, 1 outage, 1 address that now leads to an unrelated site |
| robots.txt turns AI agents away | 1 | Casa Colombia |

- **One place in five states a deal that meets the registry's rule** (6 of 30; the 95% interval for a sample this
  small runs from about 1 in 10 to 2 in 5). Of the 19 sites that could be read and were open to an assistant, about
  one in three.
- Two of the 30 were already in Slomp's registry (Uchi from its own page; Drinks Lounge from a magazine article about
  its Monday burger night, which its own site does not state). So 5 of the 6 are new to Slomp.
- If the same share held, that is about 70 places within 2 miles of downtown and about 110 on the 546 sites within 5
  miles of the center, against the 23 Austin places in the registry. The second figure stretches the sample (it was
  drawn downtown, from bars, cafes and restaurants only).
- For comparison, the hand search of Dec 16 to 25 began from places a roundup already said had a happy hour, and
  accepted 1 in 4. Random places off the map did nearly as well (1 in 5), without anyone choosing them.
- **The first page seldom says what the offer is.** In 5 of the 6, the first page gave the days and hours at most,
  and the prices sat one click further, on a menus or happy-hour page. (Café Crème stated it on the page the map
  gives.)
- **3 of the 6 state the deal in the page's data as well** (schema.org `Offer`, `Menu` or `FAQPage`), and one of them
  only there: its visible page is empty until a script runs. In the other 3 the data blocks held hours and menus but
  not the deal.
- Platforms seen: Squarespace 4, WordPress 4, Shopify 2, Wix 2, one each of SpotHopper, BentoBox, Webflow, Spillover,
  HubSpot, Square Online and Craft, 3 custom-built, 8 not identified. No one platform's shape covers them.
- A third of the sites could not be read at all. That share is a property of small-business websites, not of the
  method: expired certificates, a domain that changed hands, bot checks.
- Caveat: the 30 were read with a plain command-line client from this session's network, not with Slomp's reader on
  the build machine. Bot checks can answer differently there.

### 5.5 A rules gap found on the way: robots.txt wildcards

- Slomp checks robots.txt with Python's standard parser, and the scheduled build runs Python 3.12
  (`.github/workflows/pages.yml`).
- Tested here: Python 3.12.3 and 3.11 ignore robots.txt rules that use `*` or `$` (for example
  `Disallow: /*?format=json` or `Disallow: /*.pdf$`) and allow the address. Python 3.13.18 honors them.
- Checked against the live robots.txt of Slomp's 8 main sources and 5 of the sampled sites, for the 28 kinds of
  address Slomp requests: both versions give the same answer everywhere, so no request is known to be wrong today. The
  2,400 shop sites could not be checked from this session.
- It matters for new readers: Squarespace disallows its `?format=json` addresses with exactly such a rule, and Shopify
  and Slickdeals carry dozens of wildcard rules. This should be fixed before Slomp reads thousands more small sites
  (either the build moves to Python 3.13, or Slomp matches wildcards itself).
- Slomp's rule for AI agents already asks about the page itself, not whether an agent is merely named. That is right:
  Squarespace and Spillover name the AI agents but only close paths like `/config` and `/search`; a rule that asked
  "is an AI agent named?" would have turned away 5 of the 30 sampled sites that are in fact open.
- One researcher also found that Wix now writes `Content-Signal` lines in robots.txt (for example `search=no`), which
  Slomp does not read. Whether to honor them is the owner's decision.

## 6. Cross-checks of the researchers' files

- **Confirmed by the coordinator:** the Corpus Christi and Galveston counts and Corpus Christi's ZIP (geometry file);
  the Python 3.12 robots.txt behavior (per-place file); the big cities' distance from the point to the densest chain
  cluster, within rounding (geometry file: 4.7, 5.2, 5.7, 9.9 miles; coordinator: 4.6, 4.7, 5.9, 10.1).
- **Corrected:** Galveston's point is on land (the island's west end), not in the water. Only Corpus Christi's is in
  the bay.
- **Corrected (the coordinator's own earlier reading):** Ollie's Bargain Outlet is not a merchant Austin's 25-mile
  search is missing. See 5.3.
- **Two different "densest" places in Austin:** on all OpenStreetMap places the densest spot is downtown (2.3 miles
  from the point). On Slomp's map of chains only, it is a suburban retail area 5.9 miles north. Both are true; say
  which is meant.
- **Not checked by anyone:** every search-extract fact; every robots.txt outside the 30 sampled sites and Slomp's own
  sources; whether data.texas.gov answers without a token; whether chamber "Hot Deals" pages, Do512, tourism bureaus,
  Tanger and the rest allow automated reading.
- **Not researched at all:** asking people (a form where an owner or a visitor submits a deal, checked against the
  same evidence rule). It is the only route for deals that exist only on social media, so the report should name it
  as a method and say it was not studied.

## 7. The coordinator's assessment (analysis, not sourced fact)

### 7.1 The shape of the answer

"Center outward" is really three different searches, because three different things thin out with distance:

1. **Sources that take a location and answer with deals.** For Slomp that is one source, the weekly-ad service by ZIP.
   Every other one found needs a key, forbids automated reading or storing in its terms, belongs to the business
   owner alone, or has shut down. Ads turn out to be regional, so walking outward adds almost nothing.
2. **Lists of places, then asking each place.** The lists are open and good (OpenStreetMap, Overture, chain store
   lists, Texas state registers). None of them carries deals. Their use is the website address. The deals are on the
   places' own sites, and this is where an outward walk pays, because places are dense and independent at the core
   and sparse and chain-owned at the edge.
3. **Organisations that list a neighbourhood's deals** (chambers, downtown groups, local guides). They are pointers:
   they say where to look, district by district, and the place's own page still has to confirm.

The measured picture: the core is where the unlisted deals are (83% independents inside 5 miles), chains cover the
suburbs through ads and national promotions Slomp already reads, and the place-by-place method finds a qualifying
deal at about 1 random place in 5.

### 7.2 What to build, in order of gain for cost (all within the rules unless marked)

1. **Fix where the center is. No requests; the data is already held.** Start a search where the city's places are
   (the densest cluster of mapped places, or a population-weighted point), at least for cities whose internal point is
   off, and choose each city's ad ZIP by where its stores are. Corpus Christi (317,000 people) and Galveston are
   nearly empty at 10 miles today for this reason alone.
2. **Read independents' own sites, densest areas first, working outward.** This is the main new source of deals. The
   map already lists the sites (546 within 5 miles of Austin's center against 23 Austin places in the registry).
   Finding the deal page is the mechanical part: the site's sitemap plus its home-page links found 34 of 41 known
   deal pages, at 2 to 4 requests per place. Reading it: JSON-LD first, then phrase rules, and a deal goes in only
   under the registry's existing rule (days plus offer in the page's own words, re-read every build). Where the rules
   cannot parse a page, the page is queued for a person or an assistant session to confirm, as was done by hand in
   December. Order of work: densest cells first, since half the cells near a city hold nothing; stop when the last N
   places add less than a set share; re-read on a schedule led by the sitemap's last-modified dates.
   Honest limits: one site in three cannot be read; prose is hard to parse by rule, so not every stated deal will be
   picked up automatically; and a statewide first pass is weeks of builds at Slomp's present pace (600 site reads per
   build), which is why the order matters.
3. **Fix the robots.txt wildcard gap before step 2** (5.5).
4. **Complete the chain map from the chains' own store lists** (AllThePlaces, using only the lists gathered with
   robots.txt respected). The map decides which ring a chain's ad and promotions belong to, and it undercounts
   fast-growing chains: 19 of 61 Ollie's stores.
5. **Read Squarespace and Wix shops** the way Shopify and WooCommerce shops are read now. Their ordinary pages carry
   the price and the sale price, and their robots.txt allows those pages. An estimated 200 of the 1,239 shop sites
   Slomp cannot read today. First count the platforms in the next build's log, which costs no request.
6. **Use district guides and chamber pages as pointers**, walked district by district from the core: neighbourhood
   happy-hour pages, kids-eat-free lists, chamber "Hot Deals" (one format across many Texas chambers), tourism
   bureaus' offer pages. Only after each site's robots.txt is read, and only to find places: the place's own page
   still decides. The yield is unknown.
7. **Weekly ads: keep the anchors, do not walk ZIP codes.** Optionally show the union of the anchors within the
   radius, which costs nothing and matters at 50 miles once the map has the stores.
8. **Report coverage per city**: places on the map with a site, sites read, sites with a deal, and an estimate of how
   many places exist (two independent lists compared), so that "how complete is this city" has a number.

Only if the owner changes the keyless rule to allow free keys: Best Buy (stores by radius, sale and open-box prices,
storage for 72 hours), Ticketmaster (events by radius) and the federal gasoline averages. Kroger's terms forbid
storing and public display even with a key.

Not worth building: commercial place-search services (keys, no offers, no storing), coupon marketplaces (terms forbid
it), offers held inside Google, Apple, Nextdoor or Facebook (the owner's alone, or gone), web-search services (none
without a key), web archives (stale, and never a way round a refusal), newsletters, surplus-food apps, estate and
garage-sale sites.

### 7.3 Points the report had to get right

- Do not say Austin's search misses Ollie's at 25 miles. It does not (5.3).
- Do not present a search-extract fact as verified. Say once, early, what was measured and what was only quoted by a
  search engine, and keep the marks where a recommendation depends on them.
- The sample is 30 places in one downtown. Give the interval with the rate.
- Keep the owner's rule in view: methods that find places by themselves, not lists of named places kept by hand.
- Write for the owner: plain words, the conclusion first, numbers with what they count.
