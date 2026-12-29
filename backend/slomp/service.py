"""SlompService: one entry point for the API, the CLI and the verification harness.

Validates inputs against the fixed lists, runs the pipelines, merges restaurant promotions and regular deals into
the local result, and caches results for 30 minutes so repeat views are instant.
"""
from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone
from typing import Optional

from . import industries as ind
from . import search as keywords
from . import top as top_deals
from .config import Settings
from .db import Store as DB
from .http import PoliteClient
from .local import LocalDeals, LocalResult, window_for
from .models import City
from .online import OnlineDeals, OnlineResult
from .promos import RestaurantPromos
from .regulars import Regulars
from .reference import city as city_by_id, find_cities
from .sales import SalesResult, StoreSales, to_payload
from .sources.feeds import DealFeeds
from .sources.flipp import FlippClient
from .sources.prices import PriceSources
from .sources.shops import ShopSites
from .sources.places import PlaceSites, registry_hosts, registry_places
from .sources.stores import RestaurantLocator, StoreLocator

RESULT_TTL_S = 30 * 60
ONLINE_MAX = 100            # online deals kept per industry; requests take a slice
RADII = (10.0, 25.0, 50.0)


class InputError(ValueError):
    """An input outside the fixed lists. `choices` helps the caller fix it."""

    def __init__(self, message: str, choices: Optional[list] = None):
        super().__init__(message)
        self.choices = choices or []


def resolve_city(city_id: str) -> City:
    c = city_by_id(city_id)
    if c:
        return c
    near = [x.id for x in find_cities(city_id, 5)]
    raise InputError(f"unknown city {city_id!r}: choose a Texas city id from /api/v1/meta", near)


def resolve_industries(raw, online_only: bool = False, sales: bool = False) -> list[str]:
    ok, bad = ind.parse_ids(raw)
    if bad or not ok:
        raise InputError(f"unknown industries {bad}" if bad else "choose at least one industry", list(ind.IDS))
    return [i for i in dict.fromkeys(ok) if (not online_only or ind.BY_ID[i].online) and (not sales or ind.BY_ID[i].sales)]


def searched(industries, q) -> tuple:
    """(the industries a search is in, the words it asks for). With words and no industry, every industry."""
    asked = keywords.words(q)
    none = not (industries.strip() if isinstance(industries, str) else list(industries or []))
    return (list(ind.IDS) if asked and none else industries), asked


class SlompService:
    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or Settings()
        self.db = DB(self.settings.db_path)
        # the words earlier reads learned from labelled items and posts (industries.Lexicon); this run's are added
        # as it reads, for the next run
        self.lexicon = ind.Lexicon.learn((w, i) for _, w, i in self.db.labelled(ind.LEARN_DAYS * 86400))
        ind.use_lexicon(self.lexicon)
        self.http = PoliteClient(self.db, self.settings)
        self.flipp = FlippClient(self.http)
        self.stores = StoreLocator()
        self.shops = ShopSites(self.http)
        self.feeds = DealFeeds(self.http)
        self.prices = PriceSources(self.http, self.flipp)
        self.local_deals = LocalDeals(self.flipp, self.stores, self.shops)
        self.online_deals = OnlineDeals(self.feeds, self.prices, self.db)
        self.promos = RestaurantPromos(self.feeds, RestaurantLocator())
        self.regulars = Regulars(self.http, self.db, self.settings)
        self.places = PlaceSites(self.http, covered=registry_hosts(self.regulars.registry),
                                 known=registry_places(self.regulars.registry))
        self.regulars.also = self.places.regulars
        self.store_sales = StoreSales(self.feeds, self.http, self.db)
        self._cache: dict[tuple, tuple[float, object]] = {}
        self._locks: dict[tuple, asyncio.Lock] = {}
        self._refreshing: Optional[asyncio.Task] = None

    async def aclose(self) -> None:
        if self._refreshing:
            self._refreshing.cancel()
        await self.http.aclose()

    async def _cached(self, key: tuple, make):
        hit = self._cache.get(key)
        if hit and time.time() - hit[0] < RESULT_TTL_S:
            return hit[1]
        lock = self._locks.setdefault(key, asyncio.Lock())
        async with lock:                                  # one computation per key, however many callers
            hit = self._cache.get(key)
            if hit and time.time() - hit[0] < RESULT_TTL_S:
                return hit[1]
            value = await make()
            self._cache[key] = (time.time(), value)
            return value

    async def local(self, city_id: str, industries, radius_mi: float = 25.0,
                    now: Optional[datetime] = None, use_cache: bool = True) -> LocalResult:
        c = resolve_city(city_id)
        inds = resolve_industries(industries)
        radius = float(radius_mi)
        if radius not in RADII:
            raise InputError(f"radius must be one of {list(RADII)}", list(RADII))

        async def make() -> LocalResult:
            retail = [i for i in inds if i not in ind.LOCAL_ONLY]         # the industries weekly ads cover
            if retail:
                res = await self.local_deals.run(c, retail, radius, now, self.settings.window_days)
            else:
                start, end = window_for(c, now, self.settings.window_days)
                res = LocalResult(c, inds, radius, start, end)
            if "dining" in inds:
                promos, sources = await self.promos.near(c, radius, res.window_start, res.window_end, res.excluded)
                res.promotions = sorted(res.promotions + promos, key=lambda d: (-d.score, d.ends_in_days, d.title))
                res.sources += sources
            res.regulars, sources = await self.regulars.near(c, inds, radius, res.window_start, res.window_end,
                                                              res.excluded)
            res.sources += sources
            res.industries = inds
            return res
        if not use_cache or now is not None:
            return await make()
        return await self._cached(("local", c.id, tuple(sorted(inds)), radius), make)

    async def online(self, industries, limit: int = 25, compare: bool = True,
                     use_cache: bool = True) -> OnlineResult:
        inds = resolve_industries(industries, online_only=True)
        if not inds:
            raise InputError("Restaurants & Dining and Movies & Entertainment have local deals only; choose another "
                             "industry for online deals", [i for i in ind.IDS if ind.BY_ID[i].online])
        limit = max(1, min(int(limit), ONLINE_MAX))
        if not use_cache:
            return await self.online_deals.run(inds, limit=limit, compare=compare)
        parts = await asyncio.gather(*(self._online_part(i, compare) for i in inds))
        merged = OnlineResult(inds)
        names: set[str] = set()
        for i, part in zip(inds, parts):
            merged.deals[i] = part.deals.get(i, [])[:limit]
            for k, v in part.excluded.items():          # shared feeds are counted once, not once per industry
                merged.excluded[k] = max(merged.excluded[k], v)
            for reason, posts in part.left_out.items():
                merged.left_out.setdefault(reason, {}).update(posts)
            merged.sources += [x for x in part.sources if x["name"] not in names]
            names |= {x["name"] for x in part.sources}
            merged.generated_at = min(merged.generated_at, part.generated_at)
        return merged

    async def search(self, city_id: str, industries="", radius_mi: float = 25.0, limit: int = 25, q: str = "") -> dict:
        """Deals near a city, online deals and sales in one answer (/api/v1/search), narrowed to the deals that say
        the words in `q` when it has any (slomp/search.py)."""
        industries, asked = searched(industries, q)
        chosen = resolve_industries(industries)
        online_inds = [i for i in chosen if ind.BY_ID[i].online]
        sale_inds = [i for i in chosen if ind.BY_ID[i].sales]   # Movies & Entertainment has sales and no product deals

        async def none():
            return None
        # with words, every online deal kept is looked through, and the best `limit` of those that say them shown
        loc, onl, sal = await asyncio.gather(self.local(city_id, chosen, radius_mi),
                                             self.online(online_inds, ONLINE_MAX if asked else limit) if online_inds else none(),
                                             self.sales(sale_inds) if sale_inds else none())
        return {"local": keywords.local(loc.to_dict(), asked),
                "online": keywords.online(onl.to_dict(), asked, max(1, min(int(limit), ONLINE_MAX))) if onl else None,
                "sales": keywords.sales(sal, asked) if sal else None, "query": keywords.query(q)}

    def _online_part(self, i: str, compare: bool = True):
        """One industry's online deals, cached at the largest size, so "tech" and "tech,fashion", any limit, the
        warm-up and the home page all share one computation."""
        return self._cached(("online", i, compare),
                            lambda: self.online_deals.run([i], limit=ONLINE_MAX, compare=compare))

    async def _online_ready(self) -> list[OnlineResult]:
        """The online industries already computed, however long ago. The missing and expired ones are computed in
        the background, one at a time as warm() does, for the next request."""
        parts, due = [], []
        for i in top_deals.ONLINE_IDS:
            hit = self._cache.get(("online", i, True))
            if hit:
                parts.append(hit[1])
            if not hit or time.time() - hit[0] >= RESULT_TTL_S:
                due.append(i)
        if due and (self._refreshing is None or self._refreshing.done()):
            self._refreshing = asyncio.create_task(self._refresh_online(due))
        return parts

    async def _refresh_online(self, inds: list[str]) -> None:
        for i in inds:
            try:
                await self._online_part(i)
            except Exception:                             # best-effort, like warming
                pass

    async def top_pool(self, now: Optional[datetime] = None, wait: bool = True, online: bool = True) -> list[dict]:
        """The deals the home page picks from (top.candidates): regular deals and promotions at chains found all over
        Texas, and online deals and sales at the big online stores. `wait`: compute every online industry first (the
        CLI, the published site's build); else use the ones already computed."""
        now = now or datetime.now(timezone.utc)
        rset = await self.regulars.all(now=now)
        posts, _ = await self.promos.posts()
        parts, sales = [], None
        if online:
            parts = [await self._online_part(i) for i in top_deals.ONLINE_IDS] if wait else await self._online_ready()
            sales = await self.sales_result()
        return top_deals.candidates(now, rset.regulars, self.promos, posts, parts, sales)

    async def top(self, now: Optional[datetime] = None, wait: bool = False) -> dict:
        """The home page's biggest deals at `now` (the API's /api/v1/top)."""
        now = now or datetime.now(timezone.utc)
        return top_deals.payload(await self.top_pool(now, wait), now)

    async def sales_result(self, use_cache: bool = True) -> SalesResult:
        """Every sale at an online store that hasn't ended: the same for every city, so computed once."""
        if not use_cache:
            return await self.store_sales.run()
        return await self._cached(("sales",), self.store_sales.run)

    async def sales(self, industries, now: Optional[datetime] = None, use_cache: bool = True) -> dict:
        """Sales at online stores in the chosen industries, live at `now` (the moment of the request)."""
        inds = resolve_industries(industries, sales=True)
        if not inds:
            raise InputError("Restaurants & Dining has local deals only; choose another industry for sales",
                             list(ind.SALE_IDS))
        return to_payload(await self.sales_result(use_cache), inds, now)

    async def warm(self) -> None:
        """Compute every industry's online deals in the background, one at a time (the price sources are slow by
        design), so the first visitor doesn't wait for them."""
        try:
            await self.regulars.all()                     # regular deals are the same for every city
        except Exception:                                 # warming is best-effort
            pass
        try:
            await self.sales_result()                     # so are online stores' sales
        except Exception:
            pass
        for i in ind.IDS:
            if ind.BY_ID[i].online:
                try:
                    await self.online(i)
                except Exception:
                    pass

    def health(self) -> dict:
        return {"hosts": self.http.health(), "store_map_built": self.stores.built(),
                "venue_map_built": self.regulars.venues.built(), "cached_results": len(self._cache)}
