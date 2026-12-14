from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from slomp import industries as ind
from slomp.geo import ad_end_local, ad_start_local
from slomp.promos import brand_in, promo_dates, recurring_days
from slomp.reference import cities, city, find_cities
from slomp.service import InputError, resolve_city, resolve_industries


def test_taxonomy_mapping():
    assert ind.from_taxonomy("Electronics", "Audio").industries == ["tech"]
    assert ind.from_taxonomy("Health & Beauty", "Personal Care").industries == ["beauty"]
    assert ind.from_taxonomy("Home & Garden", "Household Supplies").industries == ["grocery"]
    assert ind.from_taxonomy("Mature", "Weapons").industries == ["sports"]


def test_sporting_goods_apparel_is_also_sports():
    c = ind.classify_ad_item("Apparel & Accessories", "Clothing", "Nike Men's Club Fleece Hoodie", "Nike", ["sports"])
    assert c.industries == ["fashion", "sports"]


def test_keyword_rules():
    assert "tech" in ind.from_text("Samsung - 48\" Class OLED 4K TV").industries
    assert ind.from_text("Advil 200mg Tablets").industries[0] == "health"
    assert "tech" in ind.from_text("Lenovo Idea Tab Pro 12.7\" Tablet").industries
    assert ind.from_text("Juniors' Denim").industries == ["fashion"]
    assert ind.from_text("Men's Flannels").industries == ["fashion"]          # apparel cue
    assert "grocery" in ind.from_text("Kellogg's Cereals").industries          # plurals


def test_dealnews_leaf_categories():
    assert ind.from_dealnews("Portable Speakers").industries == ["tech"] or ind.from_dealnews("TVs").industries == ["tech"]
    assert ind.from_dealnews("Pry Bars").industries == ["home"]


def test_ad_dates_in_the_city_zone():
    # Flipp states an ad ending 11:59 PM as "-04:00" (Eastern) or as UTC the next morning; both mean that day locally
    end = ad_end_local(datetime.fromisoformat("2026-10-05T23:59:59-04:00"), "America/Chicago")
    assert end == datetime(2026, 10, 5, 23, 59, 59, tzinfo=ZoneInfo("America/Chicago"))
    end_utc = ad_end_local(datetime(2026, 10, 7, 3, 59, 59, tzinfo=timezone.utc), "America/Denver")
    assert end_utc.date() == date(2026, 10, 6) and end_utc.hour == 23
    start_utc = ad_start_local(datetime(2026, 9, 30, 4, 0, tzinfo=timezone.utc), "America/Chicago")
    assert start_utc == datetime(2026, 9, 30, tzinfo=ZoneInfo("America/Chicago"))


def test_promo_dates():
    p = date(2026, 10, 4)
    assert promo_dates("Moe's $2 tacos Oct 6-11", p)[:2] == (date(2026, 10, 6), date(2026, 10, 11))
    assert promo_dates("Free entrée at Chuy's - October 6", p)[:2] == (date(2026, 10, 6), date(2026, 10, 6))
    assert promo_dates("Buy three by Oct 21, get 4th free", p)[1] == date(2026, 10, 21)
    assert promo_dates("Arby's B1G1 (Valid Thru 10/4)", p)[1] == date(2026, 10, 4)
    assert recurring_days("KFC 8pc bucket for $10 on Tuesdays") == [1]


def test_city_list():
    cs = cities()
    assert len(cs) > 1200 and len({c.id for c in cs}) == len(cs)
    assert city("austin").zip.startswith("787") and city("el-paso").tz == "America/Denver"
    assert find_cities("san an")[0].id == "san-antonio"
    assert {c.id for c in cs if c.name == "Reno"} == {"reno-lamar-county", "reno-parker-county"}


def test_inputs_must_come_from_the_fixed_lists():
    with pytest.raises(InputError):
        resolve_city("atlantis")
    with pytest.raises(InputError):
        resolve_industries("tech,crypto")
    assert resolve_industries("tech,sports,tech") == ["tech", "sports"]


def test_a_chain_known_by_its_acronym_is_found_in_a_title():
    # Slickdeals, Oct 2026: KFC (225 mapped Texas branches) was never matched; names under 4 letters were skipped
    kfc = brand_in("KFC Restaurant: Buy One Get One Free KFC Spicy Chicken Zinger Sandwich Combo via KFC Rewards")
    assert kfc and brand_in("Free KFC sandwich") == kfc
    assert brand_in("kfc in lower case") is None and brand_in("Jacksonville KFCs") is None


def test_a_chain_is_found_however_a_title_writes_its_apostrophe():
    # dealnews, Oct 23, 2026: "Papa Johns" was no chain's, and nor was any name written with a curly apostrophe
    papa = brand_in("Papa John's Pizza for $12")
    assert papa and brand_in("Papa Johns Jack-o'-Lantern Pumpkin-Shaped Pepperoni Pizza for $12 + delivery fee may apply") == papa
    wendys = brand_in("Wendy's Frosty Key Tag for $3")
    assert wendys and brand_in("Wendy’s Frosty Key Tag for $3") == wendys
    assert brand_in("Raising Canes Box Combo for $10") == brand_in("Raising Cane's Box Combo for $10") is not None
    dnb = brand_in("Dave & Buster's Half-Price Games")
    assert dnb and brand_in("Dave and Busters Half-Price Games") == dnb
    # a one-word name keeps its apostrophe: without it, it is often a word of its own
    assert brand_in("Premier Protein Shakes & Sparkling Protein Soda Deals at Amazon: Up to 59% off") is None
    assert brand_in("Hatch Chilis 2 lb for $5") is None and brand_in("Wendyses") is None
    assert brand_in("Papa Johnson's Grill") is None


def test_a_promotions_title_dates_come_before_its_posts():
    # Slickdeals, Dec 11, 2026: the post of a one-day offer goes on to another offer a week later
    from collections import Counter
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    from slomp.promos import RestaurantPromos
    from slomp.sources.feeds import Post
    from slomp.sources.stores import RestaurantLocator
    tz = ZoneInfo("America/Chicago")
    posted = datetime(2026, 12, 11, 12, tzinfo=tz)
    rp = RestaurantPromos(None, RestaurantLocator())

    def window(title, text, now):
        ex = Counter()
        got = rp.offer(Post(source="slickdeals", id="x", url="https://slickdeals.net/f/1-x", title=title, text=text,
                            posted_at=posted), tz, now, now + timedelta(days=7), ex)
        return (got[1].valid_from.date().isoformat(), got[1].valid_to.date().isoformat()) if got else next(iter(ex))
    kk = ("Krispy Kreme- Get a free dozen glazed doughnuts for $1 (12/12 only)",
          "When you buy any dozen at regular price Get a free original glazed or assorted ring doughnut for wearing an "
          "ugly sweater in store 12/18")
    assert window(*kk, datetime(2026, 12, 11, 12, tzinfo=tz)) == ("2026-12-12", "2026-12-12")
    assert window(*kk, datetime(2026, 12, 14, 12, tzinfo=tz)) == "promotion: outside the 7-day window"
    # a title with no dates leaves them to the post, as before
    mc = ("McDonald's App Exclusive Offer: McDonald's Breakfast Sandwiches",
          "McDonald's is offering their McDonald's App Exclusive Offer: McDonald's Breakfast Sandwiches on sale for $2 when "
          "you redeem the offer in-app, valid 1x/Week through December 31, 2026 at participating locations only.")
    assert window(*mc, datetime(2026, 12, 14, 12, tzinfo=tz))[1] == "2026-12-31"
