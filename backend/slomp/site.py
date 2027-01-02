"""The published site (GitHub Pages): what every search needs, read ahead of time and written as JSON files.

    slomp site build --out site

GitHub Pages can't run code on request, so a scheduled workflow (.github/workflows/pages.yml) runs this build and
publishes the files. The page's engine.js answers each search in the browser from them, in the shape of the server's
/api/v1/search. docs/DESIGN-static-site.md has the design.

  weekly ads      every ad running at an anchor ZIP (every Texas city is within ANCHOR_MI of an anchor); each item
                  read, classified and termed once; the leading deals' fine print read for every anchor and radius
  regular deals   the statewide set with its evidence, schedules and branch locations
  promotions      restaurant-chain offers, their dates and the chains' locations
  online deals    the ranked result for each industry
  store sales     every sale at an online store that hasn't ended (the same for every city)
  top deals       what the home page picks its biggest deals from (top.candidates)
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import re
import shutil
import time as clock
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable, Optional
from zoneinfo import ZoneInfo

from . import industries as ind
from .config import TTL
from .geo import ad_end_local, ad_start_local, miles, parse_time
from .http import FetchError
from .local import (DETAIL_ROUNDS, DETAIL_TOP_N, LocalResult, _merge, labelled_items, score, site_deals,
                    site_merchant)
from .models import BASIS_WEIGHT, City, LocalDeal, Merchant, Terms
from .promos import _NOT_A_PROMO, brand_in, promo_dates, recurring_days
from .reference import cities, merchant as merchant_entry, norm
from .regulars import Regular, host_of, status_text
from .sales import stores_payload
from .schedule import DAY_KEYS
from .service import RADII, SlompService
from .sources.feeds import SOURCE_NAMES
from .sources.flipp import Flyer, junk_reason
from .sources.roundups import FRESH_DAYS
from .sources.shops import NOT_YET, PLATFORMS, SITES_PER_BUILD, ShopSite, same_name
from .sources.stores import MAX_RADIUS_MI, _dataset, _restaurants
from .terms import clean
from .top import stores_of

ANCHOR_MI = 20.0             # every city is within this distance of an anchor ZIP whose ads it uses
ANCHOR_POP = 50_000          # and every city this big is an anchor itself: its own ZIP's ads, as the server reads them
MORE_SEARCHES = 6            # extra searches per merchant for the items of its ads no search has returned yet
WORD_SEARCHES = 160          # searches by the words of the items still without a result (search_by_words)
WORD_BATCH = 8               # of those, run at once
WORD_MIN = 5                 # a word worth a search finds at least this many missing items, by the counts
WINDOW_DAYS = 8              # one day past the page's 7, so a deal that starts between two builds is there
ONLINE_LIMIT = 48            # online deals per industry: what the page asks the server for
PLACE_LINES = 50             # the log lists this many of the pages a build leaves for a person (place_deals); every
#                              deal it read is listed, with its lines, whatever their number
CENTRAL, MOUNTAIN = "America/Chicago", "America/Denver"
ZONES = (CENTRAL, MOUNTAIN)  # Texas's two (El Paso and Hudspeth counties are on Mountain time)
STATIC = Path(__file__).parent / "static"
# The typeface the page is set in, which it loads from beside itself, and the license that travels with it.
TYPEFACE = ("libre-franklin.woff2", "libre-franklin-OFL.txt")
RETAIL = [i for i in ind.IDS if i not in ind.LOCAL_ONLY]      # the industries weekly ads cover


# --- anchors ---------------------------------------------------------------------------------------------------
def anchors(mi: float = ANCHOR_MI, pop: int = ANCHOR_POP) -> list[City]:
    """Every city of `pop` people or more, then the largest city not yet within `mi` of an anchor, until every city is
    within `mi` of one. Ads cover regions, so a city's nearest anchor lists nearly the same ads as the city itself."""
    ordered = sorted(cities(), key=lambda c: (-(c.population or 0), c.id))
    out = [c for c in ordered if (c.population or 0) >= pop]
    for c in ordered:
        if (c.population or 0) < pop and all(miles(c.lat, c.lon, a.lat, a.lon) > mi for a in out):
            out.append(c)
    return out


def nearest_anchor(c: City, anchor_list: list[City]) -> tuple[City, float]:
    best = min(anchor_list, key=lambda a: miles(c.lat, c.lon, a.lat, a.lon))
    return best, miles(c.lat, c.lon, best.lat, best.lon)


# --- small helpers ----------------------------------------------------------------------------------------------
def _iso(d: Optional[datetime | date]) -> Optional[str]:
    return d.isoformat() if d else None


def _hms(t) -> Optional[str]:
    return t.strftime("%H:%M:%S") if t else None


def _compact(d: dict, defaults: dict) -> dict:
    """Leave out the fields that hold their default value; the page puts them back."""
    return {k: v for k, v in d.items() if k not in defaults or v != defaults[k]}


TERMS_DEFAULTS = Terms().to_dict()


def _zoned_ends(vf: datetime, vt: datetime) -> dict:
    """An ad's or item's first and last moment as the server computes them for a Central-time city, plus the Mountain
    versions where they differ and the moment the source pulls it when that comes first (Flipp ends ads at 11:59 PM
    Eastern)."""
    out = {"vf": ad_start_local(vf, CENTRAL).isoformat(), "vt": ad_end_local(vt, CENTRAL).isoformat()}
    vfm, vtm = ad_start_local(vf, MOUNTAIN), ad_end_local(vt, MOUNTAIN)
    if vfm != ad_start_local(vf, CENTRAL):
        out["vfm"] = vfm.isoformat()
    if vtm != ad_end_local(vt, CENTRAL):
        out["vtm"] = vtm.isoformat()
    if vt < max(ad_end_local(vt, CENTRAL), vtm):
        out["gone"] = vt.isoformat()
    return out


def _live(vf: datetime, vt: datetime, start: datetime, end: datetime) -> bool:
    """Live at some moment in [start, end] in either Texas zone, by the server's rules."""
    return any(min(ad_end_local(vt, z), vt) >= start and ad_start_local(vf, z) <= end for z in ZONES)


# --- weekly ads -------------------------------------------------------------------------------------------------
@dataclass
class Ads:
    start: datetime
    end: datetime
    flyers: dict[int, Flyer] = field(default_factory=dict)           # every ad live at some anchor
    at: dict[str, Optional[list[int]]] = field(default_factory=dict)  # anchor id -> its live ads, in Flipp's order
    out_of_window: Counter = field(default_factory=Counter)           # anchor id -> ads outside the window
    entries: dict[str, Merchant] = field(default_factory=dict)       # Flipp's merchant name -> registry entry
    deals: dict[int, list[LocalDeal]] = field(default_factory=dict)  # ad id -> its deals, in the ad's order
    excluded: dict[int, Counter] = field(default_factory=dict)       # ad id -> its items left out, and why
    hits: dict[str, dict] = field(default_factory=dict)              # Flipp's merchant name -> item id -> search hit
    times: dict[tuple, tuple] = field(default_factory=dict)          # (ad, item) -> (from, to) as the source states
    keys: dict[tuple, str] = field(default_factory=dict)             # (ad, item) -> the server's duplicate test
    unread: dict[int, list[dict]] = field(default_factory=dict)      # ad id -> no-saving items with saving words
    stats: Counter = field(default_factory=Counter)
    site_stores: dict[str, list] = field(default_factory=dict)       # a store found on the map -> its shops' rows
    sites: dict[int, str] = field(default_factory=dict)              # a store's own site, as an ad: id -> its host


async def search_by_words(flipp, ads: Ads, listings: dict[int, list[dict]], items_of: dict[int, set],
                          anchor_list: list[City]) -> None:
    """Search for the ad items no merchant search returned by the words of their own names.

    A merchant search returns at most ~150 items, so an ad bigger than that keeps most of its items without a result
    however many ZIPs are tried: when the holiday ads came out, 37-47% of 46,000 items had none, against 17-24% the
    week before (Oct 20-25, 2026). The search also finds items by their words, across merchants. So the word that
    most of the missing items share is searched for at the ZIP whose ads hold most of them, the hits that are missing
    are kept, and so on until WORD_SEARCHES are spent or no word would find WORD_MIN items."""
    hits = ads.hits
    todo: dict[int, tuple[str, int, list[str]]] = {}       # missing item -> (a ZIP with its ad, the ad, its words)
    for a in anchor_list:
        for fid in ads.at.get(a.id) or []:
            have = hits[ads.flyers[fid].merchant]
            for raw in listings.get(fid) or []:
                iid = raw.get("id")
                if iid in items_of[fid] and iid not in have and iid not in todo:
                    todo[iid] = (a.zip, fid, ind.words_of(clean(raw.get("brand")), clean(raw.get("name"))))
    done: set[tuple[str, str]] = set()
    while todo and ads.stats["word searches"] < WORD_SEARCHES:
        gain: Counter = Counter((w, z) for z, _, words in todo.values() for w in words if (w, z) not in done)
        room = WORD_SEARCHES - ads.stats["word searches"]
        picks = [k for k, n in gain.most_common(min(WORD_BATCH, room)) if n >= WORD_MIN]
        if not picks:
            break
        done |= set(picks)
        ads.stats["word searches"] += len(picks)

        async def one(word: str, zip_code: str) -> list[dict]:
            try:
                return (await flipp.search(zip_code, word, TTL["merchant_search"])).get("items") or []
            except FetchError:
                ads.stats["searches failed"] += 1
                return []
        for got in await asyncio.gather(*(one(w, z) for w, z in picks)):
            for item in got:
                iid = item.get("id")
                if iid in todo and item.get("flyer_id") == todo[iid][1]:
                    hits[ads.flyers[todo[iid][1]].merchant][iid] = item
                    ads.stats["found by word searches"] += 1
                    del todo[iid]


async def build_ads(svc: SlompService, anchor_list: list[City], now: datetime, log=print) -> Ads:
    ld, flipp = svc.local_deals, svc.flipp
    start = now.astimezone(ZoneInfo(CENTRAL)) - timedelta(hours=1)   # an hour back: Mountain time ends an hour later
    end = start + timedelta(days=WINDOW_DAYS, hours=1)
    ads = Ads(start, end)

    async def listed(a: City) -> Optional[list[Flyer]]:
        try:
            return await flipp.flyers(a.zip)
        except FetchError:
            return None
    t0 = clock.time()
    for a, got in zip(anchor_list, await asyncio.gather(*(listed(a) for a in anchor_list))):
        if got is None:
            ads.at[a.id] = None
            continue
        ads.at[a.id] = []
        for f in got:
            if _live(f.valid_from, f.valid_to, start, end):
                ads.flyers.setdefault(f.id, f)
                ads.at[a.id].append(f.id)
            else:
                ads.out_of_window[a.id] += 1
    ads.entries = {f.merchant: merchant_entry(f.merchant) for f in ads.flyers.values()}
    log(f"ads: {len(ads.flyers)} live ads at {sum(v is not None for v in ads.at.values())}/{len(anchor_list)} anchors "
        f"({clock.time() - t0:.0f}s)")

    t0 = clock.time()
    fids = list(ads.flyers)
    listings = dict(zip(fids, await asyncio.gather(*(ld._listing(ads.flyers[f]) for f in fids))))
    items_of = {fid: {i.get("id") for i in listings[fid] if i.get("id") and not junk_reason(i)} for fid in fids}

    # Flipp's item search gives the taxonomy labels and original prices. Item records are the same everywhere, so a
    # merchant is searched at an anchor only when one of its ads there hasn't been searched yet at another.
    covered: dict[str, set[int]] = defaultdict(set)
    hits: dict[str, dict] = defaultdict(dict)
    searched: set[tuple[str, str]] = set()
    where: dict[str, list[tuple]] = defaultdict(list)   # merchant -> (its ads at an anchor, anchor order, ZIP, the ads)
    ads.hits = hits

    async def search(name: str, zip_code: str, expect: Iterable[int] = ()) -> Optional[list[dict]]:
        searched.add((name, zip_code))
        ads.stats["searches"] += 1
        try:
            items = await flipp.merchant_items(zip_code, name, expect)
        except FetchError:
            ads.stats["searches failed"] += 1
            return None
        hits[name].update({i.get("id"): i for i in items if i.get("id")})
        return items
    for k, a in enumerate(anchor_list):
        mine: dict[str, set[int]] = defaultdict(set)
        for fid in ads.at.get(a.id) or []:
            mine[ads.flyers[fid].merchant].add(fid)
        for m, ids in mine.items():
            where[m].append((len(ids), k, a.zip, frozenset(ids)))
        todo = sorted(m for m, ids in mine.items() if not ids <= covered[m])
        found = await asyncio.gather(*(search(m, a.zip, {f for f in mine[m] if items_of[f]}) for m in todo))
        for m, items in zip(todo, found):
            if items is not None:                 # a failed search is tried again at the next anchor with these ads
                covered[m] |= mine[m]

    # A search returns at most ~150 items, and which of a merchant's items it returns differs from ZIP to ZIP with no
    # pattern Slomp can see (Family Dollar: 113 or 123 of one ad's 137 items, by ZIP). So the items still without a
    # result are searched for again at other anchors that have them, in an order that doesn't favor one region, until
    # a few searches in a row turn up nothing new.
    async def complete(m: str) -> None:
        extra = dry = 0
        order = sorted(where[m], key=lambda w: hashlib.sha1(f"{m}|{w[2]}".encode()).hexdigest())
        for _, _, zip_code, ids in order:
            if extra >= MORE_SEARCHES or dry >= 3:
                break
            missing = set().union(*(items_of[f] for f in ids)) - hits[m].keys()
            if (m, zip_code) in searched or not missing:
                continue
            extra += 1
            await search(m, zip_code, {f for f in ids if items_of[f]})
            dry = 0 if missing & hits[m].keys() else dry + 1      # this search found some of them, or none
    await asyncio.gather(*(complete(m) for m in where))
    await search_by_words(flipp, ads, listings, items_of, anchor_list)
    unsearched = sum(len(items_of[f] - hits[ads.flyers[f].merchant].keys()) for f in fids)
    ads.stats["items without a search result"] = unsearched
    log(f"ads: {ads.stats['searches']} merchant searches, {ads.stats['word searches']} word searches "
        f"({ads.stats['found by word searches']} items found); {unsearched} of {sum(map(len, items_of.values()))} "
        f"items have no search result ({clock.time() - t0:.0f}s)")
    # the hits' own taxonomy labels teach the next builds the words of brands and goods no rule names
    if getattr(svc, "db", None):
        ads.stats["new labelled examples"] = svc.db.label(
            row for m, got in hits.items() if m in ads.entries for row in labelled_items(ads.entries[m], got.values()))

    t0 = clock.time()
    central = anchor_list[0] if anchor_list[0].tz == CENTRAL else next(c for c in cities() if c.tz == CENTRAL)

    def read(fid: int) -> None:                    # every item of one ad, as LocalDeals.run reads them
        f = ads.flyers[fid]
        m = ads.entries[f.merchant]
        res = LocalResult(central, RETAIL, MAX_RADIUS_MI, start, end)
        out: list[LocalDeal] = []
        unread: list[dict] = []
        for raw_listing in listings[fid]:
            why = junk_reason(raw_listing)
            if why:
                res.excluded[why] += 1
                continue
            raw = _merge(raw_listing, hits[f.merchant].get(raw_listing.get("id")))
            d = ld._deal(raw, f, m, central, start, end, res)
            if d is not None:
                ads.times[(fid, d.item_id)] = (parse_time(d.raw.get("valid_from")) or f.valid_from,
                                               parse_time(d.raw.get("valid_to")) or f.valid_to)
                out.append(d)
            elif res.excluded_items.get(int(raw.get("id") or 0)) in _NO_SAVING and _SAVING_WORDS.search(_wording(raw)):
                unread.append(raw)
        ads.deals[fid], ads.excluded[fid], ads.unread[fid] = out, res.excluded, unread
    for fid in fids:
        read(fid)
    # Whether an ad's items come from the retailer's own product feed changes what counts as a saving. The server
    # learns it from the first search that shows the ad and reads the ad's items with it from then on; so does this.
    unknown = [fid for fid in fids if fid not in ld._feed_cache]
    await ld._learn_feeds([d for fid in fids for d in ads.deals[fid]])
    for fid in unknown:
        if ld._feed_cache.get(fid):
            read(fid)
    every = [d for fid in fids for d in ads.deals[fid]]
    log(f"ads: {sum(len(x) for x in listings.values())} items in {len(fids)} ads, {len(every)} deals, "
        f"{sum(bool(ld._feed_cache.get(f)) for f in fids)} ads from retailers' product feeds ({clock.time() - t0:.0f}s)")
    for line in coverage_report(ads, items_of, anchor_list):
        log(line)

    t0 = clock.time()
    await ld._learn_feeds(every)                   # no new reads: marks the feed ads' deals, as the server does
    for d in every:
        d.score = score(d)
        # The server keys duplicates after the ad's feed check and before any fine print is read.
        ads.keys[(d.flyer_id, d.item_id)] = dedupe_key(d)
    await _lead_details(svc, ads, anchor_list, now, log)
    log(f"ads: fine print read for {sum(d.detailed for d in every)} deals ({clock.time() - t0:.0f}s)")
    return ads


async def site_ads(svc: SlompService, ads: Ads, anchor_list: list[City], log=print) -> None:
    """Every store on the map with a website (sources/shops.py): the sales its own site states become an ad of its
    own (its id negative), listed at every anchor within MAX_RADIUS_MI of one of its shops, its shops its stores, as
    LocalDeals.run reads them for one city. A merchant with a Flipp ad that the store registry doesn't list gets its
    shops from the map by its name."""
    shops = getattr(svc, "shops", None)
    if shops is None:
        return
    t0 = clock.time()
    sites, err = await shops.directory()
    if err or not sites:
        log(f"stores' own sites: the map of shops could not be read ({err or 'no shops'})")
        return
    reads = await shops.read_all(sites.values(), budget=SITES_PER_BUILD)
    made: list[tuple[ShopSite, list[LocalDeal]]] = []
    for s in sorted(sites.values(), key=lambda s: s.key):
        deals = site_deals(s, reads.get(s.host))
        if not deals:
            continue
        fid, name = s.key, deals[0].merchant
        ads.flyers[fid] = Flyer(fid, name, 0, deals[0].valid_from, deals[0].valid_to)
        ads.entries[name] = site_merchant(s)
        ads.deals[fid], ads.excluded[fid], ads.sites[fid] = deals, Counter(), s.host
        ads.site_stores[name] = s.locations
        for d in deals:
            ads.times[(fid, d.item_id)] = (d.valid_from, d.valid_to)
            ads.keys[(fid, d.item_id)] = dedupe_key(d)
        for a in anchor_list:
            if ads.at.get(a.id) is not None and any(miles(a.lat, a.lon, r[0], r[1]) <= MAX_RADIUS_MI for r in s.locations):
                ads.at[a.id].append(fid)
        made.append((s, deals))
    placed = []
    for name, m in list(ads.entries.items()):          # as LocalDeals.run does: a merchant the map has no store of
        if m.name in ads.site_stores or _known(m):
            continue
        s = same_name(sites, m.name)
        if s:
            ads.site_stores[m.name] = s.locations
            placed.append(m.name)
    known = [r for r in reads.values() if r.note != NOT_YET]
    kinds = Counter(r.platform for r in known if r.platform in PLATFORMS and not r.note)
    # an HTTP status stays in the summary ("the products could not be read (HTTP 429)"); other details go
    notes = Counter(re.sub(r" \((?!HTTP \d{3}\)).*$", "", r.note) for r in known if r.note)
    ads.stats.update({"shop sites": len(sites), "shop sites read": len(known), "shop sites with deals": len(made),
                      "shop deals": sum(len(d) for _, d in made)})
    log(f"stores' own sites: {sum(len(s.locations) for s in sites.values())} shops on the map with a website, "
        f"{len(sites)} sites; {len(known)} known ({sum(r.charged for r in reads.values())} read in this build, the "
        f"rest remembered), {len(sites) - len(known)} wait for a later build; "
        f"{', '.join(f'{k} {v}' for k, v in kinds.most_common())}; "
        f"{len(made)} sites with {sum(len(d) for _, d in made)} deals ({clock.time() - t0:.0f}s)")
    if notes:
        log("  no sales read: " + ", ".join(f"{k} {v}" for k, v in notes.most_common()))
    pace = getattr(shops, "pace", None)
    if pace and pace.refusals:                     # how Shopify's "too many requests" went (shops._Pace)
        log(f"  Shopify asked this build to slow down {pace.refusals} times: {pace.paused_s / 60:.0f} min of pauses, "
            f"then {pace.answered_paced} of {pace.asked} requests answered one at a time; "
            + ("then the build asked Shopify no more" if pace.done else "it was asked to the end"))
    for s, deals in sorted(made, key=lambda x: -len(x[1]))[:6]:
        d = deals[0]
        log(f"  {d.merchant} ({s.host}, {reads[s.host].platform}): {len(deals)} deals, e.g. {d.title[:60]!r} "
            f"${d.terms.price:,.2f}, was ${d.terms.regular:,.2f}")
    if placed:
        log(f"  merchants with a Flipp ad placed on the map by name: {', '.join(sorted(placed))}")


_NO_SAVING = ("ad price with no saving stated", "no saving amount")
# Words of a saving in an item's own text: an item left out as having none, though its text has these, is a saving
# Slomp may not be reading ("Save $1.00" beside a price, "get ... FREE" with another item, a store coupon).
_SAVING_WORDS = re.compile(r"\b(?:save|saving|savings|off|free|get|coupon|combo|bogo|rebate|reg|was)\b|\d\s?%", re.I)


def _wording(raw: dict) -> str:
    return " ".join(clean(raw.get(k)) for k in ("pre_price_text", "price_text", "post_price_text", "sale_story")
                    if raw.get(k))


def coverage_report(ads: Ads, items_of: dict[int, set], anchor_list: list[City], samples: int = 3,
                    largest: int = 4) -> list[str]:
    """Where each merchant's ad items went, for the build's log: how many have a search result (the item search is
    the only source of an item's saving text), how many became deals and why the rest were left out, with a few items
    left out as having no saving whose own text has words of one. Then the merchants the largest anchors list."""
    by_merchant: dict[str, list[int]] = defaultdict(list)
    for fid, f in ads.flyers.items():
        by_merchant[ads.entries[f.merchant].name].append(fid)
    rows = []
    for name, fids in by_merchant.items():
        items = sum(len(items_of[f]) for f in fids)
        searched = sum(len(items_of[f] & ads.hits.get(ads.flyers[f].merchant, {}).keys()) for f in fids)
        deals = sum(len(ads.deals.get(f, [])) for f in fids)
        why = sum((ads.excluded.get(f, Counter()) for f in fids), Counter())
        unread = [r for f in fids for r in ads.unread.get(f, [])]
        rows.append((items, name, len(fids), searched, deals, why, unread))
    out = ["ads by merchant: items in its ads, with a search result, deals; left out, the most common reasons first"]
    for items, name, n_ads, searched, deals, why, unread in sorted(rows, key=lambda r: (-r[0], r[1])):
        reasons = ", ".join(f"{k} {v}" for k, v in why.most_common(3))
        more = f"; {len(unread)} left out as no saving have words of one" if unread else ""
        out.append(f"  {name}: {n_ads} ads, {items} items, {searched} with a search result, {deals} deals; "
                   f"{reasons}{more}")
        for r in unread[:samples]:
            price = r.get("current_price", r.get("price"))
            out.append(f"    {clean(r.get('name'))[:60]!r} price {price!r}: {_wording(r)[:120]!r}")
    for a in anchor_list[:largest]:
        fids = ads.at.get(a.id) or []
        names = sorted({ads.entries[ads.flyers[f].merchant].name for f in fids})
        out.append(f"ads at {a.id} ({a.zip}): {len(fids)} ads from {len(names)} merchants: {', '.join(names)}")
    return out


def dedupe_key(d: LocalDeal) -> str:
    """The server's test for the same item in two overlapping ads (LocalDeals.run)."""
    return f"{d.merchant}|{norm(d.title)}|{d.terms.price}|{d.terms.pct}"


async def _lead_details(svc: SlompService, ads: Ads, anchor_list: list[City], now: datetime, log=print) -> None:
    """Read the fine print of the deals a search shows first, as the server does for the city it searches: for each
    anchor and radius, the leading DETAIL_TOP_N deals in each industry, in up to DETAIL_ROUNDS rounds (fine print can
    lower a deal, which lets unread ones into the lead)."""
    order = lambda d: (-d.score, -(d.terms.savings or 0), d.title)            # noqa: E731
    leads: list[tuple[list[LocalDeal], dict]] = []
    for a in anchor_list:
        start = now.astimezone(ZoneInfo(a.tz))
        end = start + timedelta(days=svc.settings.window_days)
        seen: dict[str, LocalDeal] = {}
        pool: list[LocalDeal] = []
        for fid in ads.at.get(a.id) or []:
            f = ads.flyers[fid]
            if min(ad_end_local(f.valid_to, a.tz), f.valid_to) < start or ad_start_local(f.valid_from, a.tz) > end:
                continue
            for d in ads.deals[fid]:
                vf, vt = ads.times[(fid, d.item_id)]
                if min(ad_end_local(vt, a.tz), vt) < start or ad_start_local(vf, a.tz) > end:
                    continue
                k = ads.keys[(fid, d.item_id)]
                keep = seen.get(k)
                if keep is None:
                    seen[k] = d
                    pool.append(d)
                elif d.valid_to > keep.valid_to:
                    pool[pool.index(keep)] = d
                    seen[k] = d
        smap = svc.stores.near(a, list({ads.entries[ads.flyers[f].merchant].name: ads.entries[ads.flyers[f].merchant]
                                         for f in ads.at.get(a.id) or []}.values()))
        dist = {}
        for d in pool:
            near = smap.nearest(d.merchant)
            m = merchant_entry(d.merchant)
            dist[id(d)] = near.distance_mi if near else (
                -1.0 if m.map_coverage == "sparse" or (not m.wikidata and not svc.stores.known(m)) else None)
        leads.append((pool, dist))
    for rnd in range(DETAIL_ROUNDS):
        todo: dict[int, LocalDeal] = {}
        for pool, dist in leads:
            ranked = sorted(pool, key=order)
            for r in RADII:
                kept = [d for d in ranked if dist[id(d)] is not None and dist[id(d)] <= r]   # nearby, or unmapped (-1)
                for i in RETAIL:
                    for d in [d for d in kept if i in d.industries][:DETAIL_TOP_N]:
                        if not d.detailed:
                            todo[d.item_id] = d
        if not todo:
            break
        log(f"ads: round {rnd + 1}: reading the fine print of {len(todo)} deals")
        await svc.local_deals.read_details(list(todo.values()))


def ad_files(ads: Ads) -> dict[str, dict]:
    """data/ads/<id>.json for every ad, and data/ads/index.json."""
    files: dict[str, dict] = {}
    merchants: dict[str, dict] = {}
    for fid, f in ads.flyers.items():
        m = ads.entries[f.merchant]
        # a store's own site is on the map by definition: a city with none of its shops within 50 mi is too far
        merchants[m.name] = {"uncertain": fid > 0 and (m.map_coverage == "sparse" or
                                                        (not m.wikidata and not _known(m)))}
        rows = []
        for d in ads.deals[fid]:
            vf, vt = ads.times[(fid, d.item_id)]
            row = {"id": d.item_id, "title": d.title, "industries": d.industries, "category": d.category,
                   "terms": _compact(d.terms.to_dict(), TERMS_DEFAULTS), **_zoned_ends(vf, vt),
                   "retailer_url": d.retailer_url, "image_url": d.image_url, "feed": d.feed, "detailed": d.detailed,
                   "score": d.score, "dk": ads.keys[(fid, d.item_id)], "source_url": d.source_url if fid < 0 else ""}
            rows.append({k: v for k, v in row.items() if v not in ("", False, None)})
        files[f"ads/{fid}.json"] = {"id": fid, "merchant": m.name, "excluded": dict(ads.excluded[fid]), "deals": rows}
    flyers = {fid: {"merchant": ads.entries[f.merchant].name, "flipp": f.merchant,
                    **_zoned_ends(f.valid_from, f.valid_to), "n": len(ads.deals[fid])}
              for fid, f in ads.flyers.items()}
    files["ads/index.json"] = {
        "built": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "anchors": {aid: ({"ads": ids, "out": ads.out_of_window[aid]} if ids is not None else
                          {"ads": None, "error": "Flipp could not be read for this area"})
                    for aid, ids in ads.at.items()},
        "flyers": flyers, "merchants": merchants, "stats": dict(ads.stats)}
    return files


def _known(m: Merchant) -> bool:
    return bool(_dataset()["merchants"].get(m.name))


def store_file(ads: Ads) -> dict:
    """Every mapped store of the merchants that advertise: the page finds the nearest one to the city itself."""
    data = _dataset()
    names = sorted({m.name for m in ads.entries.values()})
    return {"built": data.get("built", ""),
            "merchants": {n: data["merchants"].get(n) or ads.site_stores[n] for n in names
                          if data["merchants"].get(n) or ads.site_stores.get(n)}}


# --- places' own sites ------------------------------------------------------------------------------------------
async def place_deals(svc: SlompService, now: datetime, log=print) -> dict:
    """Independent places' own sites (sources/places.py): read what this build may, before the regular deals are put
    together (the deals found join them), and say what the reading came to. Returns the pages for a person to check."""
    places = getattr(svc, "places", None)
    if places is None:
        return {"pages": []}
    t0 = clock.time()
    sites, left, err = await places.directory()
    if err or not sites:
        log(f"places' own sites: the map of places could not be read ({err or 'no places'})")
        return {"pages": places.to_check()}
    got = await places.read_all(sites.values(), today=now.astimezone(ZoneInfo(CENTRAL)).date())
    waits = f", {sum(x['deals'] for x in got.stale)} of them at {len(got.stale)} sites not read again yet" if got.stale else ""
    log(f"places' own sites: {got.sites} independent places on the map with a site of their own; "
        f"{got.sites - got.waiting} known ({got.read} read in this build, the rest remembered), {got.waiting} wait for a "
        f"later build; {got.with_deal} state a standing deal ({got.deals} deals{waits}), {got.to_check} name one without "
        f"its days or its offer ({clock.time() - t0:.0f}s)")
    if got.notes:
        log("  no deal read: " + ", ".join(f"{k} {n}" for k, n in got.notes.most_common()))
    if left:
        log("  places left out: " + ", ".join(f"{k} {n}" for k, n in left.most_common()))
    # What the sites read in this build said, so that a person reading the log can hold it against the pages: first the
    # sites read for the first time, then those read again because the rules changed, then the deals that are gone.
    said = sorted(got.new, key=lambda x: (bool(x.get("again")), x["place"].lower(), x["site"]))
    deals = [x for x in said if "offer" in x]
    checks = list({(x["site"], x["why"], x["url"]): x for x in said if "why" in x}.values())     # a line for each page and reason
    for x in deals:                                # every one: a reading no log has given is a reading nobody has checked
        days = "daily" if len(x["days"]) == 7 else " ".join(DAY_KEYS[d] for d in x["days"])
        log(f"  found{' again' if x.get('again') else ''}: {x['place']} ({x['site']}): {days}"
            f"{', ' + x['time'] if x['time'] else ''} | {x['offer'][:140]} | {x['url']}")
        log(f"      its lines: {x['quote'][:230]}")       # as they stand on the page, for whoever checks the reading
    for x in sorted(got.lost, key=lambda x: x["place"].lower()):
        log(f"  no longer read: {x['place']} ({x['site']}): {x['note'] or 'its pages state no standing deal'}")
    # ...and the sites that were due a reading under the new rules and did not get one: their deals stand as last read
    for x in sorted(got.stale, key=lambda x: x["place"].lower()):
        day = datetime.fromtimestamp(x["read"], ZoneInfo(CENTRAL))
        log(f"  not read again: {x['place']} ({x['site']}): {x['note']}; {x['deals']} deal{'s' if x['deals'] != 1 else ''} "
            f"as read on {day:%b} {day.day}")
    for x in checks[:PLACE_LINES]:
        log(f"  to check: {x['place']} ({x['site']}): {x['why']} | {x['url']}")
    if len(checks) > PLACE_LINES:
        log(f"  ...and {len(checks) - PLACE_LINES} more pages to check from this build's reading")
    return {"pages": places.to_check()}


def regulars_left_out(excluded: Counter) -> str:
    """What kept entries out of the regular deals, for a build's log: first the entries whose evidence has lapsed (the
    registry's own deals go that way), then the commonest other reasons. The count of regular deals moves from build
    to build, and without this line a log cannot say why."""
    rows = [(re.sub(r"^regular deal(?: \(([^)]*)\))?: ", lambda m: f"{m.group(1)}: " if m.group(1) else "", k), n)
            for k, n in excluded.most_common() if "(yours)" not in k]
    lapsed = sum(n for k, n in rows if k.startswith("no evidence recent enough"))
    rest = [f"{k} {n}" for k, n in rows if not k.startswith("no evidence recent enough")]
    return "; ".join([f"no evidence recent enough to rely on {lapsed}"] + rest[:5]) + \
        (f"; and {len(rest) - 5} more reasons" if len(rest) > 5 else "")


def regulars_count(regs: dict) -> str:
    """How many regular deals a build shows, and how many of them were read on places' own sites: the rest are the
    registry's and the lists', and a build's log can then be held against the places reader's own count."""
    on_sites = sum(1 for r in regs["regulars"] if r.get("origin") == "found")
    return f"{len(regs['regulars'])}" + (f", {on_sites} of them read on places' own sites" if on_sites else "")


async def regulars_with_places(svc: SlompService, now: datetime, log=print) -> tuple[dict, dict]:
    """(the regular deals' file, the pages for a person to check). The places' sites are read first, because the deals
    found there join the regular deals; they are an extra, and the site is built and published without them if their
    reading fails."""
    try:
        checks = await place_deals(svc, now, log)
    except Exception as e:
        log(f"places' own sites: not read in this build ({type(e).__name__}: {e})")
        checks = {"pages": []}
    return await regulars_file(svc, now, log), checks


# --- regular deals ----------------------------------------------------------------------------------------------
def _regular(r: Regular, today: date) -> dict:
    s = r.schedule
    t = Terms(**{**r.terms.to_dict(), "conditions": list(r.conditions)})
    live = [e for e in r.evidence if e.live]
    lead = next((e for k in ("official", "rewards", "list", "article", "yours") for e in live if e.kind == k), None)
    weight = BASIS_WEIGHT.get(t.basis, 0.0) * (0.5 if t.hedge else 1.0)          # as Regulars._deal ranks it
    windows = {z: [[_hms(a), _hms(b)] for a, b in s.local_windows(today, ZoneInfo(z))] for z in ZONES}
    out = {
        "id": r.id, "brand": r.brand, "offer": r.offer, "industries": r.industries, "kind": r.kind, "origin": r.origin,
        "terms": _compact(t.to_dict(), TERMS_DEFAULTS), "link": r.link, "image_url": r.image_url, "note": r.note,
        "source_url": (lead.url if lead else "") or r.link,
        "score": round((t.pct or 0.0) * weight * r.weight, 2),
        "status": r.status, "status_text": status_text(r), "evidence": [e.to_dict() for e in r.evidence],
        "off": sorted({d for e in live for d in e.off}),
        "logo": {"url": r.logo["url"], "fit": r.logo.get("fit", "contain")} if r.logo.get("url") else None,
        "schedule": {"days": sorted(set(s.days)), "monthly": s.monthly, "until": _iso(s.until), "since": _iso(s.since),
                     "windows": windows},
        "days_text": s.days_text().replace("Every ", "Some ", t.hedge == "select weeks") +
                     ("s" if t.hedge == "select weeks" and len(s.days) == 1 else ""),
        "time_text": {z: s.time_text(today, ZoneInfo(z)) for z in ZONES},
    }
    if r.places:
        out["places"] = [[float(p["lat"]), float(p["lon"]), str(p.get("name") or r.brand), str(p.get("address") or "")]
                         for p in r.places if p.get("lat") is not None and p.get("lon") is not None]
    else:
        out["chain"] = r.chain.key if r.chain else None
        out["area"] = r.area
    return out


async def regulars_file(svc: SlompService, now: datetime, log=print) -> dict:
    now = now.astimezone(ZoneInfo(CENTRAL))           # "today" is a Texas date, wherever the build runs
    unread: Counter = Counter()
    check = svc.regulars.check

    async def noted(spec: dict, *args, **kwargs):      # which evidence pages couldn't be read here, and why
        ev = await check(spec, *args, **kwargs)
        if not ev.found:
            unread[(host_of(str(spec.get("url") or "")), ev.note or "the page no longer says this")] += 1
        return ev
    svc.regulars.check = noted
    try:
        rset = await svc.regulars.all(now=now)
    finally:
        svc.regulars.check = check
    for (host, why), n in unread.most_common():
        log(f"regular deals: evidence not read at {host}: {why}" + (f" ({n} pages)" if n > 1 else ""))
    if rset.excluded:
        log("regular deals left out: " + regulars_left_out(rset.excluded))
    today = now.date()
    for s in rset.sources:                             # the weekday roundups: a page that moved, went stale or broke
        modified = date.fromisoformat(s["modified"]) if s.get("modified") else None
        if s.get("moved_from"):
            log(f"regular deals: {s['name']}: the page moved to {s['url']} (was {s['moved_from']})")
        elif s.get("error") and s.get("url"):
            log(f"regular deals: {s['name']}: {s['error']} ({s['url']})")
        elif s.get("entries") and s.get("url") and (not modified or (today - modified).days > FRESH_DAYS):
            log(f"regular deals: {s['name']}: last modified {s.get('modified') or 'on no date it states'}, too long "
                f"ago to rely on ({s['url']})")
    # Your own file stays on your computer: the published site never shows it.
    shown = [r for r in rset.regulars if r.origin != "yours"]
    rows = [_regular(r, today) for r in shown]
    chains = {}
    for r in shown:
        if not r.places and r.chain and r.chain.key not in chains:
            chains[r.chain.key] = {"name": r.chain.name, "rows": [list(x) for x in r.chain.locations]}
    sources = [s for s in rset.sources if s.get("name") != "Your regular deals"]
    return {"built": now.isoformat(timespec="seconds"), "regulars": rows, "chains": chains,
            "excluded": {k: v for k, v in rset.excluded.most_common() if "(yours)" not in k}, "sources": sources}


# --- restaurant promotions --------------------------------------------------------------------------------------
async def promos_file(svc: SlompService, now: datetime) -> dict:
    """The parts of RestaurantPromos.near that don't depend on the city: which posts are restaurant offers, which
    chain, and the dates each states, read in both Texas zones."""
    posts, sources = await svc.promos.posts()
    excluded: Counter = Counter()
    items, chains = [], {}
    for p in posts:
        if _NOT_A_PROMO.search(p.title):
            excluded["promotion: gift card, subscription, game or merchandise"] += 1
            continue
        qid = None
        if p.seller:
            hit = svc.promos.locator.brand(p.seller)
            qid = hit[0] if hit else None
        qid = qid or brand_in(p.title)
        if not qid:
            excluded["promotion: not a mapped restaurant chain"] += 1
            continue
        text = f"{p.title}. {p.text[:400]}"
        zones = {}
        for z in ZONES:
            tz = ZoneInfo(z)
            posted = (p.posted_at or now).astimezone(tz).date()
            first, last, how = promo_dates(text, posted)
            stated = p.expires_at.astimezone(tz).date() if p.expires_stated and p.expires_at else None
            zones[z] = {"posted": _iso(posted), "first": _iso(first), "last": _iso(last), "how": how,
                        "stated": _iso(stated)}
        items.append({"id": p.id, "title": clean(p.title), "summary": clean(p.title)[:140], "url": p.url,
                      "image": p.image, "qid": qid,
                      "posted_now": p.posted_at is None, "zones": zones, "recur": recurring_days(text),
                      "app": bool(re.search(r"\bapp\b", text, re.I)), "dinein": bool(re.search(r"dine-?in", text, re.I))})
        if qid not in chains:
            b = _restaurants()["brands"][qid]
            chains[qid] = {"name": b["name"], "rows": [list(x) for x in b["locations"]]}
    return {"built": now.isoformat(timespec="seconds"), "items": items, "chains": chains,
            "excluded": dict(excluded.most_common()), "sources": sources}


# --- online deals -----------------------------------------------------------------------------------------------
async def online_files(svc: SlompService, log=print) -> dict[str, dict]:
    files = {}
    left_out: dict[str, dict[str, str]] = {}
    for i in ind.IDS:
        if not ind.BY_ID[i].online:
            continue
        t0 = clock.time()
        res = await svc.online(i, ONLINE_LIMIT)
        files[f"online/{i}.json"] = res.to_dict()
        log(f"online: {i}: {len(res.deals.get(i, []))} deals ({clock.time() - t0:.0f}s)")
        for reason, posts in getattr(res, "left_out", {}).items():
            left_out.setdefault(reason, {}).update(posts)
    for line in left_out_lines("online", left_out):
        log(line)
    return files


# The reasons a post can be left out for that may hide a real deal Slomp should have read: the build log names a few
# of those posts, so a check of the build sees what was missed, not only how much.
TELLING = ("no industry", "no price", "store not identified", "doesn't say the store ships")
TELLING_SAMPLES = 8


def left_out_lines(what: str, left_out: dict[str, dict[str, str]]) -> list[str]:
    if not left_out:
        return []
    counts = sorted(((len(v), k) for k, v in left_out.items()), key=lambda x: (-x[0], x[1]))
    lines = [f"{what}: posts left out: " + ", ".join(f"{k} {n}" for n, k in counts)]
    for n, reason in counts:
        if any(t in reason for t in TELLING):
            lines.append(f"  {reason}: " + "; ".join(list(left_out[reason].values())[:TELLING_SAMPLES]))
    return lines


def feed_lines(feeds) -> list[str]:
    """For a build's log: how many posts each deal site's feeds gave, how many pages were read past a first page, and
    the feeds that could not be read. Two builds' counts of sales, online deals and promotions can only be compared
    when they read the same posts (run 169, Nov 23, 2026 showed 13 fewer promotions and nothing said why)."""
    read = getattr(feeds, "read_log", None) or {}
    if not read:
        return []
    by_site: dict[str, list] = defaultdict(lambda: [set(), 0, 0])        # the posts' ids, feeds, pages past the first
    for r in read.values():
        site = by_site[r["source"]]
        site[0] |= r["ids"]
        site[1] += 1
        site[2] += max(0, r["pages"] - 1)
    order = sorted(by_site.items(), key=lambda kv: (-len(kv[1][0]), kv[0]))
    lines = [f"deal feeds: {sum(len(v[0]) for _, v in order)} posts from {len(read)} feeds: " +
             ", ".join(f"{SOURCE_NAMES.get(k, k)} {len(v[0])} from {v[1]}" for k, v in order) +
             f"; pages read past a first page: {sum(v[2] for _, v in order)}"]
    for label, key in (("not read", "error"), ("a later page not read", "cut")):
        failed = sorted(f"{name} ({r[key]})" for name, r in read.items() if r[key])
        if failed:
            lines.append(f"  {label}: " + "; ".join(failed[:FEEDS_NAMED]) +
                         (f"; and {len(failed) - FEEDS_NAMED} more" if len(failed) > FEEDS_NAMED else ""))
    return lines


FEEDS_NAMED = 12
NAMED_SAMPLES = 40


def _how_kind(how: str) -> str:
    """How a sale's store was decided, without the words of the one post: "the title names it and the post says …"."""
    kind = re.sub(r"\s*\([^()]*\)", "", how)
    kind = re.sub(r"\"[^\"]*\"|'[^']*'", "…", kind)
    return re.sub(r"links to \S+$", "links to its site", kind) or "not said"


def named_store_lines(sales: Iterable) -> list[str]:
    """For a build's log: how the sales' stores were decided, and every sale at a store Slomp keeps no entry for that
    the post's own words named. Those readings can go wrong ("Stuffed" of "the Stuffed Animals page"), and the log is
    where a check of the build sees each one."""
    sales = list(sales)
    if not sales:
        return []

    def how(s) -> str:
        return str((s.raw or {}).get("store_how", ""))
    listed = Counter(_how_kind(how(s)) for s in sales if s.store)
    unlisted = [s for s in sales if not s.store]
    lines = ["store sales: stores on Slomp's list were decided by: " + ", ".join(f"{k} {n}" for k, n in listed.most_common())]
    if unlisted:
        kinds = Counter(_how_kind(how(s)) for s in unlisted)
        lines.append(f"store sales: {len(unlisted)} sales at {len({s.store_name for s in unlisted})} stores Slomp keeps "
                     "no entry for, decided by: " + ", ".join(f"{k} {n}" for k, n in kinds.most_common()))
        worded = sorted((s for s in unlisted if not how(s).startswith("dealnews")), key=lambda s: (s.store_name.lower(), s.id))
        for s in worded[:NAMED_SAMPLES]:
            lines.append(f"  {s.store_name}: {s.title[:80]!r} ({s.source}; {how(s)}; {', '.join(s.industries)})")
        if len(worded) > NAMED_SAMPLES:
            lines.append(f"  and {len(worded) - NAMED_SAMPLES} more")
    return lines


# --- online stores' sales ----------------------------------------------------------------------------------------
async def sales_file(svc: SlompService, log=print) -> dict:
    """Every sale not yet ended when read; engine.js applies the industries and the moment of the search, as
    sales.select does on the server."""
    t0 = clock.time()
    res = await svc.sales_result()
    log(f"store sales: {len(res.sales)} sales at {len({s.store or s.store_name for s in res.sales})} online stores "
        f"({clock.time() - t0:.0f}s)")
    for line in named_store_lines(res.sales):
        log(line)
    places = [s for s in res.sources if s.get("own_site")]          # the venues' own ticket pages (slomp/entertainment.py)
    if places:
        log(f"places' own pages: {sum(s['posts'] for s in places)} of {len(places)} state a sale" +
            "".join(f"; {s['name'].removesuffix(' (its own site)')} not read ({s.get('error') or 'no page'})" for s in places if not s["ok"]))
    for line in left_out_lines("store sales", getattr(res, "left_out", {})):
        log(line)
    return {"built": res.generated_at.isoformat(timespec="seconds"), "generated_at": res.generated_at.isoformat(),
            "sales": [s.to_dict() for s in res.sales], "stores": res.stores or stores_payload(),
            "excluded": dict(res.excluded.most_common()), "sources": res.sources}


# --- the home page's biggest deals -------------------------------------------------------------------------------
async def top_file(svc: SlompService, now: datetime, online: bool = True) -> dict:
    """What the home page picks its biggest deals from (top.candidates). engine.js picks the ones live at the moment
    the page is opened, as top.pick does on the server. Built last, from what the other parts read."""
    pool = await svc.top_pool(now, wait=True, online=online)
    return {"built": now.isoformat(timespec="seconds"), "candidates": pool, "stores": stores_of(pool)}


# --- the site ---------------------------------------------------------------------------------------------------
def meta_file(anchor_list: list[City], built: datetime, parts: dict) -> dict:
    out = []
    for c in cities():
        a, d = nearest_anchor(c, anchor_list)
        out.append({"id": c.id, "name": c.name, "county": c.county, "population": c.population, "zip": c.zip,
                    "kind": c.kind, "lat": c.lat, "lon": c.lon, "tz": c.tz, "anchor": a.id,
                    "anchor_mi": round(d, 1)})
    return {"built": built.isoformat(timespec="seconds"), "cities": out,
            "industries": [{"id": i.id, "name": i.name, "description": i.description, "online": i.online, "sales": i.sales}
                           for i in ind.INDUSTRIES],
            "radii_mi": list(RADII), "window_days": 7, "anchor_mi": ANCHOR_MI,
            "anchors": {a.id: {"name": a.name, "zip": a.zip} for a in anchor_list}, "parts": parts}


def page_html() -> str:
    """The server's page with the engine loaded first, which switches it to the published site's mode."""
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    marker = '<script>\n"use strict";'
    if marker not in html:
        raise RuntimeError("index.html no longer has the marker the site build inserts engine.js before")
    return html.replace(marker, '<script src="engine.js"></script>\n' + marker, 1)


def page_files() -> dict[str, str | bytes]:
    """The page and what it loads from beside itself: the engine, and its typeface with that typeface's license."""
    return {"index.html": page_html(), "engine.js": (STATIC / "engine.js").read_text(encoding="utf-8"),
            **{name: (STATIC / name).read_bytes() for name in TYPEFACE}}


def write(out: Path, files: dict[str, dict | str | bytes]) -> int:
    total = 0
    for rel, content in files.items():
        p = out / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            p.write_bytes(content)
            total += len(content)
            continue
        text = content if isinstance(content, str) else json.dumps(content, ensure_ascii=False, separators=(",", ":"))
        p.write_text(text, encoding="utf-8")
        total += len(text.encode())
    return total


def learned_line(svc: SlompService, ads: Ads, onl: dict, sal: Optional[dict]) -> str:
    """What the learned industry words did in this build, and what the build gave the next one to learn from."""
    lex = getattr(svc, "lexicon", None) or ind.Lexicon()

    def by_words(rule) -> bool:
        return str(rule or "").startswith("learned:")
    n_ads = sum(by_words(d.industry_rule) for v in ads.deals.values() for d in v)
    n_online = len({d["id"] for f in onl.values() for v in f.get("deals", {}).values() for d in v
                    if by_words(d.get("industry_rule"))})
    n_sales = sum(by_words(s.get("industry_rule")) for s in (sal or {}).get("sales", []))
    return (f"industries: {lex.words()} words learned from {lex.examples} labelled items and posts filed {n_ads} ad "
            f"deals, {n_online} online deals and {n_sales} sales; this build adds "
            f"{ads.stats['new labelled examples']} examples")


async def build(out: Path, now: Optional[datetime] = None, anchor_mi: float = ANCHOR_MI, online: bool = True,
                svc: Optional[SlompService] = None, prune: bool = False, log=print, inspect: Optional[dict] = None) -> dict:
    """Read everything and write the site into `out` (replacing what is there). Returns a summary. `prune` drops
    cached responses more than 3 days past their lifetime (the workflow's cache travels between runs); `inspect`, when
    given, receives what the build read (the parity check uses it)."""
    now = now or datetime.now(timezone.utc)
    own = svc is None
    svc = svc or SlompService()
    anchor_list = anchors(anchor_mi)
    log(f"{len(anchor_list)} anchors within {anchor_mi:g} mi of every Texas city")
    t0 = clock.time()
    try:
        ads_task = asyncio.create_task(build_ads(svc, anchor_list, now, log))
        regs_task = asyncio.create_task(regulars_with_places(svc, now, log))
        promos_task = asyncio.create_task(promos_file(svc, now))
        online_task = asyncio.create_task(online_files(svc, log)) if online else None
        sales_task = asyncio.create_task(sales_file(svc, log)) if online else None
        ads = await ads_task
        await site_ads(svc, ads, anchor_list, log)
        if inspect is not None:
            inspect["ads"] = ads
        (regs, checks), promos = await regs_task, await promos_task
        onl = await online_task if online_task else {}
        sal = await sales_task if sales_task else None
        top = await top_file(svc, now, online)
        log(f"regular deals: {regulars_count(regs)}; promotions: {len(promos['items'])} offers; "
            f"home page: {len(top['candidates'])} candidates for its biggest deals")
        for line in feed_lines(getattr(svc, "feeds", None)):
            log(line)
        log(learned_line(svc, ads, onl, sal))
        files: dict[str, dict | str] = {}
        files.update({f"data/{k}": v for k, v in ad_files(ads).items()})
        files["data/stores.json"] = store_file(ads)
        files["data/regulars.json"] = regs
        # not shown on the page: the pages that name a deal without stating it in full, for a person to look at
        files["data/places-to-check.json"] = {"built": now.isoformat(timespec="seconds"), **checks}
        files["data/promos.json"] = promos
        files.update({f"data/{k}": v for k, v in onl.items()})
        if sal is not None:
            files["data/sales.json"] = sal
        files["data/top.json"] = top
        parts = {"ads": {"ads": len(ads.flyers), "anchors_read": sum(v is not None for v in ads.at.values()),
                         "anchors": len(anchor_list), **dict(ads.stats)},
                 "regulars": len(regs["regulars"]), "promotions": len(promos["items"]),
                 "online": {k.split("/")[1].removesuffix(".json"): len(next(iter(v["deals"].values()), []))
                            for k, v in onl.items()},
                 "sales": len(sal["sales"]) if sal else 0, "top": len(top["candidates"]),
                 "seconds": round(clock.time() - t0), "requests": {h: s.get("requests", 0)
                                                                  for h, s in svc.http.stats.items()}}
        files["data/meta.json"] = meta_file(anchor_list, now, parts)
        files.update(page_files())
        if out.exists():
            shutil.rmtree(out)
        size = write(out, files)
        log(f"wrote {len(files)} files, {size / 1e6:.1f} MB, to {out} ({clock.time() - t0:.0f}s in all)")
        return {**parts, "files": len(files), "bytes": size}
    finally:
        if prune:
            # A source that is briefly down falls back to its last good answer, so expired answers are kept a while.
            log(f"cache: dropped {svc.db.cache_purge(older_than_s=3 * 86400)} expired responses")
        if own:
            await svc.aclose()
