"""One test per bug the live verification found. The comment on each names the iteration and the failing test."""
import asyncio
import json
import socket
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from slomp import cli, industries as ind
from slomp.identity import identify, model_query
from slomp.online import OnlineDeals, OnlineResult, classify_post, exact_price, multi_qty
from slomp.sources.feeds import (DealFeeds, FeedPlan, Post, parse_9to5toys, parse_bluesky, parse_dealcatcher,
                                 parse_dealcatcher_store, plan)
from slomp.terms import ad_terms, bogo_of, conditions_of, post_reference, title_price
from slomp.verify import checks


def test_it01_headline_percent_is_not_turned_into_a_regular_price():
    # it01 L-MATH: Dollar General "28%" headline -> Slomp showed savings $2.04; the record says $2.00
    t = ad_terms({"current_price": "5.25", "discount": 28}, feed=False)
    assert t.pct == 28.0 and t.regular is None and t.savings is None


def test_it01_rounded_title_price_uses_exact_text_price():
    # it01 O-FID: dealnews "$51" (page: $50.99); Slickdeals "$26.40" (post: "= $26.39")
    assert exact_price("Target offers the LEGO set for $50.99. That's a $13 low.", 51.0) == 50.99
    assert exact_price("on sale for $47.99 - 45% (automatically applied at checkout) = $26.39 .", 26.4) == 26.39
    assert exact_price("for $12.99 and up", 49.0) == 49.0


def test_it01_multibuy_online_is_per_unit():
    # it01 O-MER: "12-Pack for 3 for $15" was shown as $15 for one 12-pack (Amazon: $6.97 each)
    assert multi_qty("Pepsi Zero Sugar 12-oz. Can 12-Pack for 3 for $15 via Sub. & Save", 15.0) == 3
    assert multi_qty("Sony WH-1000XM6 for $398", 398.0) == 1


def test_it01_checkout_discount_is_a_condition():
    # it01 O-MER: Fanttik X8 "$72 when you add it to cart and proceed for an extra 10% off in checkout"
    assert "discount applied in cart" in conditions_of("is $72 when you add it to cart for an extra 10% off in checkout")


def test_it01_lego_identity_is_the_set_number():
    # it01 O-CMP: "LEGO Icons Williams Racing FW14B" keyed on the car's name, not set 10353
    assert identify("LEGO Icons Williams Racing FW14B & Nigel Mansell").model == ""
    assert identify("799-pc LEGO Icons Williams Racing FW14B (10353)").key == "lego|10353"


def test_it01_product_lines_and_accessories_are_not_compared():
    # it01 O-CMP: "Ultimate365" polo lines and a "case for Nintendo Switch 2" were compared as products
    assert identify("adidas Men's Ultimate365 Solid Golf Polo Shirt").model == ""
    assert model_query(identify("20-in-1 Bundle Case for Nintendo Switch 2 (Black)")) is None


def test_it01_industry_judge_disagreements():
    # it01 L-IND: KT therapy tape (Personal Care) is health; O-IND: vitamins in a beauty feed; cat-print tees
    assert ind.classify_ad_item("Health & Beauty", "Personal Care", "KT Kinesiology Therapy Tape", "", []).industries == ["health"]
    assert ind.from_text("VitaUp Men's 20-In-1 Vitamins 90-Count").industries == ["health"]
    assert ind.from_text("Women's Cat Christmas Tees from $7.69").industries == ["fashion"]
    assert ind.from_text("Purina Pro Plan Dog Food 30 lb").industries == ["pets"]


def test_it03_industry_judge_disagreements():
    # it03 L-IND: "Apothic Red" at Walgreens fell back to the pharmacy's health/beauty prior; it's wine
    assert ind.classify_ad_item(None, None, "Apothic Red", "", []).industries == ["grocery"]
    assert ind.from_text("Josh Cellars Cabernet Sauvignon").industries == ["grocery"]
    # it03 O-IND: Hip2Save's kids feed put drawstring bags in Baby & Kids; they're bags
    assert ind.from_text("Walmart Drawstring Bags Just $5 (Reg. $13) | Cute Hearts & Gingham Print").industries == ["fashion"]


def test_it04_landing_pages_are_not_store_pages():
    # it04 L-RET: Dollar General's "store page" for Febreze was its coupons landing page
    from slomp.sources.flipp import is_product_link
    assert not is_product_link("https://www.dollargeneral.com/deals/coupons?ab=Circular_AdsPromos", [])
    assert is_product_link("https://www.petsmart.com/cat/furniture/whisker-city-plush-mansion-12345.html", [])


def test_it04_price_with_space_after_dollar_sign():
    # it04 O-FID (test bug): Slickdeals wrote "= $ 18.60"
    from slomp.verify.pages import has_price
    assert has_price("40% off with code ADIDAS40 = $ 18.60 . Shipping", 18.6)
    assert not has_price("$118.60", 18.6)


def test_it04_industry_judge_disagreements():
    # it04 L-IND: "Diamond Mesh Gate" at Kroger was jewelry (bare "diamond"); it's a safety gate
    assert "fashion" not in ind.from_text("Diamond Mesh Gate").industries
    assert "baby" in ind.from_text("Diamond Mesh Gate").industries
    assert "fashion" in ind.from_text("1 Ct. T.W. Lab-Grown Diamond Ring").industries
    # it04 L-IND: a reptile terrarium at PetSmart was Home (taxonomy: Decor); a pet-only store decides
    c = ind.classify_ad_item("Home & Garden", "Decor", "Thrive Acrylic Reptile Terrarium", "", ["pets"], exclusive=True)
    assert c.industries == ["pets"]


def test_it04_audit_keyword_collisions():
    # found by auditing iteration 4's keyword-labelled items, before a judge test hit them
    assert ind.from_text("Liz Claiborne Signature Plush Solid Bath Towel").industries == ["home"]      # not toys
    assert ind.from_text("Linden Street Cotton Flannel Queen Sheet Set").industries[0] == "home"        # not fashion
    assert ind.from_text("Bosch 800 Series Espresso, Coffee and Cold Brew Machine").industries[0] == "home"
    assert ind.from_text("Manscaped The Lawn Mower 5.0 Ultra Essentials kit").industries[0] == "beauty"
    assert "fashion" not in ind.from_text("Wingstop Watch Party Bundle").industries
    assert ind.from_text("Apple Watch Series 11 GPS 42mm").industries == ["tech"]
    assert ind.from_text("Citizen watches").industries == ["fashion"]


def test_it05_gardening_gloves_are_home():
    # it05 L-IND: Miracle-Gro floral crinkle gloves at Tractor Supply were Fashion (taxonomy: Clothing Accessories)
    c = ind.classify_ad_item("Apparel & Accessories", "Clothing Accessories",
                             "Miracle-Gro Women's Polyester Floral Crinkle Gloves, 1-Pair", "", ["home", "pets"])
    assert c.industries == ["home"]
    assert ind.classify_ad_item("Apparel & Accessories", "Clothing Accessories", "Women's Knit Gloves", "", []).industries == ["fashion"]


def test_it05_audit_online_labels():
    # found by auditing iteration 5's online labels
    assert ind.from_text("MAREE Toner Pads Just $7 Shipped on Amazon").industries == ["beauty"]
    assert ind.from_text("Always Discreet Pads or Underwear").industries[0] == "health"
    assert ind.from_text("Egg Night Light Only $9.99 | Up to 100-Hour Battery").industries == ["home"]
    assert ind.from_text("Creativity for Kids Mini Garden Terrariums from $5").industries[0] == "toys"
    assert ind.from_text("Zoo Med Reptile Terrarium 20 Gallon").industries == ["pets"]
    assert "tech" in ind.from_dealnews("Drones").industries


def test_it06_industry_judge_disagreements():
    # it06 L-IND: a Ring indoor security cam at Best Buy was Home (taxonomy: Home Security); judge: Tech
    c = ind.classify_ad_item("Home & Garden", "Home Security", "Ring - Pan-Tilt Indoor Security Cam", "Ring", ["tech"])
    assert "tech" in c.industries
    # it06 L-IND: a pintle hook at Tractor Supply was Home (taxonomy: Hardware); judge: Automotive
    c = ind.classify_ad_item("Hardware", "Hardware Accessories", "bROK WARRIOR 15t Capacity Warrior Bolt-On Pintle Hook",
                             "", ["home", "pets"])
    assert c.industries == ["auto"]


def test_it06_audit_taxonomy_labels():
    # found by auditing taxonomy-labelled items from iterations 4-6
    assert ind.classify_ad_item("Business & Industrial", "Material Handling", "20 Ton Hydraulic Low-Profile Bottle Jack", "", []).industries == ["auto"]
    assert ind.classify_ad_item("Hardware", "Plumbing", "Tubeless Tire Repair Kit, 9-Piece", "", []).industries == ["auto"]
    assert ind.classify_ad_item("Sporting Goods", "Outdoor Recreation", "Threshold™ throws", "", []).industries == ["home"]
    assert ind.classify_ad_item("Hardware", "Adhesives, Coatings & Sealants", "Elmer's® Washable School Glue, 1 Gal", "", []).industries == ["office"]
    assert ind.classify_ad_item("Electronics", "Electronics Accessories", "V20 3Ah Advanced Battery Starter Kit", "", []).industries == ["home"]
    assert "fashion" in ind.classify_ad_item("Business & Industrial", "Signage", "Cat & Jack kids' clothing", "", []).industries
    assert ind.classify_ad_item("Health & Beauty", None, "Dr Teal's Lotion 18 oz., Foaming Bath or Epsom Salt Soak", "", []).industries == ["beauty", "health"]
    from slomp.sources.flipp import junk_reason
    assert junk_reason({"display_type": 1, "name": "Must be an ExtraCare cardholder and present card at checkout"})
    assert not junk_reason({"display_type": 1, "name": "Limited Edition Holiday Mug"})


def test_it08_industry_judge_disagreements():
    # it08 L-IND: "Body Wash ... with Hyaluronic Acid & Vitamin B3" was Health (an ingredient); judge: Beauty
    t = "Caress Black Orchid & Patchouli Oil Moisturizing Body Wash, Body Soap with Hyaluronic Acid & Vitamin B3"
    assert ind.classify_ad_item("Health & Beauty", None, t, "Caress", []).industries == ["beauty"]
    assert ind.from_text(t).industries[0] == "beauty"
    assert ind.from_text("Aveeno Daily Moisturizing Lotion with Oat").industries[0] == "beauty"
    # it08 L-IND: a Funko plush at GameStop, filed by Flipp under Baby Toys, was Baby & Kids; judge: Toys
    c = ind.classify_ad_item("Baby & Toddler", "Baby Toys", "Funko Jurassic Park 6-in Mini Beanbag Plush", "Funko", ["tech"])
    assert c.industries == ["toys"]
    c = ind.classify_ad_item("Baby & Toddler", "Baby Toys", "Itzy Ritzy Itzy Bitzy Spiral Stroller Toy", "", [])
    assert "baby" in c.industries


def test_it09_implausible_savings_are_named():
    # it09 L-REC: GameStop's ad lists a $4.99 plush at $0.02 ("100% off"); Slomp rejected the saving but recorded
    # it as "no saving stated"
    t = ad_terms({"current_price": "0.02", "original_price": 4.99, "discount": 100}, feed=False)
    assert t.basis == "none" and t.rejected.startswith("99.6% off")


def test_it09_industry_judge_disagreements():
    # it09 L-IND: Michaels scrapbooks and photo albums were Grocery (taxonomy: Household Supplies); judge: Home, Toys
    c = ind.classify_ad_item("Home & Garden", "Household Supplies", "ALL Scrapbook & Photo Albums", "", ["toys", "home"])
    assert "grocery" not in c.industries and c.industries[0] in ("toys", "home")
    assert ind.classify_ad_item("Home & Garden", "Household Supplies", "Charmin Ultra Soft Toilet Paper", "", []).industries == ["grocery"]
    assert ind.classify_ad_item("Home & Garden", "Household Supplies", "Sterilite 66 Qt. Storage Tote", "", []).industries == ["home"]
    # it09 O-IND: a Perler fuse-bead kit (Hip2Save kids feed) was Baby & Kids; judge: Toys
    assert ind.from_text("Perler Harry Potter Fuse Bead Kit Only $8 on Amazon").industries == ["toys"]


def test_it10_removed_posts_and_late_night_ad_ends():
    from datetime import datetime, timezone
    from slomp.sources.feeds import post_gone
    # it10 O-FID: dealnews' feed linked an ended deal straight to its Amazon store listing page (no redirect)
    u = "https://www.dealnews.com/s313/Amazon/22242953.html"
    assert post_gone(u, u, "<h1>Amazon Deals</h1>", "Hudson Baby Long-Sleeve Fleece Sleeping Bag for $11")
    live = "https://www.dealnews.com/Hudson-Baby-Sleeping-Bag-for-11/22242953.html"
    assert not post_gone(live, live, "<h1>Hudson Baby Long-Sleeve Fleece Sleeping Bag for $11</h1>",
                         "Hudson Baby Long-Sleeve Fleece Sleeping Bag for $11")
    # it10 L-FID: "through Oct 4" is 11:59 PM Eastern at Flipp, which pulls the item at 10:59 PM Central
    from slomp.geo import ad_end_local
    vt = datetime.fromisoformat("2026-10-04T23:59:59-04:00")
    now = datetime(2026, 10, 4, 23, 9, tzinfo=timezone.utc).replace(hour=4, day=5)    # 11:09 PM CDT, Oct 4
    assert min(ad_end_local(vt, "America/Chicago"), vt) < now < ad_end_local(vt, "America/Chicago")


def test_final_check_filing_is_office_only_with_office_nouns():
    # found in the final UI check: "Gain Plus Super Filings ... Laundry Detergent" (an ad typo for Flings) was Office
    assert ind.from_text("Gain Plus Super Filings 45 ct. or Liquid Laundry Detergent 134 Load").industries == ["grocery"]
    assert ind.from_text("Bankers Box Filing Cabinet Folders").industries == ["office"]


def test_ui_review_labels_stay_within_what_the_store_sells():
    # found while adding pictures: the source filed these under Food or Beverages
    from slomp.reference import merchant

    def label(store, l1, l2, title):
        m = merchant(store)
        return ind.classify_ad_item(l1, l2, title, "", m.industries, m.exclusive, m.sells, m.food).industries

    food = ("Food, Beverages & Tobacco", "Food Items")
    assert label("JCPenney", *food, "3-5/8 ct. t.w. lab-grown diamond; 2-3/4 ct. center stone") == ["fashion"]
    assert label("Best Buy", *food, "Ninja - CREAMi Deluxe 11-in-1 Ice Cream and Frozen Treat Maker") == ["home"]
    assert label("Lowe's", "Food, Beverages & Tobacco", "Beverages", "100-Pack Carbon Steel Utility Razor Blades") == ["home"]
    assert label("Kohl's", *food, "Itzy Ritzy Rainbow Ritzy Rings") == ["baby"]
    assert label("JCPenney", None, None, "Martha Stewart 4-Pc. Wine Glass Set") == ["home"]
    # real food stays food, and a hardware store's barbecue sauce is real
    assert label("H-E-B", *food, "Jumbo Raw White Shrimp") == ["grocery"]
    assert label("Walmart", *food, "Doritos Nacho Cheese Tortilla Chips") == ["grocery"]
    assert label("Ace Hardware", *food, "Sauces, Seasonings & Rubs") == ["grocery"]
    assert label("Ace Hardware", "Home & Garden", "Household Supplies", "Glad ForceFlex Trash Bags") == ["grocery"]


def test_ui_review_bogo_punctuation_and_ranking():
    # found while adding pictures: the ad picture said "BUY ONE, GET ONE 50% OFF" but the card said "50% off"
    assert bogo_of("BUY ONE. GET ONE 50% OFF regular retail of equal or lesser value") == ("buy 1 get 1 50% off", 25.0)
    assert bogo_of("Buy 1 get 1 50%* off with myWalgreens") == ("buy 1 get 1 50% off", 25.0)
    assert bogo_of("Buy 1 get 1 50% off*") == ("buy 1 get 1 50% off", 25.0)
    t = ad_terms({"current_price": "", "percent_off": 50.0, "sale_story": "Buy 1 get 1 50%* off with myWalgreens"}, feed=False)
    assert (t.bogo, t.pct, t.basis) == ("buy 1 get 1 50% off", 25.0, "store_regular")     # ranked, not zero-weighted


def test_ui_review_bogo_glued_and_ordinal():
    assert bogo_of("Buy 1 get 150% OFF* WITH CARD") == ("buy 1 get 1 50% off", 25.0)        # CVS: missing space
    assert bogo_of("Buy 2 get 3rd FREE* WITH CARD") == ("buy 2 get 1 free", 33.3)           # the third one is free
    assert bogo_of("BUY 2 GET 3 FREE") == ("buy 2 get 3 free", 60.0)                        # Randalls: really three
    assert bogo_of("Buy 1, get 50% off the second") == ("buy 1 get 1 50% off", 25.0)
    assert bogo_of("Buy 1 get 1 FREE*") == ("buy 1 get 1 free", 50.0)


def test_a_second_item_for_half_off_is_not_free():
    # regular deals audit: "buy 1, get 1 for 50% off individual meals" (Whole Foods) was read as buy one get one free
    assert bogo_of("Tuesdays: $2 off Rotisserie Chicken; buy 1, get 1 for 50% off individual meals") == ("buy 1 get 1 50% off", 25.0)
    assert bogo_of("Buy one, get one at half price") == ("buy 1 get 1 50% off", 25.0)
    assert bogo_of("Buy 1 get 1 for $1") == ("", None)                     # a second one for a dollar is not a free one
    assert bogo_of("Buy 1 get 1 FREE*") == ("buy 1 get 1 free", 50.0)


def test_it11_industry_judge_disagreements():
    # it11 L-IND: a hair cream with only a top-level "Health & Beauty" label was shown under Health too
    t = "SheaMoisture Silk Press Prep Hair Cream with Plant-Derived Straightening Complex"
    assert ind.classify_ad_item("Health & Beauty", None, t, "", []).industries == ["beauty"]
    # it11 L-IND: bladder control pads filed under Personal Care were Beauty; judge: Health
    t = "Composure Bladder Control Pads 24-66 ct. or Male Guard 52 ct."
    assert ind.classify_ad_item("Health & Beauty", "Personal Care", t, "", []).industries == ["health"]


def test_it12_industry_judge_disagreements():
    from slomp.online import classify_post
    from slomp.sources.feeds import Post
    # it12 L-IND: a can cooler at Cabela's, filed under Kitchen & Dining, was shown under Home; judge: Sports
    t = "Puffin Drinkwear The Hoodie Can Cooler with Bass Pro Shops Logo - Black"
    assert ind.classify_ad_item("Home & Garden", "Kitchen & Dining", t, "", ["sports"]).industries == ["sports"]
    assert ind.classify_ad_item("Home & Garden", "Kitchen & Dining", "Igloo 52 qt. Cooler", "", []).industries == ["home"]
    # it12 L-IND: a makeup setting spray with only a top-level "Health & Beauty" label was shown under Health too
    t = "Milani Make It Last Charcoal Jumbo XL Setting Spray, Matte Finish, Long Lasting"
    assert ind.classify_ad_item("Health & Beauty", None, t, "", []).industries == ["beauty"]
    # it12 O-IND: bubble wands from Hip2Save's kids feed were shown under Baby & Kids; judge: Toys
    p = Post(source="hip2save", id="hip2save:1", url="https://hip2save.com/x", text="", feeds=["hip2save sales-deals/kids"],
             title="Halloween Mini Bubble Wands 30-Pack Only $4.79 on Amazon (Reg. $10)", feed_industries=["baby", "toys"])
    assert classify_post(p).industries == ["toys"]
    assert ind.from_text("Scrubbing Bubbles Bathroom Cleaner").industries == ["grocery"]
    # it12 O-IND: "tote" made a six-pack of storage totes Fashion; judge: Home
    assert ind.from_text("Foldable Storage Tote 6-Pack Only $9.99 on Amazon (Reg. $33) – Organize Your Closet").industries == ["home"]
    assert ind.from_text("Women's Canvas Tote Only $12 at Target").industries == ["fashion"]


def test_serve_explains_a_busy_port(capsys, monkeypatch):
    # a second `slomp serve` beside a running one died with "[Errno 48] ... address already in use" and no way forward
    import uvicorn
    monkeypatch.setattr(uvicorn, "run", lambda *a, **k: pytest.fail("must not start on a port that is taken"))
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        port = taken.getsockname()[1]
        assert cli.main(["serve", "--port", str(port)]) == 1
    err = capsys.readouterr().err
    assert f"Port {port} is already in use" in err and "Ctrl+C" in err and f"slomp serve --port {port + 1}" in err


def test_serve_starts_on_a_free_port(monkeypatch):
    import uvicorn
    started = []
    monkeypatch.setattr(uvicorn, "run", lambda app, **k: started.append((app, k)))
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    assert cli.main(["serve", "--port", str(port)]) == 0 and started == [("slomp.api:app", {"port": port})]


def test_a_site_whose_certificate_cannot_be_verified_is_a_failed_read_not_a_crash(tmp_path):
    # regular deals research: older httpcore let ssl.SSLCertVerificationError through, which stopped a whole search
    import asyncio
    import ssl
    from slomp.config import Settings
    from slomp.db import Store
    from slomp.http import FetchError, PoliteClient

    class Broken:
        calls = 0

        async def get(self, url, *a, **k):
            Broken.calls += not url.endswith("/robots.txt")     # robots.txt is read first, through the same client
            raise ssl.SSLCertVerificationError(1, "[SSL: CERTIFICATE_VERIFY_FAILED] unable to get local issuer certificate")

    client = PoliteClient(Store(tmp_path / "slomp.db"), Settings(cache_dir=tmp_path, assistant=False))
    client._client = Broken()
    with pytest.raises(FetchError) as err:
        asyncio.run(client.get("https://example.test/page", ttl_s=60))
    assert "certificate" in err.value.reason and Broken.calls == 1          # no retries: a retry can't fix a certificate


def test_a_please_wait_verification_screen_is_a_bot_check(tmp_path):
    # Austin happy hours, Dec 16: a restaurant's site answered 200 with "One moment, please... Please wait while your
    # request is being verified", and the confirmer took the screen for the page and said the deal was gone
    import asyncio
    import httpx
    from slomp.config import Settings
    from slomp.db import Store
    from slomp.http import Blocked, PoliteClient

    screen = (b"<!DOCTYPE html><html><head><title>One moment, please...</title></head><body><div id='text'>"
              b"Please wait while your request is being verified...</div></body></html>")

    def answer(request):
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow:\n")
        return httpx.Response(200, content=screen, headers={"content-type": "text/html"})

    client = PoliteClient(Store(tmp_path / "slomp.db"), Settings(cache_dir=tmp_path, assistant=False))
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(answer))
    with pytest.raises(Blocked):
        asyncio.run(client.get("https://restaurant.test/happy-hour", ttl_s=60, html=True))


def test_robots_rules_addressed_to_ai_assistants_are_seen(tmp_path):
    # regular deals, run 1: three sites let ordinary readers in but tell Anthropic's agents, by name, to keep out
    import asyncio
    import time
    from slomp.config import Settings
    from slomp.db import Store
    from slomp.http import PoliteClient, Response

    robots = {
        "https://zoo.test": "User-agent: GPTBot\nUser-agent: Claude-Code\nUser-agent: ClaudeBot\nDisallow: /\n\n"
                            "User-agent: *\nDisallow: /admin/\n",
        "https://open.test": "User-agent: GPTBot\nDisallow: /\n\nUser-agent: *\nDisallow: /search\n",
        "https://shut.test": "User-agent: *\nDisallow: /\n",
    }
    client = PoliteClient(Store(tmp_path / "slomp.db"), Settings(cache_dir=tmp_path))

    async def fake_get(url, *a, **k):
        origin = url[:url.index("/", 8)]
        return Response(url, url, 200, "text/plain", robots[origin].encode(), time.time())
    client.get = fake_get
    ask = lambda u: (asyncio.run(client.allowed(u)), asyncio.run(client.turns_away_ai(u)))      # noqa: E731
    assert ask("https://zoo.test/plan-a-visit") == (True, True)       # Slomp may read it; an AI assistant may not
    assert ask("https://open.test/deals") == (True, False)            # only another company's bot is named
    assert ask("https://shut.test/deals") == (False, False)           # closed to everyone: the ordinary rule covers it


# --- the manual comparison of Oct 13, 2026 ---------------------------------------------------------------------------
def test_oct13_a_saving_in_a_title_is_not_its_price():
    # "$199 off" was read as a $19 price, and "$1,100 under the Pro model" as the price
    assert title_price("Clearance deal on Black Titanium Apple Watch Ultra 3 with Milanese Loop live again at $199 off")[0] is None
    assert title_price("Segway’s more advanced GT3 electric superscooter at $1,100 under the Pro model, now at $1,400 low "
                       "(Reg. $1,700)")[0] == 1400
    assert title_price("Apple AirPods Pro 3 see $50 discount to $199")[0] == 199
    assert title_price("Save $50 on Beats Studio Pro, now $199")[0] == 199
    assert title_price("Colgate Toothpaste Only 49¢ at Walgreens (Reg. $5)")[0] == 0.49        # Hip2Save's style; not $5
    assert title_price('Sony 65" TV for $1,299.99 + free shipping')[0] == 1299.99
    # titles from the recorded runs: no price, where one was made up from a saving or an order size
    assert title_price("Welax S3 Ergonomic Office Chair: $45 OFF + free shipping")[0] is None             # was $4
    assert title_price("Official fall Prime Day AirPods deals now live at up to $120 off")[0] is None     # was $12
    assert title_price("Macy's Star Deals Week: Up to 80% off + free shipping w/ $39")[0] is None         # was $39
    assert title_price("Household Essentials at Amazon for $15 off $50 + free shipping")[0] is None
    assert title_price("Fanatics Men's Speed Goes Pro Hoodie for $9 + free shipping w/ $49")[0] == 9
    assert title_price("First Autoship Order: 50-Pk 0.5-Oz Catit Creamy Lickable Cat Treats (Salmon) $8.55 + Free S&H "
                       "on $49+")[0] == 8.55


def test_oct13_9to5toys_titles_state_the_saving():
    def deal(title, text):
        xml = (f"<rss><channel><item><title>{title}</title><link>https://9to5toys.com/2026/10/13/x/</link>"
               f"<pubDate>Tue, 13 Oct 2026 14:00:00 +0000</pubDate><description>{text}</description></item></channel></rss>")
        return OnlineDeals(None, None)._deal(parse_9to5toys(xml.encode(), "9to5toys", [])[0],
                                             datetime(2026, 10, 13, 20, tzinfo=timezone.utc), OnlineResult(["tech"]))
    d = deal("Nothing's 2026 Headphone (a) in black hit one of the lowest prices ever today at $119 (40% off)",
             "Amazon is now offering the Nothing Headphone (a) for $119 shipped.")
    assert (d.price, d.pct, d.basis) == (119.0, 40.0, "store_regular")
    d = deal("New ORICO 8-in-1 45W USB-C Power Strip with tilted design plunges to $20 (Save 46%)",
             "Amazon now offers the ORICO power strip for $19.99.")
    assert d.pct == 46.0 and d.industries == ["tech"]
    d = deal("Greenworks' 80V 20-inch cordless electric pole hedge trimmer hits new $243 2026 low ($107 off)",
             "Amazon is now offering the Greenworks 80V pole hedge trimmer for $243 shipped.")
    assert (d.price, d.reference_price) == (243.0, 350.0)


def test_oct13_the_stores_usual_price_in_9to5toys_words():
    assert post_reference("This one normally fetches $37 at Amazon.", 20.0)[:2] == (37.0, "store_regular")
    assert post_reference("That's down from the usual $70 price tag.", 56.0)[:2] == (70.0, "store_regular")
    assert post_reference("Regularly fetching $399, it's now $299.", 299.0)[:2] == (399.0, "store_regular")


def test_oct13_a_drugstore_rewards_scenario_is_not_an_online_product():
    # shown under Beauty in three runs: several products, paid partly in CVS rewards to spend in the store later
    now = datetime(2026, 10, 13, 20, tzinfo=timezone.utc)
    res = OnlineResult(["beauty"])
    p = Post(source="hip2save", id="hip2save:1", url="https://hip2save.com/deals/cvs-best-digital-coupons/",
             title="WOW! Over $68 of Beauty Products Just $4.52 After CVS Rewards", text="", posted_at=now,
             reference=68.0, feed_industries=["beauty"])
    assert OnlineDeals(None, None)._deal(p, now, res) is None
    assert res.excluded["an in-store rewards scenario or a bundle of products"] == 1


def test_oct13_thin_industries_keywords():
    # car gear the keyword rules filed under Tech or Grocery, or nowhere
    assert ind.from_text("iZEEKER 4K+1080P Wireless Dash Camera Front and Rear").industries == ["auto", "tech"]
    assert ind.from_text("Febreze Car Air Freshener Vent Clips, Leather, 2-Count").industries == ["auto"]
    assert ind.from_text("VEVOR Electric Winch 13500 lb w/ 92 ft synthetic rope").industries == ["auto"]
    assert ind.from_text("Autel OBD2 Scanner").industries == ["auto"]
    assert ind.from_text("Opti-Free Puremoist Multi-Purpose Disinfecting Solution with Lens Case, 2-Pack").industries[0] == "health"
    assert ind.from_text("ORICO 8-in-1 45W USB-C Power Strip").industries == ["tech"]
    assert ind.from_text("Chamberlain B4613T Smart Garage Door Opener").industries == ["home"]
    assert ind.from_text("Glade Air Freshener Spray 6-pack").industries == ["grocery"]        # not every freshener is a car's


# --- the third manual comparison (Oct 15, 2026): 79 single-product posts, none read at a wrong price ----------------
def _post9(title, text):
    xml = (f"<rss><channel><item><title>{title}</title><link>https://9to5toys.com/2026/10/15/x/</link>"
           f"<pubDate>Thu, 15 Oct 2026 14:00:00 +0000</pubDate><description>{text}</description></item></channel></rss>")
    return OnlineDeals(None, None)._deal(parse_9to5toys(xml.encode(), "9to5toys", [])[0],
                                         datetime(2026, 10, 15, 20, tzinfo=timezone.utc), OnlineResult(["tech"]))


def test_oct15_a_9to5toys_saving_with_the_price_in_the_post():
    d = _post9("AirPods Pro 3 currently $50 off at Amazon, AirPods Max 2 $120 off",
               "Amazon is still offering them down at $199 right now. That's a solid $50 off the list price.")
    assert (d.price, d.reference_price, d.industries) == (199.0, 249.0, ["tech"])
    d = _post9("Apple's 2026 Mac Studio still $200 off (Amazon all-time low), Mac mini up to $150 off",
               "Amazon is currently offering the most affordable 2026 Mac Studio down at $2,299 shipped.")
    assert (d.price, d.reference_price) == (2299.0, 2499.0)
    # an "up to" saving is no reference, and a body with no price gives none
    assert _post9("Nothing Phone (3) up to $280 off original price for today only at Best Buy",
                  "Amazon has matched its fall Prime Day pricing.") is None


def test_oct15_the_inventory_states_its_percent_in_the_title():
    from slomp.sources.feeds import parse_theinventory
    xml = ("<rss><channel><item><title>Spyder Golf Polo Just $8 on Amazon (60% Off)</title>"
           "<link>https://theinventory.com/x</link><pubDate>Thu, 15 Oct 2026 14:00:00 +0000</pubDate>"
           "<description>A golf polo.</description></item></channel></rss>")
    assert parse_theinventory(xml.encode(), "theinventory", [])[0].pct_stated == 60


def test_oct15_more_goods_get_their_industry():
    assert ind.from_text("Greenworks 40V 12-Inch Brushless Snow Shovel 4.0Ah Battery and Charger").industries == ["home"]
    # a brand is no rule's word (the sixth comparison took the brands out): the words learned from labelled items
    # file it (test_oct25_learned_words_file_what_no_rule_names)
    assert ind.from_text("Bluetti Pioneer Na(Sodium) station").industries == []
    assert ind.from_text("Bluetti AC180 Portable Power Station").industries == ["tech"]       # dealnews' own category
    assert ind.from_text("DIY Squishy Making Kit").industries == ["toys"]
    assert ind.from_text("Kids Fairy Potion Kit").industries == ["toys"]
    assert ind.from_text("TP-Link's tiny portable router").industries == ["tech"]
    assert ind.from_text("Zesty Paws Salmon Oil for Dogs & Cats").industries == ["pets"]
    assert ind.from_text("CAP Barbell 25 lb Hex Dumbbell").industries == ["sports"]
    assert ind.from_text("Apple's 2026 Mac Studio").industries == ["tech"]
    assert "fashion" in ind.from_text("Nike Dri-FIT Golf Cap").industries


# --- the fourth manual comparison (Oct 17, 2026) ---------------------------------------------------------------------
def _inventory(title, text):
    from slomp.sources.feeds import parse_theinventory
    xml = (f"<rss><channel><item><title>{title}</title><link>https://theinventory.com/x</link>"
           f"<pubDate>Fri, 16 Oct 2026 14:00:00 +0000</pubDate><description>{text}</description>"
           "</item></channel></rss>")
    return OnlineDeals(None, None)._deal(parse_theinventory(xml.encode(), "theinventory", [])[0],
                                         datetime(2026, 10, 16, 20, tzinfo=timezone.utc), OnlineResult(["home"]))


def test_oct17_the_inventory_gives_the_price_in_the_post_when_its_title_gives_the_saving():
    # The post's own sentence (round 3's evidence): the title said only "$30 Off", so the post was left with no price
    d = _inventory("12-in-1 Air Fryer Toaster Oven Combo $30 Off on Amazon",
                   "The current Amazon price of $129.98 represents a $30 discount from the $159.99 regular price.")
    assert (d.price, d.reference_price, d.basis) == (129.98, 159.99, "store_regular")
    # a percent in the title, and a list price in the post: the post's words say which kind of price it is
    d = _inventory("98-Inch TCL Mini-LED 4K TV Deal: 45% Off at Amazon",
                   "Amazon has it for $2,197.99, while the list price is $3,999.99.")
    assert (d.price, d.reference_price, d.basis) == (2197.99, 3999.99, "list")
    # amounts that don't agree with the title's saving are not taken for the price
    assert _inventory("Hauslane 30-Inch Wall Mount Range Hood $50 Off on Amazon",
                      "Free shipping on orders over $35. The hood is $449.99.") is None


def test_oct17_a_regular_price_named_after_its_amount():
    assert post_reference("It's $129.98, a $30 discount from the $159.99 regular price.", 129.98)[:2] == \
        (159.99, "store_regular")


def test_oct17_goods_and_sales_without_an_industry():
    assert ind.from_text("Aospenice 19-Quart Cold Therapy Knee Ice Machine").industries == ["health"]
    assert ind.from_text("Argo Books Lifetime Accounting Software").industries == ["tech"]
    assert ind.from_text("Cricut Maker 3 with Design Space software").industries == []      # not every software
    assert ind.from_text("Countertop Ice Machine").industries == ["home"]                # an ice maker isn't therapy
    assert ind.from_text("Carhartt, Dickies, Workwear & More Deals at Woot").industries == ["fashion"]   # "workwear"
    assert ind.from_text("Woot Pest Prevention Deals").industries == ["home"]
    assert ind.from_text("Wellness CORE Grain-Free Dry Dog Food").industries == ["pets"]    # the pet food brand
    assert "beauty" in ind.from_text("Target Oral Care & Sanitizing Essentials Deals").industries
    # "Apple Outlet" and "Wellness Aisle" are no rule's words: Best Buy's line and the department's name file them
    # (test_oct25_learned_words_file_what_no_rule_names, test_oct20_woot_category_sales_get_their_industry)
    assert ind.from_text("Apple Outlet Deals at Best Buy").industries == []


def _sale(title, seller="", source="dealnews", text="", category="", links=(), now=None):
    from collections import Counter

    from slomp.sales import StoreSales
    now = now or datetime(2026, 10, 17, 17, tzinfo=timezone.utc)
    p = Post(source=source, id=f"{source}:1", url=f"https://www.{source}.com/x/1.html", title=title, text=text,
             seller=seller, deal_type="sale" if source == "dealnews" else "", category=category, posted_at=now,
             links=list(links))
    why = Counter()
    return StoreSales(None, None).sale(p, now, why), why


def test_oct17_sales_at_brands_slomp_did_not_know():
    # dealnews names the retailer in its own field and files the post under its own category: no store list needed
    s, _ = _sale("Wilson Fall Sale: Up to 50% off + free shipping w/ $75", "Wilson", category="Sports Fitness")
    assert (s.store, s.store_name, s.industries) == ("", "Wilson", ["sports"])
    s, _ = _sale("Dearfoams Semi-Annual Friends & Family Sale: 20% off sitewide", "Dearfoams", category="Shoes",
                 text="Shipping adds $6.95, or get free shipping on orders of $45 or more.")
    assert (s.store_name, s.industries) == ("Dearfoams", ["fashion"])


# --- the fifth manual comparison (Oct 20, 2026) ----------------------------------------------------------------------
def test_oct20_woot_category_sales_get_their_industry():
    assert ind.from_text("Auto Parts & Accessories Sell Out Deals at Woot").industries == ["auto"]
    assert ind.from_text("Gloves & Safety Wear Sale at Woot").industries == ["home"]
    # A sale named after a department is that department's: the industries' own names say which, so a store's
    # "Auto Deals", "Sports Overstock" or "Wellness Aisle" sale needs no word of its own
    for title, inds in (("Auto Deals Market Sale at Woot: Up to 60% off", ["auto"]),
                        ("Sports Overstock Clearance Deals at Woot: Up to 70% off", ["sports"]),
                        ("Wellness Aisle Clearance at Woot: Up to 80% off", ["health"]),
                        ("Outdoors Clearance at Woot: Up to 50% off", ["sports"])):
        s, _ = _sale(title, "Woot", text="Free shipping with Prime.")
        assert (s.store, s.industries, s.industry_rule.split(":")[0]) == ("woot", inds, "department"), title
    # a product is not a department's sale, and an event's name is no department ("Back to School")
    assert ind.from_text("Gatorade Sports Drink 24-pack").industries == ["grocery"]
    s, _ = _sale("Back to School Sale at Woot: Up to 50% off", "Woot", text="Free shipping with Prime.")
    assert s is None or not s.industry_rule.startswith("department")


def test_oct20_a_title_that_names_the_old_price_first():
    # 9to5Toys: read at $2,000, the price it was cut from
    assert title_price("Originally $2,000 Samsung 4K 3D Odyssey gaming monitor is down to $900 today")[0] == 900
    assert title_price("Was $50, now $30: Kids Puzzle Set")[0] == 30
    assert title_price("Better Homes & Gardens Wood Serving Board Just $9.71 on Walmart.com (Reg. $30)")[0] == 9.71


def test_oct20_dealnews_saving_under_list_and_the_inventorys_one_amount():
    assert post_reference("It's $12 under list price.", 17.84)[:2] == (29.84, "list")
    d = _inventory("Dreame 10Qt Dual-Basket Air Fryer With Ceramic Coating $20 Off", "Now $229.99 on Amazon\u2014$20 off.")
    assert (d.price, d.reference_price) == (229.99, 249.99)
    # a body that gives the price without the saving still gives no price
    assert _inventory("Dreame 10Qt Dual-Basket Air Fryer $20 Off", "Now $229.99 on Amazon.") is None


def test_oct20_goods_without_an_industry():
    assert ind.from_text("Dynacraft Spider-Man 6V Super Car Ride-On").industries == ["toys"]
    assert ind.from_text("Star Wars Imperial Remnant AT-RT RC Walker").industries == ["toys"]
    assert ind.from_text("Godinger Dublin Crystal Cracker Tray").industries == ["home"]
    assert ind.from_text("Waterdrop C33 Ice Maker Filter for GE Opal Ice Maker 3-Pack").industries == ["home"]
    assert ind.from_text("Large Magnifying Glass w/ Lights").industries == ["office"]
    assert ind.from_text("Utz Pub Mix 42 Oz. Barrel (Pack of 2)").industries == ["grocery"]
    assert ind.from_text("Aospenice 19-Quart Cold Therapy Knee Ice Machine").industries == ["health"]


# --- the sixth comparison (Oct 25, 2026): what is general, not what one search found ---------------------------------
def _learned(*examples):
    """A lexicon from (title, industries, how many such labelled examples)."""
    return ind.Lexicon.learn((ind.words_of(t), inds) for t, inds, n in examples for _ in range(n))


def test_oct25_learned_words_file_what_no_rule_names():
    lex = _learned(("Bluetti AC180 Portable Power Station", ["tech"], 6), ("BLUETTI AC70 Solar Generator", ["tech"], 4),
                   ("Dearfoams Women's Cozy Slipper", ["fashion"], 9),
                   ("Honeycrisp Apple, 3 lb Bag", ["grocery"], 20), ("Apple iPad 11-inch", ["tech"], 12))
    title = "Bluetti Pioneer Na(Sodium) station"
    assert ind.from_text(title).industries == []                      # no rule names the brand
    assert lex.classify(title).industries == ["tech"] and lex.classify(title).rule == "learned:bluetti (10 labelled)"
    assert lex.classify("Dearfoams Fireside Shearling Scuff").industries == ["fashion"]
    # a word the labels disagree on is no word to file by ("apple": fruit and tablets), except where a store sells
    # only one of them: Best Buy sells no groceries
    assert lex.classify("Apple Outlet Deals").industries == []
    best_buy = ("tech", "home", "toys", "office", "sports", "health", "auto")
    assert lex.classify("Apple Outlet Deals", allowed=best_buy).industries == ["tech"]
    # too few examples teach nothing
    assert _learned(("Zyntrix Widget", ["home"], ind.LEARN_MIN - 1)).classify("Zyntrix Widget").industries == []
    # the rules still come first, and the lexicon is used only once it is set
    ind.use_lexicon(lex)
    assert ind.from_text("Bluetti AC180 Portable Power Station").rule == "keywords:tech"
    assert ind.learned(title).industries == ["tech"]
    s, _ = _sale("Apple Outlet Deals at Best Buy: Up to 40% off", "Best Buy", text="Free shipping on $35.")
    assert (s.store, s.industries) == ("bestbuy", ["tech"]) and s.industry_rule.startswith("learned:apple")
    # an event's words are no goods': "Family Size" chips teach "family" groceries, not a Friends & Family Sale's
    ind.use_lexicon(_learned(("Lay's Family Size Potato Chips", ["grocery"], 20)))
    s, why = _sale("Zyntrix Friends & Family Sale: 30% off + free shipping", source="hip2save")
    assert s is None and why["sale: no industry"] == 1


def test_oct25_words_are_learned_only_from_the_sources_own_labels():
    from slomp.local import labelled_items
    from slomp.models import Merchant
    from slomp.online import labelled_posts
    walmart = Merchant("Walmart", [], [], [], [], ["grocery", "home", "tech"])
    hits = [{"name": "Bluetti AC180 Portable Power Station", "_L1": "Electronics", "_L2": "Power"},
            {"name": "Mystery Gift Box"},                                  # no taxonomy label: nothing to learn
            {"name": "Great Value Chicken Breast", "_L1": "Media"}]          # a label that names no industry
    rows = labelled_items(walmart, hits)
    assert [(r[1], r[3]) for r in rows] == [("flipp", "tech")] and "bluetti" in rows[0][2].split()
    petsmart = Merchant("PetSmart", [], [], [], [], ["pets"], exclusive=True)
    assert [r[3] for r in labelled_items(petsmart, [{"name": "Zesty Paws Salmon Oil"}])] == ["pets"]
    # a dealnews post under a category the table knows teaches; one under an unknown leaf, or from another site, not
    posts = [Post(source="dealnews", id="dealnews:1", url="u", title="Bluetti AC180 Power Station for $399", text="",
                  category="Power Stations"),
             Post(source="dealnews", id="dealnews:2", url="u", title="Mystery Box for $5", text="", category="Nope"),
             Post(source="slickdeals", id="slickdeals:3", url="u", title="Bluetti AC180 for $399", text="")]
    assert [(r[1], r[3]) for r in labelled_posts(posts)] == [("dealnews", "tech")]
    # what a keyword rule, a learned word or a merchant's line decided is never a label: the rules would teach
    # themselves
    for rule in ("keywords:tech", "learned:bluetti (10 labelled)", "merchant", "taxonomy:Food+keywords agree",
                 "taxonomy:Food+not sold here, so keywords"):
        assert not ind.source_label(rule, "Food, Beverages & Tobacco"), rule
    assert ind.source_label("taxonomy:Electronics > Power", "Electronics")
    assert not ind.source_label("override:home", None)                 # an override on an item with no label


def test_oct25_labelled_examples_are_kept_between_builds(tmp_path):
    import time

    from slomp.db import Store
    db = Store(tmp_path / "slomp.db")
    row = ind.example("flipp", "walmart|bluettiac180", ["Bluetti AC180"], ["tech"])
    assert db.label([row]) == 1 and db.label([row]) == 0              # the same item seen again is one example
    assert db.labelled(60 * 86400) == [("flipp", ["bluetti"], ["tech"])]
    db.label([ind.example("flipp", "walmart|old", ["Old Thing"], ["home"])], seen_at=time.time() - 90 * 86400)
    assert len(db.labelled(60 * 86400)) == 1                          # forgotten after LEARN_DAYS


def test_oct25_a_sale_at_a_store_no_list_knows():
    # 9to5Toys, Oct 15: the title names the store, and the post links to its site
    s, _ = _sale("PUMA's Stock Up sale slashes extra 40% off: Shoes, bags, hoodies, jackets, more from $8 (Up to 69% off)",
                 source="9to5toys", text="If you have 4+ items, you'll get 40% off. Just apply code STOCKUP.",
                 links=["https://click.linksynergy.com/deeplink?id=x&murl=https%3A%2F%2Fus.puma.com%2Fus%2Fen%2Fsale"])
    assert (s.store, s.store_name, s.industries) == ("", "PUMA", ["fashion"])
    assert s.raw["store_how"] == "the title names it (PUMA’s sale) and the post links to us.puma.com"
    # a name before event words and a sale word, with shipping in the post; what it sells, its labelled goods say
    s, why = _sale("Wilson Fall Sale: Up to 50% off + free shipping w/ $75", source="hip2save")
    assert s is None and why["sale: no industry"] == 1
    ind.use_lexicon(_learned(("Wilson Evolution Indoor Basketball", ["sports"], 9)))
    s, _ = _sale("Wilson Fall Sale: Up to 50% off + free shipping w/ $75", source="hip2save")
    assert (s.store_name, s.industries) == ("Wilson", ["sports"])
    assert s.raw["store_how"] == "the title names it (Wilson sale) and the post says it ships"
    # "at X" names a store only with a link to X's own site
    ind.use_lexicon(_learned(("Dearfoams Women's Cozy Slipper", ["fashion"], 9)))
    s, _ = _sale("Extra 30% off Sitewide at Dearfoams", source="hip2save", text="Free shipping on $45.",
                 links=["https://www.dearfoams.com/sale"])
    assert (s.store_name, s.industries) == ("Dearfoams", ["fashion"])
    assert s.raw["store_how"] == "the title: 'at Dearfoams', and the post links to www.dearfoams.com"
    s, why = _sale("Extra 30% off Sitewide at Dearfoams", source="hip2save", text="Free shipping on $45.")
    assert s is None and why["sale: store not identified"] == 1
    # events, departments and goods are not stores; nor is a store a post gives no sign of shipping from
    for title in ("Fall Sale: Up to 50% off sitewide + free shipping", "Kids' Shoe Sale: 40% off + free shipping",
                  "Halloween Costume Sale: Up to 60% off + free shipping", "Women's Boots Sale: 50% off + free shipping",
                  "Extra 20% off at Checkout + free shipping", "Black Friday Deals: Up to 70% off + free shipping",
                  "Today's Deals: Up to 50% off + free shipping"):
        s, why = _sale(title, source="hip2save")
        assert s is None and why["sale: store not identified"] == 1, title
    s, why = _sale("Zyntrix Fall Sale: Up to 50% off", source="hip2save")
    assert s is None and why["sale: store not identified"] == 1


def test_oct25_air_conditioners_are_not_hair_care():
    assert ind.from_text("Midea 8,000 BTU U-Shaped Smart Inverter Window Air Conditioner").industries == ["home"]
    assert ind.from_text("Pantene Pro-V Conditioner").industries == ["beauty"]


def test_oct25_the_build_log_names_the_posts_left_out():
    import asyncio

    from slomp.sales import StoreSales
    from slomp.site import left_out_lines
    now = datetime(2026, 10, 25, 15, tzinfo=timezone.utc)

    class Feeds:
        async def read(self, plan):
            return [Post(source="hip2save", id="hip2save:1", url="u", title="Zyntrix Fall Sale: Up to 50% off", text="",
                         posted_at=now),
                    Post(source="dealnews", id="dealnews:2", url="u", title="Mystery Brand Sale: 30% off + free shipping",
                         text="", seller="Mystery Brand", deal_type="sale", category="Nope", posted_at=now),
                    Post(source="dealnews", id="dealnews:3", url="u", title="Expired: Old Sale 20% off", text="",
                         posted_at=now)], ""
    res = asyncio.run(StoreSales(Feeds(), None).run(now, check=False))
    lines = left_out_lines("store sales", res.left_out)
    assert lines[0] == "store sales: posts left out: sale: store not identified 2, sale: no industry 1"
    assert lines[1] == ("  sale: store not identified: 'Zyntrix Fall Sale: Up to 50% off' (Hip2Save; title name "
                        "'Zyntrix', no links); 'Expired: Old Sale 20% off' (dealnews; title name 'Expired', no links)")
    assert lines[2] == "  sale: no industry: 'Mystery Brand Sale: 30% off + free shipping' (dealnews, category 'Nope')"
    assert left_out_lines("online", {}) == []


def test_oct25_a_sale_that_names_several_departments_counts_for_each():
    # Slickdeals, Oct 2026: shown under Toys only
    s, _ = _sale("Kohl's Lowest Price of the Season Clearance Sale: Up to 85% Off Apparel, Toys + Extra 50% Off",
                 source="slickdeals")
    assert (s.store, s.industries) == ("kohls", ["fashion", "toys"])


def test_oct25_a_shipping_condition_is_not_what_is_on_sale():
    # dealnews, Oct 23: left out as "a membership" by the shipping clause its title ends with
    s, _ = _sale("1-800-Flowers Friends & Family Event Sitewide Deals: Up to 25% off + free shipping w/ Passport "
                 "membership", "1-800-Flowers", category="Flowers")
    assert s is not None and s.store_name == "1-800-Flowers"
    s, why = _sale("Sam's Club Membership: $25 off + free shipping", "Sam's Club", category="Warehouse Clubs")
    assert s is None and why["not a store sale: a membership"] == 1


def test_nov09_the_online_left_out_posts_reach_the_build_log(tmp_path, monkeypatch):
    # run 124 (Nov 9): the service merged each industry's result without the posts left out, so the log had no line
    import asyncio

    from slomp.config import Settings
    from slomp.service import SlompService
    monkeypatch.setenv("SLOMP_CACHE_DIR", str(tmp_path))
    svc = SlompService(Settings())

    async def run(inds, limit=25, compare=True):
        res = OnlineResult(inds)
        res.left_out["no industry"] = {f"dealnews:{inds[0]}": f"'A {inds[0]} post' (dealnews)"}
        return res
    svc.online_deals.run = run
    merged = asyncio.run(svc.online(["tech", "home"]))
    assert merged.left_out["no industry"] == {"dealnews:tech": "'A tech post' (dealnews)",
                                              "dealnews:home": "'A home post' (dealnews)"}


def _named(title, text="", links=(), source="hip2save"):
    from slomp.sales import named_store
    return named_store(Post(source=source, id=f"{source}:1", url=f"https://www.{source}.com/x/1.html", title=title,
                            text=text, posted_at=datetime(2026, 11, 16, 17, tzinfo=timezone.utc), links=list(links)))


def test_nov16_a_store_named_after_the_offer():
    # Hip2Save, Nov 10-16: the offer comes first and the store after it; 22 posts a build had no store
    # a link to the name's own website, through an affiliate redirect, names it, whatever its words also mean
    assert _named("Buy 1, Get 1 FREE Comfrt Workout Tops & Leggings",
                  links=["https://go.skimresources.com/?id=1&url=https%3A%2F%2Fcomfrt.com%2Fcollections%2Fbogo"]) == \
        ("Comfrt", "the title names it (Comfrt) and the post links to comfrt.com")
    assert _named("Buy 1, Get 1 50% Off Hugz Weighted Stuffed Animals | Great Gift Idea",
                  links=["https://hugz.com/collections/all"])[0] == "Hugz"
    assert _named("Today ONLY: Up to 80% Off 32 Degrees Clothes + Free Shipping",
                  links=["https://www.32degrees.com/collections/sale"])[0] == "32 Degrees"
    assert _named("Up to 50% Off Mattress Firm Mattresses", links=["https://www.mattressfirm.com/sale"])[0] == \
        "Mattress Firm"
    # so do the post's own words sending the reader there
    assert _named("Up to 70% Off Comfrt Early Black Friday Sale (Starting at $19!)",
                  "Hop on over to Comfrt where you can score up to 70% off hoodies.") == \
        ("Comfrt", "the title names it (Comfrt) and the post says 'Hop on over to Comfrt'")
    assert _named("Last Day to Score Buy 1, Get 1 FREE Comfrt Hoodies & Sweatpants!",
                  "Hurry over to Comfrt.com where hoodies are buy one, get one free.")[0] == "Comfrt"
    assert _named("*Rare* BOGO Free Charlotte Tilbury Makeup Sale + Free Shipping",
                  "Head over to Charlotte Tilbury where makeup is buy one, get one free.")[0] == "Charlotte Tilbury"
    assert _named("Up to 80% Off Soma Sale = $2 Panties, $10 Bras & More", "Head on over to Soma for this sale.")[0] == \
        "Soma"
    # "Offer" is a sale word: Slickdeals' "Barnes & Noble Offer: ..."
    assert _named("Barnes & Noble Offer: The Criterion Collection Blu-rays 50% Off + Free S&H", source="slickdeals") == \
        ("Barnes & Noble", "the title names it (Barnes & Noble sale) and the post says it ships")
    # That a post ships does not say from where: the words after an offer are as often the goods as a store.
    for title, text in (("Up to 80% Off Soma Sale = $2 Panties, $10 Bras & More", "Panties from $2 shipped."),
                        ("Up to 75% Off Electric Bikes + FREE Shipping", "Save big on Electric Bikes this week."),
                        ("Up to 50% Off Stuffed Animals Sale + Free Shipping", "Save on Stuffed Animals at checkout."),
                        ("Buy 1, Get 1 FREE Comfrt Hoodies & Sweatpants", "Cozy hoodies from Comfrt are back."),
                        ("Up to 60% Off 2 Pairs of Shoes + Free Shipping", ""),
                        ("Up to 50% Off Black Friday Deals", "")):
        assert _named(title, text) == ("", ""), title
    # goods that are goods only together are no store's name, at the start of a title either
    for title in ("Stuffed Animals Sale: 50% off + free shipping", "Christmas Tree Sale: Up to 60% Off + Free Shipping"):
        assert _named(title) == ("", ""), title
    assert _named("Mattress Firm Sale: Up to 50% off + free shipping")[0] == "Mattress Firm"


def test_nov16_the_log_says_what_an_unnamed_store_post_had_to_go_on():
    from slomp.sales import store_evidence
    p = Post(source="hip2save", id="hip2save:2", url="https://hip2save.com/deals/comfrt/", posted_at=None,
             title="Up to 70% Off Comfrt Early Black Friday Sale (Starting at $19!)", text="Hoodies from $19 shipped.",
             links=["https://hip2save.com/deals/", "https://go.example.net/?u=https%3A%2F%2Fshop.example.org%2Fsale"])
    assert store_evidence(p) == ("title name 'Comfrt', links to go.example.net, shop.example.org, says it ships, "
                                 "begins 'Hoodies from $19 shipped.'")
    p = Post(source="hip2save", id="hip2save:3", url="https://hip2save.com/deals/bikes/", posted_at=None,
             title="Up to 75% Off Electric Bikes", text="Head over to Jasion where bikes are on sale.")
    assert store_evidence(p) == ("title name 'Electric', no links, sends readers to 'Jasion', "
                                 "begins 'Head over to Jasion where bikes are on sale.'")
    s, why = _sale("Up to 75% Off Electric Bikes + FREE Shipping", source="hip2save")
    assert s is None and why["sale: store not identified"] == 1


def test_nov16_single_products_no_rule_named():
    # Slickdeals, Nov 10-16: 21 posts with no industry. Kinds of goods, never their brands:
    for title, inds in (
            ("3-Pk 10' KYEHD 60W USB-C Fast Charging Cables $4", ["tech"]),
            ("12-Pk LiCB AAA Rechargeable 1100mAh 1.2V NiMH Batteries $14.15", ["tech"]),
            ("Google Nest Wifi Pro 6E AXE5400 Tri-Band Mesh Router (Various Colors) $70", ["tech"]),
            ('Anbernic RG28XX 2.83" Retro Game Handheld (3 Colors) $33.45 + Free S&H', ["tech"]),
            ("Anbernic RG DS Handheld Retro Game Emulation System (Various Colors) $81.85", ["tech"]),
            ("Woot! App: 1-Year NordVPN Internet Security Software (10 Devices, Digital) $20", ["tech"]),
            ("Prime Members: 4-Ct FLYRUIT Bluetooth Air Tracker Tags for Apple Find My (iOS Only) $10", ["tech"]),
            ("Merach 3D Motion Rocking Stair Stepper w/ Resistance Bands $30 + Free S&H", ["sports"]),
            ("Prime Members: 4-Pc ZEAGUS Metal Hand Grip Strengthener Set $13.05", ["sports"]),
            ("2-Pk J-B Weld Original Steel Reinforced Epoxy $10.20", ["home"]),
            ("2-Pk Dozyant Propane Tank Gauge Level Indicator & Leak Detector (5-40 lb) $13", ["home"]),
            ('78" Gimfoom 6GPM Dual Power Cordless Fuel Transfer Pump w/ 4x Adapters $25', ["auto"]),
            ("Melissa & Doug Deluxe Wooden Magnetic Responsibility Chart w/ 90 Magnets $10.30", ["toys"])):
        assert ind.from_text(title).industries == inds, title
    # and where no rule names the kind of goods, how it connects, what it runs on or what it holds says electronics
    for title in ("2-Pk Tapo Smart Energy 2.4G WiFi 15A Monitoring Matter Compatible Plug $15",
                  'Wyze Scale Ultra Wi-Fi/BluetoothSmart Scale w/ 4.3" Color Display (2 colors) $40',
                  "2-Pk ECO-WORTHY 10.24kWh 48V 100Ah Wall Mount Battery $1456 + Free S&H",
                  "Bluetti 900Wh Pioneer Na(Sodium) station"):
        c = ind.from_text(title)
        assert (c.industries, c.rule) == (["tech"], "keywords:gadget-cue"), title
    # only then: a rule that names the goods still decides, and words that only sound alike do not count
    assert ind.from_text("USB Rechargeable Bike Light").industries == ["sports"]
    assert ind.from_text("Men's Heated Vest with USB Battery Pack").industries == ["fashion"]
    assert ind.from_text("Lithium Battery Jump Starter").industries == ["auto"]
    assert ind.from_text("Ryobi 18V Lithium-Ion Battery").industries == ["home"]
    for title in ("Stepper Motor Driver Board", "Wood Router with Plunge Base", "Rechargeable Hand Warmer 2-Pack",
                  "New/Select Former Subscribers: 1-Yr Paramount+ Premium Streaming Service $70"):
        assert ind.from_text(title).industries == [], title


def test_nov16_the_log_says_what_the_learned_words_know_of_an_unfiled_title():
    lex = _learned(("Anbernic RG35XX Handheld", ["tech"], 6), ("Anbernic Carry Case", ["fashion"], 2),
                   ("Zyntrix Widget", ["home"], 3))
    assert lex.classify("Anbernic RG28XX").industries == []                  # 75% tech: under the share to file by
    assert lex.explain("Anbernic RG28XX Zyntrix") == "anbernic: 8 labelled, 75% tech"
    assert lex.explain("Zyntrix Widget") == "no word with 8 labelled examples"
    ind.use_lexicon(lex)
    assert ind.explain_unlearned("Anbernic RG28XX") == "anbernic: 8 labelled, 75% tech"
    ind.use_lexicon(None)
    assert ind.explain_unlearned("Anbernic RG28XX") == ""



def test_nov22_kinds_of_clothing_and_gadgets_the_first_build_left_unfiled():
    # run 161: the week's unfiled products were filed, and other kinds of goods took their place
    for title, inds in (("Tommy Hilfiger Ivory Trousers Now 60% Off at Belk", ["fashion"]),
                        ("MNK Pull-On Pocket Jumpsuit: 60% Off at Boscov's", ["fashion"]),
                        ("Alfred Dunner Patchwork Blouse: About 60% Off at Boscov's", ["fashion"]),
                        ("Prime Members: Baseus Spacemate RD1 10-in-1 Mini Docking Station $90 + Free S&H", ["tech"]),
                        ("Oura Ring 5 Smart Ring + Earn $30 Target Circle Rewards $299 + Free S&H", ["tech"])):
        assert ind.from_text(title).industries == inds, title
    # words that only look like them
    for title in ("Drano Max Gel Clog Remover", "Robe Hooks 2-Pack", "Dock Lines for Boats 2-Pack",
                  "Smart Balance Buttery Spread"):
        assert "fashion" not in ind.from_text(title).industries and "tech" not in ind.from_text(title).industries, title
    assert ind.from_text("Diamond Ring 1/2 ct tw").industries == ["fashion"]          # a ring is still jewelry


def test_nov22_one_stray_label_does_not_silence_a_learned_word():
    # run 161's log: "slides: 8 labelled, 88% fashion" filed nothing, because 7 of 8 is under nine in ten
    lex = _learned(("Easy Spirit Slides", ["fashion"], 7), ("Playground Slides", ["toys"], 1))
    assert lex.classify("Easy Spirit Bateson 3 Slides: Cushioned Comfort, 60% Off").industries == ["fashion"]
    # two that disagree are a real disagreement, and a word seen too seldom still teaches nothing
    assert _learned(("Easy Spirit Slides", ["fashion"], 7), ("Playground Slides", ["toys"], 2)).classify("Slides").industries == []
    assert _learned(("Easy Spirit Slides", ["fashion"], 6), ("Playground Slides", ["toys"], 1)).classify("Slides").industries == []
    # where there are many examples, nine in ten is still the rule
    lots = _learned(("Garden Hose", ["home"], 44), ("Panty Hose", ["fashion"], 6))
    assert lots.classify("Hose").industries == []


def test_nov22_a_store_named_by_the_posts_own_words():
    # run 161's log: none of Hip2Save's unnamed posts carries a link, so only their words can name the store
    # a website the title itself names, spelled as the post spells it
    assert _named("Need New HVAC Filters? Extra 20% Off Any Size on FilterKing.com + Free Shipping!",
                  "Head over to Filter King where you can save an extra 20%.") == \
        ("Filter King", "the title names its website (FilterKing.com)")
    assert _named("Extra 20% Off Any Size on FilterKing.com")[0] == "FilterKing"
    assert _named("Up to 45% Off Custom Shades at Blinds.com + Free Shipping")[0] == "Blinds.com"   # named for its goods
    # the site the post sends the reader to holds the title's name
    assert _named("Buy 1, Get 1 50% Off Hugz Weighted Stuffed Animals | Helps w/ Anxiety & Stress",
                  "Hurry over to GiveHugz.co where they are buy one, get one 50% off.") == \
        ("Hugz", "the title names it (Hugz) and the post says 'Hurry over to GiveHugz.co'")
    assert _named("Up to 70% Off Comfrt Hoodies", "Hop on over to Comfrt's Black Friday Sale and save.")[0] == "Comfrt"
    # the title names no one: the store the post sends the reader to, when it ships
    assert _named("These Luxury Blankets Are Worth the Hype! Take 50% OFF With Our Code",
                  "Hop on over to Minky Couture where you can save 50%. Shipping is free on $75.") == \
        ("Minky Couture", "the post says 'Hop on over to Minky Couture' and that it ships")
    assert _named("These Luxury Blankets Are Worth the Hype! Take 50% OFF",
                  "Hop on over to Minky Couture where you can save 50%.") == ("", "")
    # a sale named for the store's own event after the offer, in a post that ships
    assert _named("Up to 75% Off Laura Geller Early Black Friday Sale | Full-Face Palette & Brush Set Just $39 Shipped") == \
        ("Laura Geller", "the title names it after the offer (Laura Geller sale) and the post says it ships")
    assert _named("Up to 70% Off Comfrt Early Black Friday Sale (Starting at $19!)", "Hoodies from $19 shipped.")[0] == "Comfrt"
    # not goods given an event, a sale with no event of its own, a page of the deal site, a step of the order, an
    # e-mail address, a site that only holds a word of the title, or a store of the registry (find_store reads those)
    for title, text in (("Up to 50% Off Stuffed Animals Black Friday Sale + Free Shipping", ""),
                        ("Up to 60% Off Air Fryers Black Friday Sale + Free Shipping", ""),
                        ("Up to 80% Off Soma Sale + Free Shipping", ""),
                        ("Up to 60% Off Toys + Free Shipping", "Head over to Hip2Save's deals page for more."),
                        ("Up to 60% Off Toys + Free Shipping", "Head to the checkout and use our code."),
                        ("Extra 20% Off: write to deals@filterking.com for a code + Free Shipping", ""),
                        ("Buy 1, Get 1 FREE Hugz Animals", "Hurry over to TheBigHugzAndKissesCompany.com today."),
                        ("Up to 60% Off on Amazon.com + Free Shipping", "")):
        assert _named(title, text) == ("", ""), title



NOV22 = datetime(2026, 11, 22, 17, tzinfo=timezone.utc)


def test_nov22_more_ways_a_post_sends_its_reader_to_a_store():
    # run 164's log showed how each post without a store begins: the store was there, in words Slomp did not read
    # any "... over to" a website, or to a name and "where": a store of the registry
    s, _ = _sale("Up to 75% Off Electric Bikes + FREE Shipping", source="hip2save", now=NOV22,
                 text="For a limited time, make your way over to AliExpress.com where you can grab sweet deals on "
                      "select electric bikes.")
    assert (s.store, s.raw["store_how"]) == ("aliexpress", "the post: 'make your way over to AliExpress.com'")
    # ... or one it doesn't list, spelled as the title spells it
    assert _named("Up to 70% Off Throws, Clothes, Gift Sets & More",
                  "Today, November 20th only, click over to BarefootDreams.com for your last chance to score hot "
                  "deals on throws. Shipping is free on orders of $50.") == \
        ("BarefootDreams", "the post says 'click over to BarefootDreams.com' and that it ships")
    # (a title that names it too is read from both, below: the website of the title's name)
    assert _named("Up to 60% Off Hoodies + Free Shipping",
                  "Today only, rush over to Minky Couture, where you can save big.")[0] == "Minky Couture"
    # a name that starts with a number: the word after the number is the name's, whatever else it means
    assert _named("Today ONLY: Up to 80% Off 32 Degrees Clothes + Free Shipping",
                  "Today, October 25th only, hurry over to 32 Degrees where they are offering free shipping.") == \
        ("32 Degrees", "the title names it (32 Degrees) and the post says 'hurry over to 32 Degrees'")
    assert _named("Up to 60% Off Clothes + Free Shipping", "Hurry over to 32 Degrees where everything ships free.") == \
        ("32 Degrees", "the post says 'Hurry over to 32 Degrees' and that it ships")
    assert _named("Up to 60% Off 5.11 Tactical Boots + Free Shipping",
                  "Head over to 5.11 Tactical where boots are 60% off.")[0] == "5.11 Tactical"
    # the words go on after the title's name: the store's sale, or the rest of its name; no shipping is needed
    assert _named("Up to 70% Off Comfrt Hoodies", "Hop on over to Comfrt Black Friday Sale and save.")[0] == "Comfrt"
    assert _named("Up to 60% Off Minky Blankets", "Hop on over to Minky Couture where you can save.") == \
        ("Minky", "the title names it (Minky) and the post says 'Hop on over to Minky Couture'")
    # the "to" left out before where the sentence goes on
    assert _named("Corkcicle Gave Hip2Save Readers an EXCLUSIVE 30% OFF Code!",
                  "Cheers to an awesome Corkcicle deal! Through November 30th only, hurry over Corkcicle where you "
                  "can save 30% off.") == \
        ("Corkcicle", "the title names it (Corkcicle) and the post says 'hurry over Corkcicle'")
    # Not words that send no one anywhere, a page of the deal site, a page of goods (a store called "Stuffed" or
    # "Air" is what main read here), a count of days, or a step of the order.
    for title, text in (("Up to 50% Off Toys + Free Shipping", "These savings carry over to December 1st."),
                        ("Up to 50% Off Toys + Free Shipping", "Savings carry over to January where prices go up."),
                        ("Up to 50% Off Toys + Free Shipping", "Prices are low all over Texas where it is hot."),
                        ("Up to 50% Off Toys + Free Shipping", "We handed the list over to the team."),
                        ("Up to 50% Off Toys + Free Shipping", "Come on over to Hip2Save's deals page where we list them."),
                        ("Up to 50% Off Toys + Free Shipping", "Click to Enlarge the picture, then Jump to Recipe."),
                        ("Up to 50% Off Stuffed Animals + Free Shipping", "Hurry over to the Stuffed Animals page where prices are slashed."),
                        ("Up to 50% Off Air Fryers + Free Shipping", "Head over to Air Fryers and save."),
                        ("Up to 50% Off 12 Days of Deals + Free Shipping", "Head over to 12 Days of Deals where shipping is free."),
                        ("Up to 50% Off Toys + Free Shipping", "Head to 5 Stores near you where pickup is free."),
                        ("Extra 20% Off at Checkout + Free Shipping", "Use our code at Checkout. Head over to Checkout now.")):
        assert _named(title, text) == ("", ""), (title, text)


def test_nov22_a_store_the_title_misspells_is_the_one_whose_sale_the_post_names():
    from slomp.sales import store_of_sale
    # run 164: "lululelmon Black Friday Sale" names no store, and the post's first words name the store's sale
    title = "lululelmon Black Friday Sale + Free Shipping = Popular Styles from $29 Shipped"
    text = "You don't want to miss the prices during the Lululemon Black Friday Sale! Score HOT deals on apparel!"
    s, _ = _sale(title, source="hip2save", text=text, category="Black Friday, Deals, Gift Ideas, Mens", now=NOV22)
    assert (s.store, s.name, s.offer, s.industries) == ("lululemon", "Black Friday Sale", "From $29", ["fashion"])
    assert s.raw["store_how"] == "the post names its sale: 'Lululemon Black Friday Sale'"

    def read(title, text):
        store, how, called = store_of_sale(Post(source="hip2save", id="hip2save:1", url="https://hip2save.com/x/",
                                                title=title, text=text, posted_at=NOV22))
        return (store.key if store else "", called)
    assert read(title, text) == ("lululemon", "Black Friday Sale")
    assert read("Early Black Friday Deals are LIVE + Free Shipping", "Shop Kohl's Early Black Friday Deals now!") == \
        ("kohls", "Early Black Friday Deals")
    assert read("Friends & Family Sale: 30% Off + Free Shipping", "The Kohl's Friends & Family Sale is back!") == \
        ("kohls", "Friends & Family Sale")
    # only a sale with a name of its own, which the title gives it too; only one store's; never against a store the
    # title names
    assert read("Up to 50% Off Air Fryers + Free Shipping", "These prices beat the Amazon Black Friday Sale!") == ("", "")
    assert read("Up to 50% Off Clearance Sale + Free Shipping", "It is as good as the Amazon sale last week.") == ("", "")
    assert read(title, "Go see Lululemon. Black Friday Sale prices are everywhere.") == ("", "")
    assert read("Black Friday Sale is LIVE: Up to 50% Off",
                "Shop the Target Black Friday Sale and the Walmart Black Friday Sale.") == ("", "")
    assert read("Kohl's Black Friday Sale: Up to 60% Off", "It rivals the Amazon Black Friday Sale!") == ("", "")
    # a store the title names, listed or not, is read first
    s, _ = _sale("Comfrt Black Friday Sale: Up to 70% Off + Free Shipping", source="hip2save", now=NOV22,
                 text="This rivals the Amazon Black Friday Sale!", category="Deals, Womens")
    assert (s.store, s.store_name) == ("", "Comfrt")


def test_nov22_what_a_store_named_by_the_posts_words_sells():
    from slomp.sales import sale_name
    # Once named, run 164's posts were filed by their store's own name: "Barefoot" is a wine and "Degree" a deodorant.
    s, _ = _sale("Up to 70% Off Barefoot Dreams Throws, Clothes, Gift Sets & More", source="hip2save", now=NOV22,
                 text="Today, November 20th only, click over to BarefootDreams.com for your last chance to score hot "
                      "deals on throws. Shipping is free on orders of $50.")
    assert (s.store_name, s.name, s.industries) == ("Barefoot Dreams", "Throws, Clothes, Gift Sets & More", ["fashion", "home"])
    # ... and "Today ONLY:" before an offer is no sale's name
    s, _ = _sale("Today ONLY: Up to 80% Off 32 Degrees Clothes + Free Shipping", source="hip2save", now=NOV22,
                 text="Today, October 25th only, hurry over to 32 Degrees where they are offering free shipping.")
    assert (s.store_name, s.name, s.industries, s.conditions) == ("32 Degrees", "Clothes", ["fashion"], ["today only"])
    assert sale_name("Last Chance: Up to 50% Off Toys", None, "") == "Toys"
    assert sale_name("Black Friday: Up to 50% Off Toys", None, "") == "Black Friday"          # a day is a sale's name
    # the name still says what the store sells when nothing else does
    s, _ = _sale("Up to 60% Off at Mattress Firm + Free Shipping", source="hip2save", now=NOV22,
                 links=["https://www.mattressfirm.com/sale"])
    assert (s.store_name, s.industries) == ("Mattress Firm", ["home"])
    # a title that names no goods: the department the source files the post under; a headline about the deal site's
    # own post gives the sale no name
    s, _ = _sale("Corkcicle Gave Hip2Save Readers an EXCLUSIVE 30% OFF Code!", source="hip2save", now=NOV22,
                 text="Cheers to an awesome Corkcicle deal! Through November 30th only, hurry over Corkcicle where you "
                      "can save 30% off.", category="Deals, Gift Ideas, Home Deals & Tips, Sponsored Posts")
    assert (s.store_name, s.name, s.offer, s.industries, s.industry_rule) == \
        ("Corkcicle", "Sale", "30% off", ["home"], "category department:home")
    # kinds of goods these titles named that no rule knew
    for words, inds in (("Clothes", ["fashion"]), ("Kids Clothes", ["fashion"]), ("Loungewear", ["fashion"]),
                        ("Knitwear & Rainwear", ["fashion"]), ("Sherpa Throws", ["home"]),
                        ("Dog Clothes", ["pets"]), ("Doll Clothes", ["toys"]), ("Clothes Dryer", ["home"]),
                        ("Clothes Hangers", []), ("Clothespins", []), ("Swear Jar", []), ("Cookware Set", ["home"]),
                        ("Longwear Lipstick", ["beauty"]), ("Streetwear & Athleisure", ["fashion"]),
                        ("Best Buy Throws In a Free Gift", [])):
        assert ind.from_text(words).industries == inds, words


def test_nov22_the_store_check_reads_the_wordings_the_sale_reader_does():
    import asyncio
    from types import SimpleNamespace

    from slomp.verify import sales_checks as sc
    from slomp.verify.checks import FAIL, PASS

    def checked(store, store_name, title, body):
        page = f'<html><body><article><div class="entry-content"><p>{body}</p></div></article></body></html>'

        async def get(url, **_):
            return SimpleNamespace(status=200, text=page, final_url=url)
        sale = SimpleNamespace(source_url="https://hip2save.com/x/", store=store, store_name=store_name, title=title)
        return asyncio.run(sc.sale_store(SimpleNamespace(get=get), sale))[0]
    assert checked("", "Barefoot Dreams", "Up to 70% Off Barefoot Dreams Throws",
                   "Today only, click over to BarefootDreams.com for your last chance.") == PASS
    assert checked("", "Corkcicle", "Sip in Style With 30% Off Corkcicle",
                   "Through November 30th only, hurry over Corkcicle where you can save 30%.") == PASS
    assert checked("lululemon", "lululemon", "lululelmon Black Friday Sale + Free Shipping",
                   "You don't want to miss the prices during the Lululemon Black Friday Sale!") == PASS
    assert checked("", "Barefoot Dreams", "Up to 70% Off Throws", "Save on throws and robes today.") == FAIL


NOV24 = datetime(2026, 11, 24, 15, tzinfo=timezone.utc)


def test_nov24_the_build_log_says_how_each_store_was_decided():
    # Run 169's totals moved and its log could not say why: it named neither the stores of its sales nor how many
    # posts it had read (the feeds' part of this is tested with the feeds).
    import asyncio

    from slomp.sales import StoreSales
    from slomp.site import named_store_lines

    class Feeds:
        async def read(self, plan):
            def post(source, n, title, text="", **more):
                return Post(source=source, id=f"{source}:{n}", url="u", title=title, text=text, posted_at=NOV24, **more)
            return [post("dealnews", 1, "Kohl's Black Friday Sale: Up to 60% off + free shipping w/ $49", seller="Kohl's",
                         deal_type="sale", category="Clothing"),
                    post("dealnews", 2, "Wilson Fall Sale: Up to 50% off + free shipping w/ $75", seller="Wilson",
                         deal_type="sale", category="Sports Fitness"),
                    post("hip2save", 3, "Up to 70% Off Barefoot Dreams Throws, Clothes, Gift Sets & More",
                         "Today only, click over to BarefootDreams.com for your last chance. Shipping is free on $50.",
                         category="Deals, Home Deals & Tips"),
                    post("hip2save", 4, "*HOT* Up to 90% Off Otterbox Phone Cases | Styles from $3.99 Shipped",
                         "Through November 30th, hustle over to Woot.com where they are offering deals on phone cases.",
                         category="Deals, Mens")], ""
    res = asyncio.run(StoreSales(Feeds(), None).run(NOV24, check=False))
    assert named_store_lines(res.sales) == [
        "store sales: stores on Slomp's list were decided by: the post: … 1, the source's store field 1",
        "store sales: 2 sales at 2 stores Slomp keeps no entry for, decided by: the title names it and the post names "
        "its website 1, dealnews' retailer field 1",
        "  Barefoot Dreams: 'Up to 70% Off Barefoot Dreams Throws, Clothes, Gift Sets & More' (Hip2Save; the title names "
        "it (Barefoot Dreams) and the post names its website (BarefootDreams.com); fashion, home)"]
    assert named_store_lines([]) == []


def test_nov24_a_posts_dates_are_checked_before_its_store():
    # Run 169 printed eight posts without a store and five were months old ("Today, October 25th only"): the list
    # is for posts that would otherwise be shown.
    from collections import Counter

    from slomp.sales import StoreSales

    def left_out(text, posted):
        why = Counter()
        p = Post(source="hip2save", id="hip2save:1", url="https://hip2save.com/x/", posted_at=posted, text=text,
                 title="Up to 70% Off Zyntrix Hoodies + Free Shipping")
        assert StoreSales(None, None).sale(p, NOV24, why) is None
        return dict(why)
    october = datetime(2026, 10, 25, 15, tzinfo=timezone.utc)
    assert left_out("Today, October 25th only, save on hoodies.", october) == {"sale: ended": 1}
    assert left_out("Save on hoodies while they last.", october) == {"sale: no end date and posted over 7 days ago": 1}
    assert left_out("Save on hoodies while they last.", datetime(2026, 9, 1, tzinfo=timezone.utc)) == \
        {"sale: posted over 30 days ago": 1}
    assert left_out("Save on hoodies while they last.", NOV24) == {"sale: store not identified": 1}


def test_nov24_four_more_ways_a_post_names_its_store():
    # runs 169 to 171: the posts still without a store, each with how it begins
    # a sale the title names for its store, and the post's words send the reader there
    assert _named("Our Place Black Friday Sale Gets Even Better with an EXTRA Promo Code!",
                  "Looking to upgrade your kitchen? Through November 30th, head to Our Place to score deals.") == \
        ("Our Place", "the title names it (Our Place sale) and the post says 'head to Our Place'")
    # the website of the title's name, written out in the post
    assert _named("Over 55% Off OOFOS Sandals & Shoes + Free Shipping",
                  "Through August 31st, browse OOFOS.com and score up to 58% off select styles.") == \
        ("OOFOS", "the title names it (OOFOS) and the post names its website (OOFOS.com)")
    assert _named("Up to 55% Off Novilla Mattresses? Now That’s Dreamy!",
                  "For a limited time, Novilla.com is offering up to 40% off select mattresses.")[0] == "Novilla"
    assert _named("Up to 60% Off Blinds + Free Shipping", "Shop Blinds.com where shipping is free.")[0] == "Blinds.com"
    # ... or its address, as Slickdeals' posts write them into their text
    assert _named("Up to 50% Off Zyntrix Hoodies", "See https://www.zyntrix.com/collections/sale for the whole sale.") == \
        ("Zyntrix", "the title names it (Zyntrix) and the post links to www.zyntrix.com")
    # a small word or an abbreviation inside a name
    assert _named("Life in Lilac Black Friday Sale: Up to 50% Off EVERYTHING + Chance to Win a NYC Trip!",
                  "Life in Lilac is a favorite of ours. Head over to Life in Lilac where everything is on sale.") == \
        ("Life in Lilac", "the title names it (Life in Lilac sale) and the post says 'Head over to Life in Lilac'")
    assert _named("Last Day to Score Up to 55% Off Dr. Martens Boots & Shoes",
                  "Head over to Dr. Martens where boots are up to 55% off.") == \
        ("Dr. Martens", "the title names it (Dr. Martens) and the post says 'Head over to Dr. Martens'")
    assert _named("Up to 50% Off House of Harlow Dresses", links=["https://houseofharlow.com/sale"]) == \
        ("House of Harlow", "the title names it (House of Harlow) and the post links to houseofharlow.com")
    # a code, or "sitewide", shows a sale is online as shipping does, where the title says whose sale it is
    assert _named("Ruggable’s Pre-Black Friday Sale = Up to 40% Off Our Favorite Washable Rugs!",
                  "This Ruggable Rug coupon doesn't come around often. Use promo code HIP15 to save.") == \
        ("Ruggable", "the title names it (Ruggable’s sale) and the post gives a code")
    assert _named("Zyntrix Black Friday Sale: 40% Off Sitewide") == \
        ("Zyntrix", "the title names it (Zyntrix sale) and the post says it is sitewide")
    assert _named("These Luxury Blankets Are Worth the Hype! Take 50% OFF With Our Code",
                  "Hop on over to Minky Couture where you can save 50%.") == \
        ("Minky Couture", "the post says 'Hop on over to Minky Couture' and gives a code")
    # a post of round 5 that had no store until now
    s, _ = _sale("PUMA's Stock Up sale slashes extra 40% off: Shoes, bags, hoodies, jackets, more from $8 (Up to 69% off)",
                 source="9to5toys", now=NOV24,
                 text="If you have 4+ items, you'll get 40% off the final price. Just apply code STOCKUP during checkout.")
    assert (s.store_name, s.name, s.industries) == ("PUMA", "Stock Up sale", ["fashion"])
    assert s.raw["store_how"] == "the title names it (PUMA’s sale) and the post gives a code"
    # Not with nothing that says where or that the sale is online; not a site of another name, or goods; and a bare
    # "Name Sale" takes more than a code.
    for title, text in (("Life in Lilac Black Friday Sale: Up to 50% Off EVERYTHING", "Life in Lilac is a favorite of ours."),
                        ("Last Day to Score Up to 55% Off Dr. Martens Boots & Shoes", "Lace up for the latest deal on Dr. Martens boots."),
                        ("Ruggable’s Pre-Black Friday Sale = Up to 40% Off Our Favorite Washable Rugs!", "This rug coupon is rare."),
                        ("Up to 50% Off Zyntrix Hoodies", "See https://www.amazon.com/zyntrix for the whole sale."),
                        ("Up to 50% Off Zyntrix Hoodies", "Browse ZyntrixOutletStore.com for more."),
                        ("Up to 50% Off Pots and Pans + Free Shipping", "Head over to Pots and Pans where shipping is free."),
                        ("Zyntrix Sale: 40% Off", "Use code HIP20 at checkout.")):
        assert _named(title, text) == ("", ""), (title, text)


def test_nov24_a_sales_own_name_is_not_a_store():
    # The first words of a title that names a sale and no store. They were read as stores ("Buy", "Stock", "Pink")
    # whenever the post shipped; found by probing before a code was let stand in for shipping.
    for title in ("Buy More, Save More Sale: Up to 25% Off + Free Shipping", "Stock Up Sale: 50% off + free shipping",
                  "Spend & Save Event: $20 off $100 + free shipping", "Bundle & Save Event: Up to 50% Off + Free Shipping",
                  "Stock Up & Save Event: 40% off + free shipping", "Fill a Bag Sale: 30% Off + Free Shipping",
                  "Pink Friday Sale: Up to 50% Off + Free Shipping", "Green Monday Sale: Up to 50% Off + Free Shipping",
                  "Travel Tuesday Sale: Up to 50% Off + Free Shipping", "Christmas in July Sale: Up to 50% Off + Free Shipping",
                  "Stock Up Sale: 50% off with promo code SAVE50", "Buy More Save More Event: Up to 25% Off Sitewide"):
        assert _named(title) == ("", ""), title
    # a store's name before the same words is one
    assert _named("PUMA's Stock Up sale: Up to 50% off + free shipping")[0] == "PUMA"
    assert _named("Wilson Fall Sale: Up to 50% off + free shipping w/ $75")[0] == "Wilson"
    assert _named("Wilson Up to 50% Off Sale + Free Shipping")[0] == "Wilson"
    assert _named("Made by Mary Black Friday Sale: 40% Off + Free Shipping")[0] == "Made by Mary"
    assert _named("Barnes & Noble Offer: The Criterion Collection Blu-rays 50% Off + Free S&H", source="slickdeals")[0] == \
        "Barnes & Noble"


def test_nov24_a_sales_name_is_the_sale_not_the_headline():
    from slomp.sales import sale_name
    from slomp.stores_online import by_key
    k = by_key()
    for title, store, name, sale in (
            # the writer's comment before or after the sale is no part of its name
            ("Up to 55% Off Novilla Mattresses? Now That’s Dreamy!", None, "Novilla", "Mattresses"),
            ("Wow! Up to 70% Off Comfrt Hoodies! Today Only!", None, "Comfrt", "Hoodies"),
            ("Hurry! Up to 60% Off Zyntrix Boots & Shoes", None, "Zyntrix", "Boots & Shoes"),
            # a headline that goes on after the sale it names
            ("Our Place Black Friday Sale Gets Even Better with an EXTRA Promo Code!", None, "Our Place", "Black Friday Sale"),
            ("PUMA's Stock Up sale slashes extra 40% off: Shoes, bags, hoodies, jackets, more from $8 (Up to 69% off)",
             None, "PUMA", "Stock Up sale"),
            ("Woot’s latest monitor sale takes up to 51% off Samsung, Alienware, more with deals from just $68",
             k["woot"], "Woot", "latest monitor sale"),
            # what goes on stays when it says what is on sale, or which wave of the sale this is
            ("Target Black Friday Deals on Toys: Up to 50% off", k["target"], "Target", "Black Friday Deals on Toys"),
            ("Kohl's Black Friday Sale Preview: Up to 60% off", k["kohls"], "Kohl's", "Black Friday Sale Preview"),
            ("Zyntrix Sale on Boots Up to 50% Off", None, "Zyntrix", "Sale on Boots"),
            # and a second sentence that states the sale or its goods is read as before
            ("Wayfair's massive 2026 Way Day sale now live! Thousands of deals up to 80% off", k["wayfair"], "Wayfair",
             "massive 2026 Way Day sale"),
            ("Crocs Classic Clogs from $12.49?! Don't Miss This EXTRA 50% Off Sale!", k["crocs"], "Crocs", "Classic Clogs")):
        assert sale_name(title, store, name) == sale, title


def test_nov24_what_the_newly_named_posts_become():
    home = "Black Friday, Deals, Gift Ideas, Home Deals & Tips"
    s, _ = _sale("Our Place Black Friday Sale Gets Even Better with an EXTRA Promo Code!", source="hip2save", now=NOV24,
                 text="Looking to upgrade your kitchen? Through November 30th, head to Our Place to score up to 45% off "
                      "sitewide.", category=home)
    assert (s.store_name, s.name, s.offer, s.industries) == ("Our Place", "Black Friday Sale", "Up to 45% off", ["home"])
    s, _ = _sale("Life in Lilac Black Friday Sale: Up to 50% Off EVERYTHING + Chance to Win a NYC Trip!", source="hip2save",
                 now=NOV24, text="Head over to Life in Lilac where everything is on sale.", category=home)
    assert (s.store_name, s.name, s.offer, s.industries) == ("Life in Lilac", "Black Friday Sale", "Up to 50% off", ["home"])
    s, _ = _sale("Up to 55% Off Novilla Mattresses? Now That’s Dreamy!", source="hip2save", now=NOV24,
                 text="For a limited time, Novilla.com is offering up to 40% off select mattresses.",
                 category="Deals, Home Deals & Tips, Sponsored Posts")
    assert (s.store_name, s.name, s.offer, s.industries) == ("Novilla", "Mattresses", "Up to 55% off", ["home"])
    s, _ = _sale("Last Day to Score Up to 55% Off Dr. Martens Boots & Shoes", source="hip2save", now=NOV24,
                 text="Head over to Dr. Martens where boots are up to 55% off.", category="Deals, Kids, Mens, Shoes")
    assert (s.store_name, s.name, s.industries) == ("Dr. Martens", "Boots & Shoes", ["fashion"])
    s, _ = _sale("Ruggable’s Pre-Black Friday Sale = Up to 40% Off Our Favorite Washable Rugs!", source="hip2save", now=NOV24,
                 text="This Ruggable Rug coupon doesn't come around often. Use promo code HIP15 to save.",
                 category="Deals, Home Deals & Tips, Product Reviews, Sponsored Posts")
    assert (s.store_name, s.name, s.offer, s.industries) == ("Ruggable", "Pre-Black Friday Sale", "Up to 40% off", ["home"])


# --- Dec 21, 2026: Target's $89.99 Beats Solo 4 never reached Slomp --------------------------------------------------
# Best Buy's weekly ad had it at $99.99; Target had it at $89.99 from Dec 15. Target has no weekly ad on Flipp, and
# DealCatcher's feed, the one source that posted it, holds its 50 newest posts (about six hours, nearly all Amazon): the
# post was gone from it within hours, and a post older than 72 hours is dropped anyway. DealCatcher's page for Target
# still listed it, so Slomp reads the big retailers' pages there (feeds.DEALCATCHER_STORES).
DEC21 = datetime(2026, 12, 21, 9, tzinfo=timezone.utc)


def _dc_page(deals, coupons=("40% Off Pajamas",)):
    """A DealCatcher store page as served: a schema.org catalog of the store's offers, and a card per deal."""
    items = [{"@type": "ListItem", "position": n + 1, "item": {"@type": "Offer", "name": c}} for n, c in enumerate(coupons)]
    cards = []
    for d in deals:
        offer = {"@type": "Offer", "url": f"https://www.dealcatcher.com/coupons/target?offer={d['id']}",
                 "validFrom": d["posted"], "availability": f"https://schema.org/{d.get('stock', 'InStock')}",
                 "seller": {"@type": "Organization", "name": d.get("store", "Target")}, "price": d["price"],
                 "priceCurrency": "USD", **({"priceValidUntil": d["ends"]} if d.get("ends") else {})}
        items.append({"@type": "ListItem", "position": len(items) + 1, "item": {
            "@type": "Product", "@id": f"https://www.dealcatcher.com/coupons/target#product-{d['id']}", "name": d["name"],
            "description": d.get("text", "No special codes or coupons are required."), "category": d["category"],
            "image": f"https://images.dealcatcher.com/offers/{d['id']}.png", "offers": offer}})
        cls = "relative flex flex-col bg-white" + (" expired" if d.get("expired") else "")
        cards.append(f'<article class="{cls}" id="deal-{d["id"]}"><div><h3 class="text-gray-900" tabindex="0">'
                     f'<a href="/deals/electronics/audio-video/{d["slug"]}-{d["id"]}" class="">{d["name"]}</a></h3>'
                     f'<span class="text-slate-900"><!--[--><span><sup>$</sup>89<sup>99</sup></span><!--]--></span>'
                     f'<!--[--><span class="text-gray-600 line-through text-sm font-normal"><!--[-->${d["was"]:,.2f}<!--]-->'
                     f'</span><span>55% off </span><!--]--></div></article>')
    graph = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "name": "dealcatcher"},
        {"@type": "OfferCatalog", "name": "Target Coupons, Promo Codes & Deals", "itemListElement": items}]}
    return (f'<html><head><script type="application/ld+json" id="schema-org-graph" data-hid="schema-org-graph">'
            f'{json.dumps(graph)}</script></head><body>{"".join(cards)}</body></html>').encode()


BEATS = {"id": 507527, "slug": "beats-solo-bluetooth-wireless-on-ear-headphones",
         "name": "Beats Solo 4 Bluetooth Wireless On-Ear Headphones", "price": 89.99, "was": 199.99,
         "posted": "2026-12-15T13:28:20.829938+00:00", "category": "Headphones & Audio"}


def test_dec21_dealcatcher_store_page_gives_each_deal_with_its_post_and_regular_price():
    page = _dc_page([BEATS,
                     {**BEATS, "id": 496959, "slug": "gold-bond-plumping-collagen-body-face-oz", "price": 4.99, "was": 11.99,
                      "name": "Gold Bond Plumping Collagen Body & Face Serum, 8 oz", "category": "Makeup & Skincare",
                      "posted": "2026-12-07T16:45:08+00:00", "ends": "2026-12-22T04:59:00"},
                     {**BEATS, "id": 1, "slug": "gone", "name": "Sold Out Speaker", "stock": "OutOfStock"},
                     {**BEATS, "id": 2, "slug": "old", "name": "Expired Speaker", "expired": True}])
    posts = parse_dealcatcher_store(page, "dealcatcher target", [])
    assert [p.title for p in posts] == ["Beats Solo 4 Bluetooth Wireless On-Ear Headphones",
                                        "Gold Bond Plumping Collagen Body & Face Serum, 8 oz"]   # no coupon, none gone
    b, g = posts
    # the same id and link as the feed's post, so the two merge
    assert b.id == "dealcatcher:beats-solo-bluetooth-wireless-on-ear-headphones-507527"
    assert b.url == "https://www.dealcatcher.com/deals/electronics/audio-video/beats-solo-bluetooth-wireless-on-ear-headphones-507527"
    assert (b.price, b.reference, b.seller, b.category, b.listed) == (89.99, 199.99, "Target", "Headphones & Audio", True)
    assert b.posted_at == datetime(2026, 12, 15, 13, 28, 20, 829938, tzinfo=timezone.utc) and not b.expires_stated
    assert g.expires_stated and g.expires_at == datetime(2026, 12, 22, 4, 59, tzinfo=timezone.utc)   # UTC: Dec 21 Eastern


def test_dec21_a_deal_the_store_page_lists_is_shown_for_a_week_after_it_was_posted():
    beats = parse_dealcatcher_store(_dc_page([BEATS]), "dealcatcher target", [])[0]
    res = OnlineResult(["tech"])
    d = OnlineDeals(None, None)._deal(beats, DEC21, res)                        # posted 5.8 days before
    assert (d.price, d.pct, d.basis, d.seller, d.industries) == (89.99, 55.0, "store_regular", "Target", ["tech"])
    assert d.raw["listed"]
    feed_post = Post(**{**beats.__dict__, "listed": False})                        # the same post from the feed alone
    assert OnlineDeals(None, None)._deal(feed_post, DEC21, res) is None and res.excluded["older than 72 hours"] == 1
    assert OnlineDeals(None, None)._deal(beats, DEC21 + timedelta(days=2), res) is None      # over a week
    assert res.excluded["on the store's page, posted over 7 days ago"] == 1
    beats.expires_at, beats.expires_stated = DEC21 + timedelta(days=5), True                  # a stated end still holds
    assert OnlineDeals(None, None)._deal(beats, DEC21 + timedelta(days=2), res) is not None


def test_dec21_the_feeds_post_takes_what_the_store_page_says_about_it():
    rss = ("<rss><channel><item><title>Target - Beats Solo 4 Bluetooth Wireless On-Ear Headphones $89.99</title>"
           "<link>https://www.dealcatcher.com/deals/electronics/audio-video/beats-solo-bluetooth-wireless-on-ear-headphones-507527</link>"
           "<pubDate>Tue, 15 Dec 2026 13:28:20 +0000</pubDate><description>Get these while supplies last.</description>"
           "</item></channel></rss>").encode()

    class Feeds:
        async def read(self, p):
            if p.name == "dealcatcher":
                return parse_dealcatcher(rss, p.name, []), ""
            if p.name == "dealcatcher target":
                return parse_dealcatcher_store(_dc_page([BEATS]), p.name, []), ""
            return [], ""
    res = asyncio.run(OnlineDeals(Feeds(), None).run(["tech"], now=DEC21, compare=False))
    (d,) = res.deals["tech"]
    assert (d.title, d.price, d.reference_price, d.category, d.raw["feeds"]) == (
        "Beats Solo 4 Bluetooth Wireless On-Ear Headphones", 89.99, 199.99, "Headphones & Audio",
        ["dealcatcher", "dealcatcher target"])


def test_dec21_dealcatchers_own_categories_decide_the_industry():
    def industries(title, category):
        return classify_post(Post(source="dealcatcher", id="dealcatcher:x", url="", title=title, text="",
                                  category=category, listed=True), learn=False).industries
    assert industries("Bosch 18V Brushless Screw Gun Kit with 4Ah Battery and Charger", "Tools & Home") == ["home"]
    assert industries("Disney Mickey Mouse 2-Slice Toaster (DCM-21BK)", "Kitchen & Appliances") == ["home"]
    assert industries("Gillette Fusion5 Men's Shaving Razor Set with Blades", "Men's Care") == ["beauty"]  # not apparel
    assert industries("Zebra 26-Pack Creative Travel Artist Markers", "Toys & Hobbies") == ["toys"]
    assert industries("Apple Watch Series 11 GPS 46mm", "Wearable Technology") == ["tech"]


def test_dec21_the_big_retailers_store_pages_are_read_and_a_changed_page_is_an_error_not_a_crash():
    pages = {(p.name, p.url) for p in plan(["tech"]) if p.source == "dealcatcher-page"}
    assert ("dealcatcher target", "https://www.dealcatcher.com/coupons/target") in pages and len(pages) == 8

    class Http:
        async def get(self, url, ttl_s=0, **kw):
            assert kw.get("html")                                                 # a web page: bot checks count
            return SimpleNamespace(status=200, body=b"<html><body>a new layout</body></html>")
    posts, err = asyncio.run(DealFeeds(Http()).read(FeedPlan("dealcatcher-page", "dealcatcher target",
                                                             "https://www.dealcatcher.com/coupons/target", [])))
    assert posts == [] and err == "unreadable feed (no deal catalog on the page)"


def test_dec21_the_verifier_allows_a_listed_deal_its_week():
    d = OnlineDeals(None, None)._deal(parse_dealcatcher_store(_dc_page([BEATS]), "dealcatcher target", [])[0], DEC21,
                                      OnlineResult(["tech"]))
    assert not [i for i in checks.online_ranking(d, [d], DEC21)[1]["issues"] if "older" in i]
    assert "post older than 168 hours with no future end date" in \
        checks.online_ranking(d, [d], DEC21 + timedelta(days=2))[1]["issues"]


# --- Dec 27, 2026: Slickdeals' frontpage, from its own Bluesky account ------------------------------------------------
# Slickdeals' robots.txt keeps programs away from its own feeds (Dec 14), and it posts the same frontpage deals to its
# Bluesky account, whose API Bluesky's robots.txt allows. 4 of the account's last 100 posts matched an online deal Slomp
# had published. The post gives the deal and its thread; the thread's data block gives the store and the prices.
def _bsky_feed(now):
    def post(n, text, uri, desc, hours, reason=None):
        item = {"post": {"uri": f"at://did:plc:x/app.bsky.feed.post/{n}", "author": {"handle": "slickdeals.net"},
                         "record": {"text": text, "createdAt": (now - timedelta(hours=hours)).isoformat()},
                         "embed": {"external": {"uri": uri, "title": text, "description": desc,
                                                "thumb": "https://cdn.bsky.app/img/feed_thumbnail/plain/x.jpg"}}}}
        return {**item, "reason": reason} if reason else item
    utm = "?utm_source=rss&utm_content=fp&utm_medium=RSS2&utm_source=bsky"
    return json.dumps({"feed": [
        post(1, "Lenovo IdeaPad Slim 3i Laptop: Intel N355, 15.6\" FHD, 8GB DDR5, 128GB UFS $300 + Free S&H *ad",
             "https://slickdeals.net/f/20590962-299-99-lenovo-ideapad-slim-3i" + utm,
             "Best Buy has Lenovo IdeaPad Slim 3i Laptop on sale for $299.99. Shipping is free.", 5),
        post(2, "Nike Men's Air VaporMax Plus Shoes (Black/Gold) $120 + Free S&H *ad",
             "https://slickdeals.net/f/20589297-nike-men-s-air-vapormax-plus-shoes" + utm,
             "Nike has Men's Air VaporMax Plus Shoes for $119.97.", 220),                     # nine days ago
        post(3, "someone else's post", "https://slickdeals.net/f/1-x", "", 1, reason={"$type": "repost"}),
        post(4, "Our new blog post", "https://slickdeals.net/blog/x", "", 1)]}).encode()


def _sd_thread(thread_id, store="Best Buy", final="299.99", listed="499.99", expired="No"):
    deal = {"forum": "Hot Deals", "title": "Lenovo IdeaPad Slim 3i", "store": store, "category": "Laptops|Computers",
            "categoryPaths": ["Computers > Laptops", "Computers"], "isExpiredDeal": expired, "threadId": thread_id,
            "isFrontpageDeal": True, "finalPrice": final, "listPrice": listed}
    return (f'<html><head><meta property="og:image" content="https://slickdeals.net/attachment/x.jpg"></head><body>'
            f'<script>var dataLayer={{"visitor":{{"ipAddress":"203.0.113.9","isMachine":false}},"thread":'
            f'{json.dumps(deal)}}};</script></body></html>')


def test_dec27_slickdeals_frontpage_posts_on_bluesky_are_read_as_its_deals():
    posts = parse_bluesky(_bsky_feed(DEC21), "bluesky slickdeals.net", [])
    assert [p.id for p in posts] == ["slickdeals:20590962", "slickdeals:20589297"]       # no repost, no blog post
    p = posts[0]
    assert p.url == "https://slickdeals.net/f/20590962-299-99-lenovo-ideapad-slim-3i"     # no tracking query
    assert p.title.endswith("$300 + Free S&H") and "*ad" not in p.title
    assert (p.price, p.seller, p.source) == (300.0, "Best Buy", "slickdeals")
    assert p.posted_at == DEC21 - timedelta(hours=5)


def test_dec27_a_sale_valid_one_date_only_ends_that_day():
    from slomp.sales import sale_dates
    p = Post(source="slickdeals", id="slickdeals:20572326", url="", text="",
             title="Kohl's Coupon Offer 40% Off (Valid 12/22 Only, Exclusions Apply)",
             posted_at=datetime(2026, 12, 22, 21, tzinfo=timezone.utc))
    _, ends, how = sale_dates(p, DEC21 + timedelta(days=6))
    assert (ends.month, ends.day, ends.hour, how) == (12, 22, 23, "the post says “12/22 Only”")


def test_dec27_a_slickdeals_thread_gives_the_store_category_and_prices():
    from slomp.sources.feeds import slickdeals_details
    p = parse_bluesky(_bsky_feed(DEC21), "bluesky slickdeals.net", [])[0]
    p = slickdeals_details(p, _sd_thread(20590962), DEC21)
    assert (p.seller, p.category, p.price, p.reference, p.reference_basis) == (
        "Best Buy", "Computers > Laptops", 299.99, 499.99, "list")
    assert p.image == "https://slickdeals.net/attachment/x.jpg" and "203.0.113.9" not in json.dumps(p.__dict__, default=str)
    d = OnlineDeals(None, None)._deal(p, DEC21, OnlineResult(["tech"]))
    assert (d.price, d.reference_price, d.pct, d.basis, d.basis_text, d.industries) == (
        299.99, 499.99, 40.0, "list", "List $499.99", ["tech"])
    gone = slickdeals_details(parse_bluesky(_bsky_feed(DEC21), "b", [])[0], _sd_thread(20590962, expired="Yes"), DEC21)
    res = OnlineResult(["tech"])
    assert OnlineDeals(None, None)._deal(gone, DEC21, res) is None and res.excluded["expired"] == 1
    two = slickdeals_details(parse_bluesky(_bsky_feed(DEC21), "b", [])[0], _sd_thread(20590962, store="Steam|Nintendo"), DEC21)
    assert two.seller == "Steam / Nintendo"
    other = slickdeals_details(parse_bluesky(_bsky_feed(DEC21), "b", [])[0], _sd_thread(1), DEC21)   # another thread's data
    assert (other.seller, other.reference) == ("Best Buy", None)


def test_dec27_slickdeals_categories_decide_by_their_top_category():
    def industries(category, title):
        return classify_post(Post(source="slickdeals", id="slickdeals:1", url="", title=title, text="",
                                  category=category), learn=False).industries
    assert industries("Tech & Electronics > Audio / Video > Sound Bars", "Bose Smart Ultra Soundbar") == ["tech"]
    assert industries("Health & Beauty > Protein Powder & Shakes", "12-Pk Orgain Protein Shake") == ["health"]
    assert industries("Home & Home Improvement > Home Decor > Holiday", "6' Pre-Lit Christmas Tree") == ["home"]


def test_dec27_the_feed_reads_threads_only_for_deals_recent_enough_to_show():
    now = datetime.now(timezone.utc)
    feed_url = next(p.url for p in plan(["tech"]) if p.name == "bluesky slickdeals.net")
    pages = {feed_url: _bsky_feed(now),
             "https://slickdeals.net/f/20590962-299-99-lenovo-ideapad-slim-3i": _sd_thread(20590962).encode()}
    asked = []

    class Http:
        async def get(self, url, params=None, ttl_s=0, **kw):
            asked.append(url)
            body = pages.get(url)
            return SimpleNamespace(status=200 if body else 404, body=body or b"",
                                   text=(body or b"").decode() if body else "")
    posts, err = asyncio.run(DealFeeds(Http()).read(FeedPlan("bluesky", "bluesky slickdeals.net", feed_url, [])))
    assert err == "" and [p.seller for p in posts] == ["Best Buy", "Nike"]
    assert posts[0].reference == 499.99 and posts[1].reference is None
    assert asked == [feed_url, "https://slickdeals.net/f/20590962-299-99-lenovo-ideapad-slim-3i"]   # not the 9-day-old one
