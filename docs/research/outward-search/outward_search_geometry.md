# The geometry of an outward search (tiling, capped sources, distance, the centre, stopping rules, re-reads, ZIP-shaped sources)

Research notes, gathered 2026-12-25 and 26 for Slomp (a Texas deals website). This is the researcher's own final report; lines about the research session's own files and network settings are left out. Read its first lines for how far each fact can be trusted: most facts marked as search extracts were not read on the page itself, because the session's network could not open those hosts. The coordinator's cross-checks and corrections are in slomp_context_and_measurements.md, which wins where the two disagree.

---

**Access note.** Web search worked; page reading was blocked by this session's network allowlist (h3geo.org, s2geometry.io, arxiv.org and pure.psu.edu would need allowing in the environment's network settings). Citations rest on search extracts, except "read" (GitHub copies on cdn.jsdelivr.net) and "computed" (h3, s2sphere, or Slomp's `stores_tx.json` and `restaurants_tx.json`: 26,299 mapped chain stores and restaurants).

## 1. Tiling and ordering
- **Rings and square grids.** Equal-area rings have rᵢ = r₁√i. Square ring k has 8k cells whose corners are √2 farther than its edges, so sort cells by centre distance, not spiral index. Geohash precision 5 is 4.1 × 4.9 km at Dallas: 58/294/1,086 cells touch a 10/25/50-mile disk (computed).
- **H3** (read: https://cdn.jsdelivr.net/gh/uber/h3@master/website/docs/api/traversal.mdx, https://cdn.jsdelivr.net/gh/uber/h3@master/website/docs/library/restable.md). `gridDisk(origin, k)` returns the 1+3k(k+1) cells within k steps; `gridRing(origin, k)` the 6k cells exactly k away. Res 6 cells average 36.1 km² with 3.72 km edges; res 7, 5.16 km² and 1.41 km. Cells touching the three disks (computed): res 6, 30/149/553 (k = 3/7/14); res 7, 169/941/3,654 (k = 8/19/37). Rule: k ≈ R ÷ (1.5 × edge).
- **S2** (read: https://cdn.jsdelivr.net/gh/google/s2geometry@master/src/s2/s2region_coverer.h). `S2RegionCoverer::GetCovering(S2Cap)` with `max_cells` (default 8), `min_level`, `max_level`. Median covering-to-disc area ratio: 1.98 at 8 cells, 1.42 at 20, 1.11 at 100. Fixed level 12 (5.07 km²) needs 194/1,089/4,217 cells (computed). S2 is a quadtree per cube face, which suits adaptive subdivision.
- **Circle queries.** A hexagonal lattice (centres r√3 apart) has covering density 2π/(3√3) ≈ 1.209 and is optimal (Kershner 1939, via https://www.arxiv.org/pdf/1410.1372); a square lattice (spacing r√2) has π/2 ≈ 1.571 (computed). At R/r = 25 that is 817 queries against 1,041.

## 2. Capped sources
- **Adaptive subdivision.** Query a cell; if the answer hits the cap (Google Nearby Search allows at most 20, https://developers.google.com/maps/documentation/places/web-service/nearby-search), split in four and recurse. For point-and-radius APIs, re-cover the circle with seven of half the radius. It is complete when every leaf returns fewer than the cap. At least n/k queries are needed, and O(n/k) per numeric attribute is achievable and asymptotically optimal (Sheng, Zhang, Tao, Jin, PVLDB 2012, https://arxiv.org/pdf/1208.0075). Simulated on Slomp's places it costs 3–5 × n/k: 25 miles around Dallas (4,714 places) takes 1,053/368/64 queries at caps 20/50/240, where a uniform circle lattice fine enough for the densest mall takes about 34,000/3,100/150.
- **k-nearest interfaces.** Bae et al., GeoInformatica 2009 (https://www.cs.du.edu/~snarayan/sada/docs/knnOnlinePDF.pdf) cover a range completely with "Quad Drill Down" or a greedy Delaunay-triangulation method; at k = 7, half the range took 8 calls and all of it 40. Yan, Gong, Zhang et al., TKDE 2016 (https://ieeexplore.ieee.org/document/7335622): full crawl, cost bounded by dimension and object count whatever the distribution. Liu et al., PVLDB 2015 (https://arxiv.org/abs/1505.02441): unbiased COUNT and SUM estimates from sampled Voronoi cells, without a full crawl. SmartCrawl, SIGMOD 2019 (https://www2.cs.sfu.ca/~jnwang/papers/sigmod2019-deeper-crawler.pdf): highest-estimated-benefit query first under a budget.

## 3. Better than straight-line distance
- Road distance averages about 1.2 × straight-line (https://conservancy.umn.edu/bitstream/handle/11299/180057/TransitCircuity.pdf), so drive time reorders results mainly at bays, lakes and rivers. Compute it once per city and cache it.
- **Self-hosted on the OSM extract Slomp already holds:** Valhalla isochrones, 4 contours by default (https://valhalla.github.io/valhalla/api/isochrone/api-reference); GraphHopper `/isochrone` and `/spt` (read: https://cdn.jsdelivr.net/gh/graphhopper/graphhopper@master/docs/web/api-doc.md); OSRM has no isochrone service, so use `table` (read: https://cdn.jsdelivr.net/gh/Project-OSRM/osrm-backend@master/docs/http.md).
- **Hosted:** openrouteservice free plan, 500 isochrones a day, 20 a minute (https://openrouteservice.org/plans/); Mapbox, 4 contours, 60 minutes at most (https://docs.mapbox.com/api/navigation/isochrone); Geoapify free plan, 3,000 credits a day, 15-minute isochrones at most (https://www.geoapify.com/pricing).
- **Huff:** P_ij = (S_j^α / D_ij^β) / Σ_k (S_k^α / D_ik^β), Esri defaults α = 1, β = 1.5 (https://doc.esri.com/en/arcgis-pro/3.7/tool-reference/business-analyst/understanding-huff-model.html). Free; use it to rank results and weight re-reads.

## 4. The centre
- The internal point is the centroid of the city limits, moved inside if it falls outside (https://polidata.org/comments/2021/20210323_ncsl_web/pl2020-tech-doc_appA-21-24_geographic-concepts-selected.pdf). Census publishes population centres only down to block groups, not for cities (https://www.census.gov/geographies/reference-files/time-series/geo/centers-population.html).
- **Measured on Slomp's data.** Galveston has 0 mapped places within 5 miles of its point and 5 within 10. Corpus Christi has 0 and 24, and its representative ZIP is 78373. The densest commercial area is 4.7 miles from the point in Dallas, 5.2 in Houston, 5.7 in Austin and 9.9 in San Antonio.
- **Polycentric.** 57.7% of 359 US metros were monocentric in 2010; the polycentric ones are the large ones (https://doi.org/10.1080/02723638.2014.940693). In Dallas–Fort Worth 66.9% of jobs lie more than 10 miles from downtown (https://www.brookings.edu/wp-content/uploads/2016/07/0406_job_sprawl_press_release.pdf), and nationally at least half of retail jobs do (https://www.brookings.edu/articles/job-sprawl-revisited-the-changing-geography-of-metropolitan-employment).
- **Gradient.** With density D₀e^(−br), ring yield ∝ r·e^(−br), peaking at r = 1/b; the share within R is 1 − (1+bR)e^(−bR). Fitted on Slomp's places, b ≈ 0.065 per mile in Dallas, 0.10 in Houston and Austin, 0.12 in San Antonio. Of places within 50 miles, the first 10 hold 14% (Dallas), 23% (Houston), 36% (Austin) and 49% (San Antonio); the first 25 hold 62%, 80%, 78% and 84%.
- **Seeds from place data.** DBSCAN (0.5 mile, 15 points) finds 141 clusters within 50 miles of Dallas holding 59% of places, 97 around Houston and 43 around Austin (computed). HDBSCAN with H3 produced 10,956 downloadable US retail-centre boundaries (https://data.geods.ac.uk/dataset/73fd543c-3d4e-47b7-9c0d-066eb3a55c1d). Also OSM `landuse=retail` polygons (https://wiki.openstreetmap.org/wiki/Tag:landuse=retail) and LODES block-level jobs, fields CNS07 (retail) and CNS18 (food service) (https://lehd.ces.census.gov/data/lodes/LODES8/LODESTechDoc8.4.pdf).

## 5. Stopping and completeness
- **Expand to N results:** incremental nearest-neighbour search on a priority queue (Hjaltason and Samet, TODS 1999, https://www.cs.umd.edu/users/hjs/pubs/incnear2.pdf).
- **Best-first by yield:** key the queue by expected new items per request. Within 25 miles of Dallas, 51% of res-7 cells hold no mapped place; reaching 90% of places takes 752 cells nearest-first and 263 densest-first (at 50 miles, 1,997 and 451).
- **Marginal yield:** stop after k consecutive cells that add under x% new. With f₁ and f₂ the items seen once and twice in n sightings, the chance the next sighting is new ≈ f₁/n (Good–Turing) and the total is at least S_obs + f₁²/(2f₂) (Chao1) (https://ftp.fau.de/cran/web/packages/spacc/vignettes/richness-estimation.html).
- **Capture–recapture** (https://en.wikipedia.org/wiki/Mark_and_recapture): N̂ = n₁n₂/m; Chapman N̂ = (n₁+1)(n₂+1)/(m+1) − 1, with variance (n₁+1)(n₂+1)(n₁−m)(n₂−m) / ((m+1)²(m+2)). Source 1's coverage ≈ m/n₂. It assumes independent sources, equal catchability and exact matching; sources share blind spots, so treat N̂ as a floor. Applied to two commercial business lists in https://pmc.ncbi.nlm.nih.gov/articles/PMC2900563.

## 6. Re-reads
- With change rate λ and re-read interval I, average freshness is (1 − e^(−λI))/(λI): my derivation under Cho and Garcia-Molina's Poisson model (https://dl.acm.org/doi/abs/10.1145/342009.335391). A page that changes every 90 days is 96% fresh read weekly and 85% read monthly.
- Their result: equal intervals beat intervals proportional to change rate. Rate estimate: λ̂ = −ln(1 − X/n)/I for X changes seen in n visits (https://heather.cs.ucdavis.edu/~matloff/LaTeX/FTP/FTP.pdf).
- Later work: optimal importance-weighted allocation in O(n log n) (Azar et al., PNAS 2018, https://www.erichorvitz.com/Crawl_1801519115.full.pdf); the same under per-host limits and a total budget (Kolobov et al., SIGIR 2019, https://research.microsoft.com/%7Ehorvitz/SIGIR_2019_crawl_under_politeness_constraints.pdf); skip short-lived content (Olston and Pandey, WWW 2008, https://archives.iw3c2.org/www2008/papers/fp597.html); use change signals where they exist (Busa-Fekete et al., 2025, https://arxiv.org/abs/2502.02430).

## 7. ZIP-shaped sources
- Order by distance to the Gazetteer ZCTA internal point. ZCTAs are block-built approximations; ZIPs are delivery routes with no public boundary; PO-box ZIPs have no ZCTA (https://www.census.gov/programs-surveys/geography/guidance/geo-areas/zctas.html, https://www.huduser.gov/portal/periodicals/cityscpe/vol20num2/ch16.pdf).
- Print distribution is finer than ZIP: USPS EDDM targets carrier routes (https://postalpro.usps.com/mailing/every-door-direct-mail), and newspapers zone inserts by ZIP (https://www.piworld.com/article/newspaper-inserting-this-time-its-personal-24736/).
- Ad content is coarser: Slomp's own table (/home/user/slomp/docs/DESIGN-static-site.md) has 93% of ads shared at 0–10 miles, 89% at 10–20, 84% at 20–30 and 80% at 30–40.

## Could not verify
- Any paper's full text: exact bounds in Yan 2016 and Liu 2015; Cho and Garcia-Molina's own formulas.
- Yelp's result total (third parties say 240, Yelp's FAQ says 1,000).
- The Chapman variance (one search extract); exact road-circuity values; who wrote PMC2900563.
- Mapbox's free tier, Geoapify's isoline credit cost, Valhalla's default time limits.
- None found: a 2020–2026 paper on crawling location services; a published US restaurant density gradient; any retailer's own description of ad zones.
- Downtown coordinates (the allowed Overpass mirrors returned nothing), so centres are compared with the densest cluster.

## Three most useful ideas
1. **Seed from density, not the internal point.** Take each city's densest clusters from the OSM extract as seeds and work densest-first. It costs no requests, reaches 90% of mapped places in about a third as many cells as nearest-first, and would fix the near-empty 10-mile results in Galveston and Corpus Christi.
2. **Order ZIP reads by what they added, and stop on marginal yield.** Read the 303 anchors in order of the ads each contributed last build that no earlier anchor had, and stop after k in a row add none. Publish a Chapman estimate per city from OSM against AllThePlaces.
3. **Split each build's budget by value and change rate.** Read large-city anchors and fast-changing sources every build, rotate the rest, time ad reads to validity dates, and re-read stable restaurant pages weekly.

