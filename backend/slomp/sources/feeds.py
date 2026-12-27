"""Online deal feeds: public RSS from deal sites, read into plain `Post` records.

  dealnews     category feeds with structured retailer, price, deal type and expiry, and editor comparisons
  Slickdeals   front page, popular, and keyword searches (community-vetted)
  Hip2Save     category feeds; titles carry "Only $X on <Store> (Reg. $Y)"
  Ben's Bargains, The Inventory, 9to5Toys, DealCatcher: general feeds, classified by keywords
  DealCatcher store pages: the deals it lists for a big retailer (Target, Walmart, ...), past what its feed holds
  Slickdeals on Bluesky: its frontpage deals, as its own account posts them; each deal's page gives store and prices

Every field is read defensively; a post without a parseable price is kept only so it can be counted as excluded.
"""
from __future__ import annotations

import asyncio
import html as htmllib
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from functools import lru_cache
from typing import Optional
from urllib.parse import parse_qs, unquote, urlsplit

from ..config import TTL
from ..geo import parse_time
from ..http import FetchError, PoliteClient
from ..reference import DATA, norm, store_from_domain
from ..terms import clean, money, post_reference, title_price

DN = "{https://www.dealnews.com/ns/rss/1.0.htm}"
CONTENT = "{http://purl.org/rss/1.0/modules/content/}encoded"
ATOM = "{http://www.w3.org/2005/Atom}"

# Which dealnews category feeds serve each industry (root categories; see data/dealnews_categories.json).
DEALNEWS_FEEDS: dict[str, list[int]] = {
    "tech": [39, 142, 191], "sports": [211], "fashion": [202], "home": [196], "beauty": [759], "health": [765],
    "grocery": [214, 637, 804], "toys": [226, 294], "baby": [224], "pets": [221], "auto": [238], "office": [182],
    "dining": [377],
}
HIP2SAVE_FEEDS: dict[str, list[str]] = {
    "grocery": ["sales-deals/groceries"], "beauty": ["sales-deals/beauty"], "baby": ["sales-deals/baby", "sales-deals/kids"],
    "toys": ["sales-deals/toys"], "fashion": ["sales-deals/mens", "sales-deals/women", "sales-deals/shoes"],
    "office": ["sales-deals/office-supplies", "sales-deals/school-supplies"], "pets": ["sales-deals/pet-food-supplies-dog-cat"],
    "health": ["health-wellness"], "home": ["home-deals-coupons-tips"],
}
# Slickdeals' robots.txt disallows its search feeds ("Disallow: /newsearch.php?*rss=*", read Dec 14, 2026), and its
# forum feeds redirect to one. Slomp read them until then, one per word for each industry's online deals, the front
# page and popular deals, "sitewide" and "storewide" for sales, and "restaurant" and the freebies forum for restaurant
# promotions. Its category pages are allowed: the same list of deal cards on each (parse_slickdeals_page), with the
# post on the thread's page (slickdeals_post_text). Restaurant promotions read them (promos.FEEDS). Online deals do
# not yet: a card gives a price and the price it is marked down from, and how that reads as a deal's basis wants a
# build that compares prices to judge (docs/VERIFICATION.md, "Austin by hand").
SLICKDEALS_PAGE = "https://slickdeals.net/deals/{}/"
GENERAL_FEEDS = {
    "bensbargains": "https://bensbargains.com/rss/",
    "theinventory": "https://theinventory.com/rss",
    "9to5toys": "https://9to5toys.com/feed/",
    "dealcatcher": "https://www.dealcatcher.com/rss",
}
# DealCatcher's feed holds its 50 newest posts: about six hours, nearly all Amazon (Dec 21, 2026). Its page for a store
# lists that store's deals for weeks, the newest and best first, so a deal at Target the feed rolled past within hours
# is still there: Target's $89.99 Beats Solo 4 (posted Dec 15, 2026) was on Target's page and in no feed Slomp read,
# and Target has no weekly ad on Flipp. The stores: the big retailers whose page lists products (Best Buy, Costco and
# Sam's Club have no page there). Only the page as served is read, its first 30 deals; the rest load in the browser.
DEALCATCHER_STORES = ("target", "walmart-store", "kohls-store", "macys-store", "lowes", "walgreens", "newegg",
                      "wayfair")
DEALCATCHER_STORE_PAGE = "https://www.dealcatcher.com/coupons/{}"
# Slickdeals posts its frontpage deals to its own Bluesky account (@slickdeals.net), about 11 a day, and Bluesky's
# robots.txt allows reading its public API ("Crawling the public parts of the API is allowed", Dec 27, 2026): the
# same list as the frontpage feed Slickdeals' own robots.txt keeps programs away from (SLICKDEALS_PAGE, above). A post
# gives the deal's title, a price and its thread on slickdeals.net; the thread's own data block gives the store,
# Slickdeals' category, the final and list prices, and whether the deal has expired (slickdeals_details). Of the
# account's last 100 posts, 4 matched an online deal Slomp had published.
BLUESKY_FEED = "https://public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed"
BLUESKY_ACCOUNTS = ("slickdeals.net",)
# A frontpage deal's thread is read while a post this old can still be shown: a store's sale with no end is shown for
# a week (sales.UNDATED_DAYS), and Kohl's 40% coupon of Dec 22, which its thread marks expired, was otherwise shown
# on Dec 27.
DETAILS_DAYS = 7
SOURCE_NAMES = {"dealnews": "dealnews", "slickdeals": "Slickdeals", "hip2save": "Hip2Save", "bensbargains": "Ben's Bargains",
                "theinventory": "The Inventory", "9to5toys": "9to5Toys", "dealcatcher": "DealCatcher"}


@dataclass
class Post:
    source: str                         # "dealnews", "slickdeals", ...
    id: str
    url: str
    title: str
    text: str                           # description as plain text
    posted_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    expires_stated: bool = False        # True when the expiry is a real stated end, not a feed placeholder
    price: Optional[float] = None       # structured price, when the feed gives one
    reference: Optional[float] = None   # a "Reg. $Y" price stated in the title
    reference_basis: str = ""           # what that price is, when not the store's regular price: "list" (a list price)
    pct_stated: Optional[float] = None  # "(40% off)" stated by the post
    seller: str = ""
    deal_type: str = ""                 # dealnews: product | deal | sale
    category: str = ""                  # the feed's own category for the post
    feeds: list[str] = field(default_factory=list)            # which feeds it came from
    feed_industries: list[str] = field(default_factory=list)  # industries implied by those feeds
    merchant_link: str = ""
    image: str = ""
    links: list[str] = field(default_factory=list)       # every link in the post body
    others: list[tuple[str, float]] = field(default_factory=list)   # other stores' prices the post itself lists
    listed: bool = False                # the store's own page on the source still lists the deal (DealCatcher's)


def _plain(fragment: str) -> str:
    return clean(htmllib.unescape(re.sub(r"<[^>]+>", " ", fragment or "")))


def _when(raw: Optional[str]) -> Optional[datetime]:
    if not raw:
        return None
    try:
        d = parsedate_to_datetime(raw)
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return parse_time(raw)


def _items(xml_bytes: bytes) -> list[ET.Element]:
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        # Some feeds carry a stray control character or an unescaped '&'.
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", xml_bytes.decode("utf-8", "replace"))
        text = re.sub(r"&(?!#?\w+;)", "&amp;", text)
        root = ET.fromstring(text.encode())
    return root.findall(".//item") or root.findall(f".//{ATOM}entry")


def _first_link(fragment: str) -> str:
    m = re.search(r'href=["\'](https?://[^"\']+)', fragment or "")
    return htmllib.unescape(m.group(1)) if m else ""


def _links(fragment: str) -> list[str]:
    return [htmllib.unescape(u) for u in re.findall(r'href=["\'](https?://[^"\']+)', fragment or "")]


def _image(*candidates: Optional[str]) -> str:
    """The first usable picture: a plain image URL, or the first <img> in an HTML fragment. Always https."""
    for c in candidates:
        c = (c or "").strip()
        if not c:
            continue
        m = re.search(r'<img[^>]+src=["\']([^"\']+)', c)
        url = htmllib.unescape(m.group(1)) if m else (c if re.match(r"(?:https?:)?//\S+$", c) else "")
        if url.startswith("//"):
            url = "https:" + url
        if url.startswith("http://"):
            url = "https://" + url[7:]
        if url.startswith("https://"):
            return url
    return ""


def _child(it: ET.Element, local: str) -> Optional[ET.Element]:
    """A child element by its tag name without the namespace (feeds disagree about namespaces)."""
    for ch in it:
        if isinstance(ch.tag, str) and ch.tag.rsplit("}", 1)[-1] == local:
            return ch
    return None


@lru_cache(maxsize=1)
def dealnews_paths() -> dict[int, str]:
    data = json.loads((DATA / "dealnews_categories.json").read_text())["categories"]
    return {int(k): v["path"] for k, v in data.items()}


def dealnews_url(cid: int) -> str:
    return f"https://www.dealnews.com/c{cid}/{dealnews_paths().get(cid, '')}/?rss=1"


PLACEHOLDER_DAYS = (7, 30, 90)       # dealnews' made-up expiries: this many days after posting


def dealnews_stated(expires: Optional[datetime], posted: Optional[datetime], raw: str = "") -> bool:
    """Is a dealnews expiry the deal's real end? Every post has one. An editor sets the real ones, usually at a round
    time (11:59 PM, midnight Pacific as 02:59 or 03:00 Eastern, 1:00 AM); the rest are a placeholder a fixed number
    of days after posting at the posting's own time, give or take the hour a clock change moves it. Of 1,127 posts
    read on Oct 6, 2026, 695 had a placeholder; only 146 of the 432 real ends were at 23:59:00, the old test."""
    if not expires:
        return False
    if not posted:
        return raw[11:19] == "23:59:00"
    d = (expires - posted).total_seconds()
    return not any(abs(d - n * 86400 - shift) < 120 for n in PLACEHOLDER_DAYS for shift in (0, 3600, -3600))


# --- per-source parsers ----------------------------------------------------------------------------------------
def parse_dealnews(xml_bytes: bytes, feed: str, industries: list[str]) -> list[Post]:
    out = []
    for it in _items(xml_bytes):
        link = clean(it.findtext("link")).split("?")[0]
        m = re.search(r"/(\d{5,})(?:\.html)?$", link)
        exp_raw = clean(it.findtext(DN + "expires"))
        exp = parse_time(exp_raw)
        posted = _when(it.findtext("pubDate"))
        out.append(Post(
            source="dealnews", id=f"dealnews:{m.group(1) if m else link}", url=link, title=clean(it.findtext("title")),
            text=_plain(it.findtext("description")), posted_at=posted,
            expires_at=exp, expires_stated=dealnews_stated(exp, posted, exp_raw),
            price=money(it.findtext(DN + "price")), seller=clean(it.findtext(DN + "retailer")),
            deal_type=clean(it.findtext(DN + "dealType")).lower(), category=clean(it.findtext(DN + "category")),
            feeds=[feed], feed_industries=list(industries),
            image=_image(it.find("{http://search.yahoo.com/mrss/}content").get("url", "")
                         if it.find("{http://search.yahoo.com/mrss/}content") is not None else "",
                         it.findtext("description"))))
    return out


def parse_slickdeals(xml_bytes: bytes, feed: str, industries: list[str]) -> list[Post]:
    out = []
    for it in _items(xml_bytes):
        link = clean(it.findtext("link")).split("?")[0]
        m = re.search(r"/f/(\d+)", link)
        content = it.findtext(CONTENT) or ""
        text = _plain(content) or _plain(it.findtext("description"))
        click = _first_link(content)
        text = re.sub(r"^Thumb Score: [+-]?\d+\s*", "", text)
        title = clean(it.findtext("title"))
        seller = slickdeals_store(text, title)
        stores = [(store_from_domain(d), money(p)) for d, p in _SD_STORE_PRICE.findall(text)]
        others = [(st, pr) for st, pr in dict(stores).items() if pr and st and st.lower() != seller.lower()]
        out.append(Post(source="slickdeals", id=f"slickdeals:{m.group(1) if m else link}", url=link, title=title,
                        text=text, posted_at=_when(it.findtext("pubDate")), seller=seller,
                        feeds=[feed], feed_industries=list(industries), merchant_link=click, links=_links(content),
                        others=others, image=_image(content, it.findtext("description"))))
    return out


_SD_CARD = re.compile(r'<li\b[^>]*\bclass="[^"]*\bbp-p-dealCard\b[^"]*"[^>]*>.*?</li>', re.S)
_SD_CARD_TITLE = re.compile(r'<a href="(/f/(\d+)[^"#?]*)"[^>]*\bclass="[^"]*\bbp-c-card_title\b[^"]*"[^>]*>(.*?)</a>', re.S)


def _sd_part(card: str, cls: str) -> str:
    m = re.search(r'\bclass="[^"]*\b' + cls + r'\b[^"]*"[^>]*>(.*?)</(?:a|span|div|p|h\d)>', card, re.S)
    return clean(htmllib.unescape(re.sub(r"<[^>]+>", " ", m.group(1)))) if m else ""


def parse_slickdeals_page(body: bytes, feed: str, industries: list[str]) -> list[Post]:
    """The deals on one of Slickdeals' category pages ("https://slickdeals.net/deals/restaurant/"), a post per card:
    its title and thread, the store (the card's subtitle: "Dominos Pizza"), the price, and when it was posted. A card
    Slickdeals marks expired, or promoted (an ad), is left out. The page is Slomp's way to Slickdeals since its
    robots.txt disallowed the search feeds (SLICKDEALS_PAGE)."""
    out = []
    for card in _SD_CARD.findall(body.decode("utf-8", "replace")):
        attrs = dict(re.findall(r'(data-[\w-]+)="([^"]*)"', card[:card.find(">")]))
        if attrs.get("data-label-expired") == "1" or attrs.get("data-label-promoted") == "1":
            continue
        m = _SD_CARD_TITLE.search(card)
        stamp = attrs.get("data-posted-at", "")
        if not m or not stamp.isdigit():
            continue
        title = clean(htmllib.unescape(re.sub(r"<[^>]+>", " ", m.group(3))))
        price = _sd_part(card, "bp-p-dealCard_price")
        out.append(Post(source="slickdeals", id=f"slickdeals:{m.group(2)}", url=f"https://slickdeals.net{m.group(1)}",
                        title=title, text=price,
                        posted_at=datetime.fromtimestamp(int(stamp), timezone.utc), seller=_sd_part(card, "bp-c-card_subtitle"),
                        feeds=[feed], feed_industries=list(industries)))
    return out


_SD_POST = re.compile(r'<div[^>]*\bclass="[^"]*\bdealDetailsRawHtml\b[^"]*"[^>]*>(.*?)</div>\s*</div>', re.S)


async def slickdeals_post_text(http: PoliteClient, url: str) -> str:
    """The post of a Slickdeals thread, which a category page's card leaves out: the deal's terms and dates ("valid
    1x/Week through December 31, 2026 at participating locations only"). "" when the page can't be read."""
    try:
        r = await http.get(url, ttl_s=TTL["page"], html=True)
    except FetchError:
        return ""
    m = _SD_POST.search(r.text) if r.status == 200 else None
    return clean(htmllib.unescape(re.sub(r"<[^>]+>", " ", m.group(1)))) if m else ""


# "Target [ target.com ] has 799-Piece LEGO ... on sale for $51.99": one store's price in a multi-store post
_SD_STORE_PRICE = re.compile(r"\[\s*((?:[a-z0-9-]+\.)+[a-z]{2,})\s*\] has [^$]{3,220}?\bfor \*?\$\s?(\d[\d,]*(?:\.\d\d)?)")


ADDRESS = re.compile(r"(?:[a-z0-9-]+\.)+[a-z]{2,}", re.I)          # a store given as its web address: "disneyplus.com"


def seller_key(name: str) -> str:
    """One seller under its spellings: "Disney+", "Disney Plus" and "disneyplus.com" are the same letters."""
    n = clean(name).lower()
    if ADDRESS.fullmatch(n):
        n = n.removeprefix("www.").rsplit(".", 1)[0]
    return norm(n.replace("+", " plus "))


_NAME_RUN = r"((?:[A-Z0-9][\w&'’.!+\-]*\s+){1,4})"
_SELLS = r"(?:has|offers|is offering|is selling)\b"


def written_name(text: str, address: str) -> str:
    """The name a post writes for the store whose web address it gives: the words just before the address in
    brackets ("32 Degrees [32degrees.com] has ...", "Disney Plus [ disneyplus.com ] is offering ..."), or the words
    that open a sentence saying it sells the thing ("Disney Plus is offering ..."). Only words that spell the
    address count, so a product's name beside a link to it is not taken for the store. "" when there is none."""
    label = seller_key(address)
    if len(label) < 3:
        return ""
    for rx in (_NAME_RUN + r"\[\s*" + re.escape(address) + r"\s*\]", r"(?:^|[.!]\s+)" + _NAME_RUN + _SELLS):
        for m in re.finditer(rx, text):
            words, loose = m.group(1).split(), ""
            for i in range(len(words) - 1, -1, -1):             # the fewest words that spell it
                name = " ".join(words[i:])
                key = seller_key(name)
                if ADDRESS.fullmatch(name) or len(key) < 3:
                    continue
                if key == label:
                    return name
                if not loose and (key.startswith(label) or label.startswith(key) or (len(label) >= 4 and label in key)):
                    loose = name                                # "PlayStation Store" for playstation.com, "Steam" for steampowered.com
            if loose:
                return loose
    return ""


def slickdeals_store(text: str, title: str) -> str:
    """The store a Slickdeals post is for, strongest evidence first: '[amazon.com]', 'via Amazon', 'Amazon has',
    a product URL in the text, 'at Amazon' in the title."""
    dm = re.search(r"\[\s*((?:[a-z0-9-]+\.)+[a-z]{2,})\s*\]", text)
    if dm:
        return store_from_domain(dm.group(1))
    vm = re.search(r"\bvia ([A-Z][\w&'.!\- ]{1,30}?)(?: \[| has| offers| is\b|[.,])", text)
    if vm:
        return vm.group(1).strip()
    hm = re.search(r"(?:^|[.!] )([A-Z][\w&'.!\-]*(?: [A-Z][\w&'.!\-]*){0,3}) (?:has|offers|is offering|is selling)\b", text)
    if hm:
        return hm.group(1).strip()
    um = re.search(r"https?://(?:www\.)?((?:[a-z0-9-]+\.)+[a-z]{2,})/", text)
    if um:
        return store_from_domain(um.group(1))
    tm = re.search(r"\bat ([A-Z][\w&'.\- ]{1,30})$", title)
    return tm.group(1) if tm else ""




_H2S = re.compile(r"(?:just|only|as low as|for|now)\s+" + r"\$\s?(\d[\d,]*(?:\.\d{1,2})?)", re.I)
_H2S_STORE = re.compile(r"\b(?:on|at|from|@)\s+([A-Z][\w&'.\- ]{1,30}?)(?:\.com)?(?:\s*\(|\s*[|!]|$|\s+\+|\s+-)", re.I)
_REG_TITLE = re.compile(r"\((?:reg(?:ularly)?\.?|was)\s*\$\s?(\d[\d,]*(?:\.\d{1,2})?)\)", re.I)


def parse_hip2save(xml_bytes: bytes, feed: str, industries: list[str]) -> list[Post]:
    out = []
    for it in _items(xml_bytes):
        title = clean(it.findtext("title"))
        link = clean(it.findtext("link"))
        pid = clean(it.findtext("{com-wordpress:feed-additions:1}post-id")) or link
        pm = _H2S.search(title)
        sm = _H2S_STORE.search(title)
        rm = _REG_TITLE.search(title)
        cats = [clean(c.text) for c in it.findall("category")]
        out.append(Post(source="hip2save", id=f"hip2save:{pid}", url=link, title=title,
                        text=_plain(it.findtext("description")), posted_at=_when(it.findtext("pubDate")),
                        price=money(pm.group(1)) if pm else None, reference=money(rm.group(1)) if rm else None,
                        seller=sm.group(1).strip() if sm else "", category=", ".join(cats[:4]), feeds=[feed],
                        feed_industries=list(industries),
                        links=_links((it.findtext(CONTENT) or "") + (it.findtext("description") or "")),
                        image=_image(getattr(_child(it, "thumbnail-image"), "text", ""), it.findtext("description"))))
    return out


def parse_bensbargains(xml_bytes: bytes, feed: str, industries: list[str]) -> list[Post]:
    out = []
    for it in _items(xml_bytes):
        title = clean(it.findtext("title"))
        link = clean(it.findtext("link"))
        m = re.search(r"\$\s?(\d[\d,]*(?:\.\d{1,2})?)\s+at\s+(.+)$", title)
        desc = it.findtext("description") or ""
        out.append(Post(source="bensbargains", id=f"bensbargains:{link.rstrip('/').rsplit('/', 1)[-1]}", url=link,
                        title=title, text=_plain(desc), posted_at=_when(it.findtext("pubDate")),
                        price=money(m.group(1)) if m else None, seller=clean(m.group(2)) if m else "", feeds=[feed],
                        feed_industries=list(industries), merchant_link=_first_link(desc), links=_links(desc),
                        image=_image(desc)))
    return out


_INV_NOW = re.compile(r"(?:is|are) (?:now |down to |on sale for )?" + r"\$\s?(\d[\d,]*(?:\.\d{1,2})?)\s*\((\d{1,2})% off\)", re.I)
_INV_OFF_AT = re.compile(r"(\d{1,2})% off at \$\s?(\d[\d,]*(?:\.\d{1,2})?)", re.I)


_INV_TITLE_PCT = re.compile(r"\((\d{1,2})% off\)", re.I)
# A title that gives only the saving ("12-in-1 Air Fryer Toaster Oven Combo $30 Off on Amazon", "Extra Wide Inflatable
# SUP 40% Off on Amazon", "98-Inch TCL Mini-LED 4K TV Deal: Save $1,802 at Amazon") leaves the price to the post. Two
# amounts there that agree with the title's saving are the price and the price it was cut from: "The current Amazon
# price of $129.98 represents a $30 discount from the $159.99 regular price." An "up to" saving gives none.
_INV_SAVING = re.compile(r"(?<!up to )(?:(?<![\w$])\$\s?(\d[\d,]*(?:\.\d{1,2})?)\s+off\b|"
                         r"\bsave \$\s?(\d[\d,]*(?:\.\d{1,2})?))", re.I)
_INV_PCT = re.compile(r"(?<!up to )(?<![\d.])(\d{1,2})\s?%\s*off\b", re.I)
_AMOUNT = re.compile(r"\$\s?(\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)")


def _inv_body_price(title: str, text: str) -> tuple[Optional[float], Optional[float]]:
    """(price, the price it was cut from) for a title that states only its saving, from the post's own amounts."""
    sv, pc = _INV_SAVING.search(title), _INV_PCT.search(title)
    saving = money(sv.group(1) or sv.group(2)) if sv else None
    if not (saving or pc):
        return None, None
    amounts = [a for a in (money(m.group(1)) for m in _AMOUNT.finditer(text)) if a]
    best: Optional[tuple[float, float, float]] = None
    for p in amounts:
        for r in amounts:
            if not p < r:
                continue
            if saving:
                err = abs(r - p - saving) / max(1.0, saving * 0.02)      # within $1, or 2% of a big saving
            else:
                err = abs((1 - p / r) * 100 - float(pc.group(1))) / 1.5    # within 1.5 points
            if err <= 1 and (best is None or err < best[0]):
                best = (err, p, r)
    if best is None and saving:
        # One amount, with the title's saving beside it: "Now $229.99 on Amazon—$20 off."
        for m in _AMOUNT.finditer(text):
            p = money(m.group(1))
            said = re.match(r"[^$]{0,30}?\$\s?(\d[\d,]*(?:\.\d{1,2})?)\s+off\b", text[m.end():m.end() + 45], re.I)
            if p and p > saving and said and abs(money(said.group(1)) - saving) <= max(1.0, saving * 0.02):
                return p, round(p + saving, 2)
    return (best[1], best[2]) if best else (None, None)


def parse_theinventory(xml_bytes: bytes, feed: str, industries: list[str]) -> list[Post]:
    out = []
    for it in _items(xml_bytes):
        title = clean(it.findtext("title"))
        text = _plain(it.findtext("description"))
        price = pct_ = reference = None
        m = _INV_NOW.search(text)
        if m:
            price, pct_ = money(m.group(1)), float(m.group(2))
        else:
            m2 = _INV_OFF_AT.search(f"{title} {text}")
            if m2:
                price, pct_ = money(m2.group(2)), float(m2.group(1))
            else:
                m3 = _INV_TITLE_PCT.search(title)       # "Spyder Golf Polo Just $8 on Amazon (60% Off)"
                if m3:
                    pct_ = float(m3.group(1))
                if title_price(title)[0] is None:
                    price, reference = _inv_body_price(title, text)
                    if price and post_reference(text, price)[0]:
                        reference = pct_ = None     # the post's words say it, and whether it is a regular or list price
        sm = re.search(r"\b(?:on|at) (Amazon|Walmart|Target|Best Buy|Nordstrom|Macy's|Kohl's|Zappos|REI|Wayfair)\b",
                       f"{title} {text}")
        out.append(Post(source="theinventory", id=f"theinventory:{clean(it.findtext('guid')) or clean(it.findtext('link'))}",
                        url=clean(it.findtext("link")), title=title, text=text, posted_at=_when(it.findtext("pubDate")),
                        price=price, reference=reference, pct_stated=None if reference else pct_,
                        seller=sm.group(1) if sm else "",
                        category=", ".join(clean(c.text) for c in it.findall("category")[:3]), feeds=[feed],
                        feed_industries=list(industries),
                        image=_image((_child(it, "thumbnail").get("url", "") if _child(it, "thumbnail") is not None
                                      else ""), it.findtext("description"))))
    return out


# 9to5Toys titles state the saving after the price: "... at $119 (40% off)", "plunges to $20 (Save 46%)",
# "hits new $243 2026 low ($107 off)".
_9TO5_PCT = re.compile(r"\((?:save\s+)?(\d{1,2})\s?%(?:\s+off)?\)", re.I)
_9TO5_OFF = re.compile(r"\(\$\s?(\d[\d,]*(?:\.\d{1,2})?)\s+off\)", re.I)
# ...or the title gives only the saving and the post's first sentence the price: "AirPods Pro 3 currently $50 off at
# Amazon" / "Amazon is still offering them down at $199 right now."
_9TO5_SAVING = re.compile(r"(?<!up to )(?<![\w$])\$\s?(\d[\d,]*(?:\.\d{1,2})?)\s+off\b", re.I)
_9TO5_BODY_PRICE = re.compile(r"\b(?:down (?:at|to)|now (?:at|just|only)|(?:offering|offers|has)\b[^.$]{0,120}?\b(?:for|at))\s+"
                              r"(?:just |only )?\$\s?(\d[\d,]*(?:\.\d{1,2})?)", re.I)


def parse_9to5toys(xml_bytes: bytes, feed: str, industries: list[str]) -> list[Post]:
    out = []
    for it in _items(xml_bytes):
        title = clean(it.findtext("title"))
        rm = _REG_TITLE.search(title)
        pm, om = _9TO5_PCT.search(title), _9TO5_OFF.search(title)
        tprice = title_price(title)[0]
        reference = money(rm.group(1)) if rm else (round(tprice + money(om.group(1)), 2) if om and tprice else None)
        text = _plain(it.findtext("description"))
        price = None
        sv = _9TO5_SAVING.search(title) if tprice is None else None
        bp = _9TO5_BODY_PRICE.search(text) if sv else None
        if sv and bp and money(bp.group(1)) and money(bp.group(1)) > money(sv.group(1)):
            price = money(bp.group(1))
            reference = reference or round(price + money(sv.group(1)), 2)
        sm = (re.search(r"\b(?:via|at|on) (Amazon|Walmart|Target|Best Buy|Woot|Newegg|B&H|Home Depot|Lowe's|eBay)\b", title)
              or re.search(r"\b(Amazon|Walmart|Target|Best Buy|Woot|Newegg|B&H|Home Depot|Lowe's|eBay|Wellbots|Anker)"
                           r"(?:'s official storefront)? (?:is (?:now )?offering|now offers|has|is now selling)\b", text)
              or re.search(r"\b(?:via|at|on) (Amazon|Walmart|Target|Best Buy|Woot|Newegg|B&H|Home Depot|Lowe's|eBay)\b", text))
        out.append(Post(source="9to5toys", id=f"9to5toys:{clean(it.findtext('{com-wordpress:feed-additions:1}post-id')) or clean(it.findtext('link'))}",
                        url=clean(it.findtext("link")), title=title, text=text,
                        posted_at=_when(it.findtext("pubDate")), reference=reference, price=price,
                        pct_stated=float(pm.group(1)) if pm and not reference else None,
                        seller=sm.group(1) if sm else "", feeds=[feed], feed_industries=list(industries),
                        links=_links((it.findtext(CONTENT) or "") + (it.findtext("description") or "")),
                        image=re.sub(r"([?&]w=)\d{4}\b", r"\g<1>600", _image(it.findtext("description")))))
    return out


def parse_dealcatcher(xml_bytes: bytes, feed: str, industries: list[str]) -> list[Post]:
    out = []
    for it in _items(xml_bytes):
        title = clean(it.findtext("title"))
        link = clean(it.findtext("link"))
        m = re.match(r"^(.{2,40}?) - (.+?)\s+\$\s?(\d[\d,]*(?:\.\d{1,2})?)\s*$", title)
        cat = re.search(r"/deals/([\w-]+)/", link)
        out.append(Post(source="dealcatcher", id=f"dealcatcher:{link.rstrip('/').rsplit('/', 1)[-1]}", url=link,
                        title=m.group(2) if m else title, text=_plain(it.findtext("description")),
                        posted_at=_when(it.findtext("pubDate")), price=money(m.group(3)) if m else None,
                        seller=m.group(1) if m else "", category=cat.group(1).replace("-", " ") if cat else "",
                        feeds=[feed], feed_industries=list(industries), image=_image(it.findtext("description"))))
    return out


_DC_CATALOG = re.compile(r'<script[^>]*\bid="schema-org-graph"[^>]*>(.*?)</script>', re.S)
_DC_CARD = re.compile(r'<article\b([^>]*\bid="deal-(\d+)"[^>]*)>(.*?)</article>', re.S)
_DC_POST = re.compile(r'<h3\b[^>]*>\s*<a href="(/deals/[^"#?]+)"')
_DC_WAS = re.compile(r'\bline-through\b[^>]*>(.*?)</span>', re.S)


def _dc_time(raw: Optional[str]) -> Optional[datetime]:
    """DealCatcher's times are UTC, with or without an offset ("2026-12-22T04:59:00" ends Dec 21 Eastern)."""
    try:
        d = datetime.fromisoformat(raw or "")
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def parse_dealcatcher_store(body: bytes, feed: str, industries: list[str]) -> list[Post]:
    """The product deals on DealCatcher's page for a store ("https://www.dealcatcher.com/coupons/target"), a post per
    deal. The page's schema.org catalog gives each deal's name, price, store, category, when it was posted (validFrom)
    and the end it states, if any (priceValidUntil); the deal's card gives its post (the same link the feed gives) and
    the price it is marked down from. The page's coupons and store-wide sales carry no price and are left out, as is a
    deal out of stock or whose card is marked expired. Every post is `listed`: the store's page still shows it."""
    page = body.decode("utf-8", "replace")
    m = _DC_CATALOG.search(page)
    if not m:
        raise ValueError("no deal catalog on the page")
    nodes = json.loads(m.group(1)).get("@graph", [])
    items = [li.get("item") or {} for n in nodes if n.get("@type") == "OfferCatalog" for li in n.get("itemListElement", [])]
    cards = {i: (attrs, card) for attrs, i, card in _DC_CARD.findall(page)}
    out = []
    for it in items:
        offer = it.get("offers") or {}
        price = offer.get("price")
        if it.get("@type") != "Product" or not isinstance(price, (int, float)) or price <= 0:
            continue
        if not str(offer.get("availability", "InStock")).endswith("InStock"):
            continue
        deal_id = str(it.get("@id", "")).rsplit("-", 1)[-1]
        attrs, card = cards.get(deal_id, ("", ""))
        if re.search(r'class="[^"]*\bexpired\b', attrs):
            continue
        link = _DC_POST.search(card)
        url = f"https://www.dealcatcher.com{link.group(1)}" if link else str(offer.get("url") or it.get("url") or "")
        if not url:
            continue
        was = _DC_WAS.search(card)
        reference = money(_plain(was.group(1))) if was else None
        ends = _dc_time(offer.get("priceValidUntil") or offer.get("validThrough"))
        out.append(Post(source="dealcatcher", id=f"dealcatcher:{url.rstrip('/').rsplit('/', 1)[-1] if link else deal_id}",
                        url=url, title=clean(it.get("name")), text=_plain(it.get("description")),
                        posted_at=_dc_time(offer.get("validFrom")), expires_at=ends, expires_stated=ends is not None,
                        price=float(price), reference=reference if reference and reference > price else None,
                        seller=clean((offer.get("seller") or {}).get("name")),
                        category=clean(it.get("category")),     # its own ("Tools & Home"), finer than the link's
                        feeds=[feed], feed_industries=list(industries), image=_image(it.get("image")), listed=True))
    return out


def _iso(raw: Optional[str]) -> Optional[datetime]:
    try:
        d = datetime.fromisoformat(str(raw or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


_SD_THREAD = re.compile(r"https://slickdeals\.net/f/(\d+)[^?#\s]*")
_SD_SELLER = re.compile(r"^(.{2,40}?) (?:has|offers|is offering|is having|via)\b")


def parse_bluesky(body: bytes, feed: str, industries: list[str]) -> list[Post]:
    """A Bluesky account's posts (app.bsky.feed.getAuthorFeed), as Slickdeals writes them: the deal's title and price
    ("Nike Men's Air VaporMax Plus Shoes (Black/Gold) $120 + Free S&H *ad") and a card linking to its thread, whose text
    begins with the store ("Walmart has ..."). Reposts, and posts that link no Slickdeals thread, are left out. The
    store and prices are read from the thread itself (slickdeals_details)."""
    data = json.loads(body)
    out = []
    for item in data.get("feed") or []:
        post = item.get("post") or {}
        if item.get("reason") or not post:           # a repost of someone else's post
            continue
        record = post.get("record") or {}
        card = ((post.get("embed") or {}).get("external") or (record.get("embed") or {}).get("external") or {})
        m = _SD_THREAD.match(str(card.get("uri") or ""))
        if not m:
            continue
        title = clean(re.sub(r"\s*\*ad\s*$", "", str(record.get("text") or "")))
        text = clean(card.get("description"))
        seller = _SD_SELLER.match(text)
        out.append(Post(source="slickdeals", id=f"slickdeals:{m.group(1)}", url=m.group(0), title=title, text=text,
                        posted_at=_iso(record.get("createdAt")), price=title_price(title)[0],
                        seller=seller.group(1) if seller else "", feeds=[feed], feed_industries=list(industries),
                        image=_image(card.get("thumb") if isinstance(card.get("thumb"), str) else "")))
    return out


_SD_DATA = re.compile(r'\{"forum"\s*:[^{}]*?"threadId"\s*:\s*(\d+)[^{}]*\}')
_OG_IMAGE = re.compile(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"')


def slickdeals_details(post: Post, page: str, now: datetime) -> Post:
    """What a Slickdeals thread's own data block says of its deal: the store, Slickdeals' category ("Computers >
    Laptops"), the final price and the list price, and whether the deal has expired. Only the deal's own object is
    read; the page's other analytics data is not. A thread without it leaves the post as it was."""
    m = next((m for m in _SD_DATA.finditer(page) if f"slickdeals:{m.group(1)}" == post.id), None)
    try:
        data = json.loads(m.group(0)) if m else {}
    except ValueError:
        data = {}
    if not data:
        return post
    post.seller = " / ".join(x.strip() for x in str(data.get("store") or "").split("|") if x.strip()) or post.seller
    paths = data.get("categoryPaths") or []
    post.category = clean(paths[0] if paths else data.get("category"))
    price, listed = money(str(data.get("finalPrice") or "")), money(str(data.get("listPrice") or ""))
    if price:
        post.price = price
    if listed and post.price and listed > post.price:
        post.reference, post.reference_basis = listed, "list"
    if str(data.get("isExpiredDeal") or "").lower() == "yes":
        post.expires_at, post.expires_stated = now - timedelta(minutes=1), True
    image = _OG_IMAGE.search(page)
    post.image = _image(htmllib.unescape(image.group(1))) if image else post.image
    return post


PARSERS = {"dealnews": parse_dealnews, "slickdeals": parse_slickdeals, "slickdeals-page": parse_slickdeals_page, "hip2save": parse_hip2save,
           "bensbargains": parse_bensbargains, "theinventory": parse_theinventory, "9to5toys": parse_9to5toys,
           "dealcatcher": parse_dealcatcher, "dealcatcher-page": parse_dealcatcher_store, "bluesky": parse_bluesky}


@dataclass
class FeedPlan:
    """A feed to read: its source, URL, and the industries posts from it belong to (empty = classify by text)."""
    source: str
    name: str
    url: str
    industries: list[str]


def plan(industries: list[str]) -> list[FeedPlan]:
    out: list[FeedPlan] = []
    for ind in industries:
        for cid in DEALNEWS_FEEDS.get(ind, []):
            out.append(FeedPlan("dealnews", f"dealnews c{cid}", dealnews_url(cid), [ind]))
        for slug in HIP2SAVE_FEEDS.get(ind, []):
            out.append(FeedPlan("hip2save", f"hip2save {slug}", f"https://hip2save.com/{slug}/feed/", [ind]))
    for name, url in GENERAL_FEEDS.items():
        out.append(FeedPlan(name.split("-")[0], name, url, []))
    for slug in DEALCATCHER_STORES:
        out.append(FeedPlan("dealcatcher-page", f"dealcatcher {slug}", DEALCATCHER_STORE_PAGE.format(slug), []))
    for account in BLUESKY_ACCOUNTS:
        out.append(FeedPlan("bluesky", f"bluesky {account}",
                            f"{BLUESKY_FEED}?actor={account}&limit=100&filter=posts_no_replies", []))
    return out


PAGE_FULL = {"dealnews": 20, "hip2save": 100}     # a page of a site's feed with this many posts may have more behind it
MORE_PAGES = 2             # how many further pages of a feed are read
FRESH_DAYS = 30            # a page with nothing posted in this long ends the reading (sales.POSTED_DAYS)


class DealFeeds:
    def __init__(self, http: PoliteClient):
        self.http = http
        # What each feed gave, for a build's log: feed name -> its site, the posts' ids, how many pages were read, why
        # the first page failed ("error") and why a later one did ("cut": what was read stands, but two builds that
        # differ by a page have not read the same posts, and nothing else would say so).
        self.read_log: dict[str, dict] = {}

    async def read(self, p: FeedPlan) -> tuple[list[Post], str]:
        """(posts, error). Errors are reported per feed so one dead feed can't sink the result.

        A feed's first page is not the feed. dealnews gives 20 to 25 posts at a time ("&start=N" gives the next ones)
        and Hip2Save 100 ("?paged=2"). In a busy week that is a day or two of posts: on Nov 22, 2026 Macy's 20 on
        dealnews spanned 1.9 days, and the 19 behind them held ten Black Friday sales still running; Hip2Save's 100
        posts for women spanned 2.5 days. So Slomp reads on while a page comes back full and still holds a post recent
        enough to show, up to MORE_PAGES more. A later page that fails leaves what was read standing."""
        posts, err = await self._page(p, p.url)
        if p.source == "bluesky" and not err:
            posts = await self._thread_details(posts)
        full = PAGE_FULL.get(p.source)
        seen = {x.id for x in posts}
        note = self.read_log[p.name] = {"source": p.source, "ids": seen, "pages": 0 if err else 1, "error": err, "cut": ""}
        if err or not full or (p.source == "dealnews" and "rss=1" not in p.url):
            return posts, err
        got, start = posts, len(posts)
        for page in range(2, 2 + MORE_PAGES):
            now = datetime.now(timezone.utc)
            if len(got) < full or not any(x.posted_at and now - x.posted_at <= timedelta(days=FRESH_DAYS) for x in got):
                break
            more = f"&start={start}" if p.source == "dealnews" else f"{'&' if '?' in p.url else '?'}paged={page}"
            got, err = await self._page(p, p.url + more)
            new = [x for x in got if x.id not in seen]
            if err or not new:
                note["cut"] = err
                break
            posts += new
            seen |= {x.id for x in new}
            start += len(got)
            note["pages"] += 1
        return posts, ""

    async def _thread_details(self, posts: list[Post]) -> list[Post]:
        """Each recent frontpage deal's thread, for its store and prices (slickdeals_details). A thread that can't be
        read leaves its post as the Bluesky post gave it."""
        now = datetime.now(timezone.utc)

        async def one(post: Post) -> Post:
            if not post.posted_at or now - post.posted_at > timedelta(days=DETAILS_DAYS):
                return post
            try:
                r = await self.http.get(post.url, ttl_s=TTL["page"], html=True)
            except FetchError:
                return post
            return slickdeals_details(post, r.text, now) if r.status == 200 else post
        return list(await asyncio.gather(*(one(x) for x in posts)))

    async def _page(self, p: FeedPlan, url: str) -> tuple[list[Post], str]:
        try:
            r = await self.http.get(url, ttl_s=TTL["feed"], html=p.source.endswith("-page"))   # a web page: bot walls too
        except FetchError as e:
            return [], e.reason
        if r.status != 200:
            return [], f"HTTP {r.status}"
        try:
            return PARSERS[p.source](r.body, p.name, p.industries), ""
        except (ET.ParseError, ValueError) as e:          # ValueError: a page without what its reader reads
            return [], f"unreadable feed ({e})"


_EXPIRED = re.compile(r"this deal (?:has |is )?expired|deal (?:has )?expired|\bexpired deal\b|this deal is no longer|"
                      r"no longer available|deal has ended|offer has ended|\bsold out\b", re.I)


_DN_STORE_PAGE = re.compile(r"^/s\d+/")
_TITLE_STOP = {"for", "with", "and", "the", "free", "shipping", "shipped", "only", "just", "deal", "off", "via", "from"}


def post_gone(url: str, final_url: str, page_text: str, title: str = "") -> str:
    """Why a deal post is no longer live ('' if it is): the site redirected it elsewhere, the feed now points at a
    store's listing page (dealnews does this for ended deals), the page marks it expired, or the page no longer
    shows the deal's title at all."""
    def path(u: str) -> str:
        return urlsplit(u).path.rstrip("/")
    if final_url and path(final_url) != path(url) and not path(final_url).startswith(path(url)):
        return "the post was removed (redirects elsewhere)"
    if "dealnews.com" in url and _DN_STORE_PAGE.match(path(final_url or url)):
        return "the post was removed (the link now goes to the store's listing page)"
    plain = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", page_text[:300000]))
    m = _EXPIRED.search(plain[:8000])
    if m:
        return f"the post is marked expired ({m.group(0)!r})"
    words = [w for w in re.findall(r"[a-z0-9]{3,}", re.sub(r"\$[\d,.]+", " ", title.lower())) if w not in _TITLE_STOP][:10]
    if len(words) >= 3 and sum(w in plain.lower() for w in words) / len(words) < 0.5:
        return "the post page no longer shows this deal"
    return ""
