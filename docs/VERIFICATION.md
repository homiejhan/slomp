# Verification log

Slomp is checked against the real sources, not against itself. Each iteration samples 10 Texas cities (3 with 200k+
people, 3 with 20k–200k, 4 under 20k) and spreads all 13 industries across them. It runs Slomp the way a user would,
then runs **200 live tests** that re-read each result from the source by a different route than the pipeline used.
Regular deals, added on Oct 5, have their own plan and results in [their own section](#regular-deals) below, and so
do online stores' sales, added on Oct 6 ([Online stores' sales](#online-stores-sales)). What Slomp misses, measured
against a manual search on Oct 13, is at the end ([Against a manual search](#against-a-manual-search-oct-13)).

Slomp was called Plum until Oct 5, 2026. The reports in `docs/verification/` from before the rename keep the old
name, in field names such as `plum_industries` and in the User-Agent they record (`Plum/1.0`).

| Group | Test | Count | Passes when |
|---|---|---|---|
| Local | Source fidelity | 40 | The item's own Flipp record, fetched fresh, has the merchant, title, price and dates Slomp shows (restaurant promotions: the post page still shows the offer) |
| Local | Time window | 15 | The source's dates overlap the next 7 days in the city's time zone, and "ends"/"starts" labels are right |
| Local | Vicinity | 20 | The chain's own store locator (AllThePlaces, independent of the OpenStreetMap data Slomp uses) has a store within the radius |
| Local | Industry | 20 | A blind judge, shown only the title and store, puts the item in the industry Slomp showed it under |
| Local | Terms and math | 10 | Percent and savings follow from the prices shown, and agree with the fresh record's own % off, $ off and original price; buy-X-get-Y offers are read as such |
| Local | Recall | 15 | A random item with a stated saving, which the source itself files under the industry, is in Slomp's output or was left out for a valid reason (no store nearby, ended, duplicate) |
| Online | Source fidelity | 25 | The deal's post page shows the price and product, and isn't marked expired |
| Online | Merchant link | 15 | The deal's store link (followed like a browser would) lands on the store Slomp names; an Amazon page's buy-box price matches, allowing for stated codes and coupons |
| Online | Comparisons | 20 | Each "same product elsewhere" listing, re-fetched, is the same product at the price shown (±2% or $1) |
| Online | Industry | 10 | Blind judge agrees |
| Online | Ranking and quality | 10 | Discounts recompute from the prices shown; order follows score; no duplicates, storewide sales or stale posts |

**Rules.** A test that can't be made (the source is down, blocks automated reading, or doesn't cover the subject) is
recorded as *inconclusive* and replaced by another subject of the same kind. A category that runs out of subjects
hands its remaining tests to its side's source-fidelity tests. Pass rates are over conclusive tests, and inconclusive
counts are reported alongside. Every failure is triaged as a **Slomp bug**, a **source error** (the source itself is
wrong or changed) or a **test bug**, fixed with a regression unit test where it is a Slomp bug, and the next iteration
runs on a fresh sample. Full per-test evidence is in `docs/verification/iteration-NN.json`.

## Summary

**1,968 of 2,000 live tests passed (98.4%)** over ten iterations: 100 city queries across 79 Texas places, from Corral City (population 41) to San
Antonio (1.5 million), including 20 places under 1,000 people, and all 13 industries (each queried 12–19 times). Another 437 attempts were inconclusive (a source
was down, blocked automated reading, or didn't cover the subject) and were replaced. The first iteration passed 94.5%;
the next nine passed 98.0–99.5%.

The 32 failures broke down into 26 **Slomp bugs**, all fixed with a regression test; 3 **source errors or drift** (an ad
mislabelled by its source, a post whose price changed); and 4 **test bugs**, fixed in the harness. One dog-bed failure
was both drift and a Slomp bug. Reviewing runs and auditing labels between iterations found about 20 more Slomp issues
before any test hit them; the biggest was false "out of stock" flags on Amazon pages.

| Category | Pass | Fail | Rate | Inconclusive |
|---|---|---|---|---|
| L-FID source fidelity | 329 | 1 | 99.7% | 0 |
| L-GEO vicinity | 199 | 1 | 99.5% | 84 |
| L-IND industry (blind judge) | 190 | 10 | 95.0% | 0 |
| L-MATH terms and math | 99 | 1 | 99.0% | 0 |
| L-REC recall | 148 | 2 | 98.7% | 63 |
| L-RET retailer page | 67 | 3 | 95.7% | 22 |
| L-WIN time window | 150 | 0 | 100.0% | 1 |
| O-CMP cross-site comparison | 10 | 0 | 100.0% | 3 |
| O-FID source fidelity | 435 | 5 | 98.9% | 0 |
| O-IND industry (blind judge) | 96 | 4 | 96.0% | 0 |
| O-MER merchant link | 145 | 5 | 96.7% | 264 |
| O-RANK ranking and quality | 100 | 0 | 100.0% | 0 |

**What the numbers do and don't say**

- **Local deals are accurate to their source.** Price, dates, merchant and title matched Flipp's own record 329 of
  330 times. The one miss was an ad Flipp pulled at 11:59 PM Eastern while Slomp still showed it until local midnight
  (fixed). The retailer's own product page confirmed the ad price or Slomp's stated regular price 67 of 70 times.
- **Industry labels are the weakest part:** 95% agreement with a blind judge for local deals, 96% online. Each miss
  was a keyword or a source label that read an item wrongly (a wine at a pharmacy, gardening gloves filed as apparel,
  a body wash "with vitamin B3"); each got a targeted fix. Expect a long tail of such cases.
- **"Near you" holds up.** 199 of 200 vicinity tests passed against the chains' own store locators, which are
  independent of the map data Slomp uses. 84 more couldn't be checked: AllThePlaces' Walmart and Target scrapes are
  partial, and it doesn't cover restaurant chains.
- **Cross-site comparison is the gap.** All 10 comparison listings tested were correct, but there were only 10. Per
  iteration, 2–5 of ~122 online deals carried a model number or UPC, and about one had 2+ other sites. Most deals in
  the feeds are no-name products sold in one place, and Walmart, Target, Best Buy and eBay block automated readers.
  Elsewhere each deal states its basis: the store's own regular price (~64%), a deal editor's check of other stores
  (~12%), price history (~8%) or a list price (~16%).
- **Merchant-link tests were mostly inconclusive** (264 of 409 attempts). Hip2Save and Slickdeals hide store links
  behind scripts or robots-disallowed redirects. The 150 conclusive ones passed 96.7%.
- **The iteration 10 fixes** (removed dealnews posts, the Eastern-time ad cutoff) were verified with regression tests
  and a live spot-check, not by an 11th iteration.

**Quality metrics** (recorded from iteration 4):

| Iter | Local deals | Firm basis | Online deals | With identity | 2+ other sites | Store-checked | Flagged changed |
|---|---|---|---|---|---|---|---|
| 4 | 1838 | 57% | 121 | 5 | 0 | 14 | 1 |
| 5 | 2226 | 50% | 121 | 5 | 0 | 13 | 0 |
| 6 | 2479 | 56% | 121 | 5 | 0 | 14 | 0 |
| 7 | 2003 | 51% | 122 | 5 | 1 | 15 | 1 |
| 8 | 1904 | 53% | 122 | 5 | 1 | 15 | 1 |
| 9 | 2046 | 52% | 122 | 4 | 1 | 14 | 0 |
| 10 | 2053 | 46% | 123 | 2 | 1 | 15 | 0 |


## Results by iteration

| Iter | Date | Cities (industries) | Passed | Rate | Inconclusive | Local | Online | Slomp bugs found |
|---|---|---|---|---|---|---|---|---|
| 1 | Oct 4 | San Antonio, El Paso, McKinney, Seguin, Pflugerville, Rockwall, Sun Valley, Woodway, Vinton, San Elizario (all 13) | 189/200 | 94.5% | 37 | 117/120 | 72/80 | 9 |
| 2 | Oct 4 | Arlington, Dallas, McKinney, Melissa, La Porte, North Richland Hills, Pottsboro, Graham, Vidor, Bayside | 199/200 | 99.5% | 35 | 120/120 | 79/80 | 1 (found by inspection) |
| 3 | Oct 5 | Irving, Garland, Plano, Horizon City, Royse City, Euless, Carthage, Noonday, Sadler, Poynor | 197/200 | 98.5% | 47 | 119/120 | 78/80 | 3 |
| 4 | Oct 5 | El Paso, Plano, Dallas, Missouri City, Deer Park, Odessa, Nome, Lyford, Pittsburg, Asherton | 196/200 | 98.0% | 38 | 117/120 | 79/80 | 3 |
| 5 | Oct 5 | Austin, Irving, Lubbock, Benbrook, Texarkana, Lufkin, Lake Worth, Rangerville, Mount Vernon, Scurry | 199/200 | 99.5% | 44 | 119/120 | 80/80 | 1 (+5 by audit, 1 by inspection) |
| 6 | Oct 5 | Irving, Lubbock, Grand Prairie, Hurst, Southlake, West Odessa, Corral City, Morgan, Savoy, Diboll | 196/200 | 98.0% | 60 | 116/120 | 80/80 | 2 (+4 by audit) |
| 7 | Oct 5 | Irving, Plano, Grand Prairie, Tyler, La Porte, La Marque, Troy, Caney City, Jayton, Wixon Valley | 199/200 | 99.5% | 42 | 119/120 | 80/80 | 0 (+8 by audit, 1 UX) |
| 8 | Oct 5 | McKinney, Dallas, Grand Prairie, Southlake, Alamo, Celina, Thorntonville, Hudson, Wells Branch, Woodway | 198/200 | 99.0% | 33 | 118/120 | 80/80 | 2 |
| 9 | Oct 5 | Laredo, Fort Worth, Grand Prairie, Wylie, Farmers Branch, Mesquite, Lipan, Lakewood Village, La Grange, Winters | 197/200 | 98.5% | 42 | 118/120 | 79/80 | 3 |
| 10 | Oct 5 | Plano, Lubbock, Dallas, Dickinson, Kyle, Hurst, Meadow, Natalia, Lake Bridgeport, Abernathy | 198/200 | 99.0% | 59 | 119/120 | 79/80 | 2 |
| **All** | | **100 city queries across 79 Texas places, all 13 industries** | **1,968/2,000** | **98.4%** | 437 | 1,181/1,200 | 787/800 | |

### Iteration 1 (seed 1007)

| Category | Pass | Fail | Inconclusive |
|---|---|---|---|
| L-FID source fidelity | 40 | 0 | 0 |
| L-WIN time window | 15 | 0 | 0 |
| L-GEO vicinity | 19 | 1 | 1 |
| L-IND industry (judge) | 19 | 1 | 0 |
| L-MATH terms and math | 9 | 1 | 0 |
| L-REC recall | 15 | 0 | 4 |
| O-FID source fidelity | 40 | 2 | 0 |
| O-MER merchant link | 11 | 4 | 30 |
| O-CMP comparisons | 3 | 0 | 2 |
| O-IND industry (judge) | 8 | 2 | 0 |
| O-RANK ranking and quality | 10 | 0 | 0 |

Only 5 comparison listings existed to test, so 17 of O-CMP's 20 tests moved to O-FID (42 run).

**Failures and fixes**

| Test | What happened | Kind | Fix |
|---|---|---|---|
| L-MATH Dollar General drain gel | Shown "saves $2.04"; the record says $2.00. Slomp derived a regular price from the ad's rounded "28%" | Slomp bug | A headline percent alone is shown as a percent; no regular price is computed from it |
| O-FID dealnews LEGO Williams Racing | Shown $51; the post says $50.99. The feed's structured price is rounded | Slomp bug | Prefer an exact price in the post text within $1 of the title's |
| O-FID Slickdeals Bedsure dog bed | Shown $26.40 (title); the post says "= $26.39" | Slomp bug | Same fix |
| O-MER Pepsi Zero Sugar "3 for $15" | Shown as $15 for one 12-pack; Amazon sells one for $6.97 | Slomp bug | "N for $X" is read as a multi-buy and compared per unit ($5.00 each) |
| O-MER Fanttik X8 inflator | $72 needs "extra 10% off in checkout"; Amazon's page shows $79.99 | Slomp bug | Cart and checkout discounts are a stated condition |
| O-MER adidas Supernova $39 | Amazon's default size and color is $74.90 | Slomp bug | Apparel sold on Amazon, Walmart or eBay carries "price varies by size or color" |
| L-IND KT therapy tape (Walgreens) | Shown under Beauty from Google's "Personal Care"; judge: Health, Sports | Slomp bug | Personal Care items are split by their words; therapy and braces go to Health |
| O-IND VitaUp vitamins | Hip2Save's beauty feed put vitamins in Beauty; judge: Health | Slomp bug | Hip2Save's categories are hints; the title decides |
| O-IND Women's cat Christmas tees | "cat" put a T-shirt in Pets; judge: Fashion | Slomp bug | Pets needs a pet product; bare pet words count only when nothing else names the item |
| O-MER Faux fur dog bed | Shown $64.99; Amazon now $72.99 for the default size | Source drift | none: the post's price changed or applied to another size |
| L-GEO Cabela's near Rockwall | The Allen, TX store is real; AllThePlaces' Cabela's scrape had 36 stores nationwide | Test bug | AllThePlaces is used only when it has at least half the stores OSM maps for that chain in Texas, and is merged across 3 runs |

**Quality finding.** Only 4 of 119 online deals carried a model number, so cross-site comparisons were rare. Slomp now
reads the Amazon page a deal links to (from the post, its page, or dealnews' Buy Now link). That page gives brand,
model number and UPC, which identify the product for other-site lookups. It also gives Amazon's live price: deals
whose price has moved back up are flagged "the deal may have ended" and ranked far lower. Also fixed: LEGO sets are
identified by set number, not the model car's name; product-line names ("Ultimate365") and accessories ("case for
Switch 2") are no longer compared as products.


### Iteration 2 (seed 2007)

All categories passed except one merchant-link test. O-CMP had no subjects: none of the 122 online deals got a
matching listing on another site, so its 20 tests moved to O-FID (45 run, all passed). Vicinity tests were
inconclusive 12 times because AllThePlaces' scrapes for Walmart (164 Texas stores vs 584 in OSM) and Target (42 vs
162) are too partial to rule anything out, and restaurant chains and GameStop have no AllThePlaces data.

| Test | What happened | Kind | Fix |
|---|---|---|---|
| O-MER Faux fur dog bed (again) | Amazon $72.99 vs the post's $64.99. Slomp's new store check caught the change, but labelled it "out of stock" | Source drift + Slomp bug | See below; Slomp now shows "store price now $72.99 (the deal may have ended)" and ranks it low |

**Found by inspecting the run, not by a failing test:** 7 of the 8 Amazon deals Slomp store-checked were flagged "out of
stock" although their pages showed a buy-box price. Every Amazon product page carries "Currently unavailable" in a
script's message table. Availability is now read from the buy box's own availability line (regression test added).
The verification parser had the same flaw and got the same fix.

**Comparison coverage, measured.** 2 of 122 online deals had a model number or UPC usable for lookups. Slomp resolved
the Amazon page for 8 deals; most of those pages give a UPC but no model number, and no free source with prices
exposes UPCs. Half the deals come from Hip2Save, whose store links are drawn by JavaScript. Verified cross-site
comparisons are therefore limited to model-numbered goods (electronics, appliances, tools, LEGO). Elsewhere each deal
says what its discount is measured against: the store's own regular price, a deal editor's check of other stores, or
a list price.

### Iteration 3 (seed 3007)

| Test | What happened | Kind | Fix |
|---|---|---|---|
| O-FID dealnews Hudson Baby sleeping bag | The post now redirects to dealnews' Amazon store page: the deal ended. Slomp's store check saw Amazon at $16.99 vs $10.94, but "Prime members" let it pass as a possible Prime-only price | Slomp bug | Slomp now re-reads the posts of its leading candidates and drops any that were removed (redirected or 404) or are marked expired |
| L-IND "Apothic Red" at Walgreens | No keyword matched, so it fell back to Walgreens' health/beauty prior; judge: grocery (it's wine) | Slomp bug | Pharmacies no longer have a prior (they sell wine, snacks and toys); wine varietals and brands added |
| O-IND Walmart drawstring bags (Hip2Save kids feed) | No keyword matched, so Hip2Save's kids category put it in Baby & Kids; judge: fashion | Slomp bug | Bag types (drawstring, crossbody, tote, duffel) added to fashion |

**Test changes from iteration 4.** A new **retailer page** test (10, taken from local source fidelity's 40) reads
the retailer's own product page for weekly-ad items (PetSmart, Old Navy, Ulta, Office Depot, Costco, Sam's Club and
others that answer a script). It passes when the page shows the ad's price, or the regular price Slomp states (weekly-ad
prices can be in-store only), and fails when it shows neither. It puts the ads themselves to a real-world test, which
source fidelity alone can't. Each report now also records quality metrics: share of deals with a firm basis,
online identity and comparison coverage, store checks, and deals flagged as changed.

### Iteration 4 (seed 4007)

First run of the retailer-page test: 9 of 10 retailer pages showed the ad's price or the regular price Slomp states.
Quality: 1,838 local deals, 57% with a firm basis (the store's own regular price), 0.1% at unconfirmed stores; 121
online deals, 14 store-checked live on Amazon (1 flagged as changed), 5 with a product identity, none with 2+ other
sites.

| Test | What happened | Kind | Fix |
|---|---|---|---|
| L-RET Dollar General Febreze | Slomp's "store page" link was Dollar General's coupons landing page, not the product | Slomp bug | Only product pages are shown as the store page |
| L-IND "Diamond Mesh Gate" at Kroger | The bare word "diamond" (added for jewelry in iteration 1) made a safety gate Fashion; judge: Baby & Kids, Pets | Slomp bug | "diamond" counts only with a jewelry noun; safety, baby and pet gates added |
| L-IND PetSmart reptile terrarium | Flipp's taxonomy said Home > Decor; judge: Pets | Slomp bug | Single-category stores (PetSmart, Petco, Ulta, Bath & Body Works, AutoZone, O'Reilly) decide their items' industry |
| O-FID Slickdeals adidas Grand Court | The post wrote "= $ 18.60" (a space after the sign) | Test bug | Price matching allows that space |

### Iteration 5 (seed 5007)

Every automated test passed (170/170); the judge disagreed once.

| Test | What happened | Kind | Fix |
|---|---|---|---|
| L-IND Miracle-Gro floral gloves (Tractor Supply) | Flipp's taxonomy says Clothing Accessories, so Fashion; judge: Home (gardening gloves) | Slomp bug | Garden, work and cleaning gloves and protective gear are Home whatever the taxonomy says |

**Found by auditing, between iterations 4 and 5:** a review of 70 random items labelled by keywords or store priors
found five collisions no judge test had hit yet: a plush bath towel (Toys), a flannel sheet set (Fashion), an espresso
machine (Grocery), a body groomer named "The Lawn Mower" (Home), and "Watch Party" (Fashion). Fixed with an early
rule for home textiles and kitchen machines, narrower toy and watch terms, and grooming terms; each has a regression
test.

**Found by inspection:** searches on other sites used Slomp's normalized model key ("Apple AIRPODSPRO3") instead of the
words as written ("Apple AirPods Pro 3", "Sony WH-1000XM6"), so the weekly-ad search could never match named products.
Fixed. Also: console bundles no longer match the console alone, and Slickdeals posts that list several stores
("Amazon has it for $51.99… Target has it for $51.99") now show those prices as "per the post", kept out of the
median of Slomp's own checks. The comparison test re-reads the post for them.

### Iteration 6 (seed 6007)

| Test | What happened | Kind | Fix |
|---|---|---|---|
| L-RET Dollar General Pedigree dog food, Tidy Cats litter | Dollar General's product pages draw prices with JavaScript, so neither price is visible to a script; the test read that as a mismatch | Test bug | A page without a structured price, where the ad price isn't visible either, is inconclusive |
| L-IND Ring indoor security cam (Best Buy) | Taxonomy "Home Security" mapped to Home; judge: Tech | Slomp bug | Home-security items are Tech and Home |
| L-IND bROK pintle hook (Tractor Supply) | Taxonomy "Hardware" mapped to Home; judge: Automotive | Slomp bug | Towing gear (pintle hooks, hitches, ball mounts, winches) is Automotive |

**Found by auditing iteration 5's online labels:** toner pads were Health (from "pads", added for incontinence
products), a night light was Tech (a generic "battery" term), a kids' terrarium kit was Pets, and DJI camera drones
were Toys (dealnews files drones under RC vehicles). Fixed with regression tests. Every deal with a real model number
now gets other-site lookups, not only the top 10 per industry.

### Iteration 7 (seed 7007)

The judge agreed on all 30 industry tests. Cross-site comparisons appeared for the first time: both comparison
listings checked out, and one deal's discount was measured against other stores' median price.

| Test | What happened | Kind | Fix |
|---|---|---|---|
| L-REC PetSmart "Foldable Pet Gate - Dog Gate" | Flipp files it under Baby Safety, so the recall test expected it under Baby & Kids; Slomp (rightly) treats everything at PetSmart as Pets | Source error | The recall test no longer fails Slomp where it deliberately overrides the source's category; the blind judge arbitrates those |

**Found by auditing taxonomy-labelled items (iterations 4–6):** Flipp files Target's promo banners under "Signage"
(Slomp had them as Office), a bottle jack under Material Handling, a tire repair kit under Plumbing, Target throws under
Outdoor Recreation, school glue under Adhesives, and power-tool batteries under Electronics; CVS fine print ("Must be an
ExtraCare cardholder…") was read as an item; and items with both health and beauty words got only one. Each fixed
with a regression test.

**Empty results.** Jayton (Automotive + Office, 25 mi) correctly returned nothing: only a Dollar General is that close.
Results now list advertising stores just beyond the radius (Tractor Supply 41 mi, Walmart 43 mi), and the page offers
a one-click 50-mile search.

### Iteration 8 (seed 8007)

Every automated test passed (170/170), including both cross-site comparison checks; the judge disagreed twice.

| Test | What happened | Kind | Fix |
|---|---|---|---|
| L-IND Caress body wash "…with Hyaluronic Acid & Vitamin B3" (Walmart) | The ingredient "Vitamin" made it Health as well as Beauty (a side effect of iteration 7's rule giving items with both kinds of words both labels); judge: Beauty | Slomp bug | Industry is read from the product's head phrase, before "with …"; the full title is used only if the head says nothing |
| L-IND Funko Jurassic Park plush (GameStop) | Flipp files it under Baby Toys; judge: Toys | Slomp bug | Baby Toys counts as Baby & Kids only when the item names babies, ages in months, teethers, rattles and the like |

### Iteration 9 (seed 9007)

| Test | What happened | Kind | Fix |
|---|---|---|---|
| L-REC Funko plush at GameStop, $0.02 "100% off" $4.99 | Slomp refused to believe a 99.6% saving from the ad (likely an ad error) but recorded it as "no saving stated" | Slomp bug (wrong reason) | Rejected savings are named: "implausible saving (99.6% off a $4.99 price: likely an ad error)"; the recall test accepts that reason |
| L-IND Michaels "ALL Scrapbook & Photo Albums" | Taxonomy Household Supplies mapped wholesale to Grocery & Household; judge: Home, Toys | Slomp bug | Household Supplies goes to Grocery & Household only for cleaning, laundry, paper and bags; the rest is Home |
| O-IND Perler fuse-bead kit (Hip2Save kids feed) | No keyword matched, so the kids feed put it in Baby & Kids; judge: Toys | Slomp bug | Craft kits, fuse beads, scrapbooks and coloring and sticker books are Toys |

La Grange (Restaurants + Sports, 25 mi) returned nothing: no sporting-goods ad within 25 miles, and none of this week's
chain promotions has a branch there.

### Iteration 10 (seed 10007)

The judge agreed on all 30 industry tests.

| Test | What happened | Kind | Fix |
|---|---|---|---|
| O-FID dealnews Hudson Baby sleeping bag (again) | The feed now linked this ended deal straight to dealnews' Amazon store listing page, so no redirect was left for iteration 3's fix to catch | Slomp bug | A post whose link is a dealnews store page, or whose page no longer shows the deal's title, counts as removed. Spot-checked live: dropped, along with 3 other ended posts |
| L-FID ULTA La Roche-Posay cleanser (Lubbock) | The ad ran "through Oct 4". Flipp encodes that as 11:59 PM Eastern and pulled the item at 10:59 PM Central; Slomp showed it until 11:59 PM local | Slomp bug | Dates still display as the day the ad names, but an item is live only until the earlier of the two times. Spot-checked live: Lubbock's ended ULTA ad is gone |

### Iteration 11 (seed 11007): after the web page rework

Putting pictures on the page exposed data errors the tests had only sampled, because the ad's own picture now sits
next to what Slomp says about it. Fixed before this run, each with a regression test:

- **The source's category labels can be absurd.** Flipp filed JCPenney diamond rings and a Best Buy ice-cream maker
  under Food, and Lowe's razor blades under Beverages. Slomp now keeps labels to what each kind of store sells (a
  `sells` list for 26 chains): a label outside it is replaced by what the item's words say, or by the store's own
  line. Food labels at stores that sell no food count only when the words agree.
- **Buy-one-get-one wording.** "BUY ONE. GET ONE 50% OFF" (a period), "Buy 1 get 1 50%* off" (an asterisk), "Buy 1 get
  150% OFF" (a missing space) and "Buy 2 get 3rd FREE" were misread as 50% off, free, "get 150" and "get 3". Offers
  without a price were also ranked last; they now rank by their effective saving.
- **Fine print is read per industry.** Slomp reads the full record of the first 24 deals in each requested industry
  (it used to read the first 40 overall), so the deals a user sees first have their buy-one-get-one terms and store
  links.

Result: **196 of 200 (98.0%)**, 61 inconclusive. Laredo, Austin, Arlington, San Angelo, Fresno, Victoria, Wallis,
Briaroaks, Premont, Navasota.

| Test | What happened | Kind | Fix |
|---|---|---|---|
| O-MER LOVEVOOK laptop backpack; UGREEN charger | The test took the first Amazon link on the post page, which was a related product, or compared a headline-style title with the listing's | Test bug (×2) | A store link the test finds itself is inconclusive unless its title matches; only Slomp's own store check can fail this way |
| L-IND SheaMoisture hair cream (Walmart) | Only a top-level "Health & Beauty" label and no keyword hit, so it was shown under both; judge: Beauty | Slomp bug | Hair, face and body creams, masks, oils and serums are Beauty |
| L-IND Composure bladder control pads (Dollar General) | Taxonomy Personal Care mapped to Beauty; judge: Health | Slomp bug | Bladder-control and incontinence products are Health |

Every source-fidelity, date, vicinity, math, recall, retailer-page, comparison and ranking test passed (168 of 170
automated tests; the two misses were the test bugs above). The recall test now treats any deliberate departure from
the source's category as inconclusive (5 this run), since the blind judge is the arbiter there.

### Iteration 12 (seed 12007): after regular deals were added

Regular deals touch code the first two outputs share: the industry list (now 14), the HTTP client, the service and
the local result. So the standard plan ran once more on the changed code, with the two local-only industries in the
draw (Lindale got Movies & Entertainment, Knox City got Restaurants & Dining).

Result: **196 of 200 (98.0%)**, 53 inconclusive. Irving, Grand Prairie, Austin, Rosenberg, Forney, Kingsville,
Lindale, Buda, Knox City, Runge. All 170 automated tests passed. The four misses were industry labels the blind judge
disagreed with, each from v1's keyword rules and each fixed with a regression test:

| Test | What happened | Kind | Fix |
|---|---|---|---|
| L-IND Puffin can cooler (Cabela's) | Taxonomy Kitchen & Dining made it Home; judge: Sports | Slomp bug | At a sporting-goods store, coolers, can coolers and ice chests are Sports & Outdoors |
| L-IND Milani setting spray (Walmart) | Only a top-level "Health & Beauty" label and no keyword hit, so it was shown under both; judge: Beauty | Slomp bug | Setting sprays, primers, eyeshadow, bronzer and several makeup brands are Beauty |
| O-IND Halloween bubble wands (Hip2Save kids feed) | No keyword matched, so the kids feed put it in Baby & Kids; judge: Toys | Slomp bug | Bubble wands, machines and guns are Toys |
| O-IND Foldable storage totes (Hip2Save) | The word "tote" made it Fashion; judge: Home | Slomp bug | Storage totes, bins, boxes and baskets are Home, ahead of the fashion rule |

## Regular deals

Regular deals ([DESIGN-regular-deals.md](DESIGN-regular-deals.md)) make a different kind of claim from the rest of
Slomp: not "this item costs $X this week" but "this place does this every Wednesday". They have their own plan. Each
run searches twelve places: Austin, Houston and Dallas at 25 miles with every industry that has regular deals, and
three randomly drawn suburbs of each with Restaurants & Dining and Movies & Entertainment at 25, 10 and 50 miles.
Then it runs **200 live tests**:

| Test | Count | Passes when |
|---|---|---|
| R-SRC evidence fidelity | 45 | The evidence page, fetched fresh and read by the test's own reader, states this place, a day the deal runs on, and every amount, percent and buy-one-get-one the card shows |
| R-X other source | 25 | A source Slomp did not use for the deal (the other deal site's list for that day) states the same offer; the same item at a different price fails |
| R-DAY schedule | 30 | The dates shown are exactly the dates a separate calendar computes from the stated days, hours and end date, in the city's time zone |
| R-GEO vicinity | 30 | The distance shown is right and within the radius, and the branch shown is itself in the chain's own store locator (AllThePlaces, fetched fresh, and used only when it is complete enough to say); for a single place, the Census geocoder puts its address where Slomp does. In run 1 any locator branch within the radius was enough |
| R-IND industry | 20 | A blind judge, given only the place and the offer, picks an industry Slomp showed it under |
| R-TXT faithful summary | 20 | A blind judge, given Slomp's card and the text of every page it cites, finds no day, price or condition the pages do not support, and no missing condition that changes who can get the deal or when. In run 1 the judge saw one passage of one page |
| R-REC recall | 30 | A deal from an answer key, researched by a separate agent with no sight of Slomp's code or data, is in Slomp's results within 50 miles of that metro's main city (25 in run 1): the place, a shared day and something of the offer itself must match. Absent is a fail, whatever the reason |

**Results in short.** Two runs, 400 tests: **361 passed (90.3%)**.

| | Run 1 | Run 2 | Both |
|---|---|---|---|
| What Slomp shows (evidence, other source, dates, location, industry, summary) | 166 of 170 | 170 of 170 | 336 of 340 (98.8%) |
| Recall against an independent answer key | 19 of 30 | 6 of 30 | 25 of 60 |
| All tests | 185 of 200 | 176 of 200 | 361 of 400 |

- **What is shown is accurate.** Across both runs every amount, percent and day on 129 sampled cards was on the
  page Slomp cites, the dates were right on 60, the branch shown was within the radius on 60, and the industry was
  right on 40. The four misses were all in run 1: two cards that left out a condition, and two the judge was shown
  too little of. Between the runs every card and every branch was checked, not a sample, and what that found
  (27 cards missing a condition or a detail over two readings, and 1 mapped branch in 12 that its chain no longer
  lists) was fixed before run 2.
- **Coverage is the weak part, and it falls off quickly.** Of the best-known recurring deals in the three metros
  (the first key), Slomp had 19 of 30. Of the next tier (the second key, which excluded the first key's businesses), it
  had 6 of 30. Chains on the two deal-site lists are covered well. Museums' free days, local happy hours and local
  kids-eat-free days are covered only where someone added them: 33 were added from the two keys.
- **Some deals Slomp will not show.** A deal stated only on social media, on a page behind a bot check, or on a site
  that turns away AI assistants is left out unless you add it to your own file.

The rules are the same as above: a test that can't be made is inconclusive and replaced, a category that runs out
hands its tests to R-SRC, and every failure is triaged and fixed with a regression test. R-X is rarely conclusive,
because the two lists seldom carry the same offer for the same chain and day, so most of its 25 tests move to R-SRC.
Full evidence is in `docs/verification/regulars-NN.json`; `regulars-00.json` is the last trial run made while the
tests themselves were being built.

### Run 1 (seed 1011, Oct 5)

Austin, San Marcos, Kyle, Round Rock; Houston, The Woodlands, Katy, League City; Dallas, Arlington, Garland, McKinney.
Slomp knew 184 regular deals statewide (60 confirmed on a company's own page, 107 on a deal-site list, 16 reported by
a dated article, 1 added by the user) and showed 174 different ones across the twelve searches.

Result: **185 of 200 (92.5%)**, 188 inconclusive (168 of them R-X).

| Category | Pass | Fail | Inconclusive |
|---|---|---|---|
| R-SRC evidence fidelity | 64 | 0 | 0 |
| R-X other source | 6 | 0 | 168 |
| R-DAY schedule | 30 | 0 | 0 |
| R-GEO vicinity | 30 | 0 | 8 |
| R-IND industry (judge) | 20 | 0 | 0 |
| R-TXT faithful summary (judge) | 16 | 4 | 0 |
| R-REC recall | 19 | 11 | 12 |

What Slomp showed matched its evidence: every amount, percent and day on 64 cards was on the page, the dates were
right on 30, a branch was within the radius on 30, and the industry was right on 20. The two weak spots were
conditions left off cards, and deals Slomp did not have at all.

| Test | What happened | Kind | Fix |
|---|---|---|---|
| R-TXT Bonefish Grill, $7 Bang Bang Shrimp on Wednesdays | The list says "You can only get the special for dine-in orders". That sentence is 71 characters, and the list reader kept follow-on sentences only up to 70 | Slomp bug | A later sentence that restricts the offer is kept and read for conditions, up to the entry's next offer |
| R-TXT Marco's Pizza, buy one get one on Tuesdays | The list says you must be signed in to a Marco's account; the card had no conditions | Slomp bug | Same fix; "signed in to an account" is now a condition |
| R-TXT Cinemark Discount Tuesdays | The judge was shown one 520-character passage. The card's conditions (members' pricing, premium formats, holidays) are stated elsewhere on the page | Test bug | The judge is shown a short company page whole |
| R-TXT Quiznos, $7.45 sub on Mondays | The judge was shown the entry without its page's title, "Monday restaurant deals", so the day looked unsupported | Test bug | List entries are shown with the title of their page |
| R-REC Hopdoddy happy hour; Houston Zoo free first Tuesday; Quality Seafood happy hour (Austin); Uchi happy hour | Each is stated on the place's own page, and Slomp had no entry | Coverage gap (×4) | Added, each confirmed on the company's page. The zoo's Oct 6 date is sold out by its own page, so Slomp holds it back this week |
| R-REC la Madeleine, Café Brazil and Mama's Daughters' Diner kids-eat-free days (Dallas); Maroma happy hour (Dallas) | Stated in dated local guides (DFWChild, CultureMap); Slomp had no entry, and la Madeleine was not on its map | Coverage gap (×4) | Added as "reported"; three restaurant groups added to the map |
| R-REC Fort Worth Zoo half-price Wednesdays | Slomp had it, but the zoo is 33 miles from Dallas and the test searched 25 | Test bug | The recall test covers the metro, 50 miles. See the note below: the entry was then removed |
| R-REC Bullock Museum free first Sunday (Austin) | Slomp had it, but the first Sunday was Oct 4 and the next is Nov 1, outside the 7 days | Test bug | The recall test counts a deal Slomp is holding back for lack of a date this week. The entry was then removed, as below |
| R-REC La Condesa happy hour (Austin) | The only page that states the offer is on a site that turns away AI assistants; La Condesa's own page gives the hours but not the offer | Left out by rule | None |

**A rule that came out of this run.** Checking the pages behind the missed deals showed that some sites let ordinary
readers in but tell AI assistants, by name, to keep out: The Infatuation (whose guide was the answer key's source for
three Austin happy hours), the Fort Worth Zoo and the Bullock Museum. Slomp's registry is researched and kept up with
an AI assistant, so those pages are no longer used as evidence, although robots.txt would let Slomp's own reader in.
That removed two entries Slomp had (the zoo and the museum above) and ruled out one source. The design document
explains the reasoning (section 2.2).

**Rechecked after the fixes** (the same answer key, so this is a check of the fixes and not a fresh measurement):
27 of the 30 conclusive deals are found. The three still missing are the ones left out by that rule.

### Between the runs: everything, not a sample

Run 1's samples passed on evidence, dates and location. But 20 or 30 samples cannot say how often a card is wrong,
and the two summary failures suggested more of the same kind. So before a second run, every regular deal within 50
miles of the three cities went through the checks, not a sample of them.

**Every card read against its page.** A blind judge, with the same instructions as R-TXT, compared all 177 cards
that cite a page with the text of that page. It marked 21. Sixteen were real, and nearly all of one kind: the card
was right as far as it went and left out something the page says.

| What the judge found | Cards | Fix |
|---|---|---|
| A condition stated a sentence or two after the offer: an account and a $10 purchase (Shake Shack), "redeem online or in the app" (Sonic), a $6, $11.99 or $12 minimum purchase (Huddle House, Main Event, Dickey's), "in the bar" (The Cheesecake Factory), "dine-in on Wednesdays only" (Outback) | 7 | The list reader keeps a restricting sentence up to three sentences on, and a later sentence about the same thing is read for conditions; six more wordings are recognized |
| The section's opening sentence says who the deals are for ("IKEA Family members can enjoy …") | 2 | The opening sentence is read for conditions |
| Hours that differ by day shown as one set (Dave & Buster's happy hour: Monday to Thursday two windows, Friday one, Sunday the other) | 1 | No hours are shown, and the card says "hours differ by day" |
| One sentence for Monday and its twin for Tuesday merged into one card that read "on Mondays" and ran both days (Wingstop) | 1 | Sentences that name different days stay separate cards |
| "Every Wednesday … Offer valid on Sept. 30": shown on Oct 5 (Wayback Burgers) | 1 | A date an offer says it is valid on is its last day |
| A registry entry without the hours its article gives (Drinks Lounge, Austin: 4 pm to midnight) | 1 | Entry corrected |
| The museum's page says its galleries are closed until Oct 30 (The Modern, Fort Worth: free Fridays, half-price Sundays) | 2 | Both entries are held back until Oct 31 |
| A weekly coupon's page states an expiry, Oct 19 (Chuck E. Cheese) | 1 | The expiry on the page is read each day and shown as the deal's last day |

The other five marks were the test's doing, and the test was changed. Three cards rest on two pages and were judged
against one (Uchi's nine-course tasting is on its menu page and its hours on its location page; a condition on
Bruster's card comes from the second of two lists). Two were Fuzzy's, whose home page is served in two versions, one
without its promotions. The judge now sees every page a card cites, and Slomp's own reader re-reads a two-version page
before counting a miss.

**Read again after those fixes.** The judge then read all 173 cards a second time, now with every page each card
cites. It marked 13. Two were the test's (a passage that missed the line the card rests on). Ten were one more kind
that the first reading could not see, because it showed the judge one page per card: when two lists describe the same
deal, the card had kept the first list's conditions and dropped what only the second one says ("Dine-in only" on
Logan's, Red Lobster's and Buca di Beppo's cards, "online or with the KFC app" on four KFC cards, a lunch-only price
at Cracker Barrel). A restriction that either list states is now shown. Where the two lists disagree on how to
order, the card names the one that says it: Buffalo Wild Wings' Tuesday wings read "dine-in only, says
EatDrinkDeals", because the other list says online orders count too. The last was a registry entry (Perry's Sunday
supper) that lacked the hours and "dine-in or to-go" from Perry's own page.

**Every branch checked against its chain's own store locator.** The first pass failed 13 chain-and-city pairs. Most
were locator scrapes with gaps (Jack in the Box: 16 branches near Texas against 504 on the map). One was not: the map
still has a Buca di Beppo in Austin that the chain no longer lists. Comparing all 74 chains that have a locator
showed how common that is: 550 of 6,462 mapped branches (8.5%) are not in their chain's own list, among them 10 of
Red Lobster's 48 and 7 of Quiznos' 8. Slomp now skips those branches when it names the nearest one
(`branch_checks.json`, design 4.6), and the R-GEO test was tightened to match: the branch shown must itself be in the
chain's locator, where the locator is complete enough to say.

**Every list deal read through.** Reading all 108 list-sourced cards turned up six more:

| Card | What was wrong | Fix |
|---|---|---|
| Bar Louie, $8 martinis on Mondays | Shown as 3–6 pm: the hours of "plus Happy Hour specials from 3-6 pm" in the same sentence | Another offer's hours in the sentence are not borrowed |
| Grimaldi's, $10.99 pizza lunch | Shown with the hours of the Social Hour in the sentence before | An offer that states its own days does not borrow the sentence before it |
| Del Taco, "$1 on Tuesdays and Thursdays" | The $1 is the every-day menu's; the Tuesday and Thursday specials had no figure in that sentence | A sentence listing several offers gives each day only its own part |
| Red Lobster, all-you-can-eat shrimp on Saturdays, Sundays and Mondays | The sentence before says it is available every day | An offer introduced as every-day is treated as one |
| Dave & Buster's, half-price games "Sundays to Thursdays" | The company's own page says Wednesday and Sunday (and Slomp's entry said Wednesday only) | Entry corrected; a list cannot add days to an offer the company dates exactly |
| Whole Foods, "buy 1, get 1 for 50% off" | Read as a free second item (a v1 wording rule) | "for 50% off" and "at half price" are read as such |

**Coverage.** Four chains the lists carry were on the map under another spelling (Famous Dave's, Morton's, The
Melting Pot, Brio), and Whole Foods' Prime-member days were added, with grocery among the industries searched.

After these fixes the same checks were repeated over everything before the second run: the evidence test passed
for all 173 deals that cite a page, the schedule test for every card in the three cities, and the location test for
159 chain-and-city pairs with none failing (61 could not be judged: no locator, or an incomplete one). The audit is
now a command, `python -m slomp.verify.regulars_run --audit`.

### Run 2 (seed 2011, Oct 5): after the fixes, with a second answer key

Austin, Pflugerville, Kyle, Cedar Park; Houston, League City, Pasadena, Katy; Dallas, Frisco, Plano, McKinney, with
Grocery added to the main cities' industries. Slomp knew 195 regular deals statewide (64 confirmed, 110 listed, 20
reported, 1 added by the user) and showed 174 different ones.

Result: **176 of 200 (88.0%)**, 178 inconclusive (169 of them R-X).

| Category | Pass | Fail | Inconclusive |
|---|---|---|---|
| R-SRC evidence fidelity | 65 | 0 | 0 |
| R-X other source | 5 | 0 | 169 |
| R-DAY schedule | 30 | 0 | 0 |
| R-GEO vicinity | 30 | 0 | 9 |
| R-IND industry (judge) | 20 | 0 | 0 |
| R-TXT faithful summary (judge) | 20 | 0 | 0 |
| R-REC recall | 6 | 24 | 0 |

Every test of what Slomp shows passed, 170 of 170, including all 20 summaries (16 of 20 in run 1). All 24 failures
are recall, and recall fell because the answer key was made harder on purpose. Its researcher was given the 28
businesses of the first key and told to name 42 others, one deal each. So this key measures the next tier of deals,
past the best-known ones, and there Slomp had 6 of 30.

| What was missing | Deals | Where it is stated | What was done |
|---|---|---|---|
| Free days at museums: Texas Science & Natural History Museum and Mexic-Arte (Austin); Holocaust Museum, Children's Museum and The Health Museum (Houston); Meadows Museum and the Nasher (Dallas) | 7 | Each museum's own page | Added, each confirmed on that page |
| Kids' meal days at Dallas-Fort Worth restaurants: Black-Eyed Pea, Slim Chickens, Modern Market, Colter's, El Rincon, Central Market's café | 6 | DFWChild's dated guide | Added as "reported", with two more from the part of the key the run did not draw |
| Happy hours at four East Austin restaurants | 4 | A local guide that answers Slomp's reader with a bot check | Sour Duck Market states its happy hour on its own page and was added. Casa Bianca, Licha's Cantina and Suerte are still missing |
| Chain early-bird menus: Texas Roadhouse, Cracker Barrel, The Capital Grille | 3 | A dated article | Added as "reported"; two chains added to the map |
| Houston steak nights: Confessions, Johnny Ritas | 2 | An article Slomp already used for five others; it gives no street addresses | Confessions added, with the address from its opening story. Johnny Ritas left out: no address on a page Slomp read |
| Taco Bell's "Tuesday Drops" | 1 | A list Slomp reads | Left out on purpose: "a money-saving promo code" names no offer |
| Dollar General's Saturday coupon | 1 | A dated post about one Saturday | Left out: the page does not say it repeats |

**Rechecked after the additions** (a check of the additions, not a fresh measurement): 33 of the second key's 42
deals are found, and 27 of the first key's 30 conclusive ones. The nine and three still missing are the ones the
tables above leave out, plus three deals from the second key that the run did not draw (a steak night without an
address, a happy hour behind the same bot check, and a thrift store's rolling weekly sale that is tied to no day).

**The new and changed cards read once more.** The 37 cards that were new or had changed since the second reading
went to the judge again: 34 were faithful. Two of the three marked were the test showing the wrong passage of a long
guide (its pointer was a phrase the guide repeats twelve times; it now uses words the page has once). The third was
Buffalo Wild Wings' Thursday wings, where the two lists disagree on how to order; the card now says so: "takeout or
delivery, says The Krazy Coupon Lady (EatDrinkDeals differs)".

**One more rule from the final audit.** The audit after run 2 failed two cards on evidence: Fuzzy's two offers,
shown as "confirmed" while its home page had stopped stating them. Slomp had forgiven a single miss for a day, in case
the page was served in two versions. It now reads such a page three times instead, and a miss ends the deal at once.
With that, the last audit of all 195 regular deals near the three cities passed the evidence test for all 194 that
cite a page, the schedule test for all 411 cards, and the location test for 176 chain-and-city pairs, with none
failing (71 could not be judged).

## The published site

The published site ([DESIGN-static-site.md](DESIGN-static-site.md)) answers each search in the browser, from data
files a scheduled build writes, with `engine.js`: a second implementation of the per-search part of Slomp (which ads
a city gets, nearest store or branch, radius, the next 7 days in the city's own time zone, duplicates, order).
`python -m slomp.verify.site_check` checks it against the server. It builds the site, then answers 60 searches twice
from the same data at the same moment, once with the server and once with `engine.js` run in Node, and compares every
field of every deal: the deals in each list and their order, stores, distances, dates, terms, scores and kinds;
regular deals and their next dates; restaurant promotions; online deals.

Half the searches are in anchor cities, which read their own ZIP's ads on the site, so everything must match. The
other half are in other cities, where regular deals, promotions and online deals must match, and the weekly ads are
measured: the server reads the city's own ZIP, the page its nearest anchor's.

| Run | Searches | Match | Anchor cities | Other cities | Other cities' weekly ads: share of the server's deals the page shows |
|---|---|---|---|---|---|
| 1 (seed 7) | 60 | 38 | 0 of 22 | 38 of 38 | 95.1% |
| 3 (seed 7, after the fixes) | 60 | **60** | 22 of 22 | 38 of 38 | 97.9% |
| 4 (seed 11, a new sample) | 60 | **60** | 22 of 22 | 38 of 38 | 96.9% |

Run 2 was stopped partway, once it had shown the last of the problems below.

**What runs 1 and 2 found, and what changed.**

- **A build bug: ads from a retailer's own product feed.** Whether an ad's items come from the retailer's product feed
  changes what counts as a saving. The server learns it from the first search that shows the ad, then reads the ad's
  items knowing it. The build read every item before learning it, so some feed items with real savings were left out
  as "no saving stated" (a $0.02 clearance plush at Waco, among others). The build now reads those ads' items again
  once it knows (114 of 364 ads).
- **Weekly ads for the biggest cities.** Run 1's anchors were the largest city, then the largest not yet within
  20 mi of one. That left Plano, Irving, Denton, Odessa and Pearland using a smaller neighbour's ads. Every city of
  50,000 people or more is now an anchor and reads its own ZIP's ads (303 anchors instead of 269).
- **Flipp's item search returns at most ~150 items per merchant, and which ones differs by ZIP.** For example, Family
  Dollar's weekly ad has 137 items, and a search at a ZIP returns either 113 or 123 of them, with no pattern by
  region or time. An item with no search result often has no saving to show and is left out. That applies to the
  server too, from whatever its own ZIP's search returned. The build keeps every result from every search it makes,
  and searches again where items are still missing. Even so, about 20% of the items in Texas ads still have no search
  result after the build's searches (Walgreens' ads run to 420 items).
- **Two problems in the check itself, not the site.** The check's server was reading more fine print than the build
  had. Two deals tied on every sort key can come in either order. Since run 3, the server in the check reads exactly
  the fine print the build read and uses the item search results the build collected; what each of those costs is
  counted separately (below). Ties on every key are accepted in either order.

**What the site gives up, measured.** Two kinds of difference are not the engine's doing:

- **Fine print.** The build reads the leading deals' fine print for every anchor at each radius. Across run 4's
  60 searches, 10 deals in a search's lead had not been read.
- **Item search results.** A city's own search returned 1,669 items that the build's searches had not.

**Against the server as it is (run 5).** This is what a user would see differ. It reran run 4's 60 searches with the
server reading its own fine print and doing its own item searches, as `slomp serve` does:

| | Weekly-ad deals the server shows that the page also shows | Page's deals that the server also shows |
|---|---|---|
| Anchor cities (22 searches, 1,994 deals) | 99.9% | 99.9% |
| Other cities (38 searches, 5,730 deals) | 95.7% | 95.4% |

Regular deals, restaurant promotions and online deals matched in all 60 searches. The reports are
`docs/verification/site-NN.json`.

**On GitHub's servers.** The checks above ran on a home connection. The first build in GitHub Actions read every
anchor's ads, every deal feed and both deal lists, but 13 company sites answered GitHub's data centers with a bot check
(the build log names them), so the 18 regular deals only their pages confirm are missing from the published site: 200
regular deals instead of 217. Chuck E. Cheese's and Fuzzy's offers still show, as listed by the deal sites.


## Online stores' sales

Sales at online stores ([DESIGN-online-stores.md](DESIGN-online-stores.md)) make a third kind of claim: "this store
has this sale, with this code, until this date". They are the same for every city, so a run reads every source once
and searches by industry: each of the 12 online industries alone, then four mixes. Then it runs **200 live tests**
(`slomp verify --iteration N --plan sales`), each reading its source again by its own route:

| Test | Count | Passes when |
|---|---|---|
| S-SRC source fidelity | 50 | The post page, read now (only the post's own text, not the site's menus or the deals beside it), names the store and states every figure of the offer and the code, and is not taken down or marked expired |
| S-END dates | 30 | The sale is live now; the end Slomp shows is one the post states (a source's own end date may be a time zone off); a sale with no end shown has none stated. Half go to ends read from the post's words |
| S-STORE store | 25 | The post sends you to the store, names it as the seller ("Amazon is offering", "Shop Now at Kohl's"), or links to its site |
| S-SHIP ships | 20 | A blind judge, given only the post, says it is from a store you can order from and have shipped |
| S-MANY a sale | 20 | The judge says it is a sale on many products, not one product at one price |
| S-IND industry | 20 | The judge picks an industry the sale was shown under in that search |
| S-OFFER offer and code | 20 | Every figure on the badge and the offer line is in the post's title; a firm percent is not an "up to" one; the code is in the post as written. Half go to sales with a code |
| S-QUAL quality | 15 | Across a search's whole list: no duplicates, nothing ended or stale, best-first order |

The judge's prompt is in `backend/slomp/verify/JUDGE-SALES.md`. Full evidence is in `docs/verification/sales-NN.json`.

**Results in short.** Four runs, 800 tests: **780 passed (97.5%)**, none inconclusive.

| | Run 1 | Run 2 | Run 3 | Run 4 |
|---|---|---|---|---|
| All tests | 190 of 200 (95.0%) | 195 of 200 (97.5%) | 197 of 200 (98.5%) | 198 of 200 (99.0%) |
| Slomp's own errors | 8 (industry) | 3 (industry 2, one product) | 1 (store) | 0 |
| Judgment calls | 0 | 0 | 2 | 2 |
| Test bugs | 2 | 2 | 0 | 0 |

| Over the four runs | Passed |
|---|---|
| S-SRC: the post shows the store, every figure and the code, and is still up | 199 of 200 (the miss was a test bug) |
| S-END: the end shown is the one the post states, and the sale is live | 118 of 120 (both misses test bugs) |
| S-STORE: the post names or links the store shown | 98 of 100 (one Slomp bug, one test bug) |
| S-OFFER: badge, offer line and code agree with the post | 80 of 80 |
| S-QUAL: no duplicates, nothing ended or stale, best-first order | 60 of 60 |
| S-SHIP: a store that ships (judge) | 80 of 80 |
| S-MANY: a sale on many products (judge) | 78 of 80 |
| S-IND: the industry (judge) | 67 of 80 |

- **What a card says is accurate.** Across 200 post-fidelity, 120 date and 80 offer tests, every offer figure, code
  and end date checked was right (the three misses there were in the tests), and every list was free of duplicates
  and of ended or stale sales. The codes were also read one by one while building,
  which led to the rule that a code's own sentence decides (below).
- **Where to file a sale was the weak part, and it improved run by run** (12, 18, 19 and 18 of 20). The first version
  gave a store-wide event every industry its store sells; it now counts for the goods its post names. What remains are
  judgment calls: a store-wide event whose post mentions baby clothing or a desk in passing is also shown under Baby &
  Kids or Office, where the judge would not look for it.

### Run 1 (seed 1013, Oct 6)

Slomp held 208 sales that had not ended, at 49 stores: 150 from dealnews, 39 Hip2Save, 12 9to5Toys, 6 Slickdeals and
1 The Inventory; 49 with a code and 137 with an end date. Searches showed 11 (Pets) to 99 (Fashion, Grocery and Health)
sales. Result: **190 of 200**, none inconclusive.

| Category | Pass | Fail |
|---|---|---|
| S-SRC source fidelity | 49 | 1 |
| S-END dates | 30 | 0 |
| S-STORE store | 24 | 1 |
| S-SHIP ships (judge) | 20 | 0 |
| S-MANY a sale (judge) | 20 | 0 |
| S-IND industry (judge) | 12 | 8 |
| S-OFFER offer and code | 20 | 0 |
| S-QUAL quality | 15 | 0 |

Every store, offer, code and end date checked was right. Before this run, while building, the codes had been read one
by one against their posts, which found three wrong ones and led to the rule that a code's own sentence decides: J.Crew's
CARDLOVE is for its credit card's holders, a QVC code (JOLLYQ20) sat in a post about Birkenstocks at QVC, and Sephora's
DELIVERED buys free delivery, not the discount. What the run found was about industries:

| Test | What happened | Kind | Fix |
|---|---|---|---|
| S-IND AliExpress Halloween Deals (under Pets); Costco Member Appreciation and October Online Savings (under Auto); Amazon Prime Big Deal Days (under Grocery); Walgreens Halloween Weekly Deals (under Baby & Kids) | A store-wide event counted for everything its store sells, which for Amazon, Costco or AliExpress is every industry | Slomp bug (×5) | A store-wide event counts for the kinds of goods its post names (its category and its words), kept to what the store sells |
| S-IND Nutramax Cosequin supplements (under Health) | A dog joint supplement read as a vitamin | Slomp bug | "for dogs" and the brand name are pet words |
| S-IND ZURU My Mini Baby sets (under Baby & Kids) | A toy line whose name says "baby" | Slomp bug | A rule for toy lines with "baby" in the name, ahead of the baby words |
| S-IND Wayfair cardboard standups (under Office) | The post's category (party supplies) is outside what Wayfair sells, and the fallback was all three of Wayfair's lines | Slomp bug | The fallback is the store's own main line |
| S-SRC 9to5Toys Fanttik tools (store not named) | The test read only the page's cut-off summary; the article names Amazon and links to it | Test bug | The test reads 9to5Toys' article body |
| S-STORE Slickdeals grocery code (store not named) | The post opens "Amazon is offering…", a phrasing the test didn't accept | Test bug | The test accepts the seller named as the subject |

### Run 2 (seed 2013, Oct 6), after those fixes

The same 208 sales, now filed more narrowly: Pets went from 11 sales to 3 (Cosequin, Woot's pet sale, Native Pet) and
Auto from 13 to 2. Result: **195 of 200**, none inconclusive. S-SRC, S-STORE, S-SHIP, S-OFFER and S-QUAL passed in
full.

| Test | What happened | Kind | Fix |
|---|---|---|---|
| S-END Woot's Amazon Essentials apparel discount; Woot's tools and kitchen discount (both Slickdeals) | The test read only Slickdeals' summary, which leaves out "Offer valid through October 13, 2026"; the editors' notes on the page say it, and Slomp's dates were right | Test bug (×2) | The test reads the editors' notes, and passes on the date the post states rather than on its exact wording |
| S-MANY Nutramax Cosequin supplements | The title says "Supplements", but the post prices one bottle | Slomp bug | A post whose text prices one item, with no sale words, "up to" or "extra" in its title, is one product |
| S-IND Kohl's today-only deals; Gap Factory clearance (both under Baby & Kids) | Neither post names any goods, so each counted for every department its store has; the judge chose Fashion (and Home for Kohl's) | Slomp bug (×2) | An event that names no goods counts for the store's main line: a department store's first two departments, another store's first. Hip2Save's own category feeds no longer count as naming goods |

### Run 3 (seed 3013, Oct 6), after those fixes

206 sales at 49 stores. Searches showed 1 (Baby & Kids) to 91 (Auto, Fashion and Sports) sales. Result: **197 of
200**, none inconclusive. S-SRC, S-END, S-SHIP, S-OFFER and S-QUAL passed in full.

| Test | What happened | Kind | Fix |
|---|---|---|---|
| S-STORE Crocs, "Up to 60% off" (Hip2Save) | The post sends you to "the official Crocs eBay Store"; Slomp showed it as a sale at Crocs. Its reader didn't take "official" before a name, nor a name in lower-then-capital letters (eBay), so the brand in the title won | Slomp bug | A store phrase may start "the official"; names like eBay and iHerb are read; a phrase naming a brand and a marketplace means the marketplace; the post's own "at …" outranks a brand the title names. Of the 206 sales, only this one changed store |
| S-MANY Toniebox Prime Big Deals at Amazon | dealnews files it as a sale: bundles of one audio player and its figures. The judge saw one product | Judgment call | None |
| S-IND Woot Prime Exclusive Deals (under Office) | The post's words name office goods among others; the judge chose Tech, Fashion and Home | Judgment call | None |

The judge also noted, beside its answers, that one sale's store was "DealNews": dealnews names itself as the retailer
of its own roundups ("The Best Amazon Prime Big Deal Days Deals"). Deal sites are no longer taken for a store, so that
roundup is now Amazon's (by its sale event). Looking at every store outside the registry then found one more slip, a
single office chair ("Welax S3 Ergonomic Office Chair: $45 OFF") taken for a sale: a post whose offer is only dollars
off, with no sale words or kinds of goods in its subject, is now one product.

### Run 4 (seed 4013, Oct 6), after all the fixes

205 sales at 47 stores (148 dealnews, 38 Hip2Save, 12 9to5Toys, 6 Slickdeals, 1 The Inventory; 48 with a code, 135
with an end). Result: **198 of 200**, none inconclusive. Every test passed except two industry calls:

| Test | What happened | Kind | Fix |
|---|---|---|---|
| S-IND Kohl's Deal Days (under Baby & Kids) | The post names baby clothing (Jumping Beans) among its brands; the judge chose Fashion, Home and Beauty | Judgment call | None |
| S-IND Woot Prime Exclusive Deals (under Office) | As in run 3: the post names a desk among its goods | Judgment call | None |

**The published site.** `python -m slomp.verify.site_check` now compares the sales too: built from the same data at the
same moment, the server's and the page's lists of sales matched in every field of every sale, with the same counts,
left-out reasons and store list, in 24 of 24 searches (seed 7, during run 1) and 30 of 30 (seed 11, on the final code).

## Against a manual search (Oct 13)

The runs above check what Slomp shows. This one asks what it misses. For the week of Oct 13–20, 2026, four searches
by hand looked for: online stores' sales, single-product online deals, Austin's weekly ads and restaurant promotions,
and regular deals in Austin, Houston and Dallas. Each finding was cross-checked: the company's own page, or two
independent dated sources. Two limits shaped the comparison:

- **Slomp's sources were out of reach from the session that ran it** (its network allowed none of them, nor the
  published site). So Slomp's side is the published site's build logs and the live runs above. The posts the manual
  search found on Slomp's own sources were run through Slomp's own feed parsers and filters offline, before and after
  this change ("replay").
- **The search tool allowed 200 searches per session turn**, shared by the four searches, so each one stopped short
  of its target: 3 sales verified both ways and 18 more from one source, 12 fresh single-product deals, 14 Austin
  weekly ads with in-window dates, 5 regular deals missing from the curated list.

Everything is in `docs/verification/manual-01.json`.

**What Slomp fetched.** The site build of Oct 13, 21:53 UTC, read 421 live ads at all 303 anchors (52,578 items,
9,202 deals), 142 sales at 42 online stores, 206 regular deals and 29 restaurant promotions. Online, it listed 10 Tech,
6 Sports, 28 Fashion, 23 Home, 7 Beauty, 5 Health, 11 Grocery, 12 Toys, 8 Baby & Kids, 2 Pets, 2 Automotive and 7
Office deals. Twelve company sites could not be read from GitHub's servers (a bot check on ten; two pages no longer
state their deals). The builds of Oct 8, 10 and 12 were alike.

**Accuracy.** The seven dealnews sales whose titles the manual search captured all went through Slomp's filters with
the right store, offer, code and end date: Wayfair's Holiday Deal Week (to Oct 18), Best Buy's Open-Box Outlet Event,
adidas' Fall Favorites (code FALL, to Oct 19), Michael Kors Outlet (EXTRA10, to Oct 15), Target's hair color and
bedding deals, and Wayfair's outdoor furniture. So did Hip2Save's Kohl's clearance post, with its GET20 code. With the
earlier runs' pass rates (98.4% for local and online deals, 97.5% for sales), what Slomp shows holds up. What it
misses is the larger gap.

**What Slomp misses, and why.**

| Area | Found by hand, not by Slomp | Cause | Changed |
|---|---|---|---|
| Sales | Samsung's monitor sale (dealnews): "up to $150" in instant credits | Only "$X off" was read as dollars off; the post's title wasn't captured, so this is the wording Slomp was tested on | Yes: "$X in instant credits", "$X instant savings" and "save up to $X" count |
| Sales | A code after a capitalised cue: "w/ Code", "Promo Code", "Use Code:" | The cue was read only in lower case. Slickdeals' and Hip2Save's titles capitalise it ("$5.98 w/ Code") | Yes. Capitals deal sites use for emphasis ("TODAY", "HOT") are still not codes |
| Sales | Lands' End (HAYRIDE50), Anthropologie, Abercrombie, Skechers | Reported only by CNN Underscored, AOL or the store itself, not by the deal sites Slomp reads | No: by design (README, Limits) |
| Sales | Nomad's 15% off for 9to5Toys readers | Nomad is not one of the 122 stores Slomp knows | No |
| Online | 9to5Toys deals whose title states the saving ("$119 (40% off)", "$20 (Save 46%)", "$243 … ($107 off)") | The parser read only "(Reg. $X)"; with no reference price a deal is never ranked | Yes. The 9to5Toys wording for a usual price ("normally fetches $37", "down from the usual $70") is read too |
| Online | Wrong prices from savings and order sizes | "$199 off" was read as a $19 price, "$45 OFF" as $4, "$1,100 under the Pro model" and "free shipping w/ $39" as prices. Of 1,315 titles in the recorded runs, 43 got a price that way, most of them store-wide sales the online list leaves out anyway | Yes: none of the 43 has a price now. A price in cents ("Only 49¢") is read too; the "Reg. $5" after it was taken instead |
| Online | Car gear and other goods filed wrongly or nowhere | Of the products the search found, dash cams were Tech only, a car air freshener and contact-lens solution were Grocery, and a winch and a USB-C power strip had no industry, so they were dropped. Checking around them found the same for OBD2 scanners and garage door openers | Yes |
| Online | Pets 2, Automotive 2, Health 5 | Mostly the sources: a lull after Prime Big Deal Days (Oct 6–7), most of the pet and auto posts the search found were store-wide sales, and DealCatcher, which had the most fresh pet and health items, states no reference price in its titles | No |
| Weekly ads | Whole Foods' and Natural Grocers' weekly deals | Every other retailer the search found with an Austin ad this week, from H-E-B to Hobby Lobby, is in Slomp's merchant list; these two are not | No |
| Weekly ads | Deals whose saving is stated only in the item's search record | 18,732 of 48,378 items (39%) had no item-search result on Oct 13, against 18–24% earlier in the week. New ads overlap last week's from Tuesday, and a search returns at most ~150 items per merchant. An item with no search result usually has no saving to show and is left out | No: needs live testing against Flipp (below) |
| Restaurant promotions | National Dessert Day offers (McAlister's, Jason's Deli, Portillo's) | Found only in freebie roundups, unverified. Slomp reads three feeds (dealnews Restaurants, two Slickdeals searches) | No |
| Regular deals | Santikos Super Tuesday ($5.99), Movie Tavern Value Tuesday ($6, DFW), ShowBiz discount Tuesdays, Denny's kids eat free (Tuesday, per its press release), Alamo Drafthouse BFD Tuesdays | Not in the curated list. Alamo's site turns Slomp away with a bot check (README) | No: each needs the company page's exact wording |

None of the curated regular deals the search checked (AMC, Regal, Cinemark, Star Cinema Grill, Luby's) was
outdated.

**Quality: one thing Slomp showed that it should not.** Hip2Save's "WOW! Over $68 of Beauty Products Just $4.52 After
CVS Rewards" was in Online › Beauty in runs 10–12 (Oct 5). It is a plan for buying several products in a store, paid back in
rewards to spend there later, not one product's online price. Every test passed it because the post was up. Posts
priced "after" a drugstore's rewards, and "over $X of" bundles, are now left out of the online list.

**Replay of the manual search's posts.** 20 posts whose titles were captured word for word (9 sales, 11 online
deals): Slomp kept 9 before this change and 12 after. Nothing it kept before is lost. The online posts were run on
their titles alone, since their feed descriptions weren't seen, so the Slickdeals ones show no reference price here.

**What would close the remaining gaps.**

- **Weekly ads.** Read the full item record for items no search returned. It costs one request per item: about 19,000
  on Oct 13, or 80 minutes at Flipp's 4 requests a second. A cap per build, with item records kept for the life of
  their ad, would spread the cost over the week.
- **Restaurant promotions.** Add a third source of dated restaurant posts, and check it the way the regular deals'
  roundups are checked.
- **Regular deals.** Add the five deals above from the companies' own pages, with their Texas branches.

### Again on Oct 14, after those fixes

**What the fixes changed in what Slomp fetched.** The four site builds of Oct 14 ran on them. The five builds of Oct
8–13 listed 118–140 online deals; these listed 146–156: Sports 3–6 became 13–15, Office 4–7 became 11, Tech 10–15
became 16–18 and Automotive 2–6 became 6–9. Pets (1–6) and Health (5–6) barely moved, and sales (138–152 at 40–43
stores) were as before. The builds' logs give counts, not the deals, so whether each added deal is right is for the
next live run's tests.

**A new gap the builds showed.** Two builds with the same 292 ads lacked an item-search result for 11,884 items
(10:22 UTC, its searches mostly from the cache) and 7,377 (15:52 UTC, most of them read again): 530 more deals in the
second. A search returns at most ~150 items per merchant. One read the day before, while last week's ad and this
week's both ran, had given most of them to last week's ad, and it stayed in the cache for a day after that ad ended.
A cached search used to be read again only when it lacked one of the merchant's ads altogether. It is now also read
again when it holds items that have ended since it was read.

**The second search.** It found 21 more dealnews sales at stores not searched before, 11 restaurant promotions
honored in Texas (5 with a dealnews or Slickdeals post) and 7 more restaurant posts that should not be shown. It also
found 12 regular deals missing from the curated list, 6 of them on the companies' own pages. All of it is in
`docs/verification/manual-02.json`.

**What held up.** Of the 21 sales replayed, Old Navy, J.Crew Factory (TREAT50), Staples' printing sale (38170),
Lowe's, Target's outdoor furniture, Woot's apparel sale, AliExpress and adidas came through with the end their posts
state. Slomp kept Dairy Queen's free Mini Blizzard (to Oct 19) and Cicis' $2.99 buffet. It rejected White Castle's and
MilkShake Factory's offers, since neither chain has a Texas branch on the map. It also rejected offers that had ended
(Dave's Hot Chicken, Jimmy John's) or start after the week (Krispy Kreme's Oct 30–31).

| Found by hand, not by Slomp | Cause | Changed |
|---|---|---|
| Old Navy's code, written 'Code "EXTRA"' | EXTRA is one of the capitals titles shout, so it was never taken for a code, even in quotes | Yes: a quoted code is a code |
| New Balance, "25% off $125" | The order size was dropped | Yes: "25% off $125+", on orders of $125+ |
| Macy's Biggest Fall Sale Event; Woot's Markdown Mania Clearance, Home & Kitchen and Fall Gardening sales | No industry: "biggest" and "mania" were not event words, "home & kitchen" and "gardening" not goods (dealnews' own category, not seen here, may have placed some) | Yes |
| KFC's buy one, get one free Zinger combo (Slickdeals) | A chain name under four letters was never matched in a title, so KFC's 225 mapped Texas branches matched nothing | Yes: an acronym in capitals ("KFC") is matched |
| A sale ending "through Sunday", "ends Monday!", "through Sunday, 10/19", "ends at 11:59pm PT on 10/19" | No end was read, so the sale was shown for 7 days after its post | Yes; "Monday through Friday" is still no end |
| MFAH's free Thursdays; Cowboy Chicken's kids eat free on Mondays | Not in the curated list | Yes: added, with phrases that name the day, so each build's read of the page confirms it |
| Kohl's 15% off for shoppers 60+ on Wednesdays (and military on Mondays); Kimbell's half-price exhibitions; Buffalo Wild Wings' BOGO days; Bush's Tender Tuesday; Main Event's kids eat free | Not in the curated list | No: Kohl's site turns automated readers away, Kimbell's evidence is a PDF, the Buffalo Wild Wings sentence names no day and its Tuesday terms conflict, Bush's states no price, and Main Event's Tuesday comes only from other sites |
| LEGO's double points and free set with $180; Ulta's "5 for $10" | Neither states a discount Slomp's sales can show | No |
| Del Taco's free cheesecake bites (Oct 14), shown to Oct 31 | The post's "Thru October 31" is about its other offers; dealnews' own end date, when its editors set one, comes first | No |
| Sales announced only by the store or other outlets (Columbia, REI Outlet, Pottery Barn, West Elm, Banana Republic Factory, eBay's HOSTING25) | Not on the deal sites Slomp reads | No: by design |

Two curated entries the search took for outdated are not: Main Event's Kids Bowl Free already ends Oct 31, and Dave &
Buster's page still has the words its entry looks for (every build reads it, and none reported a change). Others have
stopped being shown because their company page no longer states them: P.F. Chang's happy hour and Bryan Street
Tavern's Monday pizza in every build checked since Oct 8, and Fuzzy's two deals in some of them. They need checking by
hand.

**Replay.** 33 posts (21 sales and 12 restaurant posts): Slomp on main kept 18, and with this change 23. Nothing it
kept before is lost.

### A third time on Oct 15, after the second round's fixes

**A build on the merged fixes.** A site build started by hand on `main` (with the workflow's assistant setting) read
302 ads (7,848 deals, against 7,507–7,749 in the day's three scheduled builds), 164 sales at 45 stores (against
144–153) and 209 regular deals (against 207–208). Of the five regular deals the second round added, Cowboy Chicken's
page was read and confirmed. The MFAH's site turns GitHub's servers away with a bot check, so its free Thursdays show
on `slomp serve` but not on the published site. The build listed 134 online deals, against 152–155 earlier that day.
It is the one build that ran with the assistant setting, which skips sites whose robots.txt turns AI assistants away,
so the next scheduled builds are the ones to compare.

**How accurately Slomp reads an online deal.** The third search collected 79 single-product posts from Slomp's sources
(Oct 12–15: 33 from 9to5Toys, 15 dealnews, 12 Hip2Save, 12 The Inventory, 5 Slickdeals, 2 Ben's Bargains) with the
price each states and the price it is measured against. It also collected 10 posts that are not deals (a product
launch, a preorder, a store-wide event). Replayed through Slomp:

| | On main | With this change |
|---|---|---|
| Price and discount as the post states them | 13 | 20 |
| Price right, no discount found (never ranked) | 33 | 34 |
| Left out: no price or no industry | 33 | 25 |
| **A wrong price, or a discount more than 5 points off** | **0** | **0** |
| Not-a-deal posts shown | 0 of 10 | 0 of 10 |

Slomp did not show a wrong figure for any of the 79. What it misses are deals it can't read whole. Some misses
belong to the replay rather than the feed: the search index removes Slickdeals' prices from their titles, and the
replay saw only search snippets of the posts' bodies, where most posts state their regular price.

| Found by hand, not by Slomp | Cause | Changed |
|---|---|---|
| 9to5Toys titles that give only the saving: "AirPods Pro 3 currently $50 off at Amazon" ($199), "Mac Studio still $200 off" ($2,299) | No price in the title | Yes: the price from the post's first sentence ("down at $199"), the saving from the title; an "up to" saving gives none |
| The Inventory's "Spyder Golf Polo Just $8 on Amazon (60% Off)", "Zesty Paws Salmon Oil … $13.57 (20% Off)" | The title's percent was not read | Yes |
| A snow shovel, a Bluetti power station, squishy and potion kits, a travel router, Mac Studio and Mac mini | No industry | Yes |
| Salmon oil for dogs (under Grocery), CAP Barbell dumbbells (also under Fashion, for "cap") | Keyword collisions | Yes |
| Under Armour's codes: 'The coupon "OCT40" cuts an extra 40% off' | A code was read only after the word "code" | Yes |
| Woot's "Up to 75% Off Skechers Shoes + Free Shipping for Amazon Prime Members" (Hip2Save), filed as Amazon's | The Prime shipping line named the store | Yes: the post's "Hop over to Woot.com" decides |
| "Target Halloween Decor Sale" under Toys | The toys rule listed "Halloween decor" ahead of Home's | Yes: Home |
| "CVS Photo Custom Canvas Deal: 70% off + same-day pickup" | Not read as pickup only (it was left out anyway, with no industry) | Yes |
| ShowBiz's discount Tuesdays, Santikos' $5.99 Super Tuesday, Movie Tavern's Value Tuesday | Not in the curated list | Yes: added, each with the company page's sentence that names Tuesday |
| Buffalo Wild Wings' BOGO Thursdays, Denny's kids eat free, Main Event's kids eat free, Kohl's 60+ Wednesdays | Not in the curated list | No: Buffalo Wild Wings' page is about 640 days old and its Tuesday terms conflict, Denny's own pages disagree on the day, Main Event's Texas pages don't state it, and Kohl's sentence doesn't name Wednesday (its site also turns automated readers away) |

What held up besides: Woot's plush sale ($10 off $30+, PLUSHTEN, to Oct 21) and clothing sale, both Kohl's posts
(10HOME, to Oct 18), Target's extra 25% off toys (to Nov 14), and every restaurant post: Taco Bell's $4 Usual (Oct
13–19), Krispy Kreme's Lab Dozen (to Oct 15) and Pizza Hut's Haunt Box (to Nov 2). P.F. Chang's happy hour and Bryan
Street Tavern's Monday pizza, which builds have left out since Oct 8, are still offered per their sites; their
entries' wording needs updating by hand. Evidence is in `docs/verification/manual-03.json`.

### A fourth time on Oct 17, on new ground

This round looked where the first three had not: sales across the deal sites, single-product posts in the four
thinnest industries (Pets, Health, Automotive, Baby & Kids), the week's restaurant promotions, regular deals in San
Antonio, El Paso, Corpus Christi, Lubbock and Fort Worth, and weekly-ad retailers. No page could be opened from the
session that ran it, so the search saw result titles and the search tool's summaries. Ends and codes it reported
without quoting the post were left out of the replay, which therefore tests store, offer, price and industry. The
replay is now part of Slomp: `slomp replay posts.json` reads each post the way its site's feed carries it, through
Slomp's own parsers and filters (`slomp/verify/replay.py` lists the fields). On round 3's 113 posts it gives the
verdicts of the harness it replaces. Evidence is in `docs/verification/manual-04.json`.

**What Slomp fetched.** Six scheduled builds ran on `main` (the second round) from Oct 15, 20:25 UTC, to Oct 17,
01:22 UTC.

| | These builds | Before |
|---|---|---|
| Online deals | 124–141 | 146–156 on Oct 14, 152–155 early on Oct 15 |
| Sales at online stores | 156–170, at 39–44 stores | 144–153 |
| Regular deals; promotions | 208–209; 28–29 | 207–209; 27–29 |
| Weekly ads | 298–302 ads, 7,828–8,465 deals | 421 ads on Oct 13, during an overlap of two weeks' ads |
| Ad items with no item-search result | 22–24% | 39% on Oct 13 |

The second round changed online deals only by adding three Home keywords, which can only add deals, so the fall in
online deals came from what the feeds posted, not from the code. The share of ad items without a search result is
back to its usual level: the second round's re-read of searches that held an ended ad's items holds.

**Regular deals the published site has never shown.** Every build logs the evidence pages it could not read. Nine
sites have answered GitHub's servers with a bot check on every build since that log began on Oct 6: Cinemark, Regal,
AMC, Star Cinema Grill, the Modern, Goodwill Central Texas, the Mexic-Arte, the Health Museum and the Nasher. So has the
MFAH since it was added on Oct 14, and Mile High on the Cheap, a roundup, since Oct 11. A curated deal whose only
evidence is on those sites has no successful read on record, so the published site leaves it out: 13 entries,
among them Cinemark's Discount Tuesdays, Regal's Value Days (until Oct 10 the roundup stood for it), Star Cinema
Grill's Tuesdays, the Modern's free Fridays and half-price Sundays, four Goodwill days and four museums' free days.
`slomp serve`, run where those sites answer, can confirm them. AMC is not among the 13: its entry also cites two dated
articles on sites that answer. The way to bring the 13 back without going around a bot check is the same, a second
source on a site that answers; this round's searches ran out before it.

**How accurately Slomp reads a post.** Of the 41 single-product posts replayed (dealnews, DealCatcher, The Inventory,
9to5Toys, Hip2Save, Slickdeals), Slomp read no price more than $0.50 off what the post states, and it left out all 8
that are not single-product deals: Woot's store-wide sales, a 9to5Toys roundup, a "Save $8 When You Buy 2" drugstore
offer and a toilet-paper price "After CVS Rewards". It ranked none of the 33 real deals, on `main` or with this
change. 26 have no reference price in the words the search showed; in the feed, the post's body usually states one.
5 are The Inventory's titles that give only the saving ("40% Off", "$50 Off"), with the price in a body the search did
not show. 2 were over 72 hours old. Of the 28 sales and 7 restaurant posts, Slomp kept 16 sales and 4 promotions on
`main`, and 24 sales with this change. Every store it named was the post's (Banana Republic Factory's sale under
Banana Republic, which the store list counts as one store).

| Found by hand, not by Slomp | Cause | Changed |
|---|---|---|
| The Inventory's titles that give only the saving: "12-in-1 Air Fryer Toaster Oven Combo $30 Off on Amazon" (round 3's evidence), "Extra Wide Inflatable SUP 40% Off", "98-Inch TCL Mini-LED 4K TV Deal: Save $1,802" | The parser took a price only from the title or from "is now $X (N% off)"; "The current Amazon price of $129.98 represents a $30 discount from the $159.99 regular price" was read as no price | Yes: two amounts in the post that agree with the title's saving are its price and the price it was cut from, and "the $159.99 regular price" is read as a regular price. The air fryer now reads $129.98 against $159.99. Amounts that don't agree give no price |
| Woot's workwear (Carhartt, Dickies), pest-prevention and wellness-aisle sales; Target's oral care deals; Apple Outlet deals at Best Buy | No industry: the words name no goods the rules knew, and the stores sell everything | Yes |
| PUMA's Stock Up sale (9to5Toys, code STOCKUP), Wilson's fall sale, Dearfoams' friends and family sale | Stores Slomp did not know | Yes: added as brands, so their names in a title alone don't place a sale |
| A cold-therapy knee ice machine; accounting software | No industry | Yes. An ice maker, and a cutter sold "with design software", still have none |
| Taco Bell's $4 Paris Hilton Usual (Oct 20–26) and $1 Usual drop (Oct 20), Olive Garden's pasta bowl, Wendy's Boo Books | No dealnews or Slickdeals post found; Taco Bell's previous Usual week had both | No: Slomp reads the deal sites |
| Shake Shack's free burger and Taco Bell's Kevin Hart Usual (dealnews) shown to Oct 24, past their Oct 18 and Oct 19 ends | The replay saw neither post's body nor dealnews' own end date | No: the feed carries both |
| 15 regular deals: the Witte, the San Antonio Museum of Art, the McNay (Thursday nights, first Sundays), the Briscoe and the DoSeum in San Antonio; the Fort Worth Zoo's Half-Price Wednesdays and the Kimbell's half-price exhibitions (Tuesdays, Friday evenings); the Art Museum of South Texas's four monthly free days (Corpus Christi); Chimy's happy hour in Lubbock | Not in the curated list. San Antonio had no regular deal of its own | Yes, each with its page's own words. Eight of those phrases came back from the search without quotation marks, so the next builds' logs will show whether the pages carry them word for word; a phrase not found hides the deal |
| P.F. Chang's happy hour, left out since Oct 8 | The page now reads "$6 Beer & Wine \| $9 Cocktails & Sake" and gives no national hours | Yes: the new prices; hours vary by location |
| Bryan Street Tavern's Monday half-price pizza, left out since Oct 8 | Its heading moved from the home page to the specials page | Yes: the specials page |
| Fuzzy's Taco Shop's taco Tuesday and happy hour, hidden since Oct 16 | The home page no longer says either. The only other wording is on a Katy store's page written before it opened and on out-of-state pages about 20 months old | No: checked again next time |
| Jim's kids eat free (San Antonio), Tiago's kids eat free | Jim's has many branches and the search gave no list of their addresses; Tiago's home page shows signs of being hijacked | No |

**H-E-B in Austin.** H-E-B's weekly-ad pages give a sale price ("$X each", with a price per pound or ounce) and
seldom a regular price (1 of the 11 items the search saw). Its savings are separate offers: digital coupons ("$1 off
Clorox Bleach, 77 - 81 oz."), Combo Loco ("buy this, get that free") and Meal Deals, which state no amount. Slomp
leaves out an ad price with no saving by design, so most H-E-B items are left out, which is why Austin shows few
H-E-B deals. The site build's per-merchant log, on this branch, will show how H-E-B's items fare once it runs on
`main`. The search found no other retailer with a Texas weekly ad missing from Slomp's merchant list beyond the
first round's Whole Foods and Natural Grocers.

**Next time.** After a merge: the next build's per-merchant lines for H-E-B, and the evidence lines for the 15 new
regular deals. A second, readable source for each regular deal whose only page turns GitHub's servers away. Fuzzy's
current wording.

### A fifth time on Oct 20

This round followed up the fourth's open items and went further: second sources, on sites that answer GitHub's
servers, for the regular deals whose own pages don't; regular deals in nine more cities; the week's restaurant
promotions; single-product posts in the six industries the fourth round left, after each site's wording for a
reference price; and sales, after the posts' own sentences for codes and end dates. Evidence is in
`docs/verification/manual-05.json`.

**What Slomp fetched.** Eleven scheduled builds ran on `main` (still the second round) from Oct 17, 09:30 UTC, to Oct
20, 01:56 UTC: 120–141 online deals, 138–160 sales at 35–44 stores, 208–210 regular deals, 25–29 promotions and
289–309 weekly ads with 7,594–8,517 deals. Ad items with no item-search result fell to 17–19% from Oct 18 (23–25%
before), the lowest yet. The evidence lines showed three changes:

- The MFAH's robots.txt has turned AI assistants away since Oct 18. The registry is kept up with an AI assistant's
  help, so Slomp no longer reads that page at all; the MFAH's free Thursdays need a source elsewhere.
- Fuzzy's Taco Shop's evidence comes and goes. Its home page serves two versions, and 5 of the 13 builds from Oct 16
  evening on found neither phrase. The fourth round called both deals hidden since Oct 16; they were hidden in those
  five builds.
- Bryan Street Tavern's home page carries its Monday heading again since Oct 19; this branch reads it from the
  specials page in any case.

**Accuracy.** Replayed on `main` and with this change:

| | Posts | Kept on `main` | With this change |
|---|---|---|---|
| Online, the titles alone | 46 | 2 ranked | 3 |
| Online, with the snippets the search gave as page text | 46 | 4 | 8 |
| Sales | 25 | 12 | 17 |
| Restaurant promotions | 10 | 9 | 9 |

Where the search caught a post's own sentence for a code or an end, Slomp read it: ASICS (FIT40, ends Oct 20), Hurley
at Woot (ends Oct 21), Under Armour (OCT40) and PUMA (STOCKUP). Every kept sale named the right store but one:
Hip2Save's "Up to 75% Off adidas Shoes" is at eBay, and with no body to read (the post says where) the title's brand
was taken. One online price was wrong: "Originally $2,000 Samsung 4K 3D Odyssey gaming monitor is down to $900 today"
read at $2,000. It had no reference price, so it was never shown. Every other price was within $0.52 of the post's
(a costume "Under $26" read at $26). Last year's posts carry dates with no year ("thru October 26"); Slomp reads such
a date in its post's year, so a 2025 post is over, not this week's. On every earlier round's posts, nothing Slomp kept
is lost and no kept price changes.

| Found by hand, not by Slomp | Cause | Changed |
|---|---|---|
| "Originally $2,000 … down to $900 today" (9to5Toys) | The title's first amount was taken | Yes: an amount after "originally", "regularly", "was", "reg." or "list" is not the deal's price |
| dealnews' "$12 under list price" | Not read | Yes, as a list price |
| The Inventory's "Now $229.99 on Amazon—$20 off" under a "$20 Off" title | The fourth round's reading needed two amounts | Yes: one amount beside the title's saving is the price |
| Woot's auto parts and accessories, auto deals, sports overstock, and gloves and safety wear sales | No industry | Yes |
| A ride-on car, an RC walker, a cracker tray, an ice-maker filter, a magnifier, pub mix | No industry | Yes |
| Free Saturday mornings at the Museum of South Texas History (Edinburg); the Tyler Museum of Art's first Fridays and Family Days; Casa do Brasil's happy hour and kids eat free (Waco); Twin Peaks' happy hours in McAllen, Beaumont and El Paso | Not in the curated list. The Rio Grande Valley, Tyler, Waco, Beaumont and El Paso had none | Yes: 8 entries, each with its page's own words (most came back unquoted, so the builds will show whether the pages carry them word for word) |
| Cinergy's Discount Tuesdays (Amarillo, Midland, Odessa, Copperas Cove); Alamo Drafthouse's BFD Tuesdays (Laredo); Jorge's, the TAMIU planetarium, Urban Air | No branch addresses found for Cinergy; Alamo's site turns Slomp's reader away; the rest not confirmed | No |
| Regal Value Days, off the published site since Oct 11 | Regal's page and the roundup that stood for it answer GitHub's servers with a bot check | Yes: Senior Daily's Regal page (updated Sep 28) as a second source |
| The other 12 regular deals behind bot checks (Cinemark, Star Cinema Grill, the Modern's two, Goodwill Central Texas's four, the Mexic-Arte, the Health Museum, the Nasher, the MFAH) | No readable, dated page states them with their day: KXAN's Goodwill story lists the sales without days, the Modern's mentions are too old, the Cinemark ones cover several chains at once | No |
| Taco Bell's $4 Paris Hilton Usual (Oct 20–26), Applebee's Hallowings Bucket (Oct 25–31) | No dealnews or Slickdeals post yet | No: Slomp reads the deal sites |

**Next time.** After a merge: H-E-B's lines in the build's per-merchant log, and the evidence lines for the 23
regular deals the fourth and fifth rounds added. A source for the 12 regular deals still behind bot checks.

### A sixth time on Oct 25: what holds for places no search has seen

This round asked a second question besides what Slomp misses: whether its fixes would hold for stores, brands and
places that no search has seen. Every fix of the five earlier rounds was looked at again. Those that named one store,
brand or place were taken out, and each was replaced by a rule that finds such things from what Slomp reads. Evidence
is in `docs/verification/manual-06.json`.

**What Slomp fetched.** Twenty scheduled builds ran on `main` (still the second round) from Oct 20, 10:12 UTC, to Oct
25, 01:20 UTC: 114–172 online deals (114–117 in the last two), 127–200 sales at 33–76 stores (the most on Oct 23),
207–213 regular deals, 24–28 promotions, and 314–410 weekly ads with 9,044–10,306 deals. Ad items with no item-search
result rose to 37–47% (17,482–21,438 of 45,801–47,493 items), from 17–19% the week before. The holiday ads came out
and the ads grew from about 33,000 items to 46,000. A merchant search returns at most about 150 items, so a bigger ad
keeps most of its items without a result however many ZIPs are tried. The evidence lines changed in four ways:

- Goodwill Central Texas's four pages, the Mexic-Arte and the Health Museum were read again from Oct 24 (regular
  deals 207 → 213).
- Uchi's five pages, Chuck E. Cheese's two, Ross and the Contemporary Austin have answered with a bot check since Oct
  22. Their deals stand on the last good read, for a week.
- Fuzzy's Taco Shop's home page has not carried one of its two deals' phrases since Oct 22.
- P.F. Chang's and Bryan Street Tavern's lines are `main`'s old wording and address; this branch has the new.

**What was taken out.**

| An earlier round added | Taken out because | What finds such things now |
|---|---|---|
| 28 regular deals at named places: the MFAH, the Witte, SAMA, the McNay (2), the Briscoe, the DoSeum, the Fort Worth Zoo, the Kimbell (2), the Art Museum of South Texas (4), the Museum of South Texas History, the Tyler Museum of Art (2), Chimy's in Lubbock (2), Casa do Brasil (2), Twin Peaks (3), Cowboy Chicken, Showbiz, Santikos, Movie Tavern | Each was one place a search found | The weekday roundups, for chains. For a place no roundup lists, nothing yet (below) |
| PUMA, Wilson and Dearfoams as stores | Three stores a search found | A store the post names (DESIGN-online-stores.md 4.3) |
| Brands in the industry rules: Zesty Paws, Bluetti, EcoFlow, Jackery, Carhartt, Dickies, Utz, Opti-Free, Biotrue | Brands, not kinds of goods | Words learned from labelled items and posts (DESIGN.md 4.4) |
| One sale's wording: Apple "Outlet", "sports overstock", "wellness aisle", "auto deals" | One post's words | A sale named after a department takes the department's industry from the industry list's own names; learned words, kept to what the store sells |

Kept: the kinds of goods the rules lacked (ice makers, dash cams, ride-ons, RC toys, serving trays, magnifiers, power
stations, lens solution, workwear), the readers of prices, codes and dates, and the updates to three entries whose
own pages changed (P.F. Chang's, Bryan Street Tavern, Regal). Merged, this takes Cowboy Chicken's Monday kids eat free
off the published site. The MFAH's free Thursdays have not been shown since Oct 18.

**What was added, all general.**

- **Learned words.** Every build keeps the words of the items and posts that carry their source's own label: Flipp's
  taxonomy on ad items, a specialty store's line, dealnews' category on its posts. A word in 8 or more such examples,
  90% of them one industry, files what no rule does. For a store, it is kept to what the store sells.
- **Department sales and several departments.** A sale named after a department takes that industry ("Protein &
  Wellness Stock-Up Sale at Woot" → Health). A sale that names several kinds of goods counts for each ("Up to 85% Off
  Apparel, Toys" at Kohl's was Toys only).
- **Unknown stores.** A store is named from the post itself ("PUMA's Stock Up sale", "Wilson Fall Sale", "at
  Dearfoams") when the post links to the store's own site or says it ships. Hip2Save's and 9to5Toys' links are now
  kept with each post.
- **Word searches for ad items.** Ad items that no merchant search returned are searched for by the words of their own
  names, up to 160 searches a build.
- **Roundup pages that moved.** When a weekday roundup page is stale, unreadable or nearly empty, the site's sitemaps
  (listed in its robots.txt) give the current page.
- **The build log.** It now shows what the learned words filed, the word searches, roundup pages that moved or went
  stale, and the posts left out by reason. For the reasons that can hide a real deal (no industry, no price, store not
  identified, no shipping stated) it names a few of the posts.
- **Two misfilings found by checking the rules against dealnews' own category table.** Air conditioners were filed
  under Beauty ("conditioner"); power stations went under Home, where dealnews files them under Tech.
- **One misreading found by giving dealnews titles their shipping clause.** "+ free shipping w/ Passport membership"
  made 1-800-Flowers' Friends & Family Event "a membership".

**Accuracy.** The sample was taken without targeting: 58 online posts on all seven sites (52 single products, 6 not
deals), 27 sales and 12 restaurant promotions for Halloween week. Search never showed a dealnews category, so the
replay has none, and dealnews titles carry the shipping clause their URL shows. Replayed on `main` and with this
change:

| | Posts | Kept on `main` | With this change |
|---|---|---|---|
| Online | 58 | 7 ranked | 8 |
| Sales | 27 | 19 | 21 |
| Restaurant promotions (9 posts; URL slugs and a site banner left out) | 9 | 6 | 6 |

The 6 posts that are not deals were all left out. No price was read more than $0.50 from the post's, and that one
was dealnews' own update ("The price has changed to $9.99"). Seven single products have no industry by any rule: a
storage shed, a kneeling pad, touch-screen gloves, a salt and pepper shaker, cooking spoons, a chef's knife and a
sweeper kit. Learned words are meant for exactly these, since Flipp labels such goods every week, but this session
can't read the builds' labelled items to show it. Against `main`, today's sample gains:

- 1-800-Flowers' Friends & Family Event.
- Woot's Protein & Wellness sale.
- The Inventory's toddler costume, priced from the percent in its title (the third round's reading).
- Kohl's clearance, now under Fashion as well as Toys.

On every earlier round's posts, against this branch before the change: sales 75 → 70, online 36 → 35, promotions
unchanged. Every post lost was one of the items taken out:

- dealnews' Wilson and Dearfoams sales: dealnews files them under its own categories, which the replay lacks.
- 9to5Toys' Bluetti station and Best Buy's Apple Outlet deals: these need learned words.
- 9to5Toys' PUMA sale (in two rounds): it needs the post's link to puma.com, which the search never showed.

Target's Halloween costumes and decor sale is now under Home as well as Toys.

**Regular deals.** Of 12 roundup offers checked against the chains' own pages, 6 match, 3 don't and 3 couldn't be
confirmed:

- Ruby Tuesday's $6.99 burger ended Oct 13 by the chain's page, and both roundups still list it.
- EatDrinkDeals gives Buffalo Wild Wings' second order free where the chain now says 50% off.

Slomp takes a roundup modified within 45 days at its word; only the verification harness checks the chains' pages.
EatDrinkDeals' Tuesday and Wednesday pages have moved, while the old addresses Slomp reads keep a 2017 page. That
leaves those two days to The Krazy Coupon Lady alone. The new sitemap lookup is meant for this.

The search also recorded 48 pages that list regular deals at local places by city: Houston's museum district pages,
6AM City's guides for Austin, Dallas, Fort Worth and San Antonio, DFWChild's kids eat free by day, and KERA's and 360
West's free museum days. They are what would find a new place's regular deal, but no reader for them exists yet. It
would need to place a local business on the map; the registry already geocodes a street address through the Census
geocoder.

**Next time.** After a merge, the build log's new lines:

- What the learned words filed: none on the first build, since it learns from nothing.
- The word searches and the share of ad items without a search result.
- Whether EatDrinkDeals' Tuesday and Wednesday pages are found.
- The posts left out, read in place of a blind search.

### A week of builds on Nov 9–16: what their own logs showed

This round had no manual search. The sixth round made every build say what it left out, so the week's twenty
scheduled builds (runs 128–147, all on `main` at `ca21382`) were read instead: four lines of each log, and the posts
and ad items they name. This session's environment still can't reach a deal source or the published site, so
nothing below was checked against a live page.

**What Slomp fetched.** On Nov 16 (run 147): 9 of 10 sources read; about 300 weekly ads; 182 sales at 74 online
stores; 199 regular deals; 22 promotions. Of 41,637 ad items, 7,792 (18.7%) had no item-search result, after 363
merchant searches and 160 word searches that found 4,384 items; the week before the word searches it was 37–47%.
The learned words stood at 1,061, from 16,864 labelled items and posts, and filed 442 ad deals, 2 online deals and
no sales.

**Stores' own websites never caught up.** The map gave 4,496–4,505 Texas shops with a website, on 2,325–2,335
sites. Every build spent all 600 of its reads, and the sites waiting went from 1,078 on the first scheduled build
to 352 and then 256 on the last build before Nov 16, never to none: most reads went to asking again the sites that had already failed (a bot check, robots.txt, a dead address,
a closed product listing) and to the shop platforms' daily product pages. On Nov 16 the first week's records, all
kept for seven days, expired together: sites known fell from 2,069 to 1,268 and their deals from 1,971 at 219 sites
to 1,386 at 149. The reads also held most of the build's connections, and builds took 7 to 21 minutes.
*Fixed:* what a site said is remembered, failures included; reads go to products first, then new sites, then
second looks; a store waiting its turn keeps its last deals; lifetimes are spread (DESIGN.md 13).

**Savings stated only in words: 2,661 ad items in one build.** The log names items left out as "no saving stated"
whose own words state one: H-E-B 466, Dollar General 419, CVS 407, Lowe's 306, Kroger 266, Brookshire's 198,
Walgreens 184. Across the week the logs printed 183 distinct samples. Read by their wording, never by the store:

| Kind of wording | From the logs | Now |
|---|---|---|
| A saving beside the price | "Save $250", "You save 25.00", "250.00 OFF REG. PRICE", "Sale! 50¢ OFF" | read |
| A ceiling | "SAVE up to $2 per lb.", "SAVE UP TO $7.00", "Save up to $30" | read as "up to" |
| A coupon's amount | "with $3 OFF Smart Coupon", "$4 DG DIGITAL COUPON", "$4.99-1.00 Digital Coupon", "Digital Coupon - $1.00" | read |
| The figure where the price goes | "INSTANTLY SAVE [$1] WHEN YOU BUY 2", "SAVE [$2] DG DIGITAL COUPON" | read as a saving |
| Another store's price | "Depart. store value 65.00", "THEIRS $8.99" | read (list basis) |
| A percent for a quantity | "10% OFF When You Buy 6 or More", "SAVE 10% WHEN YOU BUY SIX OR MORE" | read |
| For several items | "SAVE $60 When You Buy 6", "Buy 2 Get $12.00 Off", "$7 off 2 online coupon" | shared among them |
| Buy and get | "BUY ONE AND GET ONE FREE", "BUY TWO AND GET ONE FREE", "BUY 1 GET FREE 1" | read |

The old rule took a coupon off the printed price ("$8.95 with $1 OFF coupon" as $7.95). The same store's ad prints
"$1.25 with $3 OFF Smart Coupon", so the printed price is the price with the coupon, and the rule was turned round.
Left unread on purpose (about half the samples): a coupon with no amount ("FINAL PRICE WITH COUPON", "/EA With
Digital Coupon"), a saving on an order ("Save $10 when you spend $40"), rewards, a different item that comes free
(H-E-B's "Buy X get Y Free! with yellow coupon"), "BUY 2 GET FREE" with no count, and banner percents ("Up to 50% Off
Kitchen Appliances + Extra 10% Off* with coupon"). Replayed on the 183 samples as the log gives them (the words
joined, not the fields they came in), 66 now state a saving. Ten more are Dollar General's "SAVE ... DG DIGITAL
COUPON" with the figure where the price goes; they are read when "SAVE" is the text before the price, which the
log's joined words can't show.

**Sales with no store: 22 a build, 10 different titles in the week.** Nine lead with the offer and name the store
after it: "Up to 70% Off Comfrt Early Black Friday Sale", "Buy 1, Get 1 FREE Comfrt Hoodies & Sweatpants", "*Rare*
BOGO Free Charlotte Tilbury Makeup Sale + Free Shipping", "Today ONLY: Up to 80% Off 32 Degrees Clothes + Free
Shipping", Slickdeals' "Barnes & Noble Offer: ...". *Fixed* for a post that links to a website of that name or whose
words send the reader there (DESIGN-online-stores.md 4.3). The log gives only titles, so whether these posts carry
such a link or such words is not known; the log now says, for each post still left out, what it had to go on.

**Online posts with no industry: 21 different titles, all Slickdeals.** Charging cables, a mesh router, retro game
handhelds, home batteries, security software, tracker tags, a stair stepper, a grip strengthener, epoxy, a propane
gauge, a fuel pump. *Fixed* by kinds of goods and, where no rule names the goods, by the words of how a gadget
connects and what it holds (DESIGN.md 4.4): 20 of the 21 now have an industry. The one left is a streaming
subscription, which is no industry's goods.

**Not done.** A reader for the item that comes free with another (it needs a way to show two items as one offer).
The Inventory's posts with no price in the title or the text. The 48 pages that list regular deals by city.

**Next time.** After a merge, the build log's lines to read:

- Stores' own sites: "wait for a later build" should fall to none within a few builds and stay there.
- Ad items left out with a saving's words: fewer, and what kinds remain.
- "store not identified": the evidence each post had, to see whether links or the post's words would name it.
- "no industry": what the learned words know of each title.

### A seventh time on Nov 22: Black Friday week

Five days before Black Friday the question was whether Slomp finds the week's deals. A search by hand covered every
category; its findings were compared with the build published that morning and with the posts Slomp's own sources
carried that day; the filters were then changed by general rules and tested on the day's posts, live, and on the
page. Evidence is in `docs/verification/manual-07.json`.

**The search by hand.** Seven slices (big-box and department stores; tech, office and home; fashion, sports, beauty
and health; toys, baby, pets, auto and grocery; dining and entertainment; single products; Texas weekly ads), 2026
only, each finding from the store's own page or two dated sources where one could be had, deal-site titles word for
word. It returned 239 findings: 106 sales and events, 84 single products, 29 restaurant offers and 20 weekly ads; 49
on a store's own page, 63 on two sources, 127 on one. Three limits apply. The allowance of 200 web searches ran
out, so second-pass checks were cut short in every slice and **entertainment was not searched** (one finding). No
page could be opened (store and news sites are outside the session's network), so every quote is a search result's
wording. And findings are matched to Slomp by store and event, so one card counts for each wave of a store's event.

**What Slomp showed.** The build published at 06:41 UTC had 187 sales at 58 stores, 112 of them named for Black
Friday or Cyber Monday at 44 stores. It had no Black Friday card for Walmart, Target, Kohl's, JCPenney, Nordstrom,
Belk, Staples, CVS, Walgreens or HP, although its own sources carried a post for each. Of 225 posts naming Black
Friday or Cyber Monday on the feeds it reads, 135 were shown. Weekly ads were not the gap: Flipp listed 56 ads for
Austin and 78 for Houston, among them Target's week-long circular (Nov 22–29), Home Depot's "BLACK FRIDAY DEALS",
JCPenney's "Black Friday Deals", Academy's "Black Friday Preview" (Nov 26–28) and H-E-B's, Kroger's and Randalls'
Thanksgiving ads, and 17 of the 20 ads found by hand are read from there.

**Why posts were dropped, and the rule for each.** None of the rules names a store, a brand or a place.

| What happened | Rule now |
| --- | --- |
| The biggest events are announced with no percentage ("Kohl's Black Friday Sale Starts at 12am CT!", "Want a Peek at Walmart's Black Friday Deals? Get Ready to Shop on 11/23!"), and a sale had to state a discount | A store's own event named for a day of the calendar (`slomp/days.py`) is listed without one, marked "Sale event", after every sale that states a discount, and gives way to that store's sale for the same day that does state one |
| Hip2Save puts the offer after the sale's name ("Nordstrom Black Friday Sale is LIVE \| Up to 75% Off ...", "Target's Black Friday Deals Start 11/22 (50% Off Thousands of Gifts!)"), where Slomp dropped it as an aside | When the title names a sale and states no offer before the aside, the aside is read; when it states none at all, the post's own sentence sending the reader to the store is read and quoted. A plain percent found this way is shown as the most the sale gives |
| "Belk Black Friday Sale", posted Nov 14 with no end, was hidden after 7 days, on Nov 21 | A sale named for a day not yet past lasts through that day when no end is stated. A wave before it ("Early", "Pre-", "Preview", "Countdown") keeps the 7 days |
| "Samsung Black Friday Sale 2026: Up to 36% off + trade-in offers" was left out as a trade-in | Once the offer is stated, what follows a plus comes with the sale and is not what is on sale |
| "Deals Start 11/22", "Shop on 11/23", "Starts at 12am CT", "Deals End TONIGHT" and "Last Day!" were not read | Read from the title |
| Names kept the headline's status ("Black Friday Sale is Live: FREE Poinsettias, Offers, Trees & More") | The sale is named before the words that say how it stands |
| "FREE Poinsettias, BOGO Offers, 70% Off Trees & More" was shown as 70% off | In a list of highlights, a percent that is not the first item is one item's: "up to" |
| The Inventory's single products ("Glitzhome 18\" Frosty Santa: 60% Off Modern Holiday Decor") were shown as sales at a firm 60%, two of them among the home page's biggest deals | A post with no sale word that prices one thing ("now $38.80 at Belk") is one product |
| "Target's Black Friday Deals Start 11/22" was in none of the category feeds Slomp reads | Hip2Save's own front page is read too (two pages: one post in nine is in no category feed) |
| dealnews' robots.txt asks for `Crawl-delay: 2`; Slomp asked once a second | One request every 2 seconds |
| "Arby's Delivery: Free all month" ranked on the home page as a free item | Free delivery is not something free |

One thing the page check cannot do was measured: the pages of three dealnews sales that had ended by their own dates
(adidas, Target, Best Buy) were still up and unmarked, so reading a post's page again does not tell a live undated
sale from an ended one. That is why the wave before a day is not carried through it.

**On the day's posts.** The filters before and after, on the same 3,171 posts: 203 → 249 sales (before duplicates
are merged), 50 newly kept and 4 no longer kept (the three single products and a sale whose last day was Nov 21).
Posts naming Black Friday or Cyber Monday that are shown: 135 → 174 of 225; the rest ended (14), are waves before
the day with no end (9), state no discount and are no store's event (7), name no store Slomp can tell (6), are
subscriptions, gift cards and digital goods (10), or fall to five other rules (one product, a roundup, over 30 days
old, no word that the store ships).

**Live.** The real pipeline, through Slomp's own client with the assistant setting on: 140 feeds (9to5Toys skipped,
its robots.txt turns AI assistants away; Ben's Bargains answered 403), every kept sale's page read again, 196
requests to dealnews at one every 2 seconds, 390 seconds for the first full read (two shorter runs followed as the
rules were finished; the figures are the last one's). It kept **211 sales at 72 stores** (187 at 58 that
morning), 139 of them named for Black Friday or Cyber Monday at 63 stores (112 at 44). Nineteen stores gained a
Black Friday card and none lost one: Walmart, Target, Kohl's, JCPenney, Nordstrom, Belk, Staples, CVS, Walgreens, HP,
Academy, Bath & Body Works, Crocs, Under Armour, Northern Tool, Herman Miller, Michael Kors, Spanx and Comfrt. Six
are events with no discount stated (Walmart from Nov 23, Kohl's and CVS from Nov 22, Bath & Body Works, Northern
Tool, Spanx); six took their offer from the post's own sentence; 44 undated sales are shown through Black Friday.

**On the page.** The site's files were built from that run and opened in a browser: a search for Austin shows 210
sales at 72 stores on the Sales tab (2,621 deals near the city, 112 regular deals, 109 online deals), with no page
error; an event's card reads "Sale event, no discount stated", and its details "No end date given. It is named for
Black Friday, so Slomp shows it through Fri, Nov 27." engine.js and the server pick the same sales in the same order
at five moments from Nov 22 to Dec 2 (207, 176, 139, 98 and 26 sales).

**Earlier rounds.** The 421 posts recorded in rounds 1–6, replayed before and after: 156 kept before, 157 after,
none lost. The new one is "Lowe's Halloween Clearance" of round 3, a store's event named for a day. 286 unit tests
pass (274 before).

**The 106 sales and events found by hand.** 35 were shown that morning and 9 more are found now. 29 were on none of
Slomp's sources that day (Five Below, Dollar General, Sonos, Crate & Barrel, PlayStation Direct, Discount Tire, tire
rebates, baby-gear brands). 9 are on its sources and still not shown: Costco (its one post is 25 days old and its
title puts no store's name before "Black Friday Savings"), Ulta (its early wave ended and the main event had no
post), Cabela's and Bass Pro (a title naming two stores names neither to Slomp), the early waves of DSW and Carter's,
and digital game sales, which the Sales tab leaves out by design. 8 are later waves with no post yet (Cyber Monday),
8 are giveaways and doorbusters at the store's door, and 8 are memberships, store cards, gift cards and rebates.

**Still missed.**

- **Restaurants.** None of the ten Black Friday week offers found by hand (Chipotle's buy-one-get-one on Nov 25,
  Moe's on Nov 27–29, Whataburger's on Nov 25–30, 7-Eleven's pizza, Arby's fries) was on the three feeds promotions
  are read from, and Hip2Save has no readable restaurant feed. Twelve of the 29 dining findings are gift-card bonuses
  ("$15 bonus card with $50 in gift cards") and seven are priced holiday meals; Slomp leaves both out by design.
- **Single products.** 4 of 84 are shown, 22 are on Slomp's sources with no price to compare (so never ranked), and
  58 are on none: most were posted by 9to5Toys, which Slomp does not read when run by an AI assistant.
- **Entertainment** was not searched, and the search by hand should be run again with pages it can open.

**The second pass, the same day.** The first pass's 200 searches ran out, so entertainment and the second checks of
every slice were searched again with a fixed share of the allowance each: 191 searches, 164 findings (30
entertainment, 55 sales, 72 single products, 7 restaurant and store offers; 23 on a store's own page, 23 on two
sources, 118 on one). Again no page could be opened. Its findings were compared with the build published at 08:21
UTC, which already had the rules above, and with a fresh read of the feeds. They are in the same file, under
`second_pass`.

- **Entertainment.** Of 30 offers, 15 are subscriptions (Paramount+ at $2.99 a month, Prime Video channels "up to
  79% off", Apple TV, STARZ, PlayStation Plus, Audible), 5 are gift cards and one is digital games: Slomp leaves all
  21 out by design, and reads none of dealnews' streaming, movie-ticket or gift-card categories. Eight are passes,
  tickets and memberships at venues (Six Flags' 2027 Silver Pass at $69, SeaWorld San Antonio "up to 55% off", the
  San Antonio and Fort Worth zoos, Meow Wolf), which no deal site Slomp reads had posted. One is a dated offer at a
  chain Slomp lists regular deals for (Cinemark's $5 Holiday Movie Clubhouse tickets on Saturdays and Mondays, Nov
  28 to Dec 14). Nothing here is a miss of the filters; whether Slomp should list subscriptions and passes is its
  owner's decision.
- **Restaurants.** 7-Eleven's Black Friday pizza was confirmed by a second dated source, with a Cyber Monday code
  beside it. The Black Friday offers recorded for Moe's, Arby's and Whataburger each rest on one 2026 roundup, not
  two sources as first counted, and the Torchy's card may be the 2025 release's. No 2026 offer was found for 13
  other chains.
- **Sales.** 27 of 55 were shown that morning. Ulta's main event was posted after that build and is kept now.
  Fifteen were on none of Slomp's sources (Sephora, Microsoft Store, Google Store, West Elm, Peloton).
- **Single products.** 4 of 72 are shown, 16 are on Slomp's sources with no price to compare, 52 on none.

One thing the comparison showed was wrong, and it is general:

| What happened | Rule now |
| --- | --- |
| "Costco Black Friday Appliances Deals: Up to $1,100 off" was on dealnews and not among the posts Slomp read: it was on the second page of Costco's feed. Measured: Macy's 20 posts on dealnews spanned 1.9 days and the 19 behind them held ten Black Friday sales still running; Hip2Save's 100 posts for women spanned 2.5 days. A sale that leaves a feed's first page vanished from Slomp at the next build, still running (Michael Kors' did between two reads that day) | Every dealnews and Hip2Save feed is read on while a page comes back full and still holds a post from the last 30 days, at most two pages further (DESIGN-online-stores.md 2.2) |

The pass also met five live sales left out as "store not identified" though the post said where to go ("Stanley 1913
Black Friday Sale", Gerber Childrenswear, Minky Couture, Nutrafol, Filter King). The build's own log had shown the
same that morning and the rules for it were already on `main` (the section below), so nothing more was added: this
pass's own rule for it was dropped in favour of those. A rule for sitewide sales that Slickdeals titles lead with a
store's name for was written and taken out again: every post it would have found that day was from 2023 or 2024.

**The second pass, tested.** On the day's posts, the same rules reading first pages only and reading on: 3,182 →
6,102 posts; 259 → 372 sales at 77 → 101 stores, 178 → 251 of them named for Black Friday or Cyber Monday at 65 →
83 stores; 282 → 398 online deals ranked; 12 → 16 restaurant promotions (Wingstop's and three of KFC's were on the
restaurant feed's second page). No store was lost. Of the 225 deal-site posts both passes recorded by title, 39
were among the posts read before and 54 are now; 47 of the rest are on 9to5Toys, and most others are earlier waves
that had ended. Live at 20:50 UTC, through Slomp's own client: **328 sales at 96 stores** (222 at 75 in the build
published at 13:28 UTC), 196 named for Black Friday or Cyber Monday at 80 stores (140 at 65). Twenty-five stores
gained a card, among them Costco, IKEA, Kate Spade, Microsoft Store, GameStop, PUMA and Verizon. Four are not in
this run for reasons of their own: one sale had ended, and three posts were on 9to5Toys, which a run started by an
assistant does not read. A first full read took 83 more requests to dealnews and 17 to Hip2Save. On the page, a
search for Austin shows 327 sales with no page error. A replay reads no feeds, so rounds 1–6 are unchanged; 295 unit
tests pass, four of them new.

### The first build with the Nov 16 changes (run 161, Nov 22), and what its log led to

The changes of "A week of builds" were merged on Nov 22 and build 161 ran on them. Its log against the build before
it (run 160, the old code, three hours earlier):

| | Run 160 | Run 161 |
|---|---|---|
| Ad items left out as "no saving stated" whose words state one | 2,793 | 1,377 |
| Stores' own sites waiting for a read | 567 | 334 |
| Deals from stores' own sites | 2,017 at 221 sites | 2,077 at 227 sites |
| Sale posts with no store | 30 | 23 |
| Online posts with no industry | 27 | 25 |

Where both builds read the same ads, the deals rose: H-E-B 563 to 731, Albertsons 30 to 60, Tom Thumb 14 to 30.
Online deals were 115 (129 to 137 in the three builds before) and the build took 1,088 s (518 to 700 s); nothing in
the change removes online deals, and it was the first build after Sunday's new ads, but neither is explained. The
published deals themselves could not be read from this session, only the log.

The log's new lines said what to do next:

- **Savings.** What is still left out is as intended (a different item that comes free, a coupon with no amount,
  rewards), but for three wordings: "INSTANTLY SAVE [$1] *", "SAVE ADDITIONAL $8 WHEN YOU BUY 2" and "UP TO $50 OFF
  MSRP". All three are read now (DESIGN.md 4.3).
- **Stores.** Eight unnamed posts were printed with what they had to go on, all from Hip2Save, and none carries a
  link. Three name the store in a way no rule connected (a website in the title, a site whose name holds the
  title's, a store named only in the post), and one is a sale named for the store's own event after the offer.
  All four are read now (DESIGN-online-stores.md 4.3). Four have nothing Slomp can use: a title naming goods only,
  "32 Degrees" and "Barefoot Dreams" with no word of where, and a code "gave" to readers. The log now also prints
  how each unnamed post begins.
- **Industries.** The week's unfiled products were filed, and other kinds took their place: a blouse, trousers, a
  jumpsuit, a smart ring, a docking station. Those kinds are named now, and a learned word is no longer silenced
  by one stray label (DESIGN.md 4.4). DVDs and gift cards belong to no industry Slomp shows online.

Checked offline on what the records keep: the 421 posts of rounds 1 to 6 read the same before and after as sales
(108 kept, the same stores); of 1,242 titles and item names, three are filed differently, each rightly ("Cat
Footwear ... Chukka Boot" from Pets to Fashion, a blouse and "Woot Docking Stations Sale" from nothing). 292 unit
tests pass (286 before).

### The build on those (run 164, Nov 22): how each unnamed post begins

Merged the same day, and build 164 ran on them. Its log against the build before it (run 163, on the seventh
comparison's changes, which also read Hip2Save's front page: more posts, and more of them without a store than run
161's 23):

| | Run 163 | Run 164 |
|---|---|---|
| Ad items left out as "no saving stated" whose words state one | 1,394 | 1,362 |
| Sale posts with no store | 28 | 17 |
| Online posts with no industry | 23 | 15 |
| Store sales shown | 209 at 73 stores | 214 at 76 stores |

Dollar General rose from 422 to 438 deals on the same ads, Tom Thumb from 30 to 32. The build took 640 s (644 s).

The log now prints how each post without a store begins, and that was enough to see what was missing. Of the
eight it printed, all from Hip2Save and none with a link:

| The post | Its first words | Now |
|---|---|---|
| "Up to 75% Off Electric Bikes + FREE Shipping" | "make your way over to AliExpress.com where ..." | AliExpress |
| "Up to 70% Off Barefoot Dreams Throws, Clothes, Gift Sets & More" | "click over to BarefootDreams.com for ..." | Barefoot Dreams |
| "Today ONLY: Up to 80% Off 32 Degrees Clothes + Free Shipping" | "hurry over to 32 Degrees where ..." | 32 Degrees |
| "Corkcicle Gave Hip2Save Readers an EXCLUSIVE 30% OFF Code!" | "hurry over Corkcicle where ..." | Corkcicle |
| "lululelmon Black Friday Sale + Free Shipping = Popular Styles from $29 Shipped" | "... during the Lululemon Black Friday Sale!" | lululemon |
| "Cabela's & Bass Pro Shops Black Friday Ad Preview \| ..." | "Check out the Cabela's Black Friday latest sale info ..." | none: two stores, and an ad preview |
| "The Clean Skincare Brand Collin Loves Is Having Its BEST Black Friday Sale" | "... Collin has been using Verli Skincare ..." | none: no words send the reader there |
| "Best Publix BOGO Deals \| ..." | "We've rounded up the best Publix BOGO deals ..." | none: a roundup of a grocer's weekly ad |

None of the five needed a store's name written anywhere: each is a wording (any verb before "over to", the "to"
left out, a name that starts with a number, a sale the post names as the title does), described in
DESIGN-online-stores.md 4.3.

Naming a store is not the end of it, so each of the five was followed through the rest of the reader, and three
came out wrong once named:

- "Barefoot Dreams Throws ..." was filed under Grocery and "32 Degrees Clothes" under Beauty: a store's own name was
  read as the goods ("Barefoot" is a wine, "Degree" a deodorant). An unlisted store's title is now read without its
  name first, and "clothes", "throws" and more kinds of clothing ("loungewear", "knitwear") are known as goods (they
  were not). Not every word that ends in "-wear": the logs have "longwear", which is makeup.
- The 32 Degrees sale was called "Today ONLY", and the Corkcicle one "Gave Hip2Save Readers an EXCLUSIVE Code". Now
  "Clothes" and "Sale".
- The Lululemon post states no discount; it is kept as the store's event because its sale is the one the post names,
  and shows the price its title gives ("From $29").

They now read: AliExpress, "Electric Bikes", up to 75% off, Sports; Barefoot Dreams, "Throws, Clothes, Gift Sets &
More", up to 70% off, Fashion and Home; 32 Degrees, "Clothes", up to 80% off, today only, Fashion; Corkcicle, "Sale",
30% off, Home (the department Hip2Save files it under); lululemon, "Black Friday Sale", from $29, Fashion. These are
the posts as the log printed them, with only the first 110 characters of each text; the next build's log is the
check on the whole posts.

Two readings that were already on main turned out too wide while trying look-alikes, and are fixed: "Hurry over to
the Stuffed Animals page" under "Up to 50% Off Stuffed Animals" named a store called "Stuffed", and "Head over to Air
Fryers" one called "Air". The verification's own store check learned the same wordings, or it would have failed the
new sales for not saying their store.

Checked offline on what the records keep: the 421 posts of rounds 1 to 6 read the same before and after (108 kept,
the same stores, sale names and offers); of 1,242 titles and item names one is filed differently, rightly
("Everyday Deals on Clothes and Accessories for Women and Men", from nothing to Fashion). 296 unit tests pass (292
before).

### The build on those (run 169, Nov 23): the posts were named, and most of them were old

Merged on Nov 23 with the change that reads feeds past their first page, and build 169 ran at 05:18 UTC with the
assistant setting. The builds before it on the same day's posts: run 166 (21:03 UTC, the assistant setting) and run
168 (03:50 UTC, scheduled, without it), both on the code before this round's.

| | Run 166 | Run 168 | Run 169 |
|---|---|---|---|
| Sale posts with no store | 34 | 40 | 27 |
| Sale posts left out as ended | 132 | 132 | 137 |
| Sale posts left out as posted over 30 days ago | 539 | 535 | 538 |
| Store sales shown | 328 at 95 stores | 326 at 95 | 318 at 91 |
| Restaurant promotions | 55 | 55 | 42 |

**The posts.** Of the eight posts run 168 printed without a store, five are named in run 169 and gone from the
list: four of this round's five (Lululemon, AliExpress, 32 Degrees, Barefoot Dreams; the Corkcicle post was not
among the eight either build printed, so the log says nothing of it) and one no rule was written for, "Up to 90%
Off Otterbox Phone Cases", whose post begins "hustle over to Woot.com where ...": a verb on no list, read because
any verb before "over to" is. Three remain, as expected (two stores in one title, a store the post never sends the
reader to, and "Life in Lilac", below).

**Most of them were old.** The posts say so themselves: "Today, October 25th only" (32 Degrees), "Through October
31st" (Otterbox), "Today, November 20th only" (Barefoot Dreams). Once named they are left out as ended, which is why
that count rose as the unnamed count fell. A post's store is looked for before its dates, so the log's list of
unnamed posts shows posts of any age, and since feeds are read past their first page most of what it shows is old.
The count of 27 overstates what is missing, and the eight posts printed are not the eight that matter. The dates
should be checked first.

**The totals cannot be read as this round's effect.** Sales fell by 8 and promotions by 13 between runs 168 and 169,
an hour and a half apart. Promotions come from code that shares nothing with this round's change. Counts the change
cannot touch moved as much: posts left out as subscriptions were 18, 13 and 11 in the three builds, online posts
with no price 78, 86 and 65. Run 168 read 9to5Toys and run 169, started with the assistant setting, did not. And a
feed's later page that fails is dropped without a word, so two builds need not have read the same posts. The log
does not say how many posts a build read, nor which stores its sales are at; both would have settled this.

**What the list showed next**, each a wording and none a store's name:

- "Our Place Black Friday Sale Gets Even Better ..." and "head to Our Place": a sale the title names for the store,
  which the post's sending words confirm. Today that needs a link or shipping.
- "browse OOFOS.com and score ...", "Novilla.com is offering ...": the post writes the website of the title's name.
- "Life in Lilac Black Friday Sale", "Dr. Martens Boots": a name with a small word or an abbreviation inside it.
- "Ruggable's Pre-Black Friday Sale" in a post about a coupon: the sale is online, though nothing says it ships.

One reading narrowed in this round was narrowed too far and was put back after the build: words that go on after
the title's name confirm it ("Hop on over to Minky Couture" for "Minky") unless they are goods only together.

### What followed (Nov 24): the log made to answer, and four more wordings

**The totals, settled by the next builds.** Two scheduled builds ran on the same code after run 169:

| | Run 168 | Run 169 | Run 170 | Run 171 |
|---|---|---|---|---|
| Built (UTC) | Nov 23, 03:50 | Nov 23, 05:18 | Nov 23, 16:14 | Nov 24, 03:23 |
| Code | before the round | the round | the round | the round |
| Store sales shown | 326 at 95 stores | 318 at 91 | 357 at 99 | 410 at 109 |
| Restaurant promotions | 55 | 42 | 55 | 56 |
| Sale posts with no store | 40 | 27 | 32 | 35 |

Run 169's lower counts were that build's, not the change's: the promotions came back on the same code. What that
build failed to read cannot be told from its log, which is the point of the first change below.

**The log, made to answer.** Three changes, none of which alters what is shown:

- A post's dates are checked before its store, so the posts left out for want of a store are all posts that would
  otherwise be shown.
- The log says how each sale's store was decided, and prints every sale at a store Slomp keeps no entry for that
  the post's own words named.
- The log says how many posts each deal site's feeds gave, how many pages were read past a first page, and which
  feeds or later pages could not be read. A later page that failed used to be dropped without a word.

**Four wordings**, from the posts runs 169 to 171 printed (DESIGN-online-stores.md 4.3):

| The post | Its words | Now |
|---|---|---|
| "Our Place Black Friday Sale Gets Even Better with an EXTRA Promo Code!" | "... head to Our Place to ..." | Our Place: the title names the sale's store and the post sends the reader there |
| "Over 55% Off OOFOS Sandals & Shoes + Free Shipping" | "... browse OOFOS.com and score ..." | OOFOS: the post writes the website of the title's name |
| "Up to 55% Off Novilla Mattresses? Now That's Dreamy!" | "... Novilla.com is offering ..." | Novilla, the same way |
| "Life in Lilac Black Friday Sale: Up to 50% Off EVERYTHING ..." | "... Life in Lilac! Life in Lilac is ..." | the name is read whole; a store once the post sends the reader there, names its site, ships or gives a code |
| "Last Day to Score Up to 55% Off Dr. Martens Boots & Shoes" | "Lace up for the latest deal on Dr. Martens boots ..." | the name is read whole ("Dr" before); a store on the same terms |
| "Ruggable's Pre-Black Friday Sale = Up to 40% Off ..." | "This Ruggable Rug coupon doesn't come around often ..." | Ruggable once the post gives a code: a code shows a sale is online as shipping does |

The log prints the first 110 characters of a post, so for the last three the rest of the post decides, and the tests
write an ending for each. The next build's log will show which were named, and how.

A post of the fifth round that never had a store has one now, from its saved text: "PUMA's Stock Up sale slashes
extra 40% off: ...", whose post says "Just apply code STOCKUP during checkout".

**Found by probing, not in any log.** Before a code was let stand in for shipping, titles that name a sale and no
store were tried, and the first word of the sale's own name was being read as a store whenever the post shipped:
"Buy More, Save More Sale" as "Buy", "Stock Up Sale" as "Stock", "Spend & Save Event" as "Spend", "Pink Friday Sale"
as "Pink", "Travel Tuesday Sale" as "Travel Tuesday". Whether any reached the page is not known (the published
page cannot be read from this session, and the log did not list stores until now). They are turned away now; "Mix
& Match Sale" and "Lightning Deals" are not, and would show in the log's new list.

**Sale names.** Following the newly named posts through, three names were not names: "Black Friday Sale Gets Even
Better with an EXTRA Promo Code", "Mattresses? Now That's Dreamy", "Stock Up sale slashes : Shoes, bags, hoodies,
jackets, more". Now "Black Friday Sale", "Mattresses" and "Stock Up sale" (DESIGN-online-stores.md 4.4). Two saved
sales at Woot are named shorter by the same rule ("latest monitor sale", "audio sale").

Checked offline on what the records keep: of the 421 posts of rounds 1 to 6, three read differently, all above
(PUMA's sale kept, two Woot names); of 1,559 titles and item names none is filed differently. 306 unit tests pass
(299 before).

### Entertainment bought online (Nov 24): what the second pass's 30 findings led to

The second pass found 30 entertainment offers and Slomp showed none: 21 were subscriptions, gift cards and digital
games, left out by design, and 9 were tickets, passes and memberships no source carried. The owner decided that
subscriptions and tickets belong under Movies & Entertainment, and they are listed now (`slomp/entertainment.py`;
DESIGN-online-stores.md 4.6): on the Sales tab, marked "Subscription" or "Tickets & passes", read from dealnews'
Streaming Services, Movie Tickets and Things to Do, and from any post whose title says in plain words that it is
one. Gift cards stay out.

**On the day's posts** (read Nov 24, 08:20 UTC, with the three feeds: 61, 13 and 6 posts): 35 offers before duplicates
are merged and pages read again. Left out, each with its reason: 4 for one group of people (students, teachers, the
military), 4 with no seller named, 2 gift cards, 2 goods that ship under the ticket categories (a roll of paper
tickets, a board game), 2 that are no subscription (a series to buy, films that are always free), 2 with no price or
discount; and by the same times as any sale, the plans posted months ago.

**Live**, through Slomp's own client: 330 sales at 87 stores, 26 of them entertainment offers from 10 sellers: 20
subscriptions (Paramount+ at $2.99 a month for 2 months, regularly $13.99; eleven Prime Video channels and bundles;
Peacock from $2.99 a month; HBO Max at $5.49 a month for 12 months, regularly $10.99; MasterClass 50% off; YouTube
TV) and 6 tickets and passes (two AMC ticket packages, one at $36 where the post gives $98; two Fandango ticket
offers; Groupon's sale; free photos with Santa). Eight offers whose posts dealnews had taken down were dropped by
the page re-read, as any sale's would be. None is among the home page's biggest deals. A first run kept 14: a
store's Black Friday sale was taking its subscriptions as duplicates of itself, and two channels at one price were
merged; both rules now leave them alone.

**On the page**, with only Movies & Entertainment chosen: Near you, Regulars, Sales (26) and Stores (10), no Online
tab, the chip "Bought online", and a card's details quote the sentence that gives the regular price. With Tech
beside it the Sales tab has both, each under its own category; with only Restaurants & Dining there is no Sales tab.
No page error. engine.js and the server pick the same sales in the same order at four moments from Nov 24 to Dec 3,
with Movies & Entertainment alone (25, 21, 8, 3) and with every industry that has sales (327, 266, 69, 27).

**Against the 30 findings.** Eight are shown now, all subscriptions: Paramount+ (monthly and annual), Prime Video's
channel sale, Apple TV, STARZ, Crunchyroll and Peacock. Not shown: the nine at venues (Six Flags' 2027 pass,
SeaWorld San Antonio, Texas Tides, the San Antonio and Fort Worth zoos, Meow Wolf, Moody Gardens, AMC's popcorn
pass) and Cinemark's $5 tickets, which no deal site posted, so reading two more of dealnews' categories did not
bring them; the five gift cards and the digital games, by design; and six subscriptions that were not among the
day's posts in those categories. The tickets Slomp does show are the ones deal sites post.

**What was not tested live.** Hip2Save's robots.txt turns AI assistants away by name as of Nov 24 (it did not on Nov 22), so a run an
assistant starts no longer reads it (scheduled builds do). The rule for a site that gives no category was therefore
tested on Slickdeals' posts and in unit tests only. 314 unit tests pass, eight of them new.

### Build 172 (Nov 24): Hip2Save now turns AI assistants away

Merged on Nov 24, and build 172 ran at 10:13 UTC, started with the assistant setting like the checks before it. The
log's new line about the feeds, on its first run:

    deal feeds: 3780 posts from 142 feeds: dealnews 2951 from 89, Slickdeals 729 from 35, DealCatcher 50 from 1,
    The Inventory 50 from 1, 9to5Toys 0 from 1, Ben's Bargains 0 from 1, Hip2Save 0 from 14; pages read past a
    first page: 96
      not read: 9to5toys (the site's robots.txt turns away AI assistants); bensbargains (HTTP 403); hip2save
      health-wellness (the site's robots.txt turns away AI assistants); ... [all 14 Hip2Save feeds]

Hip2Save's robots.txt now tells AI assistants by name to keep out. The four builds started with the assistant
setting before this one (runs 161, 164, 166 and 169) had all read it, so the change came between Nov 23, 05:18 UTC
and Nov 24, 10:13 UTC. Slomp's own reader is still let in: the scheduled build seven hours earlier (run 171) read
it. Nothing was done to get around it.

| | Run 171 (scheduled) | Run 172 (started by the assistant) |
|---|---|---|
| Store sales shown | 410 at 109 stores | 312 at 80 |
| Online deals | 208 | 137 |
| Restaurant promotions | 56 | 56 |
| Sale posts with no store | 35 | 2 |

What follows from it:

- **A build the assistant starts now publishes a thinner site**, without Hip2Save's sales and deals, until the next
  scheduled build. Builds meant for the page should be started by the schedule or by the owner.
- **This round was not tested by this build.** Its wordings are all read from Hip2Save's posts, and build 172 had
  none: no sale at a store named by a post's words (25 sales at 24 unlisted stores, all by dealnews' retailer
  field). A scheduled build's log will show them.
- **For the owner to decide**: whether the assistant goes on reading what the logs of scheduled builds print of
  Hip2Save's posts (titles and their first 110 characters), as it has of 9to5Toys' since that site turned
  assistants away.

With dates checked before stores and Hip2Save unread, two posts were left without a store, both from Slickdeals and
neither a store's sale (a phone plan, a sale of digital films). One named store had no industry: "DiscountMugs
Sale", whose goods are in its one-word name.

### Places' own ticket pages (Nov 24): the venue offers no deal site carried

Ten of the second pass's entertainment findings were at places to go: the nine at venues (Six Flags' 2027 pass,
SeaWorld San Antonio, Texas Tides, the San Antonio and Fort Worth zoos, Meow Wolf's two, Moody Gardens, AMC's popcorn
pass) and Cinemark's $5 tickets. No deal site posted them. The owner asked for them to be read from the places' own
pages, and allowed this session to reach those sites. They are read now (`slomp/entertainment.py`, "a venue's own
page"; DESIGN-online-stores.md 4.6): `slomp/data/venue_pages.json` lists 15 places in Texas and where each sells its
tickets, and what is on sale comes from the page on every build, in the page's words.

**The pages were read first**, 30 of them on 14 sites, through Slomp's own client with the assistant setting on: 27
read, one address guessed wrong (404), and two not read: the Fort Worth Zoo's robots.txt turns AI assistants away by
name, and cinemark.com answers from a host this session may not reach.

**A first version read each page as one run of words, and it took perks for sales.** On those 27 pages it showed
"20% off" for Moody Gardens (a member's "20% Off at concessions and restaurants", then "15% Off any attraction ticket
purchase", also a member's benefit), "20% off" for LEGOLAND Discovery Center ("20% off admission for friends and
family who visit with you", then "10% off in our Cafe" read up against the next tile's "New Pass"), and it dropped
SeaWorld's headline because a menu's "Military Offers" sat 46 characters before it. Its quotes ran on into the next
tile. The reader now takes a page block by block, as it is laid out, and settles what a percent is off from its own
line and the lines touching it. On the same 27 pages: 17 state a saving on tickets and 10 state none, and each of
the 10 is right: Moody Gardens' three (its Black Friday offer is hotel rooms; its ticket discounts are a member's and
the military's), LEGOLAND's two ticket pages (perks, and "40% off ends September 10, 2026", which is over), the San
Antonio Zoo's membership and ticket pages, the Dallas Zoo's home page (its saving is on a plush toy that comes with
tickets) and membership page, and a Six Flags page that says nothing itself.

**Live**, through Slomp's client: 33 pages read, the 18 listed that could be and 15 sale pages found from them
("black-friday-deal", "special-offers", "promotions", "discount-offers"). 12 of the 15 places state a sale:

| Place | Shown | The page's words |
|---|---|---|
| Six Flags Over Texas, Six Flags Fiesta Texas, Schlitterbahn New Braunfels | 2027 Silver Pass for $69, ends Nov 27 | "Get a 2027 Silver Pass for $69. Ends 11/27." |
| SeaWorld San Antonio | Up to 50% off, through Black Friday | "Black Friday: Save Up to 50% on Tickets!" |
| Texas Tides (Galveston) | Up to 55% off, ends Nov 30 | "Save up to 55% on Tickets, Passes and More! Offer Ends Nov 30th" |
| San Antonio Zoo | Membership for $39.99, through Black Friday | "For a limited time, get a San Antonio Zoo Membership for just $39.99, SAVE $15, and receive TWO FREE bonuses!" |
| Houston Zoo | 10% off memberships, code MERRY26 | "Get 10% off Membership GC with code MERRY26" |
| Dallas Zoo | 10% off memberships, ends Nov 30 | "Now through Nov. 30, save 10% on membership!" |
| Meow Wolf (Houston and Grapevine) | 20% off a Portal Pass | "20% off + 2 free months Portal Pass Supremium" |
| SEA LIFE Grapevine, SEA LIFE San Antonio | 50% off the Texas Annual Pass, through Black Friday | "Black Friday Sale: 50% Off Texas Annual Pass" |
| LEGOLAND Discovery Center Dallas/Fort Worth | 25% off an Annual Pass, ends Dec 1 | "Black Friday Annual Pass Sale: 25% off a Whole Year of Fun" |

No card: Moody Gardens and LEGOLAND Discovery Center San Antonio (read; no sale on tickets stated), and the Fort Worth
Zoo (not read). Four things the live read showed, each fixed:

- My list had Texas Tides in Houston, and its own page gives Galveston. The six places whose pages give an address
  were then checked against it. The others' cities are in their names or, for Six Flags Over Texas, Fiesta Texas,
  Meow Wolf and LEGOLAND Dallas/Fort Worth, from what I know of them and not from a page.
- The San Antonio Zoo states its sale on its home page and not where it sells memberships, so its home page is
  listed.
- LEGOLAND's sale names the pass before the percent. That is read when the line names the ticket's own sale, and
  not otherwise.
- Meow Wolf's card first read "Up to 50% off", from its headline "up to 50% off tickets". The next lines of that
  page say what it is: "Buy One, Get One 50% Off ... save 50% on a second General Admission ticket". Half off the
  second is not half off, so a percent the page says is off the second of two is no longer shown under the page's
  looser name for it, and the card is the pass's 20%.

**The whole build, live**: 355 sales at 103 stores. Movies & Entertainment has 38 offers from 22 sellers: 20
subscriptions and 18 tickets and passes, 6 of them from deal sites' posts and 12 from places' own pages. None is among
the home page's biggest deals.

**Each card checked against its page.** The harness's four checks (`slomp/verify/sales_checks.py`, which now reads a
place's own page for the words Slomp quotes, the end it shows and the code): each of the 12 pages read again, not
from the cache: 48 of 48 pass.

**On the page**, with only Movies & Entertainment chosen: Sales (38) and Stores (22). A place's card gives its name in
full and its city ("Six Flags Fiesta Texas · San Antonio"; three parks sell the same pass, and which park is the
point), its details quote the page, say "Read less than an hour ago on sixflags.com" and "This is Six Flags Over
Texas's own page, not a deal site's post", and the button reads "See it on sixflags.com". The tab's notes name the
place that could not be read (Fort Worth Zoo), under Movies & Entertainment only; the notice over the list counts
the 142 deal-site feeds and not the 15 places. No page error, and nothing scrolls sideways at a phone's width.
engine.js and the server pick the same sales in the same order at six moments from Nov 24 to Dec 2, with Movies &
Entertainment alone (37, 33, 30, 27, 7, 3) and with every industry that has sales (351, 293, 246, 126, 63, 55).

**Against the ten findings.** Shown: Six Flags' pass, SeaWorld San Antonio, Texas Tides, the San Antonio Zoo, and
Meow Wolf's 20% off a Portal Pass Supremium. Two differ from what the hand search wrote down, and Slomp shows the
page: Six Flags' pass ends 11/27 by its page, not Nov 30, and SeaWorld's headline on Nov 24 is up to 50%, not 55%.
Not shown: Meow Wolf's buy-one-get-one on tickets, which is not a percent off; the Fort Worth Zoo (robots.txt);
Moody Gardens, whose offer is hotel rooms; AMC's popcorn pass, which is a snack plan and on no listed page; and
Cinemark's $5 tickets, whose site this session could not reach, so it is not listed. Six cards are for places the
hand search did not name: Schlitterbahn New Braunfels, the Houston and Dallas zoos, the two SEA LIFE aquariums and
LEGOLAND Dallas/Fort Worth.

**What was not tested.** A scheduled build: whether these sites answer GitHub's runners as they answered here is not
known, and one that answers with a bot check will be reported as not read. The Fort Worth Zoo in a run no assistant
starts. Any week but this one: the rules were shaped on Black Friday week's pages; a page left up, an end that has
passed and an old year are covered by unit tests only. 326 unit tests pass, 12 of them new (`tests/test_venues.py`).

### The first published build with Entertainment (run 173, Nov 24): two rough edges

The scheduled build of 16:01 UTC was the first on the Entertainment listing, and the first of it no assistant
started, so Hip2Save was read: 442 sales at 132 stores, 82 of them from Hip2Save's 3,600 posts, one feed failing
(Ben's Bargains, HTTP 403). Movies & Entertainment had 29 offers from 13 sellers, 23 subscriptions and 6 tickets.
Read through, the list had two rough edges, and both are fixed.

**One offer as three cards.** Amazon Music Unlimited's three free months stood three times, from three dealnews
posts: "Amazon Music Unlimited 3-Month Trial: Free" (Nov 12), "... 3-Month Subscription: free" (Nov 13) and "...
Black Friday Offer: 3 months for free" (Nov 24), all Amazon's, all ending Jan 11. A subscription's posts were one
card only when their names were the same words, a rule made so that two channels at one price stay two; "Trial",
"Subscription" and "Black Friday Offer" are three wordings of one thing. Names are now compared by what they are
for and for how long: the words for the kind of offer and the day it is named for are set aside, and the term is
compared on its own (`sales.offer_words`). That also closes a hole the old rule had: it dropped the figures, so a
3-month and a 6-month trial at one seller would have been one card.

**A seller shown as a web address.** A Slickdeals post's card read "disneyplus.com" beside dealnews' "Disney+" cards.
Slickdeals gives a store Slomp's registry doesn't know as its address, and the listing showed what it was given. The
post writes the name itself, beside the address or at the head of the sentence ("Disney Plus is offering 1-Year
Disney+ w/ Hulu ..."), and that name is shown when its letters spell the address (`feeds.written_name`). Then a
seller has one spelling across a build (`sales.name_sellers`): "Disney+", "Disney Plus" and "disneyplus.com" are the
same letters once "+" is read as "plus", and the best-ranked source's spelling is used for all.

**On that build's own 442 sales**, with both rules: one seller's name changes ("disneyplus.com" to "Disney+") and
two cards are merged (the two later Amazon Music posts into the first), 440 sales. Nothing else changes: no store's
sale is merged or renamed, and "Prime Video Black Friday STARZ Subscription Deal" and "... Paramount+ ..." at $2.99 a
month are still two. On the morning's live build of 343 sales, nothing changes.

**On Slickdeals' posts of the day** (687, read Nov 24 17:20 UTC): 23 give a web address for a seller, 17 different
addresses. The post writes a name that spells the address for 11 (Shokz, 32 Degrees, PlayStation Store,
ThatDailyDeal, ShopSimon, Urban Outfitters, Fanatical, Steam, Cat Footwear, SideDeal, DiscountMugs) and none for 6,
rightly: beside lg.com stands a television's name, beside homeandcooksales.com the word "deal", and four give the
address only inside a link. These names are used for Entertainment's sellers only. Product deals on the Online tab
keep the address, because the price comparison uses it to leave the store's own site out.

**Live**, through Slomp's client (Nov 24, 17:25 UTC, started by an assistant, so without Hip2Save): 373 sales at 112
stores, 38 under Movies & Entertainment from 24 sellers: 20 subscriptions and 18 tickets and passes, 12 of those from
places' own pages. Amazon Music Unlimited is one card, "3-Month Trial", with the other two posts listed under it. No
card's seller is a web address. The Disney+ post from Slickdeals was no longer among the day's posts, so its seller
was not seen renamed live. engine.js and the server pick the same sales in the same order at six moments, with
Movies & Entertainment alone and with every industry that has sales.

**The checks.** The harness's duplicates check compared a subscription's names by shared words and called STARZ and
Paramount+ at one price a duplicate; it compares them as the pipeline does now, and on the published list it reports
the three Amazon Music cards and not the two channels. It also reports two pairs of store sales the pipeline keeps
apart on purpose, an early Black Friday sale and the day's own at Foot Locker and at Target; that disagreement is
older than this change and is left as it is.

**What was not tested.** The Disney+ post as its feed gave it: it had left Slickdeals' feeds when this was written,
and its page reads "Disney Plus is offering ...". Both wordings, with the address in brackets and without, are in
the unit tests. 329 unit tests pass, three of them new.

### The build with places' own pages (run 174, Nov 25): what it settled, and two more rough edges

The scheduled build of 01:29 UTC was the first on the venue pages and on the two fixes above: 488 sales at 157
stores, every one of the 142 feeds read. Movies & Entertainment had 39 offers from 26 sellers: 20 subscriptions and
19 tickets and passes, 13 of them from places' own pages.

**What had not been tested, and now is.** All 15 places' sites answered GitHub's runners; none sent a bot check. 13
state a sale. The Fort Worth Zoo, which a run an assistant starts does not read, was read: "Our Black Friday Sale is
live! Enjoy 15% off gift memberships.", the offer the hand search had found there. Moody Gardens and LEGOLAND
Discovery Center San Antonio were read and state no sale on tickets, as in the live run. The other 12 cards are the
live run's, word for word.

**The two fixes held.** Amazon Music Unlimited's three free months is one card, with the two other posts listed
under it, and no seller under Movies & Entertainment is shown as a web address.

**A store's sale listed as a subscription.** "Musician's Friend Black Friday Deals: Up to 60% off + free shipping"
stood under Movies & Entertainment, marked Subscription: dealnews filed it under Streaming Services, and Slomp takes
dealnews' category for what a post is. Of the day's 81 posts under dealnews' three categories (read Nov 25, 04:20
UTC), 62 are under the subscription ones. Shipping cannot tell them apart: dealnews ends 14 of the other 61 titles
with a shipping note too ("Disney+ NFL+ Premium & RedZone Bundle Streaming Plan for $45.99/mo + free shipping").
What can: a subscription's post names one. Six of the 62 titles name none. Three state one price, "free" or no
offer and were already left out, one is for teachers, and of the two sales left, MasterClass's words say "50% off
the first year of a membership" and Musician's Friend's speak of guitars, basses and amps. So a post under a
subscription category that states a percent or dollars off and no price, and names no subscription in its title or
its own words, is judged as any store's sale is (`entertainment.a_stores_sale`). On the 81 posts that changes one,
and it leaves Movies & Entertainment: Slomp's registry does not know the store, so it is left out as a sale with no
industry.

**One bundle as two cards.** Prime Video's AMC+, MGM+ and STARZ bundle stood twice: dealnews' "Prime Video Black
Friday AMC+, MGM+ & STARZ Bundle Deals", $5.49 a month for 2 months, ending Nov 30, and Slickdeals' "Amazon Prime
Video Bundle Offers: 2-Month MGM+, Starz & AMC+ Streaming $5.50/Month & More", with no end. The price is a cent
apart, one post gives no end, and the names differ by the seller's own name, "Streaming" and "& More". Two posts
whose names say the same thing for the same term are now one offer when the price is the same or a cent apart and
the end is the same or given by only one (`sales.same_price`, `sales.offer_said`); the term is read from the name
or the offer line. In run 174's list four pairs of offers at one seller are priced within a cent: this one, and
three that stay apart because they are for other things (STARZ and Paramount+ at $2.99, and HBO Max beside each of
the bundle's two posts). A store's sale is held to the same badge and the same end as before.

**On the published builds' own sales.** Run 174's 475 sales from posts: one pair merged, the bundle, and nothing
else. Run 173's 442: the same pair, beside that round's two.

**Live**, through Slomp's client (Nov 25, 04:25 UTC, started by an assistant, so without Hip2Save and the Fort Worth
Zoo): 394 sales at 122 stores, 36 under Movies & Entertainment from 24 sellers: 18 subscriptions and 18 tickets and
passes, 12 of those from places' own pages. Musician's Friend's sale is not listed, under Movies & Entertainment or
anywhere. The bundle is one card, dealnews' at $5.49 a month ending Nov 30, with the Slickdeals post listed under
it. Amazon Music Unlimited is still one card and no seller is a web address. engine.js and the server pick the same
sales in the same order at six moments, with Movies & Entertainment alone and with every industry that has sales.

**What was not tested.** A store's sale filed under a ticket category: none was among the day's posts, and those
categories are not second-guessed. 331 unit tests pass, two of them new.

### Keyword search (Nov 26): what it finds on real deals, and what that changed

A search can be narrowed to the deals that say the words typed (`slomp/search.py`, DESIGN.md 14). It adds no source
and no rule about what a deal is, so what was to be verified is the matching itself, that the server and the
published site match alike, and that the page handles it.

**The rule, in both places.** The published site matches in the browser, so the rule is in engine.js too. One test
runs the two on the same seven deals, of every kind, with 83 searches, and on odd text (accents, full-width
letters, ligatures, an apostrophe of each kind, 300 characters): the same words read, the same folding, the same
deals found. Another builds a small site and checks that the engine's answer to a search with words is what
`search.py` makes of the engine's own answer without them: the same deals in the same order in every part, the
same counts, online deals narrowed before the best two are taken.

**On real deals** (a copy of the published site's files for Austin, 25 miles, every industry, with the sales of the
Nov 25 live run), a first version let any word asked for start a word of the deal. Three things showed, and the
rule changed for each:

- "zoo" found a camera with "16X Zoom", and "wi-fi" found 51 ads, one a wreath "with" a "fir" bow: one, two and
  three letters start too many words. A word under four letters must now be the whole word, or its plural or
  singular. "zoo" finds the three zoos' sales and no ad; "wi-fi" finds 23.
- "tshirt" found nothing and "t-shirt" found 34. Words written joined or apart are now the same word. Both find the
  same 26; the eight gone were ads with a word starting with "t" and a shirt.
- "buses" did not find "bus": a plural in -es is now read both ways.

With the rule as it is, on the same deals:

| Typed | Near you | Regulars | Online | Sales |
|---|---|---|---|---|
| lego | 1 | 0 | 1 | 7 |
| nike shoes | 15 | 0 | 2 | 0 |
| air fryer, airfryer | 17 | 0 | 3 | 0 |
| tv, tvs | 39 | 0 | 2 | 6 |
| 65 tv | 6 | 0 | 0 | 0 |
| kohls | 77 | 0 | 6 | 5 |
| happy hour | 0 | 20 | 0 | 0 |
| dog food | 10 | 0 | 0 | 0 |
| earbuds, ear buds | 6 | 0 | 2 | 0 |
| smartwatch, smart watch | 1 | 0 | 2 | 0 |

The first deals of each were read and say what was asked: "65 tv" is six 65-inch televisions, "happy hour" twenty
restaurants' happy hours, "kohls" Kohl's own ads and sales, "lego" Target's LEGO ad, a LEGO set at Amazon, five
stores' LEGO sales and LEGOLAND's pass. "nike shoes" finds a "Nike Air Max 270" whose title has no "shoes": its ad
files it under Shoes, and the category is searched.

**In a browser**, on the same files: a link with words and no category (`?city=austin&q=lego`) fills the box,
leaves every category unchosen, searches them all and says so over the tabs; words typed and sent with Enter or the
button go into the address; each tab opens on all its matches, with the categories that have some as chips ("All
15, Sports 11, Fashion 15"); words that nothing says give each tab its own "No ... say" with a button that takes
the words away; that button returns to the start when no category is chosen, and to the same search without the
words when some are. A search without words is as it was. No page error, and nothing scrolls sideways at a phone's
width.

**Live, through the server's code** (the CLI, Nov 26 to 27, started by an assistant, so without Hip2Save):
`slomp sales -q lego` gave 6 sales at 5 stores across every industry with sales; `slomp local austin -q "nike
shoes" -r 10` gave 5 deals and 9 promotions, each a Nike shoe; `slomp sales -i fashion -q zzyzx` gave none; and
`slomp sales` with neither words nor an industry is refused, as before.

**What was not tested.** The page against a running server: in a browser it was tried on the published site's
engine only, and the server's answers through the API with stand-ins for its sources and through the CLI live.
Spelling: "leggo" finds nothing. A published build with it.

338 unit tests pass, seven of them new (`tests/test_search.py`).

### Runs 179 and 180 (Nov 27): keyword search published, an offer shown twice, and what stores' sales lose

**Keyword search on the published site** was the part not tested before. Run 179 published it, and in a browser on
https://homiejhan.github.io/slomp/ a link with words and no category, words typed, words nothing says and the words
taken away all behave as on the test copy: "lego" for Austin gave 1 ad nearby, 3 online deals and 6 sales; "nike
shoes" 16 nearby and 7 online. No page error, nothing scrolls sideways at a phone's width. The two fixes of run 174
held: no Musician's Friend sale under Movies & Entertainment, and the Prime Video bundle is one card with the
Slickdeals post under it. Run 179 was started by an assistant, so it skipped Hip2Save and the Fort Worth Zoo; the
scheduled run 180 read them again: 595 sales at 165 stores, all 142 feeds read, 102 sales from Hip2Save, 13 cards
from places' own pages.

**One offer as two cards, again, for a new reason.** Run 180 showed "Prime Video Black Friday Apple TV Subscription
Deal" twice and "Prime Video Black Friday Subscription Deals: Up to 79% off" twice. dealnews posted each twice, and
gave the end as 11:59 PM Eastern on Nov 30 in one post and 3 AM Eastern on Dec 1 in the other, which is midnight
Pacific that same night. End days were compared by calendar day. For subscriptions and tickets they are now the day
a shopper would say (`sales.end_day`): an end in the small hours in Texas belongs to the day before, as the page
already shows ends. On run 180's own 582 sales from posts that merges those two pairs and nothing else.

**Why not for stores' sales too.** Tried on the same 582, the rule for every sale merged 13: those two, one real
duplicate (Target's Christmas lights, from dealnews and Hip2Save), and ten sales of different things, among them
Macy's Nike sale into its Cole Haan sale, and Walmart's LEGO sale into its sports sale. They were being kept apart
only because their ends were written in different time zones. A store's sales are one sale when the store, the
badge and the end day are the same and their names share 60% of their words, and in this week "Black" and "Friday"
are two of the three words in most names.

**What that rule already costs, measured and not fixed here.** Of run 180's 555 cards for stores' sales, 72 have
other posts under them, 180 posts in all. Reading each against the card it is under, with the day it is named for
set aside:

| The post under the card is | Posts |
|---|---|
| the same sale | 11 |
| a sale whose name shares most of its other words (Best Buy's half-price appliance and phone deals) | 5 |
| a sale of something else, joined by the day's name (Gillette, Vitamix, Ninja, Yeti and Dyson under "GearWrench Black Friday Deals at Amazon"; 16 of Fanatics' sales under its storewide one) | 103 |
| a post with no discount stated, for something else ("Lowe's Black Friday Hand Tools Deals for From $15" under its appliance sale) | 61 |

So about 160 sales that are not the card they are under are listed only as "also posted" on it. The second kind
comes from the rule that an event's headline with no discount yields to a sale of the same store and day that
states one, which was made for "Amazon's Black Friday Sale Is Live". Changing either decides how many cards a store
shows in such a week, and that is the owner's call; the measure is here for it.

339 unit tests pass, one of them new.

### A store's sales told apart by what they are of (Nov 28)

The measure above led to the change (`sales.sale_said`, `sales.same_numbers`; DESIGN-online-stores.md 4.5): two
posts are the same sale when the store, the badge and the end day are the same, neither states a number the other
states differently, they are named for the same day, and what is left of their names is the same words. The day
is when, not what. The words that name an event and no goods ("sale", "event", "doorbusters", "promo code", "big",
"best of") are set aside too, by the list that already tells the whole store's sale from a brand's.

**On the day's sales before any merging** (4,031 posts read live on Nov 28, 00:16 UTC, without Hip2Save; 665 sales,
635 of them at stores), the rule as it was and the rule as it is:

| | As it was | As it is |
|---|---|---|
| Cards | 494 | 590 |
| Sales with a discount stated, under another sale's card | 115 | 19 |
| Posts with no discount stated, under a sale that states one | 49 | 51 |
| Subscriptions and tickets under another's card | 5 | 5 |

All 97 sales that are cards again were read against the card they had been under. 94 are sales of something else:
a brand's sale under another brand's (Yeti, Olight, Motorola and Apple's AirPods under "Gillette Black Friday
Deals" at Amazon), a category's under another's (boots, luggage, fine jewelry and cookware under "Black Friday
Outerwear Deals" at Kohl's), under the store's own sale for the day (15 of Fanatics'), or the same goods at
another offer (Kohl's outerwear doorbusters, up to 80% off where its outerwear sale says up to 60%). Three name
nearly the same goods and are two cards now: Home Depot's "Garage Storage and Shelving Deals" beside "Garage
Storage Deals", eBay's "Open-Box and Refurb Apple" beside "Refurb Apple", and adidas's "Men's Hats & Accessories
Deals" beside "Men's Accessories Deals". That is the cost of asking for the same words, and it errs toward
showing a sale twice, each card linked to its own post, and away from hiding one.

Of the 19 still under another card, 13 are the same sale posted again by the same source, name for name ("adidas
Terrex Black Friday Sale" twice, "Fanatics Black Friday Sale" twice). The other 6 differ only in words that name
no goods: lululemon's "Black Friday Event" under its "Black Friday Sale", Woot's "Best of Black Friday Deals"
under its "Black Friday Promo Code" (both an extra 30%), HSN's "Holiday Promo Code" under its "Coupon Code" (one
code, $20 off; the rule as it was kept these two apart), Walmart's "Black Friday Top 100 Toys Deals" under its
"Black Friday Toy Deals", and Fanatics' NHL and NBA doorbusters under its NHL and NBA sales. Under the rule as it
was, 10 of the 115 stated a number differently from the card they were under; now none does. The stores that gain
most, in sales shown: Amazon 61 to 82, Fanatics 5 to 20, Kohl's 7 to 22, eBay 23 to 33, Macy's 28 to 35.

**One sale from two sources.** The day's read had no Hip2Save, so this was checked on the six saved published
builds that have it (Nov 22 to 27): every post with a discount stated that the rule as it was had put under a
card from another source. There are eight such pairs. Four are one sale and stay one: Target's "Black Friday
Sale" from dealnews with Hip2Save's "Shop Target's Black Friday Deals NOW" (two wordings) and "Target's BIG Black
Friday Sale Is LIVE", and Wayfair's. Four are sales of something else and come apart: adidas's accessory sale
and its storewide one, and at Amazon ASUS with Belkin, Yeti with LEGO, Yeti with BIOptimizers. Asking for the very
same words, as this change first did, kept "BIG Black Friday Sale" apart from "Black Friday Sale" and would have
shown Target's sale twice; that is why event words are set aside. On the seven saved published builds, 32 merged
posts are the same sale by name, and none states a number differently from its card, so comparing the numbers
splits none of them. Not tested: pairs from two sources that the rule as it was kept apart, which need a
read with Hip2Save.

**Posts with no discount stated** ("... Deals for From $15") still give way to a sale of the same store and day
that states one, as designed (4.2). They now go under the store's own sale for that day when it has one, and of
the sales that name no goods under the plainest name: 37 moved there, as "Kohl's Black Friday Deals for
Everything under $10" from under "Black Friday Outerwear Deals" to under "Black Friday Sale", and 47 of the 51
are under the store's own sale. The other 4 are at stores with no sale of their own for the day that states a
discount (Macy's, Red Pocket). Whether such posts should be cards of their own is still the owner's to say.

**The checks.** The harness's duplicates check compares as the pipeline does, and it knows the wave before a day
from the day's own sale now. On the published list of run 180 it reports the two Prime Video pairs, which PR 10
fixed, and HSN's two $20 codes, which are one card now; no longer the early and day-of pairs at Foot Locker and
Target. On the new list it passes.

**Live, and on the page.** A full build read live on Nov 28 at 00:49 UTC, started by an assistant (140 of 157
feeds read; Hip2Save's 15 and the Fort Worth Zoo skipped, Ben's Bargains answered 403), gave 602 sales: 565
stores' sales at 102 stores, 21 subscriptions and 16 tickets, 12 of them from places' own pages, with 73 posts
under another card. The harness's duplicates check passes on it, and engine.js gives the same sales in the same
order as the server at six moments (601 down to 161). In a browser on the built site, searching by a store's
name: Kohl's 22 sales with both outerwear cards, Fanatics 20, Target 16; a card's details list the posts under
it; no page error, and nothing scrolls sideways at a phone's width.

**Left as it was.** Three pairs of cards are the same in everything but the end day: HP's "Black Friday Sale"
posted on Nov 23 with no end and again on Nov 27 ending Nov 29, Target's "Black Friday Sale" with no end beside
its "4-Day Black Friday Sale" ending Nov 29, and two Woot promo-code posts with different ends. A store's sales
with different end days were two sales before this change and still are; Target's 4-day sale shows now because
it is no longer under its toy deals.

341 unit tests pass; two are new.

### One sale posted with an end and without one (Nov 28)

The owner's call on the pairs left above: merge them. An end only one of two posts states is no difference when
the sale is named for a day, which bounds it, or when the two names are the same words; the card takes the stated
end (`sales.same_sale`; DESIGN-online-stores.md 4.5). With no day and other words they stay two: a store's
clearance goes on after its flash sale ends, though neither name names any goods. Two different stated ends are
still two sales.

**On the same 665 sales read before merging**, 590 cards become 588, and the two that go are the two pairs named:
HP's "Black Friday Sale" posted on Nov 23 with no end is under the Nov 27 post that ends Nov 29, and Target's
"4-Day Black Friday Sale" is under its "Black Friday Sale", which now ends Nov 29 as the 4-day post says.

**On the saved published builds** four pairs of cards would be one, and each reads as one sale: HP's, Nike's
"Black Friday Sale" from dealnews with no end and from Hip2Save ending Nov 28, Walmart's "Black Friday Toy Deals"
with its "Top 100 Toys Deals", and adidas's from dealnews with 9to5Toys' "Save this Black Friday" post. No pair in
any saved list is of the kind the rule keeps apart (no day, other words), so that part is tested by unit tests only.

**The checks.** The pair test is one function now, asked by the pipeline of the day's posts and by the harness's
duplicates check of a finished list, so the two cannot drift. On the published list of run 180 the check reports
four pairs (the two Prime Video pairs, HSN's codes, HP's sale); on the live build of 00:49 UTC, made before this
change, HP's and Target's; on the new list none.

**Live, and on the page.** A full build read live on Nov 28 at 05:30 UTC, started by an assistant (140 of 157
feeds read, as before), gave 587 sales: 550 stores' sales at 102 stores, 21 subscriptions and 16 tickets, with 72
posts under another card. The duplicates check passes on it, and engine.js gives the same sales in the same order
as the server at six moments. In a browser, Target shows one "Black Friday Sale" card, "Ends Sun", with the 4-day
post listed in its details, and HP one; no page error, and nothing scrolls sideways at a phone's width.

**Still two cards:** the same sale with two different ends stated, as Woot's two promo-code posts (Nov 27 and
Nov 29) and AliExpress's "Black Friday Sale" (Dec 3 and Dec 4).

341 unit tests pass. One that said a store's sale with an end and without is two now says it is one.

### One sale stated with two numbers (run 182, and Dec 7)

**What run 182 showed.** The scheduled build of Nov 28 at 14:23 UTC was the first with both merges above and the
first to read Hip2Save under them (all 157 feeds read): 633 sales, 598 of them stores' sales at 121 stores, 22
subscriptions and 13 tickets. The duplicates check passed on it, the 22 discounted posts under another card each
read as the same sale, and Target and HP had one "Black Friday Sale" card each. But 32 groups of a store's cards,
76 cards, said the same thing by name and were separate: 30 because their badges differed, 2 with one badge and
ends a day apart. Many of the 30 are different offers (Best Buy's "Black Friday Clearance" at up to 91%, its
"Doorbuster Deals" at up to 70%, its "Black Friday Sale" at up to 68%). Some are one sale stated two ways: Wayfair's
Black Friday Sale was "up to 91% off" on dealnews and "up to 80% off" on Hip2Save, Staples' "up to 60%" and "up to
50%", Kohl's "up to 70% off + extra 20% off" and "up to 70% off".

**The owner's call:** merge those, and show the bigger number.

**The rule** (`sales.same_sale`, `sales.dedupe`; DESIGN-online-stores.md 4.5). Posts that state the offer
differently are one sale when the store, the end day and the day they are named for are the same and their names
are the very same words, naming something. The post that states the bigger number leads the card and the others
are listed under it; the card is that one post's own statement, and its badge names the bigger number. Three
things keep cards apart: a name that differs by a word ("Clearance", "Doorbusters", "Top 100"), a flat percent in
one post that the other does not give, and a headline with no discount stated, which is placed as before.

**On run 182's published list**, merged again: 633 cards become 615. Seventeen cards take in 18 others, and each
was read:

| Card | Shows | Under it |
|---|---|---|
| Wayfair, Black Friday Sale | Up to 91% (dealnews), ends Dec 1 | Hip2Save's "up to 80% off" |
| Staples, Black Friday Sale | Up to 60% (Hip2Save), ends Nov 28 as dealnews says | dealnews' "up to 50% off" |
| Kohl's, Black Friday Sale | Up to 70%, "Up to 70% off + extra 20% off" (dealnews) | Hip2Save's "up to 70% off" |
| adidas, Black Friday Sale | Up to 60%, "Up to 60% off + extra 15% off" | the Nov 20 post, "up to 60% off" |
| Zappos, Black Friday Sale | Up to 70% (Hip2Save), code TAKE20 | dealnews' "up to 55% off + extra 20% off" |
| J.Crew, Black Friday Sale | Up to 95% (Hip2Save) | dealnews' "extra 40% off" |
| Under Armour, Black Friday Sale | Extra 50% | Hip2Save's earlier post, extra 40% |
| Best Buy, Black Friday PlayStation Deals | Up to 75%, ends Nov 28 | the Nov 19 post, "up to 60% off" |
| Dick's, Black Friday Deals | Up to 82%, ends Dec 5 | "Black Friday Sale", up to 80% |
| Macy's, LEGO Black Friday Deals | Up to 50% | the Nov 24 post, up to 40% |
| Macy's, Women's Clothing & Accessories | Up to 80% | the Nov 25 post, up to 73% |
| Woot, Black Friday Best Sellers | Up to 99% | up to 98% |
| Woot, Black Friday Week Deals | Up to 77% | up to 72% |
| REI, Past Season Holiday Deals | Up to 65% | the Nov 26 post, up to 40% |
| Home Depot, Black Friday Appliance Deals | Up to 45% | "up to 40% off", "up to $1,700 off" |
| Home Depot, Outdoor Power Equipment Deals | Up to 57% | "up to $350 off" |
| AliExpress, Black Friday Sale | Up to 90% + up to $180 off | "up to $76 off" |

Five of the 17 hold posts from two sources. Of the 32 groups, 20 are left, and the rule says why of each: in 14
every card's name differs by a word (Best Buy's four, lululemon's four, Walmart's three); in 3 two ends are stated
(AliExpress's Dec 3 and Dec 4, LEGO's Nov 29 and Nov 30, Home Depot's appliance post ending Nov 28 beside the one
ending Dec 2); in 3 one post gives a flat percent (J.Crew's "40% off" beside "up to 95%", Macy's "at least 70% off
1,200 items" beside "up to 80%", and Lowe's "Black Friday Deal: 50% off Energizer MAX batteries", one product's
deal read as a sale, beside its sale at up to 60%).

**On the 665 sales of Nov 28 read before merging** (no Hip2Save), 588 cards become 574: the same cards as above
where dealnews posted twice, and HP's "Black Friday Deals" at up to 68% under its sale at up to 73%, Lenovo's two
doorbuster posts, Lowe's appliance sale with and without its extra 25%. **On four earlier published lists**
(Nov 24 to 27) 9, 13, 8 and 12 cards go under another, and each reads as one sale: Academy's at up to 60% and 50%,
Nordstrom's at 75% and 60%, Walmart's at 88% and 80%, Samsung's "up to 36% off" with "up to $995 off", REI's three
posts at 82%, 65% and 40%. **On the list published now** (Dec 6, 23:29 UTC, 319 sales, Hip2Save among its
sources) nothing changes: its one group of same-named cards is Best Buy's Cyber Week sale, clearance and top 100,
three cards still.

**What the rule costs.** The bigger number can be the older post's. Of the 17 cards, in three the post that leads
is older than a post under it that gives a smaller percent: REI (65% on Nov 24, 40% on Nov 26), Staples (60% on
Nov 22, 50% the next day), Zappos (70% on Nov 20, "up to 55% + extra 20%" on Nov 27). Slomp cannot tell a sale
that shrank from two counts of one sale, and shows the bigger, as asked. A card can also carry a code from the
post under it: Zappos shows "Up to 70%" with dealnews' code TAKE20, which is for the extra 20%.

**A card and its lead post.** Each card's lead post is read again, and the card used to be dropped when that
page was gone or marked expired, whatever was listed under it. That was harmless while the posts under a card
said the same thing, and is not now: the older post leads when its number is bigger, and it is the first its
source expires. So the posts are merged again without the gone one, and the next post leads and is read in its
turn (`StoreSales._cards`). A unit test marks REI's Nov 24 post expired and gets the Nov 26 post's card, "Up to
40%", where the sale would have left the list.

**A rule tried and dropped.** Merging every same-named pair put The Jacket Maker's "up to 25% off + extra 12% off"
under its "34% off premium leather bags", and gave Lowe's sale the end date of a battery deal. A flat percent is
said of something, so one must be in both posts or in neither. Merging through the same branch also took in
headlines with no discount, which changed Kohl's badge with no second offer to show for it; those are left to the
rule that already places them.

**The checks.** The harness's duplicates check asks `sales.same_sale`, so it follows the rule: on run 182's list
as published the rule finds 19 pairs (Home Depot's three appliance posts are three), and on the list merged
again none. A card that takes another's lead or end
can then match a third card, so the merging repeats until a pass merges nothing; a unit test gives it three posts
in three orders and gets one card each time.

**On the page.** Run 182's list merged again, in a browser with its clock set to Nov 28, 15:00 UTC: Wayfair shows
one "Black Friday Sale" card, "Up to 91%", "Ends Tue", with Hip2Save listed under "Also posted"; Staples one, "Up
to 60%", "Ends today"; Kohl's one, badged "Up to 70%" with "Up to 70% off + extra 20% off" on the line beside it
and code TAKE20; Best Buy still shows its clearance, doorbusters and sale as three cards. No page error, and
nothing scrolls sideways at a phone's width. Kohl's other cards with an extra 20% are badged "Extra 20%" as
before: the badge changes only where two posts of one sale carried different badges.

**Live, on Dec 7.** A full build read live at 13:52 UTC, started by an assistant (140 of 157 feeds read: 16
turned away by robots.txt as before, Hip2Save's among them, and one HTTP 403), gave 219 sales: 208 stores' sales
at 80 stores, 4 subscriptions and 7 tickets, 5 of them from places' own pages, with 10 posts under another card.
Cyber Week is over, and none of the day's 224 sales is of the kind this rule merges: the rule as it stood and the
new one both give 214 cards from them. So the live build shows the rule does no harm on an ordinary day and
nothing more; what it merges is shown on the saved lists above. The duplicates check passes on the live list,
engine.js gives the same sales in the same order as the server at each of the moments checked, and the Sales tab
opens in a browser with no page error.

343 unit tests pass, two of them new: the merging on the real titles above, and the card that outlives its lead
post.

### "Today Only" posts shown for weeks (Dec 8)

**What the build of Dec 8 showed.** Run 201, the first scheduled build with the two-numbers rule (05:44 UTC, all 157
feeds read): 287 sales, the duplicates check passing, and two Hip2Save cards whose titles say "Today Only" ending
weeks later. "40% Off Super Mario Toys at Target – Today ONLY", posted Dec 6, was shown through Dec 24, and "Today
Only: Up to 80% Off Video Games + FREE Shipping for Prime Members", posted Nov 30, through Dec 12 and still on the
site eight days after its day. Both read the end from the body: Hip2Save's page of a store's deals of the day ends
with the store's own sale ("Through December 24th, ..."), and the body's date came before the title's "Today Only".
It also kept Target's OtterBox deal as two cards, dealnews' ending Dec 7 and Hip2Save's "Today Only" ending Dec 24.

**The owner's call:** fix it.

**The rule** (`sales.sale_dates`; DESIGN-online-stores.md 4.4). The title's one-day words ("Today Only", "Ends
Tonight", "Last Day", "Dec 7 only") come before any date in the body. Not one-day words about the shipping alone,
and not a name for a kind of deal or a sale ("Today-Only Deals", "One Day Sale"). A source's own end still comes
first. The harness's end check now also reads a headline's "Ends Tonight" and "Last Day", which the pipeline has
read for a month.

**On every saved published list** (Nov 21 to Dec 8), ten posts' titles say one day. Replayed with each card's title
and the words its end was read from:

| Title | Shown ending | Now |
|---|---|---|
| 40% Off Super Mario Toys at Target – Today ONLY (Dec 6) | Dec 24 | Dec 6 |
| Today Only: Up to 80% Off Video Games + FREE Shipping for Prime Members (Nov 30) | Dec 12 | Nov 30 |
| FREE Shipping on Any HSN Order + Extra $20 Off Coupon (Today Only!) (Nov 21) | Nov 30 | Nov 21 |
| Last Day to Save 40% Off Target Boots – Styles from $12! (Nov 21) | no end | Nov 21 |
| Up to 60% Off Under Armour Hoodies + Last Day for FREE Shipping (Nov 26) | Nov 29 | Nov 29 |
| five more that already ended on their day | their day | their day |

Target's OtterBox deal of Dec 7 ("Today Only: 40% Off OtterBox Tech & Accessories at Target") is on the same Hip2Save
page as the Super Mario toys, and now ends Dec 7 like dealnews' post of it, so the two are one card.

**What it costs.** A headline whose "Today Only" is one item's among several ("FREE Shipping on Any HSN Order + Extra
$20 Off Coupon (Today Only!)") ends the whole card that day, though part of it may run on: a card gone a day early,
rather than one shown after its deal ended.

344 unit tests pass, one of them new, built from the titles above.

## Austin by hand (Dec 14): every store first, then its deals

The owner asked for a search by hand of every deal on now, beyond general search engines, starting from the location
of every store in the area, compared with what Slomp shows, and the code changed where Slomp doesn't see what it
could. Austin, 25 miles, every industry (the city the README and the API examples use). The record is
`docs/verification/manual-08.json`, with all 631 findings.

**Every store first.** OpenStreetMap could not be read: overpass-api.de and Geofabrik reset every connection from
the session, and the overpass.kumi.systems mirror answered that its database is missing. AllThePlaces, which
collects the chains' own store locators, could: its map tiles read in ranges gave 33,473 places within 25 miles, of
them 4,715 shops, restaurants and venues of 527 chain brands. Slomp's own files know 216 of those brands. The 311 it
doesn't include Trader Joe's, Barnes & Noble, HomeGoods, Total Wine, Victoria's Secret, Natural Grocers, Tacodeli,
Via 313, Jiffy Lube, Great Clips, Discount Tire and Mattress Firm. Flipp lists 35 merchants with a weekly ad in ten
Austin-area ZIP codes, 33 of them in Austin's own.

**Then the deals.** Seven searches, by kind of business: grocery and big-box; retail chains; restaurant chains;
Austin's own restaurants and bars; entertainment; malls and local shops; and the chains Slomp doesn't know. They
read the businesses' own pages through search results, Austin's local outlets, Flipp's ads item by item, dealnews'
store pages and Slickdeals' threads. 631 findings: 440 deals (84 standing weekly deals, 74 coupons, 68 gift-card
bonuses, 55 holiday events, 52 promotions, 45 weekly ads, 33 sales, 29 card or membership offers) and 191 businesses
checked with none. 158 deals are verified by the business's own page or two dated sources. The session's 200 web
searches ran out midway, so three of the seven searches are thin, and no store's own site could be opened.

**What Slomp shows.** The published site was built on Dec 13 at 03:04 UTC. Run 209 of that evening reports a
successful deploy, and the site still serves run 208's files, so on Dec 14 Austin shows none of the 73 local shops'
own-website deals (each read Dec 11-12 and shown that day and the next) and no ad of Target, Walmart, Dollar General
or Michaels, whose new ads began Dec 13-14. A live run of the same search shows them (895 ad deals against 747).
Of the 158 verified deals, the business of 96 has some card on Slomp; about 14 of the 41 verified offers at those
businesses, gift cards and weekly ads aside, are the same offer.

**What Slomp could see and didn't, changed:**

- *Slickdeals' robots.txt disallows its search feeds* (`Disallow: /newsearch.php?*rss=*`), and its forum feeds
  redirect to one. Slomp checked robots.txt for web pages only and read 34 of them. It now checks every request and
  every redirect. Restaurant promotions read Slickdeals' restaurant and freebies category pages instead, which
  robots.txt allows, with each post from its thread's page. That page lists every restaurant deal, where the search
  for the word "restaurant" found only titles that said it: "12 Days of Denny's BOGO and other deals" never did.
  Live, restaurant promotions near Austin went from 7 to 12, among them Denny's 12 days, McDonald's $2 breakfast
  sandwich and free fries (in the app, through Dec 31), Carl's Jr.'s Twelve Days of Crave and Whataburger's free
  Patty Melt. Online deals and sales lose Slickdeals for now (19 of 112 online deals and 3 of 282 sales in run 208):
  read from a card, an online deal's marked-down price became its basis and filled 92 of 116 places, and that wants a
  build that compares prices to judge.
- *A restaurant chain written with a curly apostrophe, or a two-word name without one*, was no chain's ("Papa Johns
  Jack-o'-Lantern ... Pizza for $12"). Across 1,906 saved titles only that one changes.
- *A promotion's dates came from its whole post*, which can carry another offer's: Krispy Kreme's "$1 dozen (12/12
  only)" ran through Dec 18, the date of a second offer in the post. The title's dates now come first.

**Seen and not changed, with why:**

- *Austin's own happy hours and weekly specials*: about 40 at independent places from 2026 local roundups (Fish Shop,
  Güero's, Lenoir, Odd Duck, Bar Toti's). Slomp's regular deals are chains and places added by hand; a reader for
  maintained local roundups is what DESIGN-regular-deals.md 8 calls for, and none of those sites could be read here.
  Twenty at 13 places were added from their own websites on Dec 16 (below).
- *AMC's and Regal's Tuesday discounts* are in the registry but not shown: their pages answer bot checks and the
  dated articles standing in for them aged out. Alamo Drafthouse's $7 Tuesdays in Austin and the LBJ Library's
  half-price Tuesdays are not in it.
- *The store map* is OpenStreetMap's of Oct 5: IKEA Round Rock is not on it, so its Flipp ad shows as not on the
  map, nor Lowe's Market in Lago Vista. AllThePlaces could add the chains' own locators to `scripts/build_stores.py`.
- *A city's weekly ads are its own ZIP's*: Lowe's Market's ad reaches Pflugerville, Kyle, Georgetown and Bee Cave,
  not 78703. At 25 miles no other ad is lost this way today.
- *ALDI, JD's and Five Below* ads give prices and no savings, which Slomp leaves out by design.
- *No source in Slomp*: other chains' promotions (Urban Air's BOGO 50%, Natural Grocers' Holly Deals, Victoria's
  Secret, Hallmark), services (oil changes, haircuts, tires), and 311 chain brands at all.
- *Out of scope by design*: gift-card bonuses, card-linked and membership offers, mall-app and Groupon coupons, free
  events.

The network of this environment gained three hosts for the store list: overpass.kumi.systems, data.alltheplaces.xyz
and alltheplaces-data.openaddresses.io.

348 unit tests pass, five of them new.

### The first build with robots.txt on every request hung (run 211, Dec 15)

Run 211, the first scheduled build from the merge above, read the ads, the sales and the online deals as usual, then
went silent at 09:12 UTC on the shops' own sites, a two-minute step, until the workflow's three hours ran out and
cancelled it. Nothing was published; the site kept run 210's files of Dec 14.

The cause was the new redirect check. A request holds one of its host's places in Slomp's queue (two for most
hosts) while it is answered. When a shop's http address redirected to https, the check read the https site's
robots.txt through the same queue, and http and https are one host: two such requests held both places, and each
waited for a third. A unit test reproduces it (two requests redirected from http to https time out), and passes now
that a redirect's robots.txt is read straight from the client, outside the queue. 349 unit tests pass.

## Austin's own happy hours (Dec 16): from each place's own website

The owner asked for Austin's local happy hours on Slomp. The search by hand of Dec 14 had found about 40 at
independent places in local roundups; a search found the own website of 37 of them, and the environment's network
gained each site and the Census geocoder. The registry's rule holds (DESIGN-regular-deals.md 4.3): a place goes in
only when its own page states the offer with its days, and the entry's phrases are copied word for word from that
page, so every build reads them again and a place that drops its happy hour drops out. The roundups only pointed the
way; where one and the place's own page disagreed, the page won (June's All Day: 3-5 pm, not 4-6).

**Added: 20 entries at 13 places**, each confirmed by `slomp regulars` on Dec 16:

| Place | Days and hours | Offer |
|---|---|---|
| Bar Toti | every day, 5-6 pm | $5 off aperitivos and signature cocktails |
| Ēma (Domain Northside) | weekdays, 4-6 pm | $5 craft beer, $9 wine and mezze, at the bars |
| Swift's Attic | weekdays, 4-5:30 pm | snacks and cocktails from $6 |
| Nômadé Cocina | Sun, Tue-Thu, 4:30-6 pm; Tue; Wed | $5 margaritas; half-price tequila; half-price wine bottles |
| Odd Duck | Sun-Thu, 4:30-5:30 pm | 25% off selected food and wine bottles |
| Scholz Garten | weekdays, 3-5 pm | $5 appetizers |
| Lulu's | Tue-Fri, 4-7 pm | $2 off specialty cocktails |
| Jeffrey's | Mon all night; Sun | 25% off in the lounge; half-price wine bottles |
| June's All Day | weekdays, 3-5 pm; Mon from 5 pm | 25% off wine bottles; half-price sparkling wine |
| Joann's Fine Foods | Sun-Thu, 3-6 pm; Mon all night | $5 margaritas; $5 tacos |
| Güero's Taco Bar | Mon all day; Tue-Fri, 3-6 pm | the $5-and-under menu |
| Parkside | Sun-Fri, 5-6 pm; Wed | half off drinks and select food; half-price oysters and sparkling wine |
| Lucky Robot | weekdays, 4:30-6 pm | nigiri, maki and hot tastings from $6 |

The Census geocoder doesn't know 1201 S Lamar Blvd, so Odd Duck's pin uses the coordinates of 1203, next door.
Already in the registry: Uchi, Sour Duck Market, Kerbey Lane, Chuy's, Hopdoddy and Torchy's Hooky Hour.

**Left out: 24 places, with why.**

- *The own site gives no days, hours or prices for it* (9): Jupiter Supper Club (its pages disagree on the hours),
  Zilker Brewing, Drink at Fareground, High Road DelicaTexan, Fish Shop, Las Palomas, The Roosevelt Room, Vic & Al's,
  Suerte.
- *No happy hour on the own site* (9): Oria, Rosie's Wine Bar, B.D. Riley's, Lenoir, Kinda Tropical, Fonda San
  Miguel, LeRoy and Lewis, De Nada Cantina. Bar Hacienda moved and its new site has none.
- *Only in a PDF menu* (1): Este.
- *Bot checks* (2): Caroline, and La Condesa (below).
- *Not reachable from here* (2): South Austin Beer Garden and Ski Shores Café refused the connection.
- *Closed* (1): Side Eye Pie's South Congress trailer.

**La Condesa's page served a screen the bot-check detector didn't know.** Its reservations page, which roundups cite
for weekday half-price drinks at the bar, answered Slomp with HTTP 200 and "One moment, please... Please wait while
your request is being verified". The detector looked for other challenge wording, so the confirmer read the screen
as the page and reported the deal gone. The detector now knows this screen (a unit test fails without the change):
such a read counts as a bot check, which the confirmer treats as unread rather than as a page that dropped the deal.
La Condesa is left out, since Slomp doesn't get past bot checks.

The environment's network gained the 37 sites, with and without "www", and geocoding.geo.census.gov. The build on
GitHub's servers needs none of that. 350 unit tests pass, one of them new.

### The shops' own sites lost their map (run 212, Dec 16)

Run 212, the first build with the redirect fix, finished in 20 minutes, and read none of the shops' own sites: "the
map of shops could not be read (overpass-api.de: disallowed by robots.txt; overpass.kumi.systems: its answer could not
be read)". Run 210 had read 2,425 deals from 261 of them. overpass-api.de's robots.txt says `Disallow: /api/`, which
Slomp obeys on every request since Dec 14, and its usage policy discourages apps that only read the map. The mirror,
now Private.coffee's, answers every query with "No such file or directory /opt/osm/db//osm3s_osm_base": its database
is missing. VK's server, also on the OpenStreetMap wiki's list, disallows everything in robots.txt but its own pages,
and Geofabrik's disallows downloads of its extracts.

The map now comes from ovp.dresel.systems' North America server, listed on the wiki as free and without a key, four
queries at a time per address: its robots.txt allows everything, and its data was a day old. Slomp's query for every
Texas shop with a website took two minutes there and gave 2,381 sites, against 2,372 from overpass-api.de on Dec 14.
Private.coffee's stays second, for when it is back. The map is kept a week, so one query a week reaches the server.

The environment's network gained overpass.private.coffee, wiki.openstreetmap.org, maps.vk.com and ovp.dresel.systems
to check them. The owner asked on Dec 16 for pull requests to be merged without asking once the tests pass; the rule
is in `CLAUDE.md`.

### Runs 213 and 214 failed on a robots.txt that redirects (Dec 16)

The two builds after the map moved, runs 213 and 214, read the map again and failed while reading the shops' own sites,
with "RecursionError: maximum recursion depth exceeded" 161 redirect checks deep. Nothing was published; the site kept
run 212's files. A shop's robots.txt redirected to its home page. The redirect check (Dec 15) reads an unread site's
robots.txt to judge where a redirect goes; it judged the home page that the robots.txt read was sent to by reading
robots.txt again, which redirected again. Run 212 had no map, so no shop was read and this never came up.

A robots.txt read now carries a mark that its redirects keep (httpx carries a request's extensions to them), and the
redirect check lets marked requests through: RFC 9309 has a robots.txt's redirects followed. A unit test of a shop
whose robots.txt redirects to its home page hit the same RecursionError before the change and reads robots.txt once
after it. 351 unit tests pass.

## Dallas's and Houston's own happy hours (Dec 17): from each place's own website

The owner asked for Dallas's and Houston's local happy hours, as Austin's were added the day before. Two searches of
2026 local roundups (D Magazine, Dallas Observer, CultureMap, The Infatuation, PaperCity; Houstonia, Houston
Chronicle, Houston Public Media, CultureMap) listed 38 Dallas-area and 40 Houston places, and a third found the
websites the first two lacked. Two were left out before reading: Wooster's Garden closed in February, and Grand Prize
Bar has no site of its own. That left 76 own sites, and the environment's network gained them all. The rule is
Austin's (DESIGN-regular-deals.md 4.3): an entry goes in only when the place's own page states the offer with its
days, in phrases copied word for word, so every build reads it again.

**Added: 27 entries at 19 places**, each confirmed by Slomp's evidence check on Dec 17:

| Place | Days and hours | Offer |
|---|---|---|
| Harwood Arms (Harwood) | Mon-Thu 4-7 pm; Fri 11 am-7 pm | $7 bar bites |
| D.L. Mack's (West Village) | every day, 4-6 pm, bar and patio | $10 martinis and wine by the glass |
| The Libertine Bar (Lower Greenville) | Tue-Fri, 4-7 pm | $5 frozen margaritas, $6 cocktails, half-price house wine bottles |
| Hillside Tavern (Lakewood) | Wednesdays | every wine bottle a third off |
| Hudson House (Lakewood) | weekdays, 3-6 pm, bar | half-price martinis and wine by the glass, $3 oysters, $10 cheeseburgers |
| Oddfellows (Bishop Arts) | weekdays, 3-6 pm | $7 cocktails and appetizers |
| AM/FM (Design District) | Mondays all day; Tue-Fri 2-6:30 pm | $3 tacos, $6 smash burgers |
| Bit of Grub (Far North Dallas) | weekdays, 2:30-6:30 pm | a special each day, from $2 margaritas |
| The Reserve at The Highland | every day 4-7 pm; Mon; Tue; Wed | $4 off cocktails; half-price wine bottles; half-price steaks; half-price bubbly and rosé |
| The Mucky Duck Bar (Addison) | Mondays; Tuesdays | $8 burger meal; $3 tacos |
| Radici (Farmers Branch) | Tue-Fri, 5-6 pm | three courses for $30 |
| Ramen Tatsu-ya (3 Houston, 6 Austin restaurants) | weekdays, 3-5 pm | $5 munchies, $4 drinks |
| The Branch (Museum District) | Thu-Sun, 4-6 pm | $7 menu |
| Bori (Spring Branch, Montrose) | weekdays, 11 am-1:30 pm and 5-6 pm | $1-3 off dishes |
| Latuli (Memorial) | every day, 3-6 pm, bar | $2 oysters, $4 sliders, $10 pizza |
| Brennan's of Houston | weekdays, 2-6 pm | $8 cocktails |
| Feges BBQ (Spring Branch) | Tue-Sat 3-6 pm food, 3-7 pm drinks; Sunday drinks all day | $10 sandwiches; $5 frozen margaritas, half-price wine |
| Fielding's Wood Grill (The Woodlands) | every day, 3-6 pm | half-price craft cocktails |
| Yuma (Washington Ave) | Wednesdays from 4 pm | $25 steak night plate |

Ramen Tatsu-ya's happy-hour page is the brand's, without a location named, so the entry has every Texas restaurant its
own locations page lists. The Census geocoder matched 600 W Sam Houston Pkwy N to the south side of the beltway and
found no match for 19129 Preston Rd or 12990 Bee St, so those three pins use OpenStreetMap's buildings at the same
addresses. Bori's dish prices sit too far from its happy-hour heading for one passage, so its entry quotes the
nearest one, Korean dumplings at $11 instead of $13.

**Left out: 57 places, with why.**

- *The own site gives no days or no offer for it* (43). Dallas: Thomas Avenue Beverage Co., Bowen House and
  Parliament (prices without days), Las Palmas, Mercat Bistro, Columbian Country Club, HG Sply, Double D's, Frenchie
  and Cork & Pig (hours without an offer), Clifton Club and Claremont (menus whose prices are not marked as happy
  hour's), The Old Monk, Fortune House, Meridian, Double Wide, The Saint, Stock & Barrel, Casa Brasa, Thai Orchid,
  Even Coast, Cafe Gecko, Easy Slider. Houston: Little Bird, Concrete Rose, '93 Til, Hotel Saint Augustine's
  L'Apéro Lounge, Exilio, Haii Keii, Aroma, Better Luck Tomorrow, Bludorn, Winnie's, Tiny Champions, Navy Blue,
  Hamsa, Anvil, Eight Row Flint, State of Grace, Cafe Leonelli, the Original Ninfa's, Spice, Remi.
- *Only in a PDF* (1): Nuri Steakhouse.
- *Bot checks* (7): Chet's and Frankie's Downtown; Kira, Kirkwood, Atlantic Ocean, Mack Allen's, Hugo's.
- *Not readable from here* (5): DeEva Kitchen & Bar's certificate did not verify; Nobie's and Hungry's dropped the
  connection; By the Wayside and Eastbound redirect to addresses this environment's network doesn't allow.
- *A chain based outside Texas* (1): Marmo (Atlas Restaurant Group, also in Annapolis).

The environment's allowed hosts are capped at their current number (about 150): additions beyond it were refused
until the Austin sites left out on Dec 16, four map and wiki hosts no longer used, and the unused www or bare twin of
six confirmed Austin sites were removed. 351 unit tests pass.

## Fort Worth's, San Antonio's and El Paso's own happy hours (Dec 18): from each place's own website

The owner asked for the local happy hours of San Antonio, Fort Worth and El Paso, as for Austin, Dallas and Houston.
Three searches of 2026 local roundups (Fort Worth: PaperCity, CultureMap, Fort Worth Report, The Fort Worth Guide;
San Antonio: San Antonio Current, Express-News, CultureMap, The Infatuation; El Paso: El Paso Times, El Paso Inc.,
KTSM, Visit El Paso) listed 40, 33 and 33 places, each with its own website. The rule is the same
(DESIGN-regular-deals.md 4.3): an entry goes in only when the place's own page states the offer with its days, in
phrases copied word for word.

**Added: 45 entries at 26 places**, each confirmed by Slomp's evidence check on Dec 18:

| Place | Days and hours | Offer |
|---|---|---|
| Grace (Fort Worth) | every day, 4-6 pm | half-price bubbles by the glass |
| Buffalo Bros (Sundance Square) | weekdays 3-6 pm; Mon; Wed | $2.50 pints, 75-cent wings; half-price pizzas; 10 wings $8 |
| Thompson's Bookstore | Mon all day; Tue-Fri and Sun 3-8 pm; Wed | $7.50 cocktails and wine; 30% off whiskey |
| The Dirdie Birdie | weekdays, 3-6 pm | from $5 |
| Terra Mediterranean | weekdays, 4-6 pm | $12 lamb burger and fries |
| Birdie's Social Club | Tue-Fri, 3-7 pm | $4 beers, $5 wells, 20% off cocktails |
| Hudson House (Fort Worth) | weekdays, 3-6 pm, bar | half-price martinis and wine, $3 oysters |
| Le Margot | Mondays | half-price wine bottles |
| Meraki | Wed-Sat 4:30-5:30 pm; Fri-Sat 10-11 pm | half off food and drinks |
| LOT 12 Rooftop Bar | Wed all day; Thu 4-6 pm | $3 drafts and birria tacos; $3 beer, half-price ranch water |
| Sidesaddle Saloon (Stockyards) | weekdays, 3-6 pm | $3.50 beer, $8 ranch water |
| Jue Let (Pearl) | weekdays, 4-6 pm | $5 cocktails, wine, drafts, snacks |
| Best Quality Daughter | weekdays, 3-6 pm | half-price wine and house cocktails |
| Ladino | weekdays, 5-6:30 pm | $5 off cocktails and wine |
| Down on Grayson | weekdays, 3-6 pm | $5 frozens, half-price appetizers |
| Double Standard | every day, 11:30 am-6 pm | $1.50 oysters, $2 drafts |
| Pink Shark | every day, 3-8 pm | 99-cent oysters, $9 martini flights |
| River North Icehouse | Mon-Thu 4-7 pm, Fri 2-7 pm; Mon; Tue; Wed | $2 off cocktails; $1 wings; $1.50 tacos; $20 steak |
| Costa Pacifica Margarita Garden | Wednesdays | $1 oysters, $5 margaritas |
| Rosario's (Southtown) | Tue-Thu, 3-6 pm, main bar | $2 off cocktails and appetizers |
| Pharm Table | Thu and Sun, 5-7 pm | half-price wine bottles |
| Liberty Bar | Mon; Thu; Sat | half-price wine bottles; margaritas; mimosas |
| Angry Owl (El Paso) | Tue; Wed; Fri | 2 tacos $5; $7 nachos; $2 off margaritas |
| El Paso Biergarten | Mon; Wed | $3 Mexican beers; $1 wings |
| Cabo Joe's | Mon, Tue, Wed, Fri, Sat | $1 tacos, 5 wings $5, BOGO tacos, half-price burritos |
| Wing Kings (Trawood, Montwood) | Wednesdays | 10 wings $10 |

Little Red Wasp's only statement is a 2015 post whose prices differ from this year's roundups, so it is left out;
Grace's 2014 post matches them and stays. Ladino's hours are in its page's heading, too far from the offer for one
passage, so its entry quotes the offer and "every week day". The Census geocoder put 611 S Presa St on North Presa
until given the ZIP. It knows neither 2422 N Loop 1604 W (Muck & Fuss) nor 12880 Eastlake Blvd (Wing Kings in
Horizon City), and neither does OpenStreetMap, so Muck & Fuss is left out and Wing Kings has two of its three
locations.

**Left out: 80 places, with why.**

- *The own site gives no days or no offer for it* (56). Fort Worth: Annex, Buonissimo (prices without days), 61
  Osteria, Acre Distilling, Curfew, Salsa Limón, Waters, The Bearded Lady, Walloon's, Maggie's R&R, Dos Mares,
  Little Tavern, Tokyo Cafe, The Mont, Gemelle, Crystal Springs Hideaway, Quince, HG Sply, Pacific Table (a PDF),
  Maria's, Oishii, Provender Hall (prices without hours), Dal Pocha, Cafe Americana. San Antonio: Hanzo (hours
  without prices), Barbaro, Southerleigh, Mezquite, Boiler House, Anacacho, Oro, Merci Jones, Haute South, Katerina,
  The Hoppy Monk (a PDF), Vino Grotta, The Dodging Duck, Cape Bottle Room. El Paso: Unbranded, Taft-Díaz, Oak &
  Antler, The Garrison, Tibor's, The Tiki Room, The District, L&J Cafe, Bye Bye Dear, King's X (hours without an
  offer), Game Day, Union Draft House, Brew Sports Pub (prices without days), Gomez, Yvonne's, Soggy Peso, Well Made,
  Thirty 5ive.
- *Bot checks* (6): Wabi House; Bistr09; Park Tavern, Mesa Street Grill, 787, NEEP Collective.
- *robots.txt turns away AI assistants* (1): Ácenar.
- *Not readable from here* (15). Fort Worth: Clay Pigeon's happy-hour page is gone, Blackland Distillery and Piranha
  Killer Sushi did not answer. San Antonio: La Gloria, Dorrego's and Tokyo Cowboy redirect to other sites, the Hyatt
  answered "too many requests" for Q Kitchen, Paradise Unknown dropped the connection. El Paso: The Reagan and The
  Hoppy Monk's menu are gone (404), Proof & Press's certificate did not verify, Craft and Social, Whiskey Dick's,
  Chiquita's and Hope and Anchor could not be reached.
- *Older than this year's roundups* (1): Little Red Wasp.
- *No place on the map* (1): Muck & Fuss.

The environment's allowed hosts stay capped at about 150, so each city's sites were swapped in for the previous
city's unused ones before reading. 351 unit tests pass.

## Corpus Christi's own happy hours (Dec 18): from each place's own website

The owner asked for Corpus Christi's local happy hours. A search of 2026 local roundups (Visit Corpus Christi, The
Bend Magazine's happy-hour list and Local's List, Downtown Corpus Christi's listings; the Caller-Times turns away AI
crawlers, and no 2026 TV station list turned up) gave 25 places with a website of their own; a dozen more had none.
The rule is the same (DESIGN-regular-deals.md 4.3).

**Added: 5 entries at 3 places**, each confirmed by Slomp's evidence check on Dec 18:

| Place | Days and hours | Offer |
|---|---|---|
| Water Street Oyster Bar (Downtown) | every day, 3-6 pm | $5 drafts, half-price sushi rolls, oysters and white wine |
| HT Seafood Company (Padre Island) | Mondays; Wednesdays | $1 Gulf oysters; $12 crab legs |
| Rockit's Whiskey Bar & Saloon (Downtown) | Tue-Fri 4-7 pm; Wed and Thu | $2 beer, wells and wine; $3 whiskey and vodka |

The Census geocoder doesn't know 14254 S Padre Island Dr; OpenStreetMap has the building under Scuttlebutt's, which
HT Seafood replaced, and the pin uses it.

**Left out: 22 places, with why.**

- *The own site gives no days or no offer for it* (13): Brewster Street Icehouse (hours without an offer),
  Executive Surf Club, Doc's, Pier 99, Padre Island Burger Co., BKK Thai, Tannins, The Exchange, Bar Under the Sun,
  Katz 21, Dokyo Dauntaun, Ridley's, Lazy Beach. HT Seafood's weekday happy hour is likewise hours without an
  offer, so only its two day specials are in.
- *robots.txt turns away AI assistants* (4): The Post at Lamar Park, Nueces Brewing, Harrison's Landing and The
  Mariner.
- *Bot check* (1): Caller & Critic, on the Omni's site.
- *Not readable from here* (4): House of Rock's happy-hour page is gone (410), Gallery 41 redirects to another
  address, Snoopy's Pier and El Camino (Water Street Market's site) did not answer.

The environment's allowed hosts took Corpus Christi's 24 sites in place of El Paso's unused ones. 351 unit tests pass.

## Arlington's own happy hours (Dec 18): from each place's own website

The owner asked for Arlington's local happy hours. A search of 2026 local listings (Visit Arlington's happy-hour post,
Downtown Arlington's guides, Dallas Observer, CultureMap and The Infatuation, with Grand Prairie, Mansfield and
Pantego next door) gave 30 places with a website of their own, after the two Arlington places the Fort Worth pass had
read. The rule is the same (DESIGN-regular-deals.md 4.3).

**Added: 14 entries at 8 places**, each confirmed by Slomp's evidence check on Dec 18:

| Place | Days and hours | Offer |
|---|---|---|
| 4 Kahunas Tiki Lounge (Downtown) | Mon-Thu, 4-7 pm | $10 tiki cocktails |
| The Social House | Mon lunch; Tue; Thu | $4 mimosas; $5 Tito's; $3 drafts, $6 margaritas |
| Rodeo & Rye (Downtown) | weekdays, 1-6 pm | $8 cocktails, $2 featured pints, $4 wells |
| Mercado Juarez (Arlington and Fort Worth) | weekdays, 3-6 pm | $1.50 off margaritas, beer and wine |
| The Vandy (Caravan Court) | Mon-Thu, 5-7 pm, bar | $2 oysters, $2 off beer and wine |
| Cane Rosso | weekdays, 3-6 pm, dine-in | $10 Margherita pizza, $4 beers, $6 wine |
| Grease Monkey (Downtown) | Wed; Fri; weekday lunch 11 am-4 pm | $1 off whiskey; $4 shots; $7.50 burger and fries |
| Fat Daddy's (Mansfield) | Mon-Thu 3-7 pm, Fri 11 am-7 pm, Sat-Sun 11 am-3 pm | $3.75 wells and drafts, $4 margaritas |

Mercado Juarez's happy-hour page is the brand's, so the entry has both cafés its own page lists. The Social House's
$10 Wednesday cheeseburgers are left out: its calendar names the day only by its date, which a weekly read can't
match.

**Left out: 22 places, with why.**

- *The own site gives no days or no offer for it* (11): The Tipsy Oak, Big Ez, Rangers Republic, Troy's, Cooper's
  and Poured (hours without an offer), Hearsay, Mavericks, Mama Cuca's, ilusión, Mariano's Hacienda.
- *robots.txt turns away AI assistants* (2): Rodeo Goat, 1851 Club.
- *Not readable from here* (7): J. Gilligan's and El Arroyo did not answer, Maria Cuca's and Blue Goose dropped the
  connection, Shakertins, El Primo's and FireHouse Gastro Park redirect to other addresses. Read again on Dec 20, at
  the owner's request: J. Gilligan's now answers with a bot check; El Arroyo's address cannot be reached at all;
  Maria Cuca's and Blue Goose answer a bare "Slomp/1.0" but hang up on Slomp's usual user agent, a refusal Slomp
  does not get around; Shakertins' address now redirects to an unrelated coffee shop; FireHouse Gastro Park moved to
  fhgp.info, which shows no happy hour; and El Primo's moved to primosmansfield.com, which states a daily 2-6 pm
  happy hour with drafts from $4.50, but neither the Census geocoder nor OpenStreetMap knows its address (2300
  Matlock Rd, Mansfield), so it has no place on the map. None could be added. Read a third time on Dec 24, at the
  owner's request, and still none could be added: J. Gilligan's security certificate now fails verification; El
  Arroyo's address still cannot be reached (the proxy's connection fails, 502); Maria Cuca's and Blue Goose still hang
  up on Slomp's user agent; Shakertins still redirects to the coffee shop; FireHouse Gastro Park's fhgp.info now
  disallows the whole site to every agent in its robots.txt. El Primo's drink menu still states a daily 2-6 pm happy
  hour, drafts $4.50 and $5.50 ("$4.50/HH"), and the place is still off the map. The Census geocoder knows no 2300
  Matlock Rd, but it does match "2300 FM 157". OpenStreetMap shows Matlock Road carries no route number and runs about
  2.5 km east of that point, so the match would be a different road. OpenStreetMap maps the neighbors, CVS at 2200
  Matlock and Dunkin' at 2950, but not El Primo's or its shopping center, and a point guessed between them is not a
  place.
- *No place on the map* (1): The Finch in Grand Prairie (neither the Census geocoder nor OpenStreetMap knows 2955 S
  State Hwy 161).
- *A site not kept up* (1): Mr. B's Burger Pub's $3.25 drafts are on a page about four years old that no 2026 source
  repeats.

The environment's allowed hosts took Arlington's 29 sites in place of Corpus Christi's unused ones and five no longer
needed. 351 unit tests pass.

### Run 217 lost half the shops' deals to Shopify's "too many requests" (Dec 18)

Run 217 published the new happy hours (286 regular deals, up 45) and read about half as many shop sites as the runs
before it: 178 Shopify shops against 382, 133 sites with 1,169 deals against 260 with 2,422. The code that reads them
had not changed; "the products could not be read" went from 114 shops to 318. Read from here the same morning, one of
those shops answered HTTP 429, "too many requests", even for its robots.txt. Shopify limits how much one address may
ask of all its shops together, and a build reads 24 shops at once from one GitHub machine. Each shop it turned away
was remembered as a closed listing and left alone for a week.

Now a 429 is not remembered against the shop. After three in one build, the platform's other shops keep their last
deals and wait for the next build instead of being turned away one by one. A shop already remembered with a 429 is
due again at once, so the ~200 of run 217 come back at the next build, and a shop whose server fails (5xx, no answer)
is looked at again in three days rather than seven. The build log now keeps an HTTP status in its summary of shops
not read, so the next such drop says what it was. Three unit tests; 354 pass.

### Run 218: the shops came back to be looked at, and their home pages were turned away too (Dec 18)

Run 218 published Corpus Christi's and Arlington's happy hours (305 regular deals, up 19) and still read 178 Shopify
shops. Its log, which now keeps the HTTP status, said why: "the site could not be read (HTTP 429) 217". The fix above
made run 217's shops due again, but their records had lost the platform, so each was looked at from its home page
first, and Shopify answered those with 429 as well; the home-page read still remembered a 429 for three days.

Now a home page's 429 is not remembered either, and counts toward the same limit: after three in a build, shops not
yet known wait for the next build like the platform's known shops. And Shopify's shops are read four at a time, not
24, so a build asks less of Shopify at once. Two more unit tests; 356 pass.

### Run 219: Shopify still refused the shops' home pages, so they are read from their listings (Dec 21)

Run 219 (Dec 18) read the 178 Shopify shops Slomp still knew normally, through their product listings, and was turned
away by the first home pages it asked for: "the site could not be read (HTTP 429) 4", then 273 shops waited, nothing
held against them. About 200 shops had lost their "runs on Shopify" record in runs 217 and 218, and a home-page read
is how Slomp learns the platform, so they could not come back while Shopify refused those pages to the build.

A site remembered with a 429 is now read as the Shopify shop it was, straight from its product listing, and kept as
a Shopify shop again when the listing answers. If no Shopify listing answers, it is looked at from its home page as
before, and nothing is held against it. Two unit tests; 358 pass.

## Target's cheaper Beats deal never reached Slomp (Dec 21)

Searched for Beats, Slomp showed Best Buy's weekly-ad price for the Beats Solo 4, $99.99 (reg. $199.99). Target had
sold the same headphones for $89.99 since Dec 15 (its own product page, and DealCatcher's post that day). Three things
kept it out, each enough on its own:

- **No Target ad.** Flipp has no Target flyer for Austin: 37 flyers at 78701, Best Buy's among them, none Target's,
  and the published `data/ads/index.json` has none. Best Buy's ad is where the $99.99 came from.
- **The one source that posted it rolled past it in hours.** Slomp read DealCatcher only through its feed, which holds
  its 50 newest posts. On Dec 21 those spanned 5.9 hours and all 50 were Amazon's. There is no second page
  (`?page=2` gives the same 50) and no feed per store or category (`/rss/target`, `/rss/electronics`: 404). The
  dealnews and Hip2Save posts about Beats that week were Walmart's and Best Buy's.
- **Too old once missed.** An online post older than 72 hours is dropped unless it states a later end; the Target
  post was 5.8 days old.

DealCatcher's page for a store (`/coupons/target`) lists that store's deals for weeks, newest and best first. The
page as served carries a schema.org catalog of its first 30 offers: each one's name, price, store, category, when it
was posted, and its end when one is stated. It also has a card per deal with the post's link (the same link the feed
gives) and the price it is marked down from. The rest load in the browser and are not read. Its robots.txt allows
everything but `/out/` and names no AI assistant. Slomp's own client reads the pages with no bot check; the sitemap
gave curl's default agent a Cloudflare check and Slomp's agent the file.

Slomp now reads eight stores' pages there: Target, Walmart, Kohl's, Macy's, Lowe's, Walgreens, Newegg and Wayfair.
Best Buy, Costco and Sam's Club have no page there (404 or 410). The pages' coupons and store-wide sales carry no
price and are left out, as are deals marked out of stock or expired.

**How long a listed deal is shown.** The pages keep deals for weeks: Lowe's oldest was 78 days old and Wayfair's 77.
Of the 204 products on the eight pages, 122 had been posted within seven days. A deal the store's page lists is now
shown for a week after it was posted, like a store's sale with no stated end (`sales.UNDATED_DAYS`); a stated end
still decides when there is one. The Beats deal, posted Dec 15 at 13:28 UTC, is shown through Dec 22.

**Industry.** The category in a post's link ("household", "occasions") seldom says one. The catalog's own category
("Tools & Home", "Kitchen & Appliances", "Toys & Hobbies") does, and it now decides first. A Bosch screw gun had gone
to Tech by its title and a Disney toaster to Tech; both now go to Home. Six of DealCatcher's categories the keyword
rules misread or don't know have a small table: "Men's Care" read as apparel, but it is razors and body wash.

**Live, Dec 21.** `slomp online -q beats` now gives "55.0% $89.99 at Target · Beats Solo 4 Bluetooth Wireless On-Ear
Headphones, vs $199.99 (the store's own regular price) · DealCatcher". All twelve online industries, read here
without the other-site checks (Amazon and Newegg aren't reachable from this session), hold 140 deals. 93 of them come
from the store pages: Walmart 28, Macy's 15, Kohl's 14, Target 13, Walgreens 10, Lowe's 7, Wayfair 4, Newegg 2. No
store has more than five in an industry. The last published build had 9 in Tech; this run has 16. Store sales are
unchanged at 154, none from the pages.

Not yet seen is whether GitHub's build machine is served the same pages. A comment in `online.py` says DealCatcher's
post pages were behind a bot wall there, which is why its posts are not rechecked. A bot check on a store page shows
in the build log as that page's error and leaves every other source standing. Six unit tests; 364 pass.

### Run 229, the first build with the store pages (Dec 21)

Run 229 (f3af3ed, 27 minutes) read all eight of DealCatcher's store pages from GitHub's machine: "dealcatcher-page
204 from 8", no bot check, the same 204 deals read here. The published Tech list holds Target's $89.99 Beats Solo 4
third, 55% off its $199.99. The online lists went from 89 deals in run 228 to 169: Tech 9 to 15, Fashion 12 to 26,
Home 19 to 40, Toys 10 to 22, Grocery 10 to 21. 71 listed deals were left out as posted over a week before.

Shopify has not come back. Runs 227, 228 and 229 all know 129 Shopify shops and show 105 sites with 908 deals. Run 229
read 163 sites, far under its 600, and left 409 never-read sites "for a later build". That happens only once Shopify has
answered "too many requests" three times in a build: from then on the build asks Shopify nothing more. The 93 sites
remembered with a 429 since runs 217 and 218 still carry that note. They are last in line, behind the sites never
read, so the listing reads of run 219's fix never got their turn. Shopify refuses GitHub's build machine within its
first few reads, so the ~200 shops lost in runs 217 and 218 can't be learned again while it does. Pacing Shopify after
a 429 (waiting as asked, then one shop at a time) might get through; it would cost build time and is not tried yet.

### Shopify asked again after a pause, one shop at a time (Dec 24)

Until now, three 429s from Shopify ended its reads for the build (`SLOW_AFTER`). Run 229 reached three within its
first few reads, and every build since run 217 had done the same: the sites never read and the shops remembered with
a 429 waited each time, and Shopify stayed at 129 shops. The owner chose to try pacing.

A 429 now pauses every request that may reach Shopify for a minute. That covers its shops' product listings and the
home pages of sites whose platform isn't known yet; Shopify is the platform that limits by address. After the pause
the requests go one at a time, 2 seconds apart. Each further 429 doubles the pause (1, 2, 4 minutes). The 429s of
requests already under way when a pause began count once, with the one that began it. After four in a row, or 25
minutes after the first, the build asks Shopify no more and the rest wait for the next build, as before. An answer in
between starts the count again. A 429 is still held against no shop. WooCommerce sites answer for themselves and are
not paced; three 429s from them still end their reads in a build.

The build log now says how it went: how many 429s, how long the pauses were, how many of the requests made one at a
time were answered, and whether the build stopped asking. Pacing can add up to about 25 minutes to a build (run 229
took 27). Whether Shopify lets a paced build through can only be seen in the next build, since Shopify's shops are not
reachable from this session. Two new unit tests and two rewritten; 366 pass.

### Run 237, the first paced build: every shop read, none waiting (Dec 24)

The shops had begun to come back before pacing. From run 231 (Dec 22), Shopify answered most of what it had refused,
and the listing reads of run 219's fix brought the lost shops back a batch at a time. Every build still stopped after
its third 429 ("the products could not be read (HTTP 429) 3" in each), so each one left some for later:

| Run | Date | Shopify shops | Sites with deals | Deals | Waiting for a later build |
|---|---|---|---|---|---|
| 229 | Dec 21 | 129 | 105 | 908 | 409 |
| 231 | Dec 22 | 244 | 173 | 1,503 | 70 |
| 233 | Dec 23 | 292 | 197 | 1,738 | 152 |
| 235 | Dec 23 | 367 | 246 | 2,242 | 53 |
| 236 | Dec 24 | 385 | 261 | 2,355 | 23 |
| **237** | Dec 24 | **400** | **270** | **2,461** | **0** |

Run 237 (efb3560) is the first build with pacing. Its log: "Shopify asked this build to slow down 3 times: 1 min of
pauses, then 29 of 29 requests answered one at a time; it was asked to the end". The three 429s came from requests
under way together and counted as one pause. After it, Shopify answered every request, and no site was left for a
later build. The three refused shops kept the deals they had, which stand until they lapse. The whole build took 15
minutes (run 229: 27), the shop sites 216 seconds. So run 229's conclusion, that the lost shops couldn't come back
while Shopify refused the build machine, held for only a day.

## Plano's own happy hours (Dec 25): from each place's own website

The owner asked for Plano's local happy hours. Visit Plano's happy-hour guides, Local Profile, CultureMap's 2026
"where to drink" lists, Community Impact's Plano pages and OpenTable's Plano list gave 30 places, leaving out
national chains (Earls, North Italia, Seasons 52, Bulla, Tommy Bahama, Ford's Garage, Truluck's, Twin Peaks) and a
hotel bar on Marriott's site. The rule is the same as for the other cities (DESIGN-regular-deals.md 4.3).

**Added: 3 entries at 3 places**, each confirmed by Slomp's evidence check on Dec 25:

| Place | Days and hours | Offer |
|---|---|---|
| The Holy Grail Pub | every day, 3-6 pm | $5 select drafts, $4 house drinks, $5 house wine, $7 small plates |
| Taverna Rossa (Plano, and Southlake) | weekdays, 2-6 pm | $6 house liquor, $2 off Union Bear drafts and wine, $3 off signature cocktails, bites from $7 |
| Bavarian Grill | Tue-Fri, 4-7 pm, beer garden and bar | "Stein Hour": Bavarian snacks from $3.95, each with a German beer or a glass of wine |

Taverna Rossa's happy-hour page is the brand's, so the entry has both restaurants; its "late night happy hour every
night after 9pm" is left out, since no offer is stated for it. The Holy Grail Pub's page is titled "Happy Hour
Saturdays and Sundays", but its text says every day, 3-6 p.m., which is what the entry follows. Bavarian Grill's site
answered a burst of reads from here with a bot check, and the page again after a four-minute pause; a build reads it
once every few hours. Its days and its prices sit just over 500 characters apart, so the entry checks the page in
two passages. Bavarian Grill has moved to 3425 Premier Dr; older lists give 221 W Parker Rd.

**Left out: 27 places, with why.**

- *The own site gives no days, hours or offer* (10): Haywire (happy hour only as a use of its event rooms), Whiskey
  Cake, Union Bear (named only in the page's description), Suburban Yacht Club ("our daily Happy Hour", no hours or
  prices), Urban Crust, Urban Rio, Odd Muse, Twisted Root, Hanakin, and The Fillmore Pub (its happy-hour page shows
  nothing without a browser).
- *robots.txt turns away AI assistants* (2): Peppersmash, Pinstack.
- *A bot check* (3): Victory Tap, Lockhart Smokehouse, Kenny's Burger Joint.
- *A security certificate that can't be verified* (2): Legacy Hall, and Smoke (HTTP 526).
- *Not reachable from here* (2): Mexican Sugar and Vickery Park (the proxy's connection fails, 502).
- *No website of its own found* (5): Señor Locos, Big Mike's, DeEva Kitchen & Bar, Alexander's Mex Cuisine, and
  Mexican Bar Company (mexicanbarcompany.com is an empty landing page).
- *Closed or not in Plano* (3): Hub Streat and Flamant have closed (Aguasal's pop-up at Flamant ran two months
  from August); Ida Claire is in Addison.

The environment's allowed hosts took the Plano sites in place of Arlington's, read on Dec 18 and 24. 366 unit tests
pass.

## Searching outward from a city's center (Dec 26): research, nothing changed

The owner asked for a deep search of every method to find deals by starting at a city's center and working outwards.
The report is `docs/RESEARCH-outward-search.md`. The notes behind it are in `docs/research/outward-search/`: what
was measured, each researcher's findings, and how far each fact can be trusted (most outside prices and terms are
what a search engine quoted from the official page, because the session's network could not open those pages).
Nothing in Slomp was changed. What the measurements of Dec 25 and 26 found in Slomp as it stands:

- **Two cities' centers are not where the city is.** Corpus Christi's Census point is in the bay, and Galveston's is
  at the island's thinly built west end. Neither has a mapped store within 5 miles; they have 24 and 5 within 10.
  Corpus Christi's weekly ads are read at Port Aransas's ZIP (78373). No other city of 20,000 or more has fewer than
  5 mapped places within 5 miles of its point.
- **Walking ZIP by ZIP adds no merchant.** Flipp was asked at 85 ZIP codes within 60 miles of Austin. The center's
  ZIP has 19 of the 20 merchants found within 25 miles, and the twentieth (Ollie's Bargain Outlet) has no store
  nearer than New Braunfels, 47 miles out. The other ZIP codes carry the same merchants' ads in other versions, which
  are 84 to 100% the same items at the same prices. The anchors hold.
- **The map undercounts a fast-growing chain.** Slomp's map has 19 Ollie's stores in Texas and the chain's own list
  has 61 (AllThePlaces, run of Dec 19). OpenStreetMap itself has 19 to 21 today,
  depending on how the name is matched, so rebuilding the map would not close it.
- **Places' own sites, drawn at random.** 30 independent bars, cafes and restaurants within 2 miles of downtown
  Austin were read on their own sites. 6 state a standing deal with its days and its offer, 5 of them new to the
  registry; 3 give days without the offer; 10 have nothing of the kind; 10 could not be read; 1 turns AI assistants
  away.
- **robots.txt rules with `*` or `$` are not honored by the build's Python.** Python 3.12, which the build runs,
  ignores them, and Python 3.13 honors them. On the live robots.txt of the 8 main sources and 5 of the sampled
  sites, both versions give the same answer for all 28 kinds of address Slomp requests, so no request is known to be
  wrong. The shop sites were not checked. Not fixed here.

The environment's allowed hosts gained the 30 sampled sites and 9 addresses they redirect to. 366 unit tests pass.

## Where three cities' searches start, and robots.txt rules read the same on every Python (Dec 26)

The owner chose the first two steps of the build order in `docs/RESEARCH-outward-search.md`.

### Where a search starts

A city's search started at its Census internal point, the middle of its limits. Corpus Christi's is in Corpus Christi
Bay and Galveston's at the island's west end, with no mapped store within 5 miles of either. The rule is now general
(DESIGN.md 4.1, `scripts/build_texas_cities.py`): when fewer than 5 mapped places lie within 5 miles of the point, and
the map has a place inside the city's limits, more than 5 miles off, with at least ten times as many around it, the
search starts there and that spot's ZIP code is the city's. The Census geocoder says whether a spot is inside the city.

`--recenter` ran on the list as it stood. 566 cities have fewer than 5 mapped places within 5 miles of their point.
For 98 of them no spot within 30 miles is any better. The geocoder was asked the area of the other 468, and then
about 55 spots in the cities whose limits reach far enough: 523 questions through Slomp's reader, one a second. Three
cities moved, and the other 1,253 rows of `texas_cities.json` are unchanged:

| City | People | Moved | ZIP code | Mapped places within 5 / 10 / 25 mi, before | After |
|---|---|---|---|---|---|
| Corpus Christi | 317,247 | 13.5 mi | 78373 (Port Aransas) → 78415 | 0 / 24 / 294 | 196 / 216 / 323 |
| Galveston | 53,636 | 9.6 mi | 77554 → 77551 | 0 / 5 / 222 | 59 / 59 / 243 |
| Port Isabel | 5,302 | 5.1 mi | 78578, as before | 0 / 23 / 193 | 23 / 23 / 138 |

- **Port Isabel was found by the rule**, not by the research, which had looked at cities of 20,000 or more. Its point
  is 5 miles west of the town. Its 25-mile count falls because the edge of Brownsville is more than 25 miles from the
  town itself.
- **The other 563 stayed**: towns whose limits end before 5 miles, so nothing was asked about them beyond their area,
  and towns with nothing better inside their limits. Hitchcock's point has no mapped place within 5 miles, and every
  busier spot its limits could reach is in League City, Webster, Nassau Bay or Houston. Monahans has none within reach.
- **The ad lists hardly change, which stores are in range does.** Flipp, read on Dec 26: Corpus Christi has 22 ads
  from 14 merchants at 78373 and 23 from 15 at 78415 (Sprouts is new); Galveston 26 from 17 at 77554 and 27 from the
  same 17 at 77551. But an ad shows only when the merchant has a mapped store within the radius. At 10 miles that was 4
  of Corpus Christi's 14 merchants and is now 11 of 15; in Galveston 2 of 17, now 8 of 17. At 25 miles: Corpus Christi
  10, now 12; Galveston 15, now 14 (one merchant's nearest store is on the mainland, over 25 miles from the city).
- **Anchors: 302, were 303.** Around Corpus Christi the fill-in anchors changed (Sinton and Lake City in; Robstown,
  Taft and Mathis out), and 16 cities have a different nearest anchor. Portland (20,833 people) now shows Corpus
  Christi's ads, not Taft's.
- A second run gave the same file in 6 seconds, from the answers the reader remembered.
- **Not run here: the full build.** It downloads the Census files from www2.census.gov, which this environment cannot
  reach. There the area comes from the Gazetteer file, not from the geocoder; if the file has no area column, the
  geocoder is asked as it was here.

### robots.txt

- **What was wrong.** Slomp left the matching of robots.txt rules to Python's own parser, and that parser differs by
  version. On Python 3.12, which the scheduled build runs, `*` and `$` are plain characters, the first rule that
  matches decides (not the most specific), and only the first group that names the reader counts. Python 3.13 changed
  all three, and the tests ran on 3.13.
- **How it showed.** The test written on Dec 14 for Slickdeals' rule (`Disallow: /newsearch.php?*rss=*`) fails on 3.12:
  1 failed, 365 passed. The build did not honor the rule the test said it honored. No request went wrong through this,
  because the feeds that rule covers were dropped from the plan the same day.
- **The fix.** `slomp/robots.py` matches the rules as RFC 9309 gives them, and `slomp/http.py` uses it for every check,
  redirects included. Which groups name a reader is decided as before, so a site that named an AI assistant's agent
  still does.
- **Against real files.** 92 different robots.txt files (the 8 main sources, and the restaurant and shop sites read
  during the research), 48,160 decisions:
  - 40 differ from Python 3.13's parser, all in Slickdeals' file. 3.13 ranks a rule with `*` by how much of the address
    it matched, not by the rule's length, and does not match a `=` in a rule that has no `?`. RFC 9309 and Google's
    published examples read both as Slomp now does.
  - 13,736 differ from Python 3.12's parser. For Slomp's reader, at the kinds of address Slomp requests: 4, and none
    is a request Slomp makes today (a restaurant site whose first line, `Allow: /`, had opened the `/menu/` it
    disallows two lines later; and three shop addresses tried against Slickdeals' file).
  - The 52 registry evidence pages whose site's robots.txt was at hand: no decision changes.
- **To watch in the next build's log:** "disallowed by robots.txt" among the shops' own sites (37 in run 241). The
  2,400 shop sites could not be checked from here.
- **Left as it is, for the owner to decide.** A robots.txt that cannot be fetched because of a server error is read
  as "no restrictions"; RFC 9309 says to treat everything as disallowed then. Changing that would take a source out of
  a build whenever its robots.txt has a bad moment. And Wix and Cloudflare now write `Content-Signal` lines, which
  Slomp does not read.

380 unit tests pass on Python 3.12 and on 3.13 (366 before: 7 new for robots.txt, 7 for where a search starts).

### Run 242, the first build with Plano's happy hours (Dec 26)

Run 242 (2b55abb) confirmed The Holy Grail Pub and Taverna Rossa on their own pages: "regular deals: 299", up two from
run 241's 297. Bavarian Grill's site answered the build machine's first read with a bot check ("evidence not read at
bavariangrill.com: the site answered with a bot check"). Here it had answered only a burst of reads that way, so it
turns the build machine away outright. Its Stein Hour is taken out of the registry, like the other Plano sites behind
one, and Plano now has 2 entries at 2 places. The registry holds 221 entries on 141 pages of 133 sites.

The count had already dropped from 305 to 297 in run 241 (Dec 25), before the Plano change. That build's list of
evidence it could not read is the same as run 240's, so the eight deals that left came from the deal sites' roundup
lists, not from the registry.

### Run 243: Shopify's pace held up second looks at sites that aren't Shopify's (Dec 26)

Run 243 (1f6af7f) confirmed Bavarian Grill's removal: no line for it, The Holy Grail Pub and Taverna Rossa read, still
299 regular deals. Its shop sites took 25 minutes (runs 237 and 242: 4 and 10), and the pace's line said "3 of 51
requests answered one at a time". Shopify had asked it to slow down three times, at the start, and none after. But
398 sites were due for reading, against 91 the build before, most of them second looks at sites that could not be
read: slow or dead addresses. Every home page went through Shopify's pace once it was on, so 48 of those sites went
one at a time, each holding the pace for up to a minute until its request gave up.

Now only the requests that may reach Shopify take its turn: its shops' listings, and the home pages of sites never
read or that Shopify turned away. A second look at a site that answered before without being a Shopify shop (no
platform, an error, a bot check) goes at the usual pace, 24 at once. It no longer waits for a later build when
Shopify's turn is over. If one of those sites answers with a 429 after all, the pace hears of it. One unit test;
381 pass.

## Independent places' own websites, read by the build (Dec 27)

The owner chose step 3 of the build order in `docs/RESEARCH-outward-search.md`: read independent places' own sites,
densest areas first, keep a deal the rules can settle, and list the rest for a person. It is `slomp/sources/places.py`
(DESIGN-regular-deals.md 4.10). Nothing in it is a list of places or of sites: the places come from the map, and the
reading is by rule.

### The map

One Overpass query, run through Slomp's reader on Dec 27 (79 seconds): every restaurant, bar, pub, cafe and beer
garden in Texas that OpenStreetMap gives a website. 7,641 places:

| | Places |
|---|---|
| **Independent, with a site of its own: read** | **4,153** (3,220 restaurants, 475 cafes, 458 bars and pubs) |
| A chain's branch (the map gives it a brand) | 2,056 |
| Its site serves several places on the map | 1,142 |
| Its website is a page on another site (Facebook, Instagram, an ordering service) | 187 |
| The registry has it already | 87 |
| No name on the map | 16 |

- 364 of the 4,153 give a page inside a bigger site as their address (a hotel's restaurant, a branch's page), and are
  read from the pages under it only.
- **The order is by how many places the map has around each one.** The first 150 are all in central Austin; the first
  600 are in Austin (294), Houston (176) and Dallas (130). A quarter of the places have 68 or more others around
  them, half 30 or more, a quarter 11 or fewer.
- A build reads at most 150 sites it has not read, 12 at a time, and starts none after 10 minutes. The whole map
  takes 28 builds: a week when all four scheduled builds of a day run.

### The reader, held against real pages

Four sets of sites, each read live through Slomp's reader (robots.txt on every request, one request a second per
site, nothing past a bot check). The answers were kept, so the reruns while the rules were written asked no site
twice.

**1. Sites where a person had found a deal, which the reader had never read.** This is the measure that counts,
because the rules were not written from these pages. They are 19 registry sites this session's network did not allow;
the owner allowed them once the rest was built. One did not answer, and one redirects to a host that is still not
allowed, which leaves 17. The first reading, with the rules as they then stood:

| | |
|---|---|
| Sites with a deal read | 9 of 17 |
| Deals read | 17 |
| **Right: the days, the hours and the offer as the page states them** | **13** |
| Wrong | 2: a Friday offer shown under Thursday's name; a Sunday offer given Saturday and Monday too, with its offer cut off |
| No use | 2: the right days and hours, and "$8" or "$5" with nothing to its name |

So about three deals in four were right on pages the rules had not seen, and one in eight was wrong. The four bad
readings came from four ways of laying out a page that the first 86 sites had not shown, and the reader was changed
for each (below). Read again after that, the same 17 sites give a deal at 10 (30 deals); each was held against its
page's lines and the entry a person wrote, and all 30 say what their pages say. They are no longer unseen, so that
second figure is not a measure of anything new.

**2. The 30 places of the Dec 25 sample** (drawn at random near downtown Austin; a careful reader had found a deal
stated in full at 6 of them):

| Outcome | Places |
|---|---|
| **A deal read** | **3**: Café Crème (every day 4 to 6 pm, $7 signature cocktails), 1618 Asian Fusion (Monday to Thursday 4 to 6 pm, the social hour's plates and prices), ALC Steaks (Monday to Friday 4 to 7 pm, the table of regular and happy-hour prices) |
| Listed for a person | 3: Half Step ("Happy Hour Mon-Fri until 7 PM", no offer on the site), Este (hours that differ by day), Péché (the offer is the starred items of the cocktail list) |
| Its site serves several places | 3, Moonshine among them |
| Its address on the map leads to another site | 2, Uchi among them |
| No standing deal on the pages read | 10, Nasha among them |
| A bot check | 4 |
| Its robots.txt turns away AI assistants | 1 |
| Not read: a certificate that did not verify (2), HTTP 503 (1), not reachable from this session (1) | 4 |

The three deals are the ones the careful reader recorded, with the same days and hours. The other three it found were
missed: Moonshine's and Uchi's by rule (which branch a deal is for cannot be told from a site of several; an address
that leaves the place's own site is not followed), Nasha's because the three pages read do not state it.

**3. Fifty-six sites where a person had found a deal, read while the rules were written.** A deal at 29 (43 deals),
11 listed for a person, 9 that serve several places, 7 with no standing deal on the pages read. All 43 say what their
pages say: 35 have the days of an entry a person wrote, 5 some of an entry's days, 3 are on the page and not in the
registry. The reader read 40 of the 86 entries a person wrote for those sites.

**4. Seventeen sites the hand research had visited and written no entry for**: no deal read at any. 2 are listed for
a person, 3 serve several places, 6 state no standing deal, 2 answered with a bot check, and 4 could not be read.

Across sets 1 and 3, the reader reads about half of what a person reads: 58 of 120 entries at the 74 sites it could
reach.

### What the unseen sites changed

Each is a way of laying out a page, and the rule is about the layout, not the site (all tested):

- **A name inside one day's block.** "THURSDAY / Happy Hour all day, 25% off for teachers / FRIDAY / $2 off
  margaritas": the happy hour is Thursday's. A name under a day's own heading belongs to that day, and names nothing
  once the next day's heading comes.
- **Days a sentence only talks of.** "SUNDAY HAPPY HOUR" over a paragraph that goes on about "recovering from Saturday
  night" and "avoiding Monday". Under a heading that names the day, a long sentence that names more days is talk, and
  the heading's day stands. Words a page sets apart (`**$4 mimosas**`) are read as a line of their own.
- **A price set above its item.** A box of offers that puts each price on top ("$8 / Cocktails / House cocktails / $2
  / Featured pints") had been read as a menu, which puts the price after: the $8 went to the line of hours, and the
  item under it would have got the next item's price. A price in a block of its own is on top when the first of them
  comes straight after the deal's hours or the words "happy hour", and stays so while each next one follows an item
  of a line or two; the menu further down is read as a menu again.
- **An offer has to say what it is.** A price, or "half price", with nothing to its name but the deal's own ("$5 happy
  hour", "lunch specials $16") is not shown; the place is listed for a person.
- **A page of cards**, each an offer with its hours on the line under it. Those hours are that offer's, and end it:
  the next line begins another. The same offer at the same hours on several days is one deal on those days.
- **Hours on their own line** under the line of days ("EVERY MONDAY / 11AM-9PM / Half off all burgers").
- **A list of specials, a day at a time.** Under "Daily Specials" or "Monday Specials" a price is an offer where it is
  worded as one: the price first ("$1 rolled tacos"), or "for" a price ("2 tacos for $5"). A dish with its price
  after it ("fish & chips ... $21") is the menu's wording and is not read. This is what a person records most at such
  places, and the first rules left all of it out.
- **Short day names** in a list or with their hours ("Fri & Sat", "Thurs | 4:00 PM"), which the shared day reader
  does not take; and "Weekend DJ nights | Fri & Sat" is Friday and Saturday, not Saturday and Sunday.
- **Hours given two ways** now also covers a line of days and a clock beside it that disagree ("Monday-Friday | 3
  PM-7 PM" over "04:00 PM - 06:00 PM").

### What reading the first 86 sites had changed

- **Not a deal on a day.** "Points on every tab, and $5 off just for joining"; "$1 fees"; "$50 per bay per hour";
  a hotel's "15% off the best available rate"; a code for ordering online.
- **Where an offer ends.** A one-line Saturday offer had run on into the cocktail list below it. An offer goes on
  over the next lines only while they state a discount, or stand under a named deal.
- **Old news.** One deal came from a post of 2018. Posts, and addresses with a past year in them, are not read.
- **Whose page it is.** A hotel group's page for one restaurant links the happy hours of its other hotels: a place
  whose address is a page inside a site is read from the pages under it. A site that links a page for each of its
  places, or for each city, is several places' site. An address that leads to another site is not followed.
- **A date is not a year.** The year in a copyright line had made a whole page read as a one-time offer.
- **Hours given two ways.** One menu states its happy hour as 2 to 6 pm beside the offer and 4 to 6 pm at the foot of
  the same page. Such a deal is not shown; the place is listed for a person, with both lines.
- **A happy hour needs its hours**, unless the page says all day or all night; hours that differ by day are not
  guessed at.
- **A robots.txt whose sitemap line is not an address** stopped the reader. It skips such a line now, and an error at
  one site no longer ends a build's reading.

### What it does not do, and what is not known

- **How often it is right on pages it has not seen is measured once, on 17 sites: 13 of 17.** The rules have since
  been changed for the four bad readings, and no unseen site is left in this session to measure again. A page laid out
  in a way none of the sites read so far is may be read wrong.
- So a deal read this way is not shown as a hand-written one is. Its card has no check mark, and its details say
  "Read on the place's own site" with the lines it was read from and the page, where a hand-written entry says the
  company's site confirms it. The build's log lists each deal a build finds, with its page ("found: ..."), so the first
  builds can be held against the pages.
- **It finds about half of what a careful reader finds.** Missed: a deal in a picture or a PDF (the page is listed
  for a person when its link says so), a site behind a bot check (4 of the 30), a site of several places (1,142
  places on the map), prices written without a "$", and pages that are empty until a script runs and carry no data.
- **A page that contradicts itself** in a way the rules do not look for is read by the words beside the offer.
- **A place that has closed** and is still on the map, with its site still up, shows its deal until the map or the
  site changes.
- **Not run here:** a scheduled build with the reader in it, and the published page. The page was opened in a browser
  on a small site made for the purpose: a deal read this way shows without the check mark and says how it is known.

### What a build writes

- The deals join the regular deals (`data/regulars.json`, origin `found`), each with the page that states it, read
  again every two days. A deal stands while its page states it, and for 7 days when the page does not answer; a page
  that is gone takes its deal with it at once.
- `data/places-to-check.json`: the pages that name a deal without stating it in full, and why.
- The log: `places' own sites: N independent places on the map with a site of their own; ...`, why no deal was
  read at the others, the places left out, and the deals found.
- The reader is an extra. If it fails, the log says so and the site is built and published without its deals.

### Tests

23 new (`tests/test_places.py`), on short pages modelled on the cases above: 404 pass on Python 3.12 and 3.13.

### Build 246 (Dec 27), the first with the reader

Read from its log, as the project's rules ask after a merge. It ran on main at 307fae4 and took 931 seconds (721 in
build 245); the reader's part was 180.

- `places' own sites: 4162 independent places on the map with a site of their own; 150 known (150 read in this
  build, the rest remembered), 4012 wait for a later build; 9 state a standing deal (16 deals), 24 name one without
  its days or its offer`.
- **No deal at the other 141:** 57 state none on the pages read, 24 name one without its days or its offer, 21
  answered with a bot check, 10 serve several places, 7 could not be connected to, 5 answered HTTP 404, 5 lead to
  another site, 3 are disallowed by robots.txt, 3 turn away AI assistants, 2 had a certificate that did not verify, 2
  answered HTTP 202, 1 HTTP 409, 1 did not answer in 60 seconds.
- **The 16 deals**, each judged by its own lines in the log, because this session cannot open the pages:

  | | Deals |
  |---|---|
  | Read as a deal is stated: the day, the hours and the offer hang together | 13: Cedar Door (1), Cenote (2), Haymaker (7, a day at a time), Lamberts (1), Poke-Poke (1), Tenten (1) |
  | Wrong | 1: School House Pub's happy hour shown on Sunday from 1 to 10 pm, which is the last row of the hours the place is open |
  | Right, with lines of the menu added | 1: Mi Madre's happy hour, followed by "Cocktails $10" and a cocktail's ingredients |
  | In doubt | 1: Lonesome Dove's happy hour on Saturday only, 5 to 6 pm |

  That is the same rate as on the 17 unseen sites: about three in four.
- **Fixed** (2 more tests; 411 pass on Python 3.12 and 3.13; every site read before reads the same):
  - Lines of nothing but days and hours, one under another, are a table: the hours a place is open, or a deal's
    hours that differ by day. No offer takes its days from the last row of one. This covers School House Pub, and
    Lonesome Dove if its Saturday is the second of two such lines.
  - An offer stated on the deal's own line ("Happy hour Tue-Fri 4-7pm: $7 margaritas") goes on only over lines
    worded as offers. A line worded as a menu ("Cocktails $10", "Plates for sharing $15") is the menu's, and starts
    no second deal under the same name.
  - **A change of rules takes effect at once.** What a site said is kept with the number of the rules it was read
    under (`RULES`). A deal read under older rules is not shown, and its site is read again in the next build,
    outside the 150; a site that stated no deal is read again as its turn comes. So the next build reads these 9
    sites again and lists what it finds in its log.
  - The log gives a page and a reason one line, not one for each line of the page.
- **Not fixed:** one site (Anthem) is two cities' site, Austin's and Omaha's, and the map has it once. The reader
  followed its link to the Omaha happy hour. Nothing was read there as a deal, but a deal on such a page would be
  given to the Austin place.
- **The rest of the build is as it was.** Regular deals 315, which is build 245's 299 and these 16. Promotions 54
  and 54; the same 14 lines of registry evidence not read; store sales 165 and 165. Weekly ads fell from 333 to 293
  and their deals from 15,428 to 8,376 because Walgreens' week turned over on Sunday (46 ads, now 7); every other
  large merchant has the ads it had. One feed more (121), from another change. No error and no traceback.

### Build 247 (Dec 27), the first with those fixes

It ran on main at 9f916af and took 751 seconds; the reader's part was 62.

- `places' own sites: 4162 independent places on the map with a site of their own; 300 known (159 read in this
  build, the rest remembered), 3862 wait for a later build; 21 state a standing deal (34 deals), 53 name one without
  its days or its offer`. The 159 are the next 150 and the 9 sites of build 246, read again under the new rules as
  intended.
- **The two fixes did not take.** School House Pub's happy hour is still on Sunday from 1 to 10 pm, and Mi Madre's is
  still followed by "Cocktails $10". Both fixes were written from the log's one line for each deal, without the page,
  and each guessed the page wrong: the pub's hours are not rows of one line each, and Mi Madre's offer stands on the
  line under the deal's name, not on the name's own line. A rule about a page cannot be written from a reading of it.
  The log now gives the lines each deal was read from, as they stand on the page.
- **The 34 deals**, judged by their own lines:

  | | Deals |
  |---|---|
  | Read as a deal is stated | 26 at 16 places |
  | Wrong | 2: School House Pub, as before; Murray's Tavern, where "Steak Frites Night ... $35" is shown as the weekday lunch special, noon to 3 |
  | At a place the map may not mean | 4: Betelgeuse Betelgeuse is two places, and these four say which ("Monday at Montrose", "Tuesday at Washington") |
  | Right, with lines of the menu added | 1: Mi Madre's, as before |
  | In doubt | 1: Lonesome Dove, as before |

  About three in four again.
- **Fixed, a second time for two of them** (1 more test; 412 pass on Python 3.12 and 3.13; every site read before
  reads the same). The rules' number goes to 3, so the next build reads these 21 sites again:
  - **Hours above a deal's name are not its hours.** A line of days with hours that stands above the line naming
    the deal ("Sunday 1pm - 10pm" over "Happy Hour- $7 fish n' chips") is the hours the place is open as often as
    not, however the table is set. It gives the deal its days only when the deal's name stands above it too, or
    when it is a day's own heading ("THURSDAY").
  - **An offer worded price-first ends where the menu's wording begins**, wherever the deal's name stands.
  - **A line that opens with another deal's own name** ("Steak Frites Night - ...") is that deal's, not the one
    whose name and hours stand above it.
  - **Deals that say which place each is at, and name two,** make the site several places' site: it is left, as a
    site the map shows twice is.
- **The rest of the build is as it was.** Regular deals 333, which is 299 and these 34. Promotions 54, the same 14
  lines of registry evidence not read, 293 ads. No error and no traceback.
- **Not known then:** whether these four rules take. Build 248, below, shows that they did.

### Build 248 (Dec 28), the first with the second round

It ran on main at 87a8742 and took 736 seconds; the reader's part was 149.

- `places' own sites: 4162 independent places on the map with a site of their own; 450 known (171 read in this
  build, the rest remembered), 3712 wait for a later build; 23 state a standing deal (32 deals), 76 name one without
  its days or its offer`. The 171 are the next 150 and the 21 sites that had a deal, read again under the new rules.
- **The four rules took.** School House Pub and Murray's Tavern show no deal and are listed for a person. Betelgeuse
  Betelgeuse is left as a site of several places. Mi Madre's happy hour ends at its own offer.
- **The log now gives each deal's lines, and all 32 are read as their lines state.** For example "Happy hour /
  3:00-6:00 pm Monday-Friday / 1/2 off wines by the glass (excludes tap) / $2 off drafts", and "Thursday / $1 Off All
  Tequila". Lonesome Dove's, which was in doubt, are "Happy Hour Food / Saturday | 5:00-6:00 / $5 Elk Slider": the
  reading is what the page says there.
- **Nothing right was lost.** The 26 readings of build 247 that were right are all here. 6 are new, from the next
  150 sites, which now reach Dallas and Houston: Adair's Saloon, Brasil (2), Commissary, Nori Handroll Bar and
  Pressbox Grill.
- **What this shows and what it does not.** The lines each deal was read from hang together, for all 32. Whether
  other lines of the page change what they mean cannot be seen from a log. And 26 of the 32 are sites read before:
  the new evidence is the 6 new readings and the 5 places the rules were changed for.
- Regular deals 331, which is 299 and these 32. No error and no traceback.

### Build 249 (Dec 28): the next 150 sites

It ran on main at 0ae322f. `places' own sites: ...; 600 known (150 read in this build, the rest remembered), 3562 wait
for a later build; 30 state a standing deal (40 deals), 91 name one without its days or its offer`. Regular deals 339,
which is 299 and these 40. No error and no traceback.

- **8 new deals at 7 places**, each with its lines in the log. 7 are read as their lines state: Active Passion
  (Thursday 6 to 8 pm, 10% off with your own chess set), Angel Share HTX, Capone's, Curra's Hyde Park (2), Scott
  Gertner's Rhythm Room and Tango Room.
- **1 is wrong in its prices.** Lazarus Brewing's "3-6-9 Happy Hour" lines came out as "Every Monday to Thursday, 4-6
  PM, at both Lazarus taprooms ... Airport Blvd. $3 / Bean and cheese tostada $6 / Chips and dips ... $9": each price
  is set above its item, and each item had been given the next item's price. The reader knew that layout only when
  the first price came straight after a line of nothing but days and hours, or the words "happy hour".
- **Fixed** (a test on those lines; 412 pass on Python 3.12 and 3.13; every site read before reads the same): a
  price is also on top when it comes after a sentence that says when the deal runs and another price stands a line
  or two on. One price after such a sentence stays that line's own ("Weekend brunch buffet, Saturday & Sunday
  10am-2pm" / "$25"). The rules' number goes to 4, so the next build reads the 30 sites with a deal again.
- A deal's lines in the log now include the line its hours were read from.

### Build 250 (Dec 29), the first with the price fix

It ran on main at 53a52bf. `places' own sites: ...; 750 known (180 read in this build, the rest remembered), 3412 wait
for a later build; 41 state a standing deal (68 deals), 112 name one without its days or its offer`. The 180 are the
next 150 and the 30 sites with a deal, read again. Regular deals 367, which is 299 and these 68. No error and no
traceback.

- **The price fix took.** Lazarus Brewing now reads "The 3-6-9 Happy Hour: $3 Time Machine (16oz); $6 Lightning Wolf,
  Black Pearl, 40/40 or Prodigal; $9 Loaded jalapeño bacon cheese fries". The page has two items under each price, a
  beer and a dish, so the earlier reading had put the $3 dish under $6 and the $6 dish under $9. The first item under
  each price is shown.
- **The log showed 40 of the 68 deals**, the first by name, so the deals of the places after "Patterson Park" in the
  alphabet could not be read from it. The 40 are each read as their lines state. 9 of them are new: Astoria Caffe,
  Cabana Club, Cafe Izmir, Mayer's Garden, Milo Butterfingers (3) and Patterson Park (2).
- **One earlier reading is gone, and the log does not say why:** Lost & Found's happy hour, Tuesday to Friday from 4
  to 7 pm. Nothing in the rules that changed touches its lines. The likeliest cause is that its site did not answer
  when the build read it again: such a site was then noted as having no deal, and left alone for 3 to 14 days.
- **Fixed** (tests for each; 412 pass on Python 3.12 and 3.13; every site read before reads the same):
  - When the rules change and a site does not answer in the build that reads it again, what is remembered of it is
    kept as it was, unshown, and the next build tries again.
  - The log lists up to 150 deals: those of sites read for the first time ("found:"), then those read again after a
    change of rules ("found again:"), then each site that had a deal and has none now ("no longer read:", with the
    reason).
  - The rules' number goes to 5 though nothing in the reading changed, so that the next build reads every site
    with a deal once more and its log lists all of them.
- **Not fixed:** Lost & Found is read again when its turn comes, behind the sites not yet read: about a week.

### Build 251 (Dec 29): every deal, listed with its lines

It ran on main at cded505. `places' own sites: ...; 900 known (191 read in this build, the rest remembered), 3262 wait
for a later build; 44 state a standing deal (71 deals), 123 name one without its days or its offer`. Regular deals 370,
which is 299 and these 71. No error and no traceback.

- **The log listed all 71**: 3 from sites read for the first time, and 68 read again. No site that had a deal lost it.
- **All 71 were held against their lines. 68 are read as the lines state.** The other three:

  | | |
  |---|---|
  | Another deal's line added | Patterson Park's Friday ladies' night ends with "$1 Wing Night", the name of the next card on the page |
  | Its hours missing | The Lion & Crown's Monday offer runs over two lines, "$3 Miller Lite Drafts and" / "$4.5 Wells! 4 pm - 11 pm", and was shown as all day |
  | Shown twice | The Reserve at The Highland's happy hour, which the registry has from the hotel's site; the map gives the place a site of its own |

- **In doubt, and left:** The Brewtorium's weekday food specials stand on its happy-hour page and may hold only in
  those hours; White Oak Social's happy hour is read for "Sunday all day", and the page may name other days above.
- **Fixed** (a test for each; 413 pass on Python 3.12 and 3.13; every site read before reads the same). The rules'
  number goes to 6:
  - A line that names another deal ends an offer.
  - Hours on a later line of an offer are the deal's, when it has none.
  - A place of the same name within 0.3 miles of a place the registry has is that place, and is left to the
    registry.
  - The rule of Dec 27 about days above a deal's name now says what it meant: it is days *with hours* that are not
    the deal's. "Friday plans? Consider them poured." over a ladies' night line is that deal's day. And a line that
    begins "Closed" names no deal's days.
- **Where the reader stands** after six rounds of fixes, each from a build's log: 68 of the 71 deals it shows are
  right by their lines, at 44 of the 900 places read so far. The first three sets of unseen pages gave about three
  in four.

### Builds 252 and 253 (Dec 29 and 30)

**Build 252** ran on cded505, an hour before the three fixes above were merged: 1,050 places known, 79 deals at 50 of
them. 8 new readings, each read as its lines state: Adair Kitchen, Casa do Brasil, Georgia Street Taphouse (3),
Guillermo's, MAD and Sancho's.

**Build 253** ran on d967efe, with those fixes. `places' own sites: 4161 independent places on the map with a site
of their own; 1198 known (199 read in this build, the rest remembered), 2963 wait for a later build; 59 state a
standing deal (90 deals), 146 name one without its days or its offer`. Regular deals 389, which is 299 and these 90.
No error and no traceback.

- **The three fixes took.** Patterson Park's Friday reading ends at its own offer. The Lion & Crown's Monday offer
  has its hours, 4 to 11 pm. The Reserve at The Highland is left to the registry ("the registry has it already" went
  from 88 places to 93). No site that had a deal lost it.
- **12 new readings. 8 are read as their lines state**: Cavatore, Hummers Sports Cafe, Mad Dogs British Pub, OMG
  Tacos, Songkran (3) and The Cut Axe Throwing. The other four:

  | | |
  |---|---|
  | Wrong | Indian Oven: "Monday to Saturday, 10% off for healthcare workers", read under a line of buffet prices by day ("$16.99 Monday - Friday • $18.99 Saturday"). The discount is tied to no day |
  | Wrong prices | Toro Kitchen and Bar: prices set above their items, after the note "Dine-in Only". Each item had the next item's price |
  | No offer in its words | Rainbow Lodge: a happy hour Tuesday to Friday, 4 to 7 pm, whose offer came out as "available all day, exclusively in the Tied Fly Bar and on our Patio $9" |
  | Wrong name | The Rabbit Hole: Wednesday 4 to 7 pm, 50% off select whiskey, shown under "All day happy hour", the name of the block above |

- **Fixed** (a test for each, on the lines the log gave; 414 pass on Python 3.12 and 3.13; every site read before
  reads the same). The rules' number goes to 7:
  - A line that says what a price is on which days is a statement of its own, and no heading for the line under it.
  - "All day" against a deal's own hours: a name that says it is another block's name, and an offer line that says
    it is about something else.
  - Prices are set above their items also when the first of them follows a note ("Dine-in Only") and another price
    stands a line or two on. A note right under the line of days is part of the heading.
  - An offer line that has its item is whole, and is not run on into the next line (Hummers' last offer had ended
    "$1 off Specials", with the next heading).
- **Where the reader stands.** Since the second round of fixes (build 248) it has shown 66 new readings, and 8 of
  them were wrong or poor when first shown: about one in eight, against one in four in the first three sets. Each
  kind is mended once a build's log shows it, and pages laid out in new ways keep coming: 2,963 places are still to
  be read, 150 a build.

**Checked after the merge of these fixes (Dec 30), before any build had run with them.**

- **Build 253 against the builds before it, reading by reading.** Its 78 readings read again under the rules of
  Dec 29 were set beside what builds 251 and 252 showed: 76 are the same word for word, with the same lines. The two
  that differ are the two that were meant to (Patterson Park's Friday, The Lion & Crown's hours), and the one that is
  gone is The Reserve at The Highland.
- **One of the four rules was wider than it says.** As merged, the line under *any* line of days with a price took no
  days from it, unless that line was the deal's own name. A made-up list shows what that loses: under "Wednesday: $10
  burgers", the line "Kids eat free with an adult entree" was no longer Wednesday's. The rule now asks what Indian
  Oven's line showed: two prices or more, beside days that differ. The lines of all 91 live readings, read again one
  by one, and the 122 sites read before give the same readings under the wide rule and the narrow one, so nothing
  shown has changed. The rules' number goes to 8.
- **Known, and left until a build shows it.** A line that names a deal and states its offer ("Kids eat free with an
  adult entree") still lends its name to the next line when that line opens with another day: "Kids eat free...:
  Thursday: $1 off drafts". This was found by trying lines, not on a place's page. No reading in builds 246 to 253
  has that form.

### Build 254 (Dec 30)

It ran on main at cd4c5a4, with the four fixes above (rules number 7). `places' own sites: 4161 independent places
on the map with a site of their own; 1348 known (209 read in this build, the rest remembered), 2813 wait for a later
build; 61 state a standing deal (97 deals), 156 name one without its days or its offer`. Regular deals 385: 299 and
86 of these 97. No error and no traceback. Outside the places reader the log shows nothing new. The live ads went
from 361 to 275 with all 302 anchors read and no fewer deals in them (9,235, against 9,070): the week's ads turning
over, since Houston has 38 ads from 28 merchants where it had 45 from 30.

**The four fixes, on the real pages.**

| | |
|---|---|
| Indian Oven | gone, as meant: "its pages state no standing deal" |
| Rainbow Lodge | gone, as meant, and listed for a person |
| The Rabbit Hole | read as "Wednesday (4pm-7pm): 50% off Select Whiskey / Bourbon", as meant |
| Hummers Sports Cafe | not known: its site did not answer in this build |
| Toro Kitchen and Bar | **not as meant.** The wrong prices are gone, and so is the deal: the site is listed for a person ("it gives the days but not what the offer is"). The rule for prices set above their items after a note reads the page as the log's lines had let it be pictured, and the page is not that page |

**Every reading the log lists, held against build 253's and against its lines: 86.**

- 76 read again. 71 are the same word for word, with the same lines. 3 are the same deals read from another page of
  the same site (Songkran twice, Patterson Park once): these sites' front pages show the day's special, Tuesday's on
  Tuesday and Wednesday's on Wednesday, and their specials pages have them all. 1 is The Rabbit Hole's.
- **1 is wrong, and was wrong in build 253 too: Mad Dogs British Pub.** Build 253 read "Tuesday / Kids Eat Free
  Program Rules & Regulations: ..." and build 254 "Wednesday / Kids Eat Free Program Rules & Regulations: ...". The
  page prints the day it is read. By its lines alone the reading had looked right.
- 10 new, from 5 sites. 9 are read as their lines state (Coco Beach Plano 3, Foxhole Culinary Tavern 2, Jack &
  Ginger's, Texas Firehouse 2, Vickery Park). 1 is in doubt: Texas Firehouse's "Saturday Drink Specials: Buy One,
  Get One Free Pizza Special", a pizza offer under a heading for drinks.
- So 84 read as their lines state, 1 wrong, 1 in doubt. No offer has the form of the weakness noted above.

**Eleven right deals were hidden, and the log did not say so.** Five sites did not answer when they were read again
under the new rules: Haymaker (7 deals), Adair's Saloon, Commissary, TLC and Hummers Sports Cafe. A deal read under
older rules was not shown until its site had been read again, so their 11 deals left the page; they are in the 97 and
not in the 385. The log has no line for them. This runner was turned away more than the ones before it: among the
sites read for the first time, 29 answered with a bot check, against 12 and 18 in the two builds before, and 19
connections failed, against 7 and 13. A change of rules has cost right deals this way before (Lost & Found's in
build 250, one site of 41; none in builds 251 and 253; five sites of 59 here), and the rules have changed in most
builds this week.

**Changed** (a test for each; 416 pass on Python 3.12 and 3.13; the 122 sites read before and the lines of all 104
live readings of builds 251 to 254 give the same readings). The rules' number is 8:

- **A deal read under older rules stands as it was read until its site is read again.** The next build reads every
  such site; one that does not answer keeps its deals as last read, for the 7 days any page that can't be read gets.
  What is given up: a reading a fix was written for stays a build longer when its own site is the one that does not
  answer.
- **The log names them**, each with why it was not read and since when its deals stand: "not read again: The
  Tavern (tavern.example): the site answered HTTP 503; 1 deal as read on Dec 28". The first line counts them apart:
  "(97 deals, 11 of them at 5 sites not read again yet)".
- **A site that does not answer is not asked build after build without end.** It had been: a deal's site that turned
  the reader away after a change of rules was tried in every build for as long as the rules stayed changed. Now the
  next build after a failure, in 2 days after a bot check or a robots.txt refusal, and when its deals are a week old
  it is left alone for as long as any site that turns the reader away.
- **A page the reader trips over keeps its deals under the rules they were read with**, where it had stamped them
  with the new number.
- **A new reading on a site read before is listed in the log like a first one.** Only first readings and readings
  after a change of rules were, so a page that changed its offer between two readings was shown without a line, and
  once the rules stop changing nothing but new sites would have been listed.
- **A day that moves is not the deal's.** The same offer under one day at one reading and under another at the next
  is held back and listed for a person ("the day it gives changes from one reading to the next"). It stands again
  once two readings a day apart give it the same day, so a place that moves its deal for good loses a day. After
  three moves the site waits its turn like any that states no deal.
- **A deal read on the very day it names is read again the next day**, which is when a page that prints today's name
  shows itself. Mad Dogs' reading will be held back by the first build that reads it on another day than the last.
- With these goes the narrowed price-by-day rule (the note above).

**Left.** Toro Kitchen and Bar and Rainbow Lodge are for a person to read. Texas Firehouse's Saturday line stays in
doubt. A site's deals are looked for afresh only when one of them is gone or the rules change, so a deal a place adds
to a page the reader already knows is found late. The adidas page at DealNews still answers "not found" for its
second page, as in the two builds before; what its first page gave is kept.

### Build 255 (Dec 30), the first with the changes above

It ran on main at 5a3b813 (rules number 8). `places' own sites: 4161 independent places on the map with a site of
their own; 1498 known (211 read in this build, the rest remembered), 2663 wait for a later build; 68 state a standing
deal (107 deals), 168 name one without its days or its offer`. Regular deals 404. No error and no traceback. The
build took 22 minutes against 13: the shops' reader had 390 sites due where it had 112 (the map of shops was read
again), and the places' reading took 147 seconds of it.

**What was to be seen on a real build.**

- **The eleven hidden deals are back.** All five sites answered and were read again. Haymaker's seven, Adair's
  Saloon's, Commissary's and TLC's read word for word as in build 253, and Hummers Sports Cafe's no longer ends in
  "Specials".
- **No site was silent**, so the log has no "not read again:" line and its first line counts nothing apart. Those
  lines are tested and have not yet been seen on a build.
- **Regular deals: 404, where 299 and 107 make 406.** The log gave one number. Run here, all 107 readings pass the
  two steps between a reading and a regular deal, and the log's lines on the registry's evidence show that the
  regular deals were put together after the places had been read. So the registry's and the lists' share is 297, two
  fewer than in builds 243 to 254; which two the log does not say. That share has moved before (305 on Dec 25). The
  count now says how many of the regular deals were read on places' own sites, so the next log settles it.
- **Mad Dogs British Pub is under Wednesday still**, as it had to be: the build ran on Wednesday afternoon, Texas
  time. It is read again a day to a day and a half later.

**Every reading the log lists: 107.**

- 97 read again. 96 are the same word for word, with the same lines, as in the last build that read them (86 in
  build 254, 10 in build 253). 1 is Hummers', changed as meant.
- 10 new, from 7 sites. 9 are read as their lines state (Bender Bar & Grill, Kork Wine Bar, Maggie's RnR 2, Midtown
  Lounge SA, MoMo's Pasta 2, Roots Bistro's "$2.99 Taco Tuesday all day", Wildfire).
- **1 is wrong: Roots Bistro, "Tuesday to Sunday: Hand tossed pizza / $2.99 Taco Tuesdays / Karaoke Tuesday / Open
  mic Wednesday / Live bands Thursday to Sunday / Rotating craft beer / ...".** The page runs a line of what the place
  has on, its parts set apart by slashes, and the reader took the whole line as one offer on every day it names.
- So 104 read as their lines state, 2 wrong (this one, and Mad Dogs', which waits for its day to move), and Texas
  Firehouse's Saturday line in doubt as before.

**Changed** (a test for each; 418 pass on Python 3.12 and 3.13; the 122 sites read before give the same readings;
of the 230 lines and offers of builds 251 to 255 the new rule takes apart this one alone). The rules' number is 9:

- **A line of parts is read a part at a time** when each part that states an offer names its own days and its own
  item, and the parts name different days. Roots Bistro's one offer keeps to Tuesday. "Monday: $5 burgers | Tuesday:
  $2 tacos" is two deals. A table's row keeps together (its offer names no day of its own), and so does a price
  given day by day (no part names an item).
- **The log's count of regular deals says how many were read on places' own sites.**

### Build 256 (Dec 31)

It ran on main at 5a3b813, the code of build 255, four hours before the change above was merged. `places' own sites:
4161 independent places on the map with a site of their own; 1648 known (150 read in this build, the rest
remembered), 2513 wait for a later build; 79 state a standing deal (129 deals), 179 name one without its days or its
offer`. Regular deals 425. No error and no traceback. The rules had not changed, so no site was read again: the log
lists the 22 new readings, from 11 sites.

- **21 are read as their lines state**: Alfonso's Italian Restaurant, Butler's Martini Bar, Dandelion Cafe 5, El Alma
  South, Kotta Sushi Lounge 3, Lit Arcade Bar, Mignon, Pappa's Delta Blues Smokehouse, Pinthouse Pizza, Rooster's
  Roadhouse 5, and Shaw's Patio Bar and Grill's Thursday.
- **Two of the 21 name the very day they were read, under a heading of that day alone**: Alfonso's "Wednesday / $3
  off baked vegetable lasagna" and Kotta's "Wednesday / Half price on every wine by bottle", on a page called
  daily-special. The build ran on a Wednesday evening, Texas time. If those pages print the day they are read, the
  next reading holds the deals back; it comes with the next build, which reads every site again.
- One is shown poorly: Pappa's happy hour is a long sentence, and what is shown stops before its prices ("...and a
  cold…").
- **1 is wrong: Shaw's Patio Bar and Grill, "Tuesday to Saturday: Enjoy our dog friendly patio everyday, Tuesday
  Trivia, Open Mic & Margarita specials on Wednesday, $4 Texas Drafts & $5 Wine specials every Thursday, Karaoke
  Fridays and Live Music ... on Saturday".** It is Roots Bistro's line again, as a sentence: what the place has on,
  day by day, with commas where the bistro's has slashes.
- **Regular deals: 425, where 299 and 129 make 428.** As in build 255, all 129 pass the steps to a regular deal when
  run here. One more page of registry evidence reads "the page no longer says this" in this build (scholzgarten.com).
  The next log, the first with the new count line, says which share it is.

**Changed** (a test for each; 418 pass on Python 3.12 and 3.13). The rules' number is 10:

- **A sentence whose clauses each name their days is read a clause at a time**, under the same conditions as a line
  of parts: each clause that states an offer names its own days and its own item, and the clauses name different
  days. Shaw's priced clause is Thursday's alone, and is not shown from there: a price without a deal's name is no
  offer by the reader's rules, and Thursday's deal is read from the place's specials page, where it has a name.
- **An offer's own items keep together.** The first form of this rule took commas like slashes, and on the sites
  read before it cut Bryan Street Tavern's Thursday offer at its first comma ("...with $4 well drinks, Fireball
  shots, ...", a sentence that goes on to speak of the weekend). So the clauses of a sentence are taken apart only
  when every one of them names days.
- **Held against what was read before:** the 122 sites give the same readings but one, and that one is new and
  right: HT Seafood Company's "Wednesdays Crab Legs for $12", which a person had written down from the same page
  ("We offer daily specials. Mondays $1 Gulf Coast oysters, Wednesdays Crab Legs for $12, and Happy Hour Specials
  Mon-Fri ..." had been one line, and listed for a person). Of the 137 live readings of builds 251 to 256 the rule
  changes Shaw's alone, and of the 561 lines and offers in the logs of builds 245 to 256 it takes apart Roots
  Bistro's and Shaw's.

### Build 257 (Dec 31), the first on the rules of Dec 30 and 31

It ran on main at f290399 (rules number 10), on a Thursday morning, Texas time. `places' own sites: 4161 independent
places on the map with a site of their own; 1798 known (229 read in this build, the rest remembered), 2363 wait for a
later build; 82 state a standing deal (135 deals), 192 name one without its days or its offer`, and `regular deals:
431, 135 of them read on places' own sites`. No error and no traceback, and nothing new outside the places reader.

**What was to be seen on a real build.**

- **The count is whole.** All 135 of the places' deals are among the regular deals, and the registry's and the
  lists' share is 296. So it was 297 and 296 in builds 255 and 256, and no reading was lost on its way to the page.
- **Mad Dogs British Pub is held back**: "no longer read: Mad Dogs British Pub (maddogs.net): the day it gives
  changes from one reading to the next", and it is listed for a person. Its page said Thursday where the last
  reading had Wednesday. It is the first real case of a day that moves, and the watch caught it at the first
  reading on another day.
- **Alfonso's and Kotta Sushi Lounge's Wednesday deals stood.** Read on a Thursday, their pages still say Wednesday:
  the day is the deal's.
- **Roots Bistro's line and Shaw's sentence are gone**, and each place's own deal stays ("$2.99 Taco Tuesday all
  day"; "Thirsty Thursday at Shaw's! ...").
- **No site was silent**, so the "not read again:" lines have still not been seen on a build.

**Every reading the log lists: 135.**

- 127 read again. 122 are the same word for word, with the same lines. 4 are the same deals told otherwise: Cedar
  Door's page breaks its happy hour into three lines where it had one; Foxhole's Wednesday deal is read from its
  specials page now that its front page shows Thursday's; Songkran's front page words its Wednesday deal anew;
  Maggie's RnR's lines begin with "Thursday" where they began with "Wednesday" (its page lists the week from today,
  and the deal is Monday to Friday as before).
- **1 is new on a site read before, and poorly named: Shaw's "Happy Hour: $6 house Margaritas! every Wednesday,
  3-10pm...".** The day, the hours and the offer are the card's own. The name is the card's above it ("Happy Hour,
  $6 Margaritas, $6 house Wine, $5 Well Drinks, $4 Domestic Beer"). This is the weakness noted on Dec 30, on a
  place's page for the first time.
- 8 new, from 4 sites, all read as their lines state: Chicken N Pickle, CoffeeTrend, Trash Panda Drinking Club 5,
  Twin Peaks. Chicken N Pickle's and Twin Peaks' are branches of places with several; the map marks neither as a
  chain's, each has a page of its own, and the reading is that page's. The registry has neither.
- So 134 are read as their lines state and 1 is poorly named. The doubts of before stand (Texas Firehouse's
  Saturday line among them).

**Changed** (a test for each; 419 pass on Python 3.12 and 3.13; the 122 sites read before give the same readings;
of the 149 live readings of builds 251 to 257 the rule changes Shaw's alone). The rules' number is 11:

- **A deal with days and an offer of its own is not named after the deal told on the line above** when it tells its
  offer first and its days after, as Shaw's card does, or when the name's own line was read as a deal of another day
  (the list tried on Dec 30: "Kids eat free with an adult entree" no longer names Thursday's line).
- **What keeps its name:** a line that opens with days and hours gives the named deal's own ("Ladies Night: $5
  martinis" / "Every Thursday 6pm - 10pm, $2 off wine too"), and a name that states no offer of its own stands over
  each day's line. The first form of the rule took the name from both, and was narrowed before it was merged.

### Builds 258 and 259 (Dec 31 and Jan 1, 2027)

**Build 258** ran on main at f290399 (rules number 10), an hour and a half before the change above was merged.
`places' own sites: ...; 1948 known (150 read in this build, the rest remembered), 2213 wait for a later build; 90
state a standing deal (149 deals), 203 name one without its days or its offer`, and `regular deals: 445, 149 of them
read on places' own sites`. The rules had not changed, so the log lists the 14 new readings, from 8 sites.

- 12 are read as their lines state: 3rd Level Brewery's Sunday 7 to 9 pm, Amore Mio Trattoria 2, Brick House Tavern
  and Tap's happy hour, Candlelite Inn, Doc's Backyard, Maggiore's 3, Tapster's Grill, Watershed 2.
- **Wrong: 3rd Level Brewery, "Sunday, 3 - 6 pm: See 3rd Level Brewing's Round Rock happy hour lineup: weekday pint
  deals 3-6 PM plus a Sunday Sad Hour with $6 pints and sad movies".** The sentence sums up two deals, and the
  weekdays' hours went to Sunday's: where a line names days, "weekday" gave way to them.
- **Wrong or poor: Brick House Tavern and Tap, "Saturday and Sunday, until 2 pm: While enjoying a cold beverage we
  offer our guests a true next generation experience with our inventive menu of American tavern fare.Brick H...".**
  A paragraph of some 400 characters was one line, and it is shown, and quoted, from its start; its offer lies
  beyond what is shown, so the reading cannot be judged. Pappa's Delta Blues Smokehouse (build 256) is cut the same
  way, before its prices.
- In doubt: Maggiore's "Saturday, 11 am - 3 pm: Happy Hour: $5 Pitchers ..." takes its name from the line above the
  "Saturday" heading, which states other offers.

**Build 259** ran on main at 74eb68b (rules number 11), on a Thursday evening, Texas time. `places' own sites: ...;
2098 known (241 read in this build, the rest remembered), 2063 wait for a later build; 97 state a standing deal (160
deals), 214 name one without its days or its offer`, and `regular deals: 456, 160 of them read on places' own
sites`. No error and no traceback, nothing new outside the places reader, no site silent.

- **The log listed 150 of the 160 deals.** Its listing stopped at the 150 it had been allowed since Dec 29, when
  there were 71: "...and 10 more deals". The ten are the last by name (Trash Panda Drinking Club's other 4, Twin
  Peaks, Vickery Park, Watershed 2, White Oak Social, Wildfire), and were not held against anything in this build.
- Of the 139 read again and listed, 138 are the same word for word, with the same lines, as in builds 257 and 258.
  The other is Shaw's Wednesday deal, now under its own words and no longer under "Happy Hour:", as meant.
- 11 new, from 7 sites, all read as their lines state: Eight 11 Place 3, Marye's Gourmet Pizza, Shark Shack Beach
  Bar & Grill, Sway, The Ranch at Las Colinas, Two Rows, Yaga's Cafe 3.
- So of the 150 listed: 147 read as their lines state (the doubts of earlier builds among them), 2 are wrong and 1
  has its name in doubt, all three from build 258.

**Changed** (a test for each; 421 pass on Python 3.12 and 3.13). The rules' number is 12:

- **Weekdays and a day outside them in one line are two sets of days**, and the line is no one deal's. 3rd Level's
  own Sunday line stands ("Our Sunday Sad Hour runs from 7:00 pm to 9:00 pm with most pints at $6"). "Weekend" beside
  the days it is loosely said of ("Weekend DJ nights | Fri & Sat") is one set, as before.
- **A long line is shown, and quoted, from where it states its offer**: from that sentence, or from that clause in
  a sentence too long itself. Pappa's reads "Smokin' Happy Hour: …Appetizers start at $5.95 and beer starts at $3!".
- **Two sentences set together with no space are two** when a long paragraph is taken a sentence at a time
  ("...tavern fare.Brick House..."). What Brick House's page then gives is for the next log to show: the log's line
  of it stops at 230 characters, and a rule for the rest would be a rule written from a reading.
- **The log lists every deal a build read**, whatever their number. The cap now holds only the pages left for a
  person.
- **Held against what was read before.** Of the 175 live readings of builds 251 to 259, read again from their
  lines, two change and both were meant to: 3rd Level's wrong one is gone and Pappa's shows its prices. The 122
  sites read before give the same readings under the old rules and the new. One of them reads otherwise than it did
  on Dec 31 under both: The Branch's happy hour stands on a page whose address carries the date 2026-12-26, and an
  address with a past year in it is old news from Jan 1. No deal on the live pages has a year in its address.

### Build 260 (Jan 1, 2027), the first on the rules of Jan 1

It ran on main at b541181 (rules number 12), on a Friday morning, Texas time. `places' own sites: ...; 2248 known
(248 read in this build, the rest remembered), 1913 wait for a later build; 107 state a standing deal (176 deals),
218 name one without its days or its offer`, and `regular deals: 466, 176 of them read on places' own sites`. No
error and no traceback, no site silent, nothing new failing outside the places reader. The other regular deals are
290, where they were 299 three days before; the lines on the registry's evidence are the same, and the log has no
line that says what was left out.

**What was to be seen.**

- **Every deal is listed**: 17 new and 159 read again make the 176, and no line says "...and more".
- **3rd Level Brewery's Sunday 3-to-6 reading is gone**, and its Sunday 7 to 9 pm stays.
- **Pappa's is shown with its prices**: "Smokin' Happy Hour: …Appetizers start at $5.95 and beer starts at $3!; ...".
- **Brick House Tavern and Tap's reading is right, and is still shown badly.** What the log gives of it now:
  "...bring the crew for brunch every Saturday and Sunday until 2pm featuring $4 mimosas!We are open for dine-in,
  pick-up, and delivery.View Menus Book an Event Happy Hour Vi...". The words are the page's data about the place,
  where sentences and the site's buttons are set together with no space, and the rule of the build before split
  such sentences in the page's own lines only. The brunch had been read at all because "Happy Hour", one of the
  buttons, stands in the same run of words.
- **The ten readings build 259 did not list** are as build 257 had them, word for word.

**Every reading the log lists: 176.**

- 159 read again. 153 are the same word for word, with the same lines, as in the last build that listed them. Of the
  other six, Pappa's and Brick House's are the two above; Cedar Door's and TLC's pages changed their words and the
  deals are the same; Maggie's RnR's lines begin with "Friday" now; and Marye's Gourmet Pizza's daily lunch names the
  day's pizza ("8" Greek Pizza/Greek Salad" where it was "8" The Que Pizza/Garden Salad"), so its words move with the
  day while the deal stands.
- 17 new, from 10 sites. **11 are read as their lines state**: Aban Persian Restaurant, Anita's Sunday mimosas,
  Bastrop Beer Company, Jackie's Bar & Grill 2, North Street Curry Shop (with a line "$ 10 split" added, in doubt),
  Sean Patrick's 2, The Old Town Restaurant and Bar 3.
- **1 is wrong: Anita's "Friday Special", shown from Tuesday to Friday.** Its line: "Friday Special - CHALUPA PLATE •
  Enjoy two bean and cheese chalupas ... • Our All Day Specials are available Tuesday through Friday!".
- **4 are shown or named poorly.** Anita's Tuesday and Friday specials read "...: …all for just $10.99.", with no
  word of what: the rule of the build before showed a long line from the last clause before its price. Sean
  Patrick's "Tequila Tuesdays: Irish Tuesdays, come get lucky with $6 20oz pints of Guinness..." and Yummy Seafood &
  Oyster Bar's "Happy Hour 3PM-6PM!: $1 gulf oyster all-day every Tuesday!!!" are named after the card above them.
  La Fonda on Main's social hour has its days and hours right, and for its offer lines of a menu with two prices
  each ("crema, salsa cruda $ 10 $ 13").
- 1 is in doubt: Liberty Lounge, "Wednesday, until 7 pm: $3.75 wells all night long and happy hour deals until 7PM".

**Changed** (a test for each, on the lines the log gave; 423 pass on Python 3.12 and 3.13). The rules' number is 13:

- **A deal named for its day keeps to it.** Where a line's first part names the deal with its day, the days a later
  part speaks of are not the deal's. Anita's Friday Special is Friday's.
- **A long line is shown from the first clause that still holds its offer**, not the last: "...plus your choice of
  sweet or unsweet iced tea or a fountain drink, all for just $10.99.". And a long line that names the deal gives
  its first part where that is short: "Tuesday Specials - CRISPY TACO PLATE", where it gave "Tuesday Specials".
- **A line that opens with a name of its own for its day is told under that name**: "Irish Tuesdays, come get lucky
  with $6 20oz pints of Guinness...". "Every Thursday" is no such name.
- **A line that says all day is not told under a name that has hours**: "$1 gulf oyster all-day every Tuesday!!!".
- **The words a page's data gives about the place are taken a sentence at a time where sentences are set together**,
  as the page's own lines are. Brick House's brunch is then no longer read: its sentence names no deal by the
  reader's rules, and the buttons that had named one are their own line. A right reading goes with a badly shown one.
- **The log says what was left out of the regular deals**: "regular deals left out: no evidence recent enough to
  rely on 9; ...".
- **Held against what was read before.** Of the 196 live readings of builds 251 to 260, read again from their lines,
  four change and all were meant to: Anita's Tuesday, Sean Patrick's, Yummy's, and Tapster's Grill, whose name is now
  the first part of its line ("Happy Hour Items Available only for Dining In & Patio"). On the 122 sites read before,
  one reading changes, in its name only: Bryan Street Tavern's Sunday deal is "Sunday happy hour - all day!: ...".

**Left.** La Fonda's menu lines, Liberty Lounge's hours, North Street's "$ 10 split", Maggiore's Saturday name, and
Marye's words that move with the day.

### Builds 261 and 262 (Jan 1 and 2, 2027)

**Build 261** ran on main at b541181 (rules number 12), an hour before the change above was merged. `places' own
sites: ...; 2398 known (150 read in this build, the rest remembered), 1763 wait for a later build; 112 state a
standing deal (183 deals), 223 name one without its days or its offer`, and `regular deals: 481, 183 of them read on
places' own sites`. The rules had not changed, so the log lists the 7 new readings, from 5 sites.

- 5 are read as their lines state: Knife Steakhouse, Mario's Flying Pizza's Monday and Wednesday wine, Numero 28
  Allen, The All Good. The lines quoted for Knife's stop at the first sentence's end, before the line with its offer.
- **Wrong name: Mario's "Kids eat Free: Come on by for our All You Can Eat Salad and Pizza buffet Mon-Fri 11am-2pm for
  only $14.95!".** The buffet's line stands under another deal's card ("Kids eat Free! Buy One Adult Italian Entree
  receive One Kids Menu Item Free!").
- **Wrong: Ninja Ramen, "Friday to Sunday, until 1:30 am: 5% off Use NINJAMEM5 on online pickup orders, pay at the
  store."** The days and the hour are the kitchen's ("...the kitchen stays open until 1:30 AM Friday through
  Sunday."), and the offer is a code for ordering online, which stands on the line the offer runs on into.

**Build 262** ran on main at 834e58c (rules number 13), on a Friday evening, Texas time. `places' own sites: ...;
2548 known (262 read in this build, the rest remembered), 1613 wait for a later build; 120 state a standing deal
(198 deals), 232 name one without its days or its offer`, and `regular deals: 496, 198 of them read on places' own
sites`. No error and no traceback, no site silent, nothing new outside the places reader. Every deal is listed: 16
new and 182 read again. The new line is there: `regular deals left out: no evidence recent enough to rely on 29; the
chain has no mapped place in Texas 196; no concrete offer stated 131; an everyday offer, not tied to a day or time
114; a one-off date, not a standing offer 68; lists disagree on the price, so it is not shown 12; and 5 more
reasons`.

- **The fixes of the build before took.** Anita's specials stand on their own days with their words ("Tuesday
  Specials - CRISPY TACO PLATE: …plus your choice of sweet or unsweet iced tea or a fountain drink, all for just
  $10.99."; Friday's on Friday), and Wednesday's special, which had been lost under Friday's, is a deal of its own.
  Sean Patrick's and Yummy Seafood's are under their own words. Brick House's brunch is gone and its happy hour
  stays.
- Of the 182 read again, 171 are the same word for word, with the same lines. The other eleven are those five,
  four whose name is now the first part of its line (Active Passion, Tapster's Grill, Maggiore's, and Mario's, still
  wrong), Pappa's, shown from another clause, and TLC, whose page words its happy hour anew from one reading to the
  next.
- **Lamberts is no longer read**: "its pages state no standing deal". Its happy hour ("Mon-Fri 3-5pm at the Bar: Half
  Off Featured Whiskies & Specials on Ribs") had been read since build 246. Its lines as the logs gave them read the
  same under the new rules, and the log has not even a mention for it now, which a page that still named a happy
  hour would leave. So the page no longer says it; the page itself has not been seen.
- 16 new, from 9 sites. **13 are read as their lines state**: Cobble & Spoke, Graze, Hifi Bros Kitchen, Metropolitan
  Steak & Seafood, Seven Doors Kitchen & Cocktails 4, The Backyard's Thursday, Tipsy Tavern 3, Winewood Grill.
- **Wrong name: The Backyard, "Sunday, after 11 am: Happy Hour $1 off all Beers and Seltzers $2 off all Liquor Drinks:
  Sunday Funday 11am-Close $1 off Domestics and Wells".** Sunday's deal is told under the happy hour's card, offers
  and all.
- **Shown poorly: Tipsy Tavern, "Smash burger Tuesday: …$8".** The rule of the build before started a long line at
  the first sentence that holds the offer, and here that sentence is the price alone. And X- Steakhouse's happy hour
  has lines with two and three prices each ("$ 4.00 regular drafts $ 5.50"), as La Fonda's has.

**Changed** (a test for each, on the lines the logs gave; 424 pass on Python 3.12 and 3.13). The rules' number is 14:

- **A line with days of its own and words of its own before its offer is not told under the card above it**: a
  subject ("Come on by for our ... buffet Mon-Fri 11am-2pm for only $14.95!") or a name that opens with its day
  ("Sunday Funday 11am-Close $1 off Domestics and Wells"). Days and hours alone before the offer are still the named
  deal's own.
- **A sentence that says when the place is open gives no deal its days**, wherever in the line it says so.
- **What is not a deal is looked for on the line an offer runs on into**, and a code for online orders is known by
  more of its wordings ("Use NINJAMEM5 on online pickup orders").
- **The lines quoted for a deal are cut at their length**, not at a sentence's end.
- **A long line is not started right at its price**: "Smash burger Tuesday: …Brioche Bun, Cheddar Cheese, Secret
  Sauce and House Cut Fries! $8".
- **Held against what was read before.** Of the 222 live readings of builds 251 to 262, read again from their lines,
  four change and all were meant to (Mario's, Ninja Ramen, The Backyard, Tipsy Tavern). The 122 sites read before
  give the same readings under the old rules and the new.

**Left.** X- Steakhouse's and La Fonda's lines with two prices, Liberty Lounge's hours, North Street's "$ 10
split", Maggiore's Saturday name, and Marye's words that move with the day.

### Build 243 (Dec 26), the first after the centers and robots.txt change

Read from its log, as the project's rules ask after a merge. It ran on main at 1f6af7f, and the build took 33 minutes.

- "302 anchors within 20 mi of every Texas city", and 331 live ads at 302 of 302 anchors.
- 15,140 deals from the ads (14,808 in build 242).
- "disallowed by robots.txt 37" among the shops' own sites, as in build 241. The log shows only the sites read in
  that build (398 of 2,417; a refusal is remembered for 14 days), so the other sites' decisions under the new matcher
  show as their turns come.
- The same 120 feeds; 299 regular deals; 55 promotions; 180 store sales at 55 online stores (187 at 61 in build 242).
- No error and no traceback. Nothing to fix.

## Slickdeals' frontpage, from its own Bluesky account (Dec 27)

At the owner's choice, Slomp reads Slickdeals' own Bluesky account (`@slickdeals.net`) through Bluesky's public API,
which its robots.txt allows. Slickdeals posts its frontpage deals there, about 11 a day. That is the list Slickdeals'
own robots.txt keeps programs away from on its site, which Slomp has not read since Dec 14. Of the account's last 100
posts, 4 matched an online deal Slomp had published.

A post gives the deal's title and price and links its thread on slickdeals.net, which Slomp already reads for
restaurant promotions. For each post up to a week old, Slomp reads that thread's data block once. It takes the
deal's own object and nothing else from the page's analytics data: the store, Slickdeals' category ("Computers >
Laptops"), the final price, the list price, and whether the deal has expired. The list price is shown as one
("List $499.99"), on the weaker `list` basis, until Slomp's own look at other sites finds a market price. Slickdeals'
top category decides the industry: the keyword rules had read "Tech & Electronics > Audio / Video > Sound Bars" as
candy bars, and put a Bose soundbar under Grocery. "Health & Beauty" spans two industries, so it is still decided by
its sub-category and title. A deal at several stores shows them all ("Steam / Nintendo").

**Live, Dec 27.** All twelve online industries, without the other-site checks, hold 152 deals; 22 are Slickdeals', 9
of them in Tech and 6 in Fashion, at Amazon, Best Buy, Nike and others. Their threads first marked 9 as expired.

**A store sale with one date.** Store sales share the feeds, and the first run showed Kohl's "Coupon Offer 40% Off
(Valid 12/22 Only, Exclusions Apply)" on Dec 27. Slomp read dates such as "12/22 - 12/24" and "Dec 7 only", but not
"12/22 Only", so the sale had no end and would have been shown for a week after it was posted. Two fixes:
- "12/22 Only" now ends that day.
- Threads are read for posts up to a week old (the store-sales window), not three days, so a deal its thread marks
  expired drops out on that word too.

The second run had no Kohl's coupon. Six unit tests; 409 pass.

## The page's look, rebuilt without what read as machine-made (Jan 2, 2027)

**Asked:** to take out the patterns that read as AI-made ("the use of emojis, the consistent ... side-by-side
icons"), keeping what the page does. [DESIGN-plain-look.md](DESIGN-plain-look.md) has the look and the reasons.

**Found**, by counting in `backend/slomp/static/index.html` as it was on main at 1ae8345:

- No emoji characters: the page had drawn its own pictures since Nov 16, and those are what read as emoji. 30
  two-tone pictures, 15 line icons, a check seal and four small drawings in the markup, with one at the left of
  nearly every label. 7 pictographs and arrows stood in for icons besides (✓ ×5, ↗, ←).
- 9 gradients, 24 pill shapes, 19 corners rounded 10 px or more, 16 blurred shadows, 5 things that lift or grow under
  the pointer, 15 kinds of element that slide in one after another, 26 purple and plum colors, 14 uses of a tile
  tinted per category, 6 centered blocks of text, a rounded display font.
- The "unslop" repository the request pointed at was not read: several projects carry the name, and the session
  could not attach a repository outside this one. The list is the kind such detectors say they check.

**Changed.** The page looks like a store circular: black on white with hairline rules, one color (a shelf tag's
yellow, for what a deal saves), red for a deal that ends today, square corners, no shadows, and one typeface that
ships with the site (Libre Franklin, 30 KB, SIL Open Font License). Words stand where the icons were. Every count
above is 0 now, except one drawing: the logo. The logo keeps its shape with its drop in the tag's yellow, and
`docs/logo/` is redrawn. The card's picture is drawn the same way.

**Checked.**

- **The page does what it did.** 44 checks drive it by its hooks (`data-` attributes and ids), never by its looks,
  through every tab, the details of each kind, the card and its picture, the tour, the home page's deals, keywords,
  nothing found and a failed search, at 1280 px and at a phone's width. The page as it was passes 44 of 44. The new
  page passes 44 of 44, with no page errors.
- **Looked at**: 40 screens on a local stand-in for the published site, with sample deals in the shapes `engine.js`
  answers in (nothing was read from the network for this): every tab, each kind of details, the card, the tour,
  empty, failed and loading, keywords, a city whose ads come from a neighbour, the city list, at 1280 px; the main
  ones at 390 px and in the dark theme. No page errors.
- **Found and fixed on the way:** a details view with no picture, from a feed whose photos fill the tile, set its
  name against the corner with no margin; a fact line that wrapped began its second line with the dot that parts the
  facts (the dot now ends the line above); 14 category boxes wrapped with one alone on a second row (they are a
  checklist in even columns now); the + button's focus ring, in the page's ink, did not show against a light
  picture tile in the dark theme (it is drawn inside the button, in the button's own colors).
- **Keyboard and contrast.** All 11 kinds of control show a 2 px ring under the keyboard. Ink on paper 18.3 to 1,
  gray 6.5, red 6.5, a tag's words on yellow 12.9, a field's edge 3.4; dark theme 16.0, 7.6, 8.4, 12.9, 4.5.
- **Motion.** After a search three things fade in a fifth of a second, after a tab one, after a category or a day
  none; a hovered card neither moves nor fades. With "reduce motion" nothing does.
- **Tests.** `tests/test_page_look.py` counts the patterns in the page's file, and each of its five tests fails on
  the page as it was. `tests/test_site.py` checks that the published site carries every file the page names (the
  engine, the typeface) with the typeface's license, and that the server hands the typeface out. 431 pass on Python
  3.12 and 3.13.

**Not checked.** The published site itself: it shows the new page after the next scheduled build, whose log will
say it wrote two more files. The sample deals stand in for real ones, so a real ad's clipping, a real logo and a
long real name were not seen in the new look. Browsers other than Chromium were not run.
