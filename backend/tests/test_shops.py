"""Every store in an area and the sales its own site states (sources/shops.py, local.site_deals, site.site_ads)."""
import asyncio
import json
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from slomp.config import Settings
from slomp.db import Store as DB
from slomp.http import Blocked, PoliteClient, Response, cache_key
from slomp.local import SITE_DAYS, LocalDeals, site_deals, site_merchant
from slomp.sources.shops import (ShopSite, ShopSites, SiteItem, SiteRead, host_of, parse_map, platform_of,
                                 shopify_items, woo_items)

NOW = datetime(2026, 11, 9, 18, tzinfo=timezone.utc)          # Monday noon in Texas


def _shop(i, kind, website, lat=30.27, lon=-97.74, name="Bike Shed", typ="node", **tags):
    return {"type": typ, "id": i, **({"lat": lat, "lon": lon} if typ == "node" else {"center": {"lat": lat, "lon": lon}}),
            "tags": {"shop": kind, "name": name, "website": website, "addr:housenumber": "12",
                     "addr:street": "Main St", "addr:city": "Austin", **tags}}


MAP = {"elements": [
    _shop(1, "bicycle", "https://www.bikeshed.example/"),
    _shop(2, "bicycle", "https://bikeshed.example", typ="way"),                 # its building: the same shop
    _shop(3, "bicycle", "bikeshed.example/locations/north", lat=30.40, lon=-97.70, name="Bike Shed North"),
    _shop(4, "clothes", "https://www.facebook.com/somestore", name="Some Store"),   # not the shop's own site
    _shop(5, "supermarket", "https://www.heb.com/heb-store/US/tx/austin", name="H-E-B"),   # on Flipp: read there
    _shop(6, "hairdresser", "https://cuts.example", name="Cuts"),               # a service, not goods
    _shop(7, "furniture", "http://Sofa-Town.example:8080/home", lat=29.42, lon=-98.49, name="Sofa Town"),
]}


def test_the_map_gives_one_site_per_store_with_its_shops():
    sites = parse_map(MAP)
    assert sorted(sites) == ["bikeshed.example", "sofa-town.example"]
    bike = sites["bikeshed.example"]
    assert (bike.name, bike.kinds, bike.industries) == ("Bike Shed", ("bicycle",), ("sports",))
    assert [r[2:] for r in bike.locations] == [["Bike Shed", "12 Main St, Austin", "osm:node/1"],
                                              ["Bike Shed North", "12 Main St, Austin", "osm:node/3"]]
    assert bike.key < 0 and bike.key == ShopSite("bikeshed.example", "", (), ()).key
    assert host_of("WWW.Example.com/a") == "example.com" and host_of("") == host_of("not a site") == ""


def test_a_site_says_which_platform_it_runs_on():
    assert platform_of('<script src="//cdn.shopify.com/s/files/1/theme.js"></script>') == "shopify"
    assert platform_of('<body class="home woocommerce-page">') == "woocommerce"
    assert platform_of("<html><body>Just a page</body></html>") == ""


SHOPIFY = {"products": [
    {"title": "Trail Helmet", "handle": "trail-helmet", "product_type": "Helmets", "tags": ["MTB", "Safety"],
     "images": [{"src": "https://cdn.example/helmet.jpg"}],
     "variants": [{"price": "59.99", "compare_at_price": "89.99", "available": True},
                  {"price": "64.99", "compare_at_price": "89.99", "available": True}]},
    {"title": "Tube", "handle": "tube", "variants": [{"price": "8.00", "compare_at_price": None}]},
    {"title": "Gloves", "handle": "gloves", "tags": "Apparel, Winter",
     "variants": [{"price": "20.00", "compare_at_price": "40.00", "available": False},
                  {"price": "30.00", "compare_at_price": "40.00", "available": True},
                  {"price": "40.00", "compare_at_price": None, "available": True}]},
]}
WOO = [
    {"name": "Velvet Sofa &amp; Ottoman", "permalink": "https://sofa-town.example/p/velvet",
     "prices": {"price": "79900", "regular_price": "119900", "sale_price": "79900", "currency_code": "USD",
                "currency_minor_unit": 2}, "categories": [{"name": "Sofas"}], "images": [{"src": "https://x/s.jpg"}]},
    {"name": "Lamp", "permalink": "https://sofa-town.example/p/lamp",
     "prices": {"price": "5000", "regular_price": "5000", "currency_code": "USD", "currency_minor_unit": 2}},
    {"name": "Rug", "prices": {"price": "100", "regular_price": "200", "currency_code": "CAD", "currency_minor_unit": 0}},
]


def test_a_shops_products_on_sale_with_the_price_they_were():
    helmet, gloves = shopify_items(SHOPIFY, "bikeshed.example")
    assert (helmet.title, helmet.price, helmet.regular, helmet.basis, helmet.pct) == \
        ("Trail Helmet", 59.99, 89.99, "list", 33.3)
    assert helmet.url == "https://bikeshed.example/products/trail-helmet" and not helmet.options
    assert helmet.words == "Helmets MTB Safety" and helmet.image == "https://cdn.example/helmet.jpg"
    assert (gloves.price, gloves.regular, gloves.options) == (30.0, 40.0, True)     # the sold-out size isn't counted
    sofa, = woo_items(WOO, "sofa-town.example")
    assert (sofa.title, sofa.price, sofa.regular, sofa.basis, sofa.words) == \
        ("Velvet Sofa & Ottoman", 799.0, 1199.0, "store_regular", "Sofas")


class _Net:
    """A PoliteClient whose network is a dict: URL (with its query) -> body, a status, or an exception."""

    def __init__(self, tmp_path, pages):
        self.client = PoliteClient(DB(tmp_path / "c.db"), Settings(cache_dir=tmp_path))
        self.pages, self.calls, self.headers = pages, [], {}

        async def fetch(url, params, headers, html, timeout_s):
            key = cache_key(url, params)
            self.calls.append(key)
            self.headers[key] = headers or {}
            got = self.pages.get(key, 404)
            if isinstance(got, Exception):
                raise got
            status, body = (got, b"") if isinstance(got, int) else (200, got.encode() if isinstance(got, str)
                                                                         else json.dumps(got).encode())
            return Response(key, key, status, "", body, time.time())
        self.client._fetch = fetch


def _pages():
    return {"https://bikeshed.example/robots.txt": "User-agent: *\nDisallow: /cart",
            "https://bikeshed.example/": '<link href="//cdn.shopify.com/x.css">',
            "https://bikeshed.example/products.json?limit=250&page=1": SHOPIFY,
            "https://sofa-town.example/robots.txt": "",
            "https://sofa-town.example/": '<link href="/wp-content/plugins/woocommerce/x.css">',
            "https://sofa-town.example/wp-json/wc/store/v1/products?on_sale=true&page=1&per_page=100": 404,
            "https://sofa-town.example/wp-json/wc/store/products?on_sale=true&page=1&per_page=100": WOO,
            "https://walled.example/robots.txt": "",
            "https://walled.example/": Blocked("https://walled.example/", "the site served a bot check"),
            "https://private.example/robots.txt": "User-agent: *\nDisallow: /"}


def test_reading_a_sites_sales_on_each_platform_and_what_stops_it(tmp_path):
    net = _Net(tmp_path, _pages())
    sh = ShopSites(net.client)
    site = lambda host: ShopSite(host, host, ("bicycle",), ("sports",), [[30.27, -97.74, "", "", "osm:node/1"]])  # noqa
    reads = asyncio.run(sh.read_all([site(h) for h in ("bikeshed.example", "sofa-town.example", "walled.example",
                                                       "private.example")], budget=10))
    assert reads["bikeshed.example"].platform == "shopify" and len(reads["bikeshed.example"].items) == 2
    assert reads["sofa-town.example"].platform == "woocommerce" and reads["sofa-town.example"].items[0].price == 799.0
    assert reads["walled.example"].note == "the site answered with a bot check"
    assert reads["private.example"].note == "disallowed by robots.txt"
    assert all(r.charged for r in reads.values()) and sh.budget == 6
    # the cache keeps what the pages said, not the pages: the platform, and the products on sale
    store = net.client.store
    assert store.cache_get("https://bikeshed.example/").body == b"<!-- slomp: the site runs on shopify -->"
    kept = json.loads(store.cache_get("https://bikeshed.example/products.json?limit=250&page=1").body)
    assert kept["_count"] == 3 and [p["title"] for p in kept["products"]] == ["Trail Helmet", "Gloves"]
    # read again: all cached, nothing spent
    again = asyncio.run(sh.read_all([site("bikeshed.example")], budget=0))
    assert len(again["bikeshed.example"].items) == 2 and not again["bikeshed.example"].charged
    # a site not read yet waits when the build's reads are spent
    assert asyncio.run(sh.read_all([site("new.example")], budget=0))["new.example"].note.startswith("not read yet")


def _read(items, at=NOW):
    return SiteRead(platform="shopify", items=items, read_at=at.timestamp())


def test_a_stores_sale_items_become_its_deals():
    bike = ShopSite("bikeshed.example", "Bike Shed", ("bicycle",), ("sports",), [[30.27, -97.74, "Bike Shed", "", "r"]])
    items = [SiteItem("Trail Helmet", 59.99, 89.99, "list", "https://bikeshed.example/products/a", words="Helmets"),
             SiteItem("Trail Helmet", 61.99, 89.99, "list", "https://bikeshed.example/products/b"),   # same product
             SiteItem("Chain Lube", 9.50, 10.00, "list", "https://bikeshed.example/products/lube"),   # 5%: too little
             SiteItem("Gift Card", 1.0, 100.0, "list", "https://bikeshed.example/products/gc"),        # 99%: not a price
             SiteItem("Rain Jacket", 45.0, 90.0, "list", "https://bikeshed.example/products/jacket", options=True)]
    deals = site_deals(bike, _read(items))
    assert [d.title for d in deals] == ["Rain Jacket", "Trail Helmet"]
    jacket, helmet = deals
    # a bike shop's jacket is cycling gear: what the store sells decides what its words leave open
    assert jacket.industries == ["sports"] and helmet.industries == ["sports"]
    assert jacket.terms.conditions == ["price on the store's website", "some sizes or colors only"]
    assert (helmet.terms.basis, helmet.terms.savings, helmet.terms.pct) == ("list", 30.0, 33.3)
    assert helmet.id.startswith("site:") and helmet.flyer_id == bike.key and helmet.detailed
    assert helmet.source_url == helmet.retailer_url == "https://bikeshed.example/products/a"
    # shown on the day it was read and the next, as an ad states its days
    assert helmet.valid_from.isoformat() == "2026-11-09T00:00:00-06:00"
    assert helmet.valid_to.isoformat() == "2026-11-10T23:59:59-06:00" and SITE_DAYS == 2
    # a store named like a chain in the registry is told apart by its site
    assert site_merchant(ShopSite("target-feed.example", "Target", ("variety_store",), ("home",))).name == \
        "Target (target-feed.example)"
    assert site_deals(bike, SiteRead()) == [] and site_deals(bike, None) == []


class _Shops:
    """ShopSites with a fixed map and reads."""

    def __init__(self, sites, reads):
        self.sites, self.reads, self.budget = sites, reads, 0

    async def directory(self):
        return self.sites, ""

    async def read_all(self, sites, budget=None, at_once=24):
        return {s.host: self.reads[s.host] for s in sites if s.host in self.reads}


class _NoAds:
    async def flyers(self, zip_code):
        return []


def _two_stores():
    bike = ShopSite("bikeshed.example", "Bike Shed", ("bicycle",), ("sports",),
                    [[30.2672, -97.7431, "Bike Shed", "12 Main St, Austin", "osm:node/1"]])
    far = ShopSite("faraway.example", "Far Away", ("toys",), ("toys",),
                   [[31.7619, -106.4850, "Far Away", "1 Sun St, El Paso", "osm:node/2"]])
    reads = {"bikeshed.example": _read([SiteItem("Trail Helmet", 59.99, 89.99, "list", "https://bikeshed.example/p/h")]),
             "faraway.example": _read([SiteItem("Kite", 5.0, 10.0, "list", "https://faraway.example/p/k")])}
    return {s.host: s for s in (bike, far)}, reads


def test_the_server_search_shows_the_sales_of_stores_nearby(tmp_path):
    from slomp.reference import city
    from slomp.sources.stores import StoreLocator
    sites, reads = _two_stores()
    ld = LocalDeals(_NoAds(), StoreLocator(), _Shops(sites, reads))
    res = asyncio.run(ld.run(city("austin"), ["sports", "toys"], radius_mi=10, now=NOW))
    helmet, = res.deals
    assert (helmet.id[:5], helmet.merchant, helmet.store.name, helmet.store_status) == \
        ("site:", "Bike Shed", "Bike Shed", "nearby")
    assert helmet.store.distance_mi < 10 and helmet.valid_to.isoformat() == "2026-11-10T23:59:59-06:00"
    assert {"name": "Stores' own websites", "ok": True, "sites": 2} in res.sources


needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="Node isn't installed")
STATIC = Path(__file__).resolve().parents[1] / "slomp" / "static"


@needs_node
def test_the_published_page_shows_a_stores_sales_as_the_server_does(tmp_path):
    from slomp.reference import city
    from slomp.site import Ads, ad_files, site_ads, store_file
    from slomp.sources.stores import StoreLocator
    sites, reads = _two_stores()
    austin = city("austin")
    ads = Ads(NOW, NOW)
    ads.at = {"austin": []}
    lines = []
    asyncio.run(site_ads(SimpleNamespace(shops=_Shops(sites, reads)), ads, [austin], lines.append))
    assert ads.at["austin"] == [sites["bikeshed.example"].key]            # El Paso's store is too far from Austin
    assert lines[0].startswith("stores' own sites: 2 shops on the map with a website, 2 sites; 2 known (0 read in this "
                               "build, the rest remembered), 0 wait for a later build; shopify 2; 2 sites with 2 deals")
    files = ad_files(ads)
    row, = files[f"ads/{sites['bikeshed.example'].key}.json"]["deals"]
    assert row["source_url"] == "https://bikeshed.example/p/h" and row["dk"].startswith("Bike Shed|")
    assert store_file(ads)["merchants"]["Bike Shed"][0][2] == "Bike Shed"
    # the page's engine, on the files the build wrote
    site = tmp_path / "site"
    (site / "data" / "ads").mkdir(parents=True)
    shutil.copy(STATIC / "engine.js", site / "engine.js")
    meta = {"built": NOW.isoformat(), "radii_mi": [10, 25, 50], "anchors": {"austin": {"name": "Austin", "zip": "78701"}},
            "industries": [{"id": "sports", "name": "Sports", "description": "", "online": True}],
            "cities": [{"id": "austin", "name": "Austin", "county": "Travis", "population": 1, "zip": austin.zip,
                        "kind": "city", "lat": austin.lat, "lon": austin.lon, "tz": austin.tz, "anchor": "austin",
                        "anchor_mi": 0.0}]}
    others = {"meta.json": meta, "stores.json": store_file(ads), "promos.json": {"excluded": {}, "sources": [],
              "chains": {}, "items": []}, "regulars.json": {"excluded": {}, "sources": [], "chains": {}, "regulars": []}}
    for rel, content in {**files, **others}.items():
        (site / "data" / rel).write_text(json.dumps(content, default=str))
    driver = ("const fs=require('fs'),path=require('path');const [s]=process.argv.slice(1);"
              "const e=require(path.join(s,'engine.js'));"
              "e.configure({loader:p=>Promise.resolve(JSON.parse(fs.readFileSync(path.join(s,'data',p),'utf8')))});"
              f"e.search({{city:'austin',industries:'sports',radius_mi:10,now:'{NOW.isoformat()}'}})"
              ".then(r=>process.stdout.write(JSON.stringify(r.local)))")
    page = json.loads(subprocess.run(["node", "-e", driver, str(site)], capture_output=True, text=True,
                                     check=True).stdout)
    server = asyncio.run(LocalDeals(_NoAds(), StoreLocator(), _Shops(sites, reads)).run(
        austin, ["sports"], radius_mi=10, now=NOW))
    pd, = page["deals"]
    sd, = server.deals
    assert pd["id"] == sd.id and pd["source_url"] == sd.source_url and pd["store"]["name"] == sd.store.name
    assert pd["store"]["distance_mi"] == sd.store.distance_mi and pd["score"] == sd.score
    assert pd["valid_from"] == sd.valid_from.isoformat() and pd["valid_to"] == sd.valid_to.isoformat()
    assert {"name": "Stores' own websites", "ok": True, "sites": 1} in page["sources"]


def test_a_merchant_with_a_flipp_ad_and_no_mapped_stores_is_placed_by_its_name():
    from slomp.reference import city, merchant as merchant_entry
    from slomp.site import Ads, site_ads, store_file
    sites, reads = _two_stores()
    sites["faraway.example"].name = "Far Away Market"
    ads = Ads(NOW, NOW)
    ads.at = {"austin": []}
    ads.entries["Far Away Market"] = merchant_entry("Far Away Market")        # not in the store registry's map
    lines = []
    asyncio.run(site_ads(SimpleNamespace(shops=_Shops(sites, {"bikeshed.example": reads["bikeshed.example"]})), ads,
                         [city("austin")], lines.append))
    assert store_file(ads)["merchants"]["Far Away Market"][0][3] == "1 Sun St, El Paso"
    assert lines[-1] == "  merchants with a Flipp ad placed on the map by name: Far Away Market"


def test_the_map_query_names_slomp_and_tries_the_next_server(tmp_path):
    from slomp.sources.shops import OVERPASS, QUERY
    first, mirror = (cache_key(u, {"data": QUERY}) for u in OVERPASS)
    net = _Net(tmp_path, {first: 406, mirror: MAP})
    net.pages[first] = (406, "<html><title>406 Not Acceptable</title><p>Please identify your application</p></html>")

    async def fetch(url, params, headers, html, timeout_s, _orig=net.client._fetch):
        key = cache_key(url, params)
        net.headers[key] = headers or {}
        got = net.pages.get(key, 404)
        if isinstance(got, tuple):
            return Response(key, key, got[0], "text/html", got[1].encode(), time.time())
        return await _orig(url, params, headers, html, timeout_s)
    net.client._fetch = fetch
    sites, err = asyncio.run(ShopSites(net.client).directory())
    assert err == "" and sorted(sites) == ["bikeshed.example", "sofa-town.example"]
    assert net.headers[first]["User-Agent"].startswith("Slomp/1.0 (") and "Mozilla" not in net.headers[first]["User-Agent"]
    # neither answers: the log says what each said
    net2 = _Net(tmp_path / "b", {first: 406, mirror: 504})
    sites, err = asyncio.run(ShopSites(net2.client).directory())
    assert sites == {} and err == "ovp.dresel.systems: HTTP 406; overpass.private.coffee: HTTP 504"


def test_a_shop_tagged_with_another_business_site_is_not_read_as_its_own():
    from slomp.sources.shops import own_site
    # the first live map (run 126): a gun shop tagged with the rifle maker's site showed the maker's online prices
    assert not own_site("henryusa.com", ["Barrels and Bullets"])
    for host, name in (("bombcitysafes.com", "Bomb City Safes"), ("playtristore.com", "Playtri"),
                       ("jeansjewelsandjesus.com", "Jeans Jewels And Jesus Boutique"), ("rei.com", "REI"),
                       ("grovehillatx.com", "Grove Hill ATX"), ("sofa-town.example", "Sofa Town"),
                       ("shop.magickcauldron.com", "Magick Cauldron")):
        assert own_site(host, [name]), host
    assert not own_site("shop.com", ["Main Street Shop"])            # a word of no name
    m = parse_map({"elements": [_shop(9, "sports", "https://www.henryusa.com/", name="Barrels and Bullets")]})
    assert m == {}


# --- what a week of builds showed (runs 126-147, Nov 9-16, 2026) -----------------------------------------------------
def _site(host, kind="bicycle", inds=("sports",)):
    return ShopSite(host, host, (kind,), inds, [[30.27, -97.74, "", "", "osm:node/1"]])


def test_a_site_that_could_not_be_read_is_remembered_not_asked_again_by_every_build(tmp_path):
    # Sites behind bot checks, robots.txt and dead addresses were retried by every build and used up its reads
    pages = _pages()
    pages["https://gone.example/robots.txt"] = ""
    pages["https://closed.example/robots.txt"] = ""
    pages["https://closed.example/"] = '<link href="//cdn.shopify.com/x.css">'       # Shopify, its listing closed
    net = _Net(tmp_path, pages)
    sh = ShopSites(net.client)
    hosts = ("walled.example", "private.example", "gone.example", "closed.example")
    first = asyncio.run(sh.read_all([_site(h) for h in hosts], budget=10))
    assert first["walled.example"].note == "the site answered with a bot check"
    assert first["gone.example"].note == "the site answered HTTP 404"
    assert first["closed.example"].note == "the products could not be read (HTTP 404)"
    assert all(r.charged for r in first.values()) and sh.budget == 6
    asked = len(net.calls)
    again = asyncio.run(sh.read_all([_site(h) for h in hosts], budget=10))
    assert {h: r.note for h, r in again.items()} == {h: r.note for h, r in first.items()}
    assert len(net.calls) == asked and sh.budget == 10 and not any(r.charged for r in again.values())
    # ... until its time comes: then it is looked at again, after the stores with deals and the sites never read
    assert [sh.need(_site(h)) for h in hosts] == [0, 0, 0, 0]
    rec = net.client.store.cache_get("https://gone.example/")
    net.client.store.cache_put("https://gone.example/", rec.__class__(**{**rec.__dict__, "expires_at": time.time() - 1}))
    assert sh.need(_site("gone.example")) == 3 and sh.need(_site("new.example")) == 2


def test_a_store_keeps_its_last_deals_while_it_waits_for_a_read(tmp_path):
    # Nov 16: the first week's reads fell due in one build; 1,067 sites waited and their 585 deals went with them
    net = _Net(tmp_path, _pages())
    sh = ShopSites(net.client)
    bike, sofa = _site("bikeshed.example"), _site("sofa-town.example", "furniture", ("home",))
    asyncio.run(sh.read_all([bike, sofa], budget=10))
    store = net.client.store
    for key in ("https://bikeshed.example/", "https://bikeshed.example/products.json?limit=250&page=1",
                "https://sofa-town.example/wp-json/wc/store/products?on_sale=true&page=1&per_page=100"):
        c = store.cache_get(key)                                   # a day on: everything has fallen due
        store.cache_put(key, c.__class__(**{**c.__dict__, "fetched_at": c.fetched_at - 90000, "expires_at": time.time() - 1}))
    assert (sh.need(bike), sh.need(sofa), sh.need(_site("new.example"))) == (1, 1, 2)
    # one read to spend: it goes to a store with deals, before a site never read; the other store keeps yesterday's
    asked = len(net.calls)
    reads = asyncio.run(sh.read_all([_site("new.example"), bike, sofa], budget=1))
    assert sorted(h for h, r in reads.items() if r.charged) in (["bikeshed.example"], ["sofa-town.example"])
    assert len(reads["bikeshed.example"].items) == 2 and reads["sofa-town.example"].items[0].price == 799.0
    assert reads["new.example"].note.startswith("not read yet") and len(net.calls) > asked
    waited = next(r for r in reads.values() if r.items and not r.charged)
    assert time.time() - waited.read_at > 80000                    # read yesterday: its deals lapse by themselves
    # WooCommerce: the listing that answered is remembered, so the other is not asked for every day
    assert store.cache_get("https://sofa-town.example/").body == \
        b"<!-- slomp: the site runs on woocommerce /wp-json/wc/store/products -->"


def test_a_products_page_that_fails_today_leaves_yesterdays_answer_standing(tmp_path):
    pages = _pages()
    net = _Net(tmp_path, pages)
    sh = ShopSites(net.client)
    bike = _site("bikeshed.example")
    asyncio.run(sh.read_all([bike], budget=5))
    key = "https://bikeshed.example/products.json?limit=250&page=1"
    c = net.client.store.cache_get(key)
    net.client.store.cache_put(key, c.__class__(**{**c.__dict__, "expires_at": time.time() - 1}))
    pages[key] = 503
    r = asyncio.run(sh.read_all([bike], budget=5))["bikeshed.example"]
    assert len(r.items) == 2 and r.note == "" and r.charged
    assert json.loads(net.client.store.cache_get(key).body)["_count"] == 3          # still kept for tomorrow
    assert net.client.store.cache_get("https://bikeshed.example/").body == b"<!-- slomp: the site runs on shopify -->"


def test_sites_read_on_one_day_do_not_all_fall_due_on_another():
    from slomp.sources.shops import _spread
    lives = {round(_spread(f"shop{i}.example", 30.0), 1) for i in range(400)}
    assert min(lives) >= 30.0 and max(lives) <= 45.0 and len(lives) > 100


class _Clock:
    """The pace's clock (shops._Pace): its pauses advance it at once, and are kept in `slept`."""

    def __init__(self):
        self.now, self.slept = 1000.0, []

    def __call__(self):
        return self.now

    async def sleep(self, s):
        self.slept.append(round(s, 3))
        self.now += s
        await asyncio.sleep(0)


def _clocked(sh):
    c = _Clock()
    sh.clock, sh.sleep = c, c.sleep
    return c


def _shopify_shops(n, answer):
    """n Shopify shops whose product listings all give `answer` (a status, or an exception)."""
    pages = {}
    for i in range(n):
        h = f"https://shop{i}.example"
        pages.update({f"{h}/robots.txt": "", f"{h}/": '<link href="//cdn.shopify.com/x.css">',
                      f"{h}/products.json?limit=250&page=1": answer(f"{h}/products.json")})
    return pages


def test_a_platform_asking_to_slow_down_is_not_a_closed_listing(tmp_path):
    # Run 217 (Dec 18, 2026): Shopify answered "too many requests" to about 200 of its shops in one build, and each was
    # remembered for a week as a shop whose listing had closed. Half the shops' deals left the site.
    from slomp.http import FetchError
    from slomp.sources.shops import PACED_GAP_S, PAUSE_S
    pages = _shopify_shops(8, lambda url: FetchError(url, "HTTP 429", 429))
    net = _Net(tmp_path, pages)
    sh = ShopSites(net.client)
    clock = _clocked(sh)
    sites = [_site(f"shop{i}.example") for i in range(8)]
    reads = asyncio.run(sh.read_all(sites, budget=10, at_once=1))
    # the home pages answer, so Shopify is still asked: each listing after a pause, one request at a time
    assert all(r.slowed and r.note == "the products could not be read (HTTP 429)" for r in reads.values())
    assert len([k for k in net.calls if "products.json" in k]) == 8 and not sh.pace.done
    assert clock.slept == [PAUSE_S, PACED_GAP_S] * 7
    # nothing was remembered against the shops: each is a Shopify shop, due again at the next build
    assert all(sh.need(s) == 1 for s in sites)
    assert all(net.client.store.cache_get(f"https://{s.host}/").body == b"<!-- slomp: the site runs on shopify -->"
               for s in sites)
    # the next build, not asked to slow down, reads them
    for i in range(8):
        pages[f"https://shop{i}.example/products.json?limit=250&page=1"] = SHOPIFY
    again = asyncio.run(sh.read_all(sites, budget=10))
    assert all(len(r.items) == 2 and not r.note for r in again.values())


def test_a_slow_down_remembered_before_is_looked_at_again(tmp_path):
    # the ~200 shops of run 217 carry a week-long "could not be read (HTTP 429)": they are due at once
    from slomp.sources.shops import PRODUCTS_FAILED_TTL
    pages = _shopify_shops(1, lambda url: SHOPIFY)
    net = _Net(tmp_path, pages)
    sh = ShopSites(net.client)
    shop = _site("shop0.example")
    sh._remember(shop, "not read: the products could not be read (HTTP 429)", PRODUCTS_FAILED_TTL)
    assert sh.need(shop) == 3
    r = asyncio.run(sh.read_all([shop], budget=5))["shop0.example"]
    assert r.platform == "shopify" and len(r.items) == 2 and r.note == ""


def test_a_failing_shop_server_is_looked_at_again_sooner_than_a_closed_listing(tmp_path):
    from slomp.http import FetchError
    from slomp.sources.shops import ERROR_TTL, PRODUCTS_FAILED_TTL
    pages = _shopify_shops(2, lambda url: 404)
    pages["https://shop1.example/products.json?limit=250&page=1"] = FetchError("x", "HTTP 503", 503)
    net = _Net(tmp_path, pages)
    sh = ShopSites(net.client)
    reads = asyncio.run(sh.read_all([_site("shop0.example"), _site("shop1.example")], budget=5))
    assert reads["shop0.example"].note == "the products could not be read (HTTP 404)"
    assert reads["shop1.example"].note == "the products could not be read (HTTP 503)"
    left = {h: net.client.store.cache_get(f"https://{h}/").expires_at - time.time() for h in reads}
    assert left["shop1.example"] <= ERROR_TTL * 2 < PRODUCTS_FAILED_TTL <= left["shop0.example"]


def test_a_home_page_that_asks_to_slow_down_is_not_remembered_and_the_rest_wait(tmp_path):
    # Run 218 (Dec 18, 2026): the shops brought back were looked at again, and Shopify turned their home pages away too;
    # each was remembered for three days as a site that could not be read
    from slomp.http import FetchError
    from slomp.sources.shops import GIVE_UP_AFTER, PAUSE_S
    pages = {}
    for i in range(6):
        pages[f"https://new{i}.example/robots.txt"] = ""
        pages[f"https://new{i}.example/"] = FetchError(f"https://new{i}.example/", "HTTP 429", 429)
    net = _Net(tmp_path, pages)
    sh = ShopSites(net.client)
    clock = _clocked(sh)
    sites = [_site(f"new{i}.example") for i in range(6)]
    reads = asyncio.run(sh.read_all(sites, budget=10, at_once=1))
    # every one refused: after pauses of 1, 2 and 4 minutes the build asks Shopify no more, and the rest wait
    assert sum(r.slowed for r in reads.values()) == GIVE_UP_AFTER and sh.pace.done
    assert clock.slept == [PAUSE_S, 2 * PAUSE_S, 4 * PAUSE_S]
    assert all(r.note.startswith("not read yet") and not r.charged for r in reads.values() if not r.slowed)
    assert len([k for k in net.calls if k.endswith(".example/")]) == GIVE_UP_AFTER
    assert all(net.client.store.cache_get(f"https://new{i}.example/") is None for i in range(6))
    assert all(sh.need(s) == 2 for s in sites)                 # still never read: first in line next time


def test_shopify_shops_are_read_a_few_at_a_time(tmp_path):
    from slomp.sources.shops import SHOPIFY_AT_ONCE
    pages = _shopify_shops(12, lambda url: SHOPIFY)
    net = _Net(tmp_path, pages)
    plain = net.client._fetch
    busy = {"now": 0, "most": 0}

    async def fetch(url, params, headers, html, timeout_s):
        if "products.json" not in url:
            return await plain(url, params, headers, html, timeout_s)
        busy["now"] += 1
        busy["most"] = max(busy["most"], busy["now"])
        await asyncio.sleep(0.01)
        try:
            return await plain(url, params, headers, html, timeout_s)
        finally:
            busy["now"] -= 1
    net.client._fetch = fetch
    sh = ShopSites(net.client)
    reads = asyncio.run(sh.read_all([_site(f"shop{i}.example") for i in range(12)], budget=20, at_once=24))
    assert all(len(r.items) == 2 for r in reads.values())
    assert busy["most"] == SHOPIFY_AT_ONCE


def test_after_shopify_asks_to_slow_down_its_shops_are_read_one_at_a_time_after_a_pause(tmp_path):
    # Run 229 (Dec 21, 2026): Shopify said "too many requests" within the build's first few reads, and the build asked it
    # nothing more; 409 sites never read waited for a later build, as they had in every build since run 217
    from slomp.http import FetchError
    from slomp.sources.shops import PACED_GAP_S, PAUSE_S, SHOPIFY_AT_ONCE
    pages = _shopify_shops(12, lambda url: SHOPIFY)
    pages.update({k: v for k, v in _pages().items() if "sofa-town" in k})
    net = _Net(tmp_path, pages)
    plain = net.client._fetch
    sh = ShopSites(net.client)
    clock = _clocked(sh)
    busy, seen = {"now": 0, "most_paced": 0}, []

    async def fetch(url, params, headers, html, timeout_s):
        if "products.json" not in url:
            return await plain(url, params, headers, html, timeout_s)
        seen.append(clock.now)
        first, paced = len(seen) == 1, sh.pace.paced
        busy["now"] += paced                                       # the requests begun while paced, under way at once
        busy["most_paced"] = max(busy["most_paced"], busy["now"])
        try:
            await asyncio.sleep(0.01)
            if first:                                              # the first listing asked: "too many requests"
                raise FetchError(url, "HTTP 429", 429)
            return await plain(url, params, headers, html, timeout_s)
        finally:
            busy["now"] -= paced
    net.client._fetch = fetch
    for i in range(12):                                            # known Shopify shops, due for their products
        sh._remember(_site(f"shop{i}.example"), "the site runs on shopify", 30 * 86400)
    sh._remember(_site("sofa-town.example"), "the site runs on woocommerce", 30 * 86400)
    sites = [_site(f"shop{i}.example") for i in range(12)] + [_site("sofa-town.example", "furniture", ("home",))]
    reads = asyncio.run(sh.read_all(sites, budget=20, at_once=24))
    read = [h for h, r in reads.items() if r.items]
    assert len(read) == 12 and "sofa-town.example" in read         # 11 Shopify shops and the WooCommerce one
    (refused,) = [h for h, r in reads.items() if r.slowed]
    assert sh.need(_site(refused)) == 1                            # due again, nothing held against it
    # the ones under way when Shopify said it went on; then a pause, and one request at a time, a gap apart
    assert busy["most_paced"] == 1 and sh.pace.refusals == 1 and not sh.pace.done
    after = [t for t in seen if t > seen[0]]
    assert sh.pace.answered_paced == sh.pace.asked == len(after)              # each asked one at a time, answered
    assert after[0] - seen[0] >= PAUSE_S and all(b - a >= PACED_GAP_S for a, b in zip(after, after[1:]))
    assert len(seen) - len(after) <= SHOPIFY_AT_ONCE


def test_the_pace_counts_one_slow_down_once_and_ends_when_its_time_is_spent():
    from slomp.sources.shops import GIVE_UP_AFTER, PACED_FOR_S, PAUSE_S, _Pace
    clock = _Clock()
    pace = _Pace(clock, clock.sleep)

    async def ask(answer):
        async with pace.turn() as go:
            if not go:
                return "spent"
            pace.answered(pace.paced) if answer else pace.refused()
            return "asked"

    async def run():
        assert await ask(True) == "asked" and not pace.paced                 # at once, until told to slow down
        for _ in range(3):                                                   # three under way at once, all refused
            pace.refused()
        assert pace.refusals == 3 and pace.streak == 1 and clock.slept == []
        assert await ask(True) == "asked" and clock.slept == [PAUSE_S]       # one pause, then the next request
        assert await ask(True) == "asked" and clock.slept[-1] == 2.0         # a gap apart
        # refusals in a row double the pause, and the fourth ends the build's asking
        for n in range(GIVE_UP_AFTER):
            await ask(False)
        assert clock.slept[-4:] == [2.0, PAUSE_S, 2 * PAUSE_S, 4 * PAUSE_S]
        assert pace.done and await ask(True) == "spent"
        # answered now and then, it goes on until its time is spent
        clock2 = _Clock()
        p2 = _Pace(clock2, clock2.sleep)
        p2.refused()
        while not p2.done:
            async with p2.turn() as go:
                if go:
                    p2.refused() if p2.asked % 2 else p2.answered(True)
        assert clock2.now - 1000.0 <= PACED_FOR_S + PAUSE_S and p2.streak < GIVE_UP_AFTER
    asyncio.run(run())


def test_a_second_look_at_a_site_that_was_not_a_shopify_shop_does_not_wait_in_shopifys_pace(tmp_path):
    # Run 243 (Dec 26, 2026): once Shopify asked the build to slow down, 48 second looks at slow or dead sites went one at
    # a time through Shopify's pace, each holding it for up to a minute; the shops took 25 minutes instead of 4 to 10
    from slomp.http import FetchError
    from slomp.sources.shops import PAUSE_S, _Pace
    pages = {"https://dead.example/robots.txt": "", "https://dead.example/": FetchError("https://dead.example/", "no answer"),
             "https://plain.example/robots.txt": "", "https://plain.example/": "<html>a shop on no platform</html>",
             "https://new0.example/robots.txt": "", "https://new0.example/": '<link href="//cdn.shopify.com/x.css">',
             "https://new1.example/robots.txt": "", "https://new1.example/": '<link href="//cdn.shopify.com/x.css">'}
    net = _Net(tmp_path, pages)
    sh = ShopSites(net.client)
    clock = _Clock()
    dead, plain, new0, new1 = (_site(h) for h in ("dead.example", "plain.example", "new0.example", "new1.example"))
    sh._remember(dead, "not read: the site could not be read (no answer)", -1)        # due for another look
    sh._remember(plain, "the site runs on", -1)

    async def run():
        sh.pace = _Pace(clock, clock.sleep)
        sh.pace.refused()                                       # Shopify has asked this build to slow down
        await sh.read(dead)
        assert clock.slept == [] and "https://dead.example/" in net.calls                  # asked at once
        await sh.read(new0)                                     # never read: it may be a Shopify shop
        assert clock.slept[0] == PAUSE_S and "https://new0.example/" in net.calls          # its turn, after the pause
        sh.pace.done, waited = True, len(clock.slept)           # Shopify's turn in this build is over
        assert (await sh.read(plain)).note == "the site runs on no platform Slomp reads"   # still looked at
        assert (await sh.read(new1)).note.startswith("not read yet") and "https://new1.example/" not in net.calls
        assert len(clock.slept) == waited                                                  # nor waited for it
    asyncio.run(run())


def test_a_shop_shopify_turned_away_is_read_from_its_listing_not_its_home_page(tmp_path):
    # Run 219 (Dec 18, 2026): about 200 shops had lost their "runs on Shopify" record to Shopify's 429s, and Shopify kept
    # refusing their home pages to the build while its product listings answered
    from slomp.http import FetchError
    from slomp.sources.shops import ERROR_TTL
    pages = _shopify_shops(1, lambda url: SHOPIFY)
    pages["https://shop0.example/"] = FetchError("https://shop0.example/", "HTTP 429", 429)
    net = _Net(tmp_path, pages)
    sh = ShopSites(net.client)
    shop = _site("shop0.example")
    sh._remember(shop, "not read: the site could not be read (HTTP 429)", ERROR_TTL)
    r = asyncio.run(sh.read_all([shop], budget=5))["shop0.example"]
    assert r.platform == "shopify" and len(r.items) == 2 and r.note == ""
    assert "https://shop0.example/" not in net.calls                    # the home page was not asked
    assert net.client.store.cache_get("https://shop0.example/").body.startswith(b"<!-- slomp: the site runs on shopify")
    assert sh.need(shop) == 0                                           # a known Shopify shop again, read for today


def test_a_site_turned_away_that_is_not_a_shopify_shop_is_looked_at_the_usual_way(tmp_path):
    from slomp.sources.shops import ERROR_TTL
    pages = _pages()
    pages["https://sofa-town.example/products.json?limit=250&page=1"] = 404
    net = _Net(tmp_path, pages)
    sh = ShopSites(net.client)
    sofa = _site("sofa-town.example", "furniture", ("home",))
    sh._remember(sofa, "not read: the site could not be read (HTTP 429)", ERROR_TTL)
    r = asyncio.run(sh.read_all([sofa], budget=5))["sofa-town.example"]
    assert r.platform == "woocommerce" and r.note.startswith("not read yet")
    assert net.client.store.cache_get("https://sofa-town.example/").body == b"<!-- slomp: the site runs on woocommerce -->"
    assert sh.need(sofa) == 1                                           # its products are read next time
