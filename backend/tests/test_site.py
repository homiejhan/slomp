"""The published site: the build's offline pieces, and engine.js on a small hand-made dataset (needs Node)."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from slomp.geo import miles
from slomp.reference import cities
from slomp.site import ANCHOR_MI, ANCHOR_POP, STATIC, _zoned_ends, anchors, nearest_anchor, page_files, page_html, write


def test_every_city_is_near_an_anchor_and_every_big_city_is_one():
    a = anchors()
    ids = [x.id for x in a]
    assert ids[0] == "houston" and {"plano", "irving", "denton", "odessa", "round-rock"} <= set(ids)
    for c in cities():
        assert nearest_anchor(c, a)[1] <= ANCHOR_MI
        assert (c.population or 0) < ANCHOR_POP or c.id in ids
    small = [x for x in a if (x.population or 0) < ANCHOR_POP]      # the rest are spread out: 1 per 20 mi
    for x in small:
        assert all(miles(x.lat, x.lon, y.lat, y.lon) > ANCHOR_MI for y in a[:a.index(x)])
    assert [x.id for x in anchors()] == ids                           # the same every run


def test_ad_end_in_eastern_time_is_the_end_of_that_day_in_each_texas_zone():
    # Flipp writes "through Oct 7" as 11:59 PM Eastern and pulls the item then (10:59 PM Central).
    vf = datetime(2026, 10, 1, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    vt = datetime(2026, 10, 7, 23, 59, 59, tzinfo=ZoneInfo("America/New_York"))
    e = _zoned_ends(vf, vt)
    assert e["vf"] == "2026-10-01T00:00:00-05:00" and e["vfm"] == "2026-10-01T00:00:00-06:00"
    assert e["vt"] == "2026-10-07T23:59:59-05:00" and e["vtm"] == "2026-10-07T23:59:59-06:00"
    assert e["gone"] == "2026-10-07T23:59:59-04:00"


def test_an_ad_stated_in_utc_needs_no_mountain_copy_when_it_isnt_normalized():
    vf = datetime.fromisoformat("2026-10-01T15:00:00+00:00")       # mid-day: a real moment, kept as it is
    vt = datetime.fromisoformat("2026-10-07T18:00:00+00:00")
    e = _zoned_ends(vf, vt)
    assert "vfm" not in e and "vtm" not in e and "gone" not in e
    assert e["vt"] == "2026-10-07T13:00:00-05:00"


def test_the_published_page_loads_the_engine_before_its_own_script():
    html = page_html()
    i, j = html.index('<script src="engine.js"></script>'), html.index('"use strict";')
    assert i < j
    assert 'typeof SlompStatic !== "undefined"' in html


def test_the_published_site_carries_every_file_the_page_loads_from_beside_itself(tmp_path):
    # the engine, and since Jan 2, 2027 the typeface the page is set in, with the license that must travel with it
    html, files = page_html(), page_files()
    named = set(re.findall(r'(?:src|href)="([\w.-]+\.(?:js|woff2))"', html)) | set(re.findall(r'url\("([\w.-]+)"\)', html))
    assert named == {"engine.js", "libre-franklin.woff2"} and named < set(files) and files["index.html"] == html
    assert files["libre-franklin.woff2"][:4] == b"wOF2" and b"SIL OPEN FONT LICENSE" in files["libre-franklin-OFL.txt"]
    size = write(tmp_path, {**files, "data/x.json": {"a": 1}})
    assert (tmp_path / "libre-franklin.woff2").read_bytes() == files["libre-franklin.woff2"]
    assert json.loads((tmp_path / "data" / "x.json").read_text()) == {"a": 1}
    assert size == sum(p.stat().st_size for p in tmp_path.rglob("*") if p.is_file())


def test_the_server_hands_out_the_pages_typeface(tmp_path, monkeypatch):
    import asyncio

    import httpx

    from slomp import api
    monkeypatch.setenv("SLOMP_WARM", "0")
    monkeypatch.setenv("SLOMP_CACHE_DIR", str(tmp_path))

    async def go():
        async with api.lifespan(api.app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=api.app), base_url="http://slomp.test") as client:
                return await client.get("/libre-franklin.woff2"), await client.get("/")
    face, page = asyncio.run(go())
    assert face.status_code == 200 and face.headers["content-type"] == "font/woff2" and face.content[:4] == b"wOF2"
    assert 'url("libre-franklin.woff2")' in page.text


# --- engine.js on a hand-made site ------------------------------------------------------------------------------
NOW = "2026-10-06T15:00:00-05:00"          # a Tuesday afternoon in Central time
DRIVER = r"""
const fs = require("fs"), path = require("path");
const [site, casesPath] = process.argv.slice(1);
const engine = require(path.join(site, "engine.js"));
engine.configure({loader: p => Promise.resolve(JSON.parse(fs.readFileSync(path.join(site, "data", p), "utf8")))});
(async () => {
  const out = [];
  for (const c of JSON.parse(fs.readFileSync(casesPath, "utf8"))) {
    try { out.push(await engine.search(c)); } catch (e) { out.push({error: String(e)}); }
  }
  process.stdout.write(JSON.stringify(out));
})();
"""


def _site(tmp: Path) -> Path:
    data = tmp / "data"
    (data / "ads").mkdir(parents=True)
    (data / "online").mkdir()
    shutil.copy(STATIC / "engine.js", tmp / "engine.js")
    city = lambda cid, name, lat, lon, tz, anchor, mi: {                                     # noqa: E731
        "id": cid, "name": name, "county": "Test County", "population": 1000, "zip": "78701", "kind": "city",
        "lat": lat, "lon": lon, "tz": tz, "anchor": anchor, "anchor_mi": mi}
    files = {
        "meta.json": {"built": "2026-10-06T19:00:00+00:00", "radii_mi": [10, 25, 50], "anchors": {
                          "alpha": {"name": "Alpha", "zip": "78701"}, "gamma": {"name": "Gamma", "zip": "79901"}},
                      "industries": [{"id": "grocery", "name": "Grocery", "description": "", "online": True},
                                     {"id": "tech", "name": "Tech", "description": "", "online": True},
                                     {"id": "dining", "name": "Dining", "description": "", "online": False}],
                      "cities": [city("alpha", "Alpha", 30.0, -97.0, "America/Chicago", "alpha", 0.0),
                                 city("beta", "Beta", 30.1, -97.0, "America/Chicago", "alpha", 6.9),
                                 city("gamma", "Gamma", 31.8, -106.4, "America/Denver", "gamma", 0.0)]},
        "ads/index.json": {
            "anchors": {"alpha": {"ads": [1, 2], "out": 1}, "gamma": {"ads": [3], "out": 0}},
            "flyers": {"1": {"merchant": "Mart", "flipp": "Mart", "vf": "2026-10-01T00:00:00-05:00",
                             "vt": "2026-10-07T23:59:59-05:00"},
                       "2": {"merchant": "Mart", "flipp": "Mart", "vf": "2026-10-05T00:00:00-05:00",
                             "vt": "2026-10-11T23:59:59-05:00"},
                       "3": {"merchant": "Mart", "flipp": "Mart", "vf": "2026-10-01T00:00:00-05:00",
                             "vt": "2026-10-10T23:59:59-05:00", "vtm": "2026-10-10T23:59:59-06:00"}},
            "merchants": {"Mart": {"uncertain": False}}},
        "ads/1.json": {"id": 1, "merchant": "Mart", "excluded": {"no saving amount": 2}, "deals": [
            {"id": 11, "title": "Apples", "industries": ["grocery"], "terms": {"price": 1.0, "pct": 50.0,
             "basis": "store_regular"}, "vf": "2026-10-01T00:00:00-05:00", "vt": "2026-10-07T23:59:59-05:00",
             "score": 45.0, "dk": "Mart|apples|1.0|50.0"},
            {"id": 12, "title": "Laptop", "industries": ["tech"], "terms": {"price": 300.0, "pct": 25.0,
             "basis": "store_regular"}, "vf": "2026-10-01T00:00:00-05:00", "vt": "2026-10-07T23:59:59-05:00",
             "score": 22.5, "dk": "Mart|laptop|300.0|25.0"},
            {"id": 13, "title": "Old cheese", "industries": ["grocery"], "terms": {"price": 2.0, "pct": 20.0},
             "vf": "2026-09-28T00:00:00-05:00", "vt": "2026-10-05T23:59:59-05:00", "score": 1.0, "dk": "x"}]},
        "ads/2.json": {"id": 2, "merchant": "Mart", "excluded": {}, "deals": [
            {"id": 21, "title": "Apples", "industries": ["grocery"], "terms": {"price": 1.0, "pct": 50.0,
             "basis": "store_regular"}, "vf": "2026-10-05T00:00:00-05:00", "vt": "2026-10-11T23:59:59-05:00",
             "score": 45.0, "dk": "Mart|apples|1.0|50.0"}]},
        "ads/3.json": {"id": 3, "merchant": "Mart", "excluded": {}, "deals": [
            {"id": 31, "title": "Chiles", "industries": ["grocery"], "terms": {"price": 1.0, "pct": 10.0},
             "vf": "2026-10-01T00:00:00-05:00", "vt": "2026-10-06T23:59:59-05:00",
             "vtm": "2026-10-06T23:59:59-06:00", "gone": "2026-10-06T23:59:59-04:00", "score": 5.0, "dk": "y"},
            {"id": 32, "title": "Tortillas", "industries": ["grocery"], "terms": {"price": 2.0, "pct": 20.0},
             "vf": "2026-10-01T00:00:00-05:00", "vt": "2026-10-06T23:59:59-05:00",
             "vtm": "2026-10-06T23:59:59-06:00", "score": 6.0, "dk": "z"}]},
        "stores.json": {"built": "2026-10-01", "merchants": {"Mart": [
            [30.0, -97.2, "Mart West", "1 West St", "osm:node/1"], [30.12, -97.0, "Mart North", "2 North St", "osm:node/2"],
            [31.79, -106.4, "Mart El Paso", "3 Sun St", "osm:node/3"]]}},
        "regulars.json": {"excluded": {"regular deal: no evidence recent enough to rely on": 1}, "sources": [],
                          "chains": {"v:cine": {"name": "Cine", "rows": [[30.01, -97.0, "Cine Alpha", "9 Film Rd",
                                                                          "osm:way/9"]]}},
                          "regulars": [{"id": "cine-tue", "brand": "Cine", "offer": "Discount Tuesdays: $5 movies",
                                        "industries": ["dining"], "kind": "cinema", "origin": "registry",
                                        "terms": {"price": 5.0, "conditions": ["rewards members"]},
                                        "link": "https://cine.example/deals", "image_url": "", "note": "",
                                        "source_url": "https://cine.example/deals", "score": 0.0,
                                        "status": "confirmed", "status_text": "Confirmed on cine.example",
                                        "evidence": [], "off": [], "logo": None, "chain": "v:cine", "area": None,
                                        "schedule": {"days": [1], "monthly": "", "until": None, "since": None,
                                                     "windows": {"America/Chicago": [["16:00:00", "18:00:00"]],
                                                                 "America/Denver": [["16:00:00", "18:00:00"]]}},
                                        "days_text": "Every Tuesday",
                                        "time_text": {"America/Chicago": "4–6 pm", "America/Denver": "4–6 pm"}}]},
        "promos.json": {"excluded": {}, "sources": [], "chains": {}, "items": []},
        "online/grocery.json": {"generated_at": "2026-10-06T19:00:00+00:00", "excluded": {"other industry": 3},
                                "sources": [{"name": "dealnews", "ok": True}],
                                "deals": {"grocery": [{"id": "dn:1"}, {"id": "dn:2"}]}},
        "online/tech.json": {"generated_at": "2026-10-06T18:00:00+00:00", "excluded": {"other industry": 5},
                             "sources": [{"name": "dealnews", "ok": True}, {"name": "slickdeals", "ok": False}],
                             "deals": {"tech": [{"id": "dn:3"}]}},
    }
    for rel, content in files.items():
        (data / rel).write_text(json.dumps(content))
    return tmp


def _search(tmp: Path, cases: list[dict]) -> list[dict]:
    site = _site(tmp)
    (tmp / "cases.json").write_text(json.dumps(cases))
    out = subprocess.run(["node", "-e", DRIVER, str(site), str(tmp / "cases.json")], capture_output=True, text=True,
                         check=True)
    return json.loads(out.stdout)


needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="Node isn't installed")


@needs_node
def test_engine_answers_like_the_server_on_a_small_site(tmp_path):
    alpha, beta, wide, gamma = _search(tmp_path, [
        {"city": "alpha", "industries": "grocery,tech,dining", "radius_mi": 10, "limit": 1, "now": NOW},
        {"city": "beta", "industries": "grocery", "radius_mi": 10, "now": NOW},
        {"city": "alpha", "industries": "grocery", "radius_mi": 25, "now": NOW},
        {"city": "gamma", "industries": "grocery", "radius_mi": 10, "now": "2026-10-07T00:30:00-05:00"}])
    L = alpha["local"]
    assert L["window"] == {"start": "2026-10-06T15:00:00-05:00", "end": "2026-10-13T15:00:00-05:00"}
    # The same apples in two ads: the copy that runs longer is kept. Old cheese ended yesterday.
    assert [d["id"] for d in L["deals"]] == ["flipp:21", "flipp:12"]
    apples = L["deals"][0]
    assert apples["store"]["name"] == "Mart North" and apples["store"]["distance_mi"] == 8.3
    assert apples["valid_to"] == "2026-10-11T23:59:59-05:00" and apples["ends_in_days"] == 5
    assert apples["terms"]["qty"] == 1 and apples["terms"]["conditions"] == [] and apples["kind"] == "deal"
    ex = L["excluded"]
    assert ex["same item in another ad"] == 1 and ex["item already ended"] == 1 and ex["no saving amount"] == 2
    assert ex["ad outside the 7-day window"] == 1
    # Regular deals: Tuesdays 4-6 pm. Today's (it's 3 pm) counts; next Tuesday's starts after the window ends.
    reg = L["regulars"][0]
    assert reg["regular"]["next"] == ["2026-10-06"] and reg["valid_from"] == "2026-10-06T16:00:00-05:00"
    assert reg["regular"]["ends"] == "18:00" and reg["store"]["name"] == "Cine Alpha"
    # Online: each industry's list, cut to the limit; shared feeds counted once.
    O = alpha["online"]
    assert O["industries"] == ["grocery", "tech"] and O["counts"] == {"grocery": 1, "tech": 1}
    assert O["generated_at"] == "2026-10-06T18:00:00+00:00" and O["excluded"] == {"other industry": 5}
    assert [s["name"] for s in O["sources"]] == ["dealnews", "slickdeals"]
    # A city that isn't an anchor says whose ads it shows; the radius is measured from the city itself.
    assert beta["local"]["ads_from"] == {"id": "alpha", "name": "Alpha", "mi": 6.9}
    assert [d["store"]["distance_mi"] for d in beta["local"]["deals"]] == [1.4]
    assert [d["id"] for d in wide["local"]["deals"]] == ["flipp:21"] and wide["local"]["beyond_radius"] == []
    # Mountain time, 11:30 PM: an item that ends at the end of the day locally is still on (it ended an hour ago in
    # Central time); one Flipp pulls at 11:59 PM Eastern is gone.
    G = gamma["local"]
    assert G["window"]["start"] == "2026-10-06T23:30:00-06:00"
    assert [d["id"] for d in G["deals"]] == ["flipp:32"] and G["excluded"]["item already ended"] == 1
    assert G["deals"][0]["valid_to"] == "2026-10-06T23:59:59-06:00" and G["deals"][0]["store"]["distance_mi"] == 0.7


@needs_node
def test_engine_regular_deal_whose_hours_are_over_shows_next_week(tmp_path):
    late, = _search(tmp_path, [{"city": "alpha", "industries": "dining", "radius_mi": 10,
                                "now": "2026-10-06T18:30:00-05:00"}])
    reg = late["local"]["regulars"][0]
    assert reg["regular"]["next"] == ["2026-10-13"] and reg["starts_in_days"] == 7
    assert late["online"] is None and late["local"]["deals"] == []


# --- item searches cached before a merchant's new ad came out ----------------------------------------------------
class _Http:
    """Answers Flipp's item search from a 'cache' (yesterday's answer) or 'fresh' (today's), and records which."""

    def __init__(self, cached: list[dict], fresh: list[dict] | None, read_at: float = 0.0):
        self.cached, self.fresh, self.calls, self.read_at = cached, fresh, [], read_at

    async def get(self, url, params=None, *, ttl_s, use_cache=True, **kw):
        from slomp.http import FetchError, Response
        self.calls.append("cache" if use_cache else "fresh")
        if not use_cache and self.fresh is None:
            raise FetchError(url, "network error")
        items = self.cached if use_cache else self.fresh
        return Response(url, url, 200, "application/json", json.dumps({"items": items}).encode(), self.read_at,
                        from_cache=use_cache)


def _item(i: int, flyer: int, merchant: str = "Sprouts Farmers Market") -> dict:
    return {"id": i, "flyer_id": flyer, "merchant_name": merchant}


def test_a_cached_search_from_before_a_new_ad_is_read_again():
    import asyncio
    from slomp.sources.flipp import FlippClient
    yesterday = [_item(1, 10), _item(2, 10), _item(3, 99, "Other Store")]
    today = yesterday[:2] + [_item(4, 11)]
    http = _Http(yesterday, today)
    got = asyncio.run(FlippClient(http).merchant_items("78701", "Sprouts Farmers Market", {10, 11}))
    assert [i["id"] for i in got] == [1, 2, 4] and http.calls == ["cache", "fresh"]
    # nothing new expected: the cached answer stands
    http = _Http(yesterday, today)
    assert [i["id"] for i in asyncio.run(FlippClient(http).merchant_items("78701", "Sprouts Farmers Market", {10}))] \
        == [1, 2] and http.calls == ["cache"]
    # the fresh read fails: yesterday's answer is still the best there is
    http = _Http(yesterday, None)
    assert [i["id"] for i in asyncio.run(FlippClient(http).merchant_items("78701", "Sprouts Farmers Market", {10, 11}))] \
        == [1, 2] and http.calls == ["cache", "fresh"]


def test_a_cached_search_holding_an_ended_ads_items_is_read_again():
    # Oct 13-14, 2026: a search read while last week's ad and this week's both ran gave most of its ~150 items to last
    # week's. Those ended that night; the next builds kept the day-old answer and missed most of this week's items.
    import asyncio
    from datetime import datetime, timezone
    from slomp.sources.flipp import FlippClient
    read_at = datetime(2026, 10, 13, 12, 48, tzinfo=timezone.utc).timestamp()
    now = datetime(2026, 10, 14, 10, 22, tzinfo=timezone.utc).timestamp()
    last_week = [{**_item(i, 10), "valid_to": "2026-10-13T23:59:59-04:00"} for i in (1, 2, 3)]
    this_week = [{**_item(i, 11), "valid_to": "2026-10-20T23:59:59-04:00"} for i in (4, 5, 6, 7)]
    http = _Http(last_week + this_week[:1], this_week, read_at)
    got = asyncio.run(FlippClient(http).merchant_items("78701", "Sprouts Farmers Market", {11}, now=now))
    assert [i["id"] for i in got] == [4, 5, 6, 7] and http.calls == ["cache", "fresh"]
    # read before it ended, used before it ended: the answer stands
    http = _Http(last_week + this_week[:1], this_week, read_at)
    early = datetime(2026, 10, 13, 20, 0, tzinfo=timezone.utc).timestamp()
    asyncio.run(FlippClient(http).merchant_items("78701", "Sprouts Farmers Market", {11}, now=early))
    assert http.calls == ["cache"]
    # an answer that already held ended items when it was read is not read again for them
    http = _Http(last_week + this_week[:1], this_week, datetime(2026, 10, 14, 9, 0, tzinfo=timezone.utc).timestamp())
    asyncio.run(FlippClient(http).merchant_items("78701", "Sprouts Farmers Market", {11}, now=now))
    assert http.calls == ["cache"]


# --- where each merchant's ad items went, in the build's log -----------------------------------------------------
class _Flipp:
    """One H-E-B ad at every ZIP: a price beside a coupon with no amount, a price with its regular price, a bare
    price."""

    def __init__(self, flyer):
        self.flyer = flyer

    async def flyers(self, zip_code):
        return [self.flyer]

    async def flyer_items(self, flyer_id):
        return [{"id": i, "flyer_id": flyer_id, "name": name, "price": price, "display_type": 1}
                for i, name, price in ((101, "H-E-B Shredded Cheese", "2.50"), (102, "Barilla Pasta", "1.25"),
                                       (103, "Bananas", "0.50"))]

    async def merchant_items(self, zip_code, merchant, expect=()):
        food = {"merchant_name": "H-E-B", "flyer_id": self.flyer.id, "_L1": "Food, Beverages & Tobacco",
                "_L2": "Food Items"}
        return [{**food, "id": 101, "current_price": 2.5, "sale_story": "FINAL PRICE WITH COUPON"},
                {**food, "id": 102, "current_price": 1.25, "original_price": 2.0}]

    async def item(self, item_id):
        return {}


def test_the_build_logs_where_each_merchants_items_went():
    import asyncio
    from datetime import datetime
    from types import SimpleNamespace

    from slomp.local import LocalDeals
    from slomp.reference import cities
    from slomp.site import build_ads
    from slomp.sources.flipp import Flyer
    from slomp.sources.stores import StoreLocator
    austin = next(c for c in cities() if c.id == "austin")
    flyer = Flyer(1, "H-E-B", 0, datetime.fromisoformat("2026-10-14T00:00:00-05:00"),
                  datetime.fromisoformat("2026-10-20T23:59:59-04:00"))
    flipp = _Flipp(flyer)
    svc = SimpleNamespace(flipp=flipp, stores=StoreLocator(), local_deals=LocalDeals(flipp, StoreLocator()),
                          settings=SimpleNamespace(window_days=7))
    lines: list[str] = []
    ads = asyncio.run(build_ads(svc, [austin], datetime.fromisoformat("2026-10-16T12:00:00-05:00"), lines.append))
    assert [d.item_id for d in ads.deals[1]] == [102]
    at = lines.index("ads by merchant: items in its ads, with a search result, deals; left out, the most common "
                     "reasons first")
    assert lines[at + 1] == ("  H-E-B: 1 ads, 3 items, 2 with a search result, 1 deals; ad price with no saving "
                             "stated 2; 1 left out as no saving have words of one")
    assert lines[at + 2] == "    'H-E-B Shredded Cheese' price '2.50': 'FINAL PRICE WITH COUPON'"      # not the bare price
    assert lines[at + 3] == "ads at austin (78703): 1 ads from 1 merchants: H-E-B"


class _BigAd(_Flipp):
    """A toy ad bigger than one merchant search: the search returns its first 2 items; the rest are found by words."""
    NAMES = ["LEGO City Fire Truck", "LEGO Star Wars X-Wing", "LEGO Friends Cafe", "LEGO Technic Bulldozer",
             "LEGO Duplo Train", "LEGO Icons Bouquet", "LEGO Minecraft Village", "LEGO Speed Champions Car",
             "Barbie Dreamhouse", "Hot Wheels Track Set"]

    def __init__(self, flyer):
        super().__init__(flyer)
        self.queries = []

    def _item(self, i, name):
        return {"id": 200 + i, "flyer_id": self.flyer.id, "merchant_name": "H-E-B", "name": name, "_L1": "Toys & Games",
                "current_price": 20.0, "original_price": 30.0}

    async def flyer_items(self, flyer_id):
        return [{"id": 200 + i, "flyer_id": flyer_id, "name": n, "price": "20.00", "display_type": 1}
                for i, n in enumerate(self.NAMES)]

    async def merchant_items(self, zip_code, merchant, expect=()):
        return [self._item(i, n) for i, n in enumerate(self.NAMES[:2])]

    async def search(self, zip_code, query, ttl_s=None):
        self.queries.append(query)
        return {"items": [self._item(i, n) for i, n in enumerate(self.NAMES) if query.lower() in n.lower()]}


def test_items_no_merchant_search_returned_are_searched_for_by_their_words():
    import asyncio
    from datetime import datetime
    from types import SimpleNamespace

    from slomp.local import LocalDeals
    from slomp.reference import cities
    from slomp.site import build_ads
    from slomp.sources.flipp import Flyer
    from slomp.sources.stores import StoreLocator
    austin = next(c for c in cities() if c.id == "austin")
    flyer = Flyer(1, "H-E-B", 0, datetime.fromisoformat("2026-10-14T00:00:00-05:00"),
                  datetime.fromisoformat("2026-10-20T23:59:59-04:00"))
    flipp = _BigAd(flyer)
    svc = SimpleNamespace(flipp=flipp, stores=StoreLocator(), local_deals=LocalDeals(flipp, StoreLocator()),
                          settings=SimpleNamespace(window_days=7))
    lines: list[str] = []
    ads = asyncio.run(build_ads(svc, [austin], datetime.fromisoformat("2026-10-16T12:00:00-05:00"), lines.append))
    # the six LEGO sets the merchant search missed share a word; the Barbie and Hot Wheels items share none with
    # enough others to be worth a search
    assert flipp.queries == ["lego"]
    assert set(ads.hits["H-E-B"]) == set(range(200, 208))
    line = next(x for x in lines if "merchant searches" in x)
    assert "1 word searches (6 items found); 2 of 10 items have no search result" in line
