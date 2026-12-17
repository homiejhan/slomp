"""A dealnews feed is read past its first page while pages come back full and recent (slomp/sources/feeds.py)."""
import asyncio
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from types import SimpleNamespace

from slomp.sources.feeds import DealFeeds, FeedPlan


def rss(ids, age_days=1.0):
    when = format_datetime(datetime.now(timezone.utc) - timedelta(days=age_days))
    items = "".join(f"<item><title>Store Sale {i}: Up to 50% off</title><link>https://www.dealnews.com/x/{i}.html</link>"
                    f"<guid>https://www.dealnews.com/x/{i}.html</guid><pubDate>{when}</pubDate><description>d</description></item>"
                    for i in ids)
    return f'<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>{items}</channel></rss>'.encode()


class Http:
    def __init__(self, pages):
        self.pages, self.asked = pages, []

    async def get(self, url, ttl_s=0, **kw):
        self.asked.append(url)
        body = self.pages.get(url)
        return SimpleNamespace(status=200 if body is not None else 404, body=body or b"")


def read(pages, url="https://www.dealnews.com/s1/Store/?rss=1", source="dealnews"):
    http = Http(pages)
    posts, err = asyncio.run(DealFeeds(http).read(FeedPlan(source, "store", url, [])))
    return posts, err, http.asked


def test_a_full_first_page_is_followed_by_the_next_ones():
    u = "https://www.dealnews.com/s1/Store/?rss=1"
    posts, err, asked = read({u: rss(range(20)), u + "&start=20": rss(range(20, 40)), u + "&start=40": rss(range(40, 45))})
    assert (len(posts), err) == (45, "") and asked == [u, u + "&start=20", u + "&start=40"]
    # no more than two further pages, however many there are
    posts, _, asked = read({u: rss(range(20)), u + "&start=20": rss(range(20, 40)), u + "&start=40": rss(range(40, 60)),
                            u + "&start=60": rss(range(60, 80))})
    assert len(posts) == 60 and len(asked) == 3


def test_a_short_page_an_old_page_or_a_failed_one_ends_the_reading():
    u = "https://www.dealnews.com/s1/Store/?rss=1"
    assert read({u: rss(range(12))})[2] == [u]                                    # not full: nothing behind it
    assert read({u: rss(range(20), age_days=45)})[2] == [u]                       # nothing recent enough to show
    posts, err, asked = read({u: rss(range(20))})                                 # the second page fails: the first stands
    assert (len(posts), err, len(asked)) == (20, "", 2)
    posts, _, asked = read({u: rss(range(20)), u + "&start=20": rss(range(20))})  # the same posts again: stop
    assert len(posts) == 20 and len(asked) == 2


def test_hip2save_pages_by_number_and_a_site_with_no_pages_is_read_once():
    u = "https://hip2save.com/sales-deals/women/feed/"
    posts, err, asked = read({u: rss(range(100)), u + "?paged=2": rss(range(100, 200)), u + "?paged=3": rss(range(200, 230))},
                             url=u, source="hip2save")
    assert (len(posts), err) == (230, "") and asked == [u, u + "?paged=2", u + "?paged=3"]
    assert read({u: rss(range(60))}, url=u, source="hip2save")[2] == [u]          # under a page of 100: nothing behind it
    s = "https://slickdeals.net/newsearch.php?rss=1&q=sitewide"
    assert read({s: rss(range(25))}, url=s, source="slickdeals")[2] == [s]
    d = "https://www.dealnews.com/x/"                                             # not a dealnews feed address
    assert read({d: rss(range(30))}, url=d)[2] == [d]


def test_what_each_feed_gave_is_kept_for_the_build_log():
    from slomp.site import feed_lines
    u = "https://www.dealnews.com/s1/Store/?rss=1"
    feeds = DealFeeds(Http({u: rss(range(20)), u + "&start=20": rss(range(20, 40))}))       # the third page fails
    asyncio.run(feeds.read(FeedPlan("dealnews", "dealnews store A", u, [])))
    asyncio.run(feeds.read(FeedPlan("hip2save", "hip2save latest", "https://hip2save.com/feed/", [])))   # not there
    assert feeds.read_log["dealnews store A"]["pages"] == 2 and feeds.read_log["dealnews store A"]["cut"] == "HTTP 404"
    assert feed_lines(feeds) == [
        "deal feeds: 40 posts from 2 feeds: dealnews 40 from 1, Hip2Save 0 from 1; pages read past a first page: 1",
        "  not read: hip2save latest (HTTP 404)",
        "  a later page not read: dealnews store A (HTTP 404)"]
    # a reading that ends as planned (the same posts again, a short page) is not a failure
    feeds = DealFeeds(Http({u: rss(range(20)), u + "&start=20": rss(range(20))}))
    asyncio.run(feeds.read(FeedPlan("dealnews", "dealnews store A", u, [])))
    assert feed_lines(feeds) == ["deal feeds: 20 posts from 1 feeds: dealnews 20 from 1; pages read past a first page: 0"]
    assert feed_lines(None) == []


def _sd_card(tid, slug, title, store, posted, price="", was="", expired="0", promoted="0"):
    # the markup of a deal card on Slickdeals' category pages (https://slickdeals.net/deals/restaurant/, Dec 14, 2026)
    return (f'<li id="bp{tid}-DealCard" class="bp-p-blueberryDealCard bp-p-filterGrid_item bp-p-dealCard bp-c-card" '
            f'data-posted-at="{posted}" data-catalog-item="DealCard" data-label-new="0" data-label-expired="{expired}" '
            f'data-label-promoted="{promoted}" data-label-frontpage="0" data-label-popular="1" data-page="1">'
            f'<header class="js-card_header bp-c-card_header"><span class="bp-c-label">Popular</span></header>'
            f'<div class="bp-c-card_content"><span class="bp-p-dealCard_price">{price}</span>'
            + (f'<span class="bp-p-dealCard_originalPrice">{was}</span>' if was else "") +
            f'<a href="/f/{tid}-{slug}" data-sd-params="&#x7B;&quot;src&quot;&#x3A;&quot;category_page&quot;&#x7D;" '
            f'class="bp-c-card_title bp-c-link">{title}</a>'
            f'<span class="bp-c-card_subtitle">{store}</span></div>'
            f'<a href="/f/{tid}-{slug}#commentsHeader" class="bp-p-blueberryDealCard_comments bp-c-link">17</a></li>')


def test_a_slickdeals_category_page_is_read_card_by_card():
    from datetime import datetime, timezone
    from slomp.sources.feeds import parse_slickdeals_page
    page = ("<html><body><ul>" +
            _sd_card(20515230, "12-days-of-denny-s-bogo-and-other-deals", "12 Days of Denny&#39;s BOGO and other deals",
                     "Denny's", 1796996364) +
            _sd_card(20498916, "shake-shack-free-chicken-shack", "Shake Shack: Free Chicken Shack w/ $10 Purchase",
                     "Shake Shack", 1796900000, price="Free", was="$8.99") +
            _sd_card(20100000, "old-deal", "An Old Deal", "Somewhere", 1790000000, expired="1") +
            _sd_card(20100001, "an-ad", "A Paid Placement", "Advertiser", 1796990000, promoted="1") +
            "</ul></body></html>").encode()
    posts = parse_slickdeals_page(page, "slickdeals restaurant", ["dining"])
    assert [p.id for p in posts] == ["slickdeals:20515230", "slickdeals:20498916"]        # not the expired card, nor the ad
    denny = posts[0]
    assert (denny.source, denny.title, denny.seller, denny.url) == (
        "slickdeals", "12 Days of Denny's BOGO and other deals", "Denny's",
        "https://slickdeals.net/f/20515230-12-days-of-denny-s-bogo-and-other-deals")
    assert denny.posted_at == datetime.fromtimestamp(1796996364, timezone.utc) and denny.feed_industries == ["dining"]
    assert posts[1].text == "Free"


def test_robots_txt_is_checked_for_a_feed_and_for_where_a_redirect_goes(tmp_path):
    # Slickdeals' robots.txt disallows its search feeds, and its forum feeds redirect to one (Dec 14, 2026)
    import httpx
    from slomp.config import Settings
    from slomp.db import Store
    from slomp.http import Disallowed, PoliteClient
    asked = []

    def answer(request):
        asked.append(str(request.url))
        path = request.url.raw_path.decode()
        if path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /newsearch.php?*rss=*\n")
        if path.startswith("/forums/external.php"):
            return httpx.Response(301, headers={"location": "/newsearch.php?firstonly=1&rss=1&forumchoice%5B%5D=4"})
        return httpx.Response(200, text="<rss/>")

    client = PoliteClient(Store(tmp_path / "c.db"), Settings(cache_dir=tmp_path, assistant=False))
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(answer), follow_redirects=True,
                                       event_hooks={"request": [client._redirect_allowed]})

    async def get(url):
        try:
            return (await client.get(url, ttl_s=60)).status
        except Disallowed as e:
            return e.reason
    assert asyncio.run(get("https://slick.example/newsearch.php?mode=frontpage&rss=1&q=restaurant")) == "disallowed by robots.txt"
    assert asyncio.run(get("https://slick.example/forums/external.php?type=RSS2&forumids=4")) == \
        "redirected to a page robots.txt disallows"
    assert not any("newsearch" in u for u in asked)                 # neither feed was fetched
    assert asyncio.run(get("https://slick.example/deals/restaurant/")) == 200


def test_a_redirect_to_a_site_whose_robots_txt_is_unread_does_not_wait_on_itself(tmp_path):
    # Run 211 (Dec 15, 2026) hung for 2.5 hours reading shops' own sites: two requests to a shop's http:// address held
    # the host's two places in the queue, both were redirected to https://, and each redirect's robots.txt read waited
    # for a place in that same queue (http and https are one host).
    import httpx
    from slomp.config import Settings
    from slomp.db import Store
    from slomp.http import Disallowed, PoliteClient

    def answer(request):
        if request.url.path == "/robots.txt":      # the https site keeps /private out; the http one says nothing
            return httpx.Response(200, text="User-agent: *\nDisallow: /private\n" if request.url.scheme == "https" else "")
        if request.url.scheme == "http":
            return httpx.Response(301, headers={"location": str(request.url.copy_with(scheme="https"))})
        return httpx.Response(200, json={"products": []})

    client = PoliteClient(Store(tmp_path / "c.db"), Settings(cache_dir=tmp_path, assistant=False))
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(answer), follow_redirects=True,
                                       event_hooks={"request": [client._redirect_allowed]})

    async def both():
        got = await asyncio.wait_for(asyncio.gather(*(client.get(f"http://shop.example/{p}", ttl_s=60)
                                                      for p in ("products.json", "collections.json"))), timeout=10)
        try:
            await asyncio.wait_for(client.get("http://shop.example/private", ttl_s=60), timeout=10)
        except Disallowed as e:
            return [r.status for r in got], e.reason
        return [r.status for r in got], ""
    assert asyncio.run(both()) == ([200, 200], "redirected to a page robots.txt disallows")


def test_a_robots_txt_that_redirects_to_the_home_page_is_read_once(tmp_path):
    # Runs 213 and 214 (Dec 16, 2026) failed reading shops' own sites: a shop's robots.txt redirected to its home page,
    # the redirect check read that site's robots.txt to judge the redirect, whose redirect it judged by reading
    # robots.txt again, until Python's recursion limit ended the build.
    import httpx
    from slomp.config import Settings
    from slomp.db import Store
    from slomp.http import PoliteClient
    asked = []

    def answer(request):
        asked.append(request.url.path)
        if request.url.path == "/robots.txt":
            return httpx.Response(301, headers={"location": "https://shop.example/"})
        return httpx.Response(200, json={"products": []})

    client = PoliteClient(Store(tmp_path / "c.db"), Settings(cache_dir=tmp_path, assistant=False))
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(answer), follow_redirects=True,
                                       event_hooks={"request": [client._redirect_allowed]})
    r = asyncio.run(asyncio.wait_for(client.get("https://shop.example/products.json", ttl_s=60), timeout=10))
    assert r.status == 200 and asked.count("/robots.txt") == 1
