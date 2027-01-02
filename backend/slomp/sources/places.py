"""Every independent place to eat or drink, and the standing deal its own website states.

The weekly ads cover chains, and so do the deal sites. A neighbourhood bar's happy hour is on the bar's own website and
nowhere Slomp read, unless a person had found it and written a registry entry by hand (docs/DESIGN-regular-deals.md).
On Dec 25, 2026, 30 such places drawn at random near downtown Austin were read one by one: 6 state a standing deal on
their own site, with its days and what the offer is (docs/RESEARCH-outward-search.md). This module does that reading.

  The places   every restaurant, bar, pub and cafe in Texas that OpenStreetMap gives a website and no brand: one
               Overpass query, read again weekly, so a place that opens or gets mapped shows up by itself. A site that
               serves several places is left, because which branch a deal is for can't be told from it; so is a place
               the hand-kept registry has already.
  The order    where places are densest first. A build reads at most PLACES_PER_BUILD sites it has not read, or not
               lately, and starts none after READ_FOR_S. What a site said is remembered, a failure included, so no
               build asks it again for a while. The pages themselves are not kept.
  The pages    the address the map gives, then at most two pages that address links as its happy hour, its specials or
               its menus (or its sitemap lists, when it links none). Never a page of another site, never a file, never
               old news. A place whose address is a page inside a bigger site is read from the pages under it only.
  The deal     a line that states an offer, with the line that names its days: itself, or the nearest one just above.
               The offer is a discount in words ("half off", "$2 off"); or a price beside a deal's name ("happy hour",
               "Taco Tuesday"); or, under a list of specials, a price worded as an offer ("$1 rolled tacos", "2 tacos
               for $5": the price first, where a menu puts it last). The prices listed further below a happy hour
               count on its own page only. A happy hour needs its hours. A line with a date or a holiday in it is a
               one-time offer. It is shown in the page's own words (read_lines has how lines belong together).
  The rule     the registry's (DESIGN-regular-deals.md 4.3): the page is read again every RECHECK, the deal stands only
               while the page still states it (LIVE_DAYS when the page can't be read), and a site whose robots.txt
               turns away AI assistants is not read. A bot check is never worked around. But nobody wrote the deal
               down by hand, and the page says so: "Read on the place's own site", not "confirmed". An offer whose day
               moves from one reading to the next (a page that prints today's name over it) is held back until two
               readings a day apart give it the same day. When the reading's rules change (RULES), every deal's site
               is read again in the next build, and what was read stands until its site answers.
  The rest     a page that names a happy hour without its days, its hours or its offer (the prices are in a PDF, the
               hours differ by day or are given two ways) is listed for a person to look at:
               data/places-to-check.json.

Held against real pages (Dec 27, 2026; docs/VERIFICATION.md). On 17 sites it had never read, where a person had found
deals: 17 deals, 13 right, 2 wrong, 2 of no use, and the rules were changed for the layouts behind those four. On the
30 random places: 3 deals, all right, of the 6 a careful reader found. Over 74 sites with hand-written entries it
reads about half of what the person wrote down.
"""
from __future__ import annotations

import asyncio
import hashlib
import html as htmllib
import json
import re
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Iterable, Optional
from urllib.parse import urljoin, urlsplit

from ..config import DAY
from ..db import CachedResponse
from ..http import Blocked, Disallowed, FetchError, PoliteClient
from ..regulars import _CUE, Evidence, Regular, _shown, from_entry, load_entries, tidy
from ..schedule import DAY_KEYS, single_dates, time_windows, weekdays_in
from ..geo import miles
from ..reference import fold
from ..terms import clean
from .shops import _NOT_A_SHOP_SITE, OVERPASS, OVERPASS_HEADERS, _spread, address, host_of

QUERY = """[out:json][timeout:900];
area["ISO3166-2"="US-TX"]->.tx;
(nwr["amenity"~"^(restaurant|bar|pub|cafe|biergarten)$"]["website"](area.tx);
 nwr["amenity"~"^(restaurant|bar|pub|cafe|biergarten)$"]["contact:website"](area.tx););
out center tags;"""
KINDS = {"restaurant": "restaurant", "cafe": "cafe", "bar": "bar", "pub": "bar", "biergarten": "bar"}
MAP_TTL = 7 * DAY            # the places on the map
RECHECK = 2 * DAY            # the page of a deal that was found is read again this often
LIVE_DAYS = 7                # ...and the deal stands this long after its words were last seen there (the registry's limit)
NOTHING_TTL = 30 * DAY       # a site that stated no deal is looked at again after this long, or longer (_spread)
FAILED_TTL = 14 * DAY        # a bot check, robots.txt, an address that leads elsewhere: tried again then
ERROR_TTL = 3 * DAY          # a site that did not answer, or answered with an error
SOON = 3600.0                # a deal's site that failed to answer is tried again in the next build
MOVES = 3                    # a day seen to move this often is the page's own (today's name): not watched daily any more
WHY_MOVED = "the day it gives changes from one reading to the next"
PLACES_PER_BUILD = 150       # sites read for the first time, or looked at again, in one build
READ_FOR_S = 10 * 60.0       # ...and no site is started after this long: the rest wait for the next build
MAX_PAGES = 3                # pages read from one site
PER_SITE = 8                 # deals kept from one site: one for each day of a week's list, and its happy hour
KEY = "places:"              # what is remembered of a site is kept under this and its host
NEAR_MI = 0.3                # a place of the same name this near a registry entry's place is that place
RULES = 14                   # raised when the reading changes: what was read under older rules is read again in the next
#                              build, and stands as it was read until then.
#                              2 (Dec 27, 2026): a table of hours is no deal's days; a menu under an offer is not it.
#                              3 (Dec 27): hours above a deal's name are not its hours; another deal's title; deals at two places.
#                              4 (Dec 28): a price set above its item, after a sentence that says when the deal runs.
#                              5 (Dec 29): nothing in the reading; every deal is read once more so the log lists them all.
#                              6 (Dec 29): a line that names another deal ends an offer; hours on the offer's later lines.
#                              7 (Dec 30): a priced line of days is no heading; "all day" against a deal's hours; a note
#                              before prices set above their items; an offer that has its item is not run on.
#                              8 (Dec 30): only a line of prices day by day is no heading, not any line of days
#                              with a price; a day that moves from one reading to the next is held back.
#                              9 (Dec 30): a line of parts, each offer with its own day and item, is read a part at a time.
#                              10 (Dec 31): ...and so is a sentence whose clauses each name their days.
#                              11 (Dec 31): a deal with its own days is not named after the deal told on the line above.
#                              12 (Jan 1, 2027): weekdays and a day outside them in one line are two sets of days; a
#                              long line is shown from where it states its offer; two sentences set together are two.
#                              13 (Jan 1): a deal named for its day keeps to it; a line with a title of its own, or one
#                              that says all day under a name with hours, is not named after the line above; a long
#                              line is shown from the first clause that still holds its offer.
#                              14 (Jan 2): a line with a subject of its own is not named after the line above; a sentence
#                              on when the place is open gives no days; a code for online orders on a joined line

# --- the map -----------------------------------------------------------------------------------------------------
def registry_places(path) -> list[tuple[str, float, float]]:
    """The places the registry's entries are at, as (name folded, lat, lon): a place can be in the registry under one
    address (its hotel's site) and on the map under another (a site of its own)."""
    entries, _ = load_entries(path)
    return [(fold(str(p.get("name") or e.get("brand") or "")), float(p["lat"]), float(p["lon"]))
            for e in entries for p in e.get("places") or [] if p.get("lat") is not None and p.get("lon") is not None]


def registry_hosts(path) -> frozenset[str]:
    """The sites the hand-kept registry has an entry for: a person has read those, and their entries stand."""
    entries, _ = load_entries(path)
    urls = [str(u) for e in entries for u in (e.get("site"), e.get("link"), *(x.get("url") for x in e.get("evidence") or []
                                                                               if x.get("kind", "official") == "official")) if u]
    return frozenset(h for h in map(host_of, urls) if h)


@dataclass
class PlaceSite:
    host: str
    url: str                                      # the address the map gives, which may be a page inside the site
    name: str
    kind: str                                     # restaurant | cafe | bar
    lat: float
    lon: float
    address: str = ""
    ref: str = ""                                 # "osm:node/123"
    around: int = 0                               # eating and drinking places on the map in its square mile or so


def _address_given(tags: dict) -> str:
    u = str(tags.get("website") or tags.get("contact:website") or "").strip().split(";")[0].strip()
    if not u:
        return ""
    return u if re.match(r"https?://", u, re.I) else "https://" + u


def parse_map(data: dict, covered: Iterable[str] = (),
              known: Iterable[tuple[str, float, float]] = ()) -> tuple[dict[str, PlaceSite], Counter]:
    """The Overpass answer as one entry per site that serves one place, and how the rest were left out."""
    covered, known = frozenset(covered), list(known)
    left: Counter = Counter()
    rows: dict[str, list[tuple]] = {}
    cells: Counter = Counter()
    seen: set = set()
    for el in data.get("elements") or []:
        tags = el.get("tags") or {}
        kind = KINDS.get(tags.get("amenity", ""))
        lat, lon = (el.get("lat"), el.get("lon")) if "lat" in el else ((el.get("center") or {}).get("lat"),
                                                                       (el.get("center") or {}).get("lon"))
        if not kind or lat is None or lon is None:
            continue
        spot = (round(lat * 2000), round(lon * 2000), tags.get("name", ""))      # a place's node and its building
        if spot in seen:
            continue
        seen.add(spot)
        cells[(round(lat * 50), round(lon * 50))] += 1
        url = _address_given(tags)
        host = host_of(url)
        if not host:
            continue
        called = fold(tags.get("name") or "")
        if tags.get("brand") or tags.get("brand:wikidata"):
            left["a chain's branch"] += 1
        elif _NOT_A_SHOP_SITE.search(host):
            left["its website is a page on another site"] += 1
        elif host in covered or any(name == called and miles(lat, lon, y, x) <= NEAR_MI for name, y, x in known):
            left["the registry has it already"] += 1       # by its site, or by its name at the same spot
        else:
            rows.setdefault(host, []).append((url, clean(tags.get("name") or ""), kind, round(lat, 6), round(lon, 6),
                                              address(tags), f"osm:{el.get('type')}/{el.get('id')}"))
    sites: dict[str, PlaceSite] = {}
    for host, places in rows.items():
        if len(places) > 1:
            left["its site serves several places"] += len(places)
            continue
        url, name, kind, lat, lon, addr, ref = places[0]
        if not name:
            left["it has no name on the map"] += 1
            continue
        y, x = round(lat * 50), round(lon * 50)
        around = sum(cells[(y + dy, x + dx)] for dy in (-1, 0, 1) for dx in (-1, 0, 1))
        sites[host] = PlaceSite(host, url, name, kind, lat, lon, addr, ref, around)
    return sites, left


# --- reading a page ----------------------------------------------------------------------------------------------
_DAYS = r"(?:mon|tues|wednes|thurs|fri|satur|sun)days?"
# A deal with a name of its own: a happy hour, a day's promotion, a night of the week.
_PROMO = re.compile(
    r"\b(?:reverse |late[- ]night )?(?:happy|social|golden|power|cocktail)[- ]hours?\b|"
    r"\b(?:taco|tequila|margarita|martini|mimosa|wine(?: down)?|whiske?y|burger|wing|steak|pasta|pizza|oyster|sushi|"
    r"fajita|crawfish|thirsty|tiki|bourbon|mezcal|sake|pint|growler|ladies'?|industry) " + _DAYS + r"\b|"
    r"\b(?:ladies'?|(?:service )?industry|steak|burger|wing|taco|date|pint|pasta|oyster|fajita|prime rib) nights?\b|"
    r"\bkids? eat (?:for )?free\b", re.I)
# "Specials" names a dish of the day as often as a deal: it counts with a discount in words, not with a price alone.
_NAMED = re.compile(_PROMO.pattern + r"|\b(?:[a-z]+ )?" + _DAYS + r" (?:specials?|deals?)\b|"
                    r"\b(?:daily|weekly|weekday|nightly|drink|food|lunch|dinner|bar|kitchen|house|chef'?s?) specials?\b", re.I)
_HAPPY = re.compile(r"\b(?:happy|social|golden|power|cocktail)[- ]hours?\b", re.I)
_OFF = re.compile(r"\bhalf[- ]?(?:priced?|off)\b|\b(?:1/2|½)[- ]?(?:priced?|off)\b|\$\s?\d+(?:\.\d\d)? off\b|"
                  r"\b\d{1,2} ?% off\b|\b(?:2|two)[- ]for[- ](?:1|one)\b|\bbogo\b|\bbuy (?:one|1),? get (?:one|1)\b|"
                  r"\bkids? eat (?:for )?free\b|\bfree (?:appetizer|dessert|drink|beer|kids)", re.I)
_PRICE = re.compile(r"(?<![\w$.])\$\s?\d{1,3}(?:\.\d\d)?(?![\d,])")
_HH_PRICE = re.compile(r"\b(?:hh|happy hour) price", re.I)
# A line that is about when the place is open, not about a deal: its days are not the deal's.
_OPEN = re.compile(r"^\W*(?:hours|open(?:ing)?(?: hours| daily)?|closed|kitchen(?: hours)?|business hours|we(?:'re| are) open|"
                   r"bar hours|dine[- ]in|store hours)\b", re.I)
_IS_OPEN = re.compile(r"\b(?:stays?|remains?|is|are|we(?:'re| are)) open\b", re.I)     # "...the kitchen stays open until 1:30 AM
#                                                                                       Friday through Sunday."
# A short line that begins something else on the page.
_OTHER = re.compile(r"^\W*(?:brunch|lunch|dinner|breakfast|desserts?|kids'? menu|hours|locations?|contact|reservations?|"
                    r"private|catering|gift cards?|order|about|our story|follow|careers|newsletter|subscribe|©|"
                    r"copyright|address|phone|directions|parking|events?|live music|join|sign up|menus?|wine list|"
                    r"cocktails|beer|sides|entr[ée]es|appetizers|starters|salads|soups)\b", re.I)
# Wording that ties an offer to one date: not a standing deal.
_ONE_TIME = re.compile(r"\b(?:new year'?s?|christmas|thanksgiving|valentine'?s?|mother'?s day|father'?s day|easter|"
                       r"halloween|super bowl|cinco de mayo|st\.? patrick'?s|4th of july|fourth of july|memorial day|"
                       r"labor day|grand opening|one night only|this (?:" + _DAYS + r"|week|weekend|month)|tonight|"
                       r"today only)\b", re.I)
# An offer that is not a deal on a day: points, sign-ups, codes for ordering online, gift cards, catering, a hotel's
# room rate.
_NOT_A_DEAL = re.compile(r"\bpoints?\b|\bfor joining\b|\bwhen you join\b|\bjoin (?:our|the) (?:\w+ )?(?:club|list|rewards|"
                         r"newsletter|program|family)\b|\bsign(?:ing)? up\b|\bnewsletter\b|\bsubscrib|\bloyalty\b|"
                         r"\brewards?\b|\bfirst (?:order|visit|purchase)\b|\b(?:promo|coupon|discount) ?code\b|"
                         r"\bwith (?:the )?code\b|\buse (?-i:[A-Z][A-Z0-9]{4,})\b|\be?-?gift ?cards?\b|\bonline (?:\w+ )?orders?\b|\bcatering\b|\bgiveaway|"
                         r"\bsweepstakes\b|\braffle\b|\bprivate (?:events?|part(?:y|ies)|dining)\b|"
                         r"\bbest available rate\b|\broom rates?\b|\byour stay\b|\bstaycation\b|\bper night\b|"
                         r"\bbook(?:ing)? (?:now|direct|your)\b", re.I)
# A price that is a charge, not an offer.
_A_CHARGE = re.compile(r"\$\s?\d+(?:\.\d\d)?\+?\s*(?:fees?|charge|minimum|deposit|gratuity|corkage|surcharge|cover|"
                       r"tickets?|admission|entry|per (?:person|hour|bay|lane|game|round|table|guest)|pp\b|"
                       r"/ ?(?:person|hr|hour))", re.I)
# The foot of a page, or a line of it: an address, a telephone number, a copyright line.
_FOOT = re.compile(r"©|\bcopyright\b|all rights reserved|privacy policy|powered by|\(\d{3}\)\s?\d{3}[-.]\d{4}|"
                   r"\b\d{3}[-.]\d{3}[-.]\d{4}\b|,\s*(?:TX|Texas)\s+\d{5}", re.I)
_ONLY_PRICES = re.compile(r"^(?:\$\s?\d{1,3}(?:\.\d\d)?\s*(?:\||/)?\s*)+$")
# A line that is a condition of what follows, not an item of it: "Dine-in Only", "Bar & patio only"
_A_NOTE = re.compile(r"^\W*(?:(?:dine[- ]?in|take[- ]?out|bar|patio|lounge|bar (?:and|&) (?:patio|lounge))(?: area)? only|"
                     r"no substitutions|while supplies last)\W*$", re.I)
_ONLY_OFFER = re.compile(r"^(?:\$\s?\d+(?:\.\d\d)? off|(?:1/2|½|half)[- ]?(?:priced?|off)|\d{1,2} ?% off)$", re.I)
_BARE_RANGE = re.compile(r"(?<![\d$.:/-])(\d{1,2})(?::(\d\d))?\s*(?:-|to|until|till?|'?til)\s*(\d{1,2})(?::(\d\d))?"
                         r"(?![\d:%/.])(?!\s*(?:a\.?m|p\.?m|oz|for\b|years?|and under|people|guests|person))", re.I)
_CLOCK = re.compile(r"\b\d{1,2}(?::\d\d)?\s*(?:a\.?m\.?|p\.?m\.?)\b|\bnoon\b|\bmidnight\b|\bclose\b", re.I)
_BLOCK = re.compile(r"</?(?:p|div|li|ul|ol|h[1-6]|tr|table|section|article|header|footer|nav|main|aside|br|hr|dt|dd|"
                    r"figcaption|blockquote|option|button|summary|details)\b[^>]*>", re.I)
_CELL = re.compile(r"</(?:td|th)\s*>", re.I)
MAX_LINES = 9               # how far below a deal's name its prices may be listed, on its own page


_ABBR = r"(?:mon|tues?|wed|thu(?:rs?)?|fri|sat|sun)"
_ABBR_LIST = re.compile(r"\b" + _ABBR + r"\.?(?:\s*(?:&|and|,|/|\+)\s*" + _ABBR + r"\.?)+(?![a-z])", re.I)
_FULL_DAY = {"mon": "Monday", "tue": "Tuesday", "wed": "Wednesday", "thu": "Thursday", "fri": "Friday", "sat": "Saturday",
             "sun": "Sunday"}
_ABBR_TIMED = re.compile(r"\b(" + _ABBR + r")\.?(?=\s*[|,:·•–-]?\s*(?:\d{1,2}(?::\d\d)?\s*(?:a\.?m|p\.?m)|all (?:day|night)))",
                         re.I)
_KIND_OF_DAY = re.compile(r"\bweek(?:end|day)s?\b", re.I)


def days_of(line: str) -> list[int]:
    """The weekdays a line names, as schedule.weekdays_in reads them, and what places' pages do besides: short names
    in a list ("Fri & Sat", "Mon, Wed") or with their hours ("Thurs | 4:00 PM"), and "weekend" or "weekday" said
    beside the days it means ("Weekend DJ nights | Fri & Sat" is Friday and Saturday, not Saturday and Sunday)."""
    text = _ABBR_LIST.sub(lambda m: re.sub(r"\b(mon|tue|wed|thu|fri|sat|sun)[a-z]*\.?",
                                           lambda d: _FULL_DAY[d.group(1).lower()], m.group(0), flags=re.I), line)
    text = _ABBR_TIMED.sub(lambda m: _FULL_DAY[m.group(1)[:3].lower()], text)
    return weekdays_in(_KIND_OF_DAY.sub(" ", text)) or weekdays_in(text)


_SCHED_WORDS = re.compile(r"\b(?:" + _DAYS + r"|mon|tues?|wed|thur?s?|fri|sat|sun|daily|every ?day|every|weekdays?|"
                          r"weekends?|all|day|night|from|until|till?|til|to|through|thru|and|at|open|close|noon|"
                          r"midnight|a\.?m\.?|p\.?m\.?)\b", re.I)
_A_TIME = re.compile(r"\d{1,2}(?::\d\d)?\s*(?:a\.?m\.?|p\.?m\.?)?", re.I)


def _two_sets(line: str) -> bool:
    """Whether the line speaks of weekdays, or of the weekend, and names a day outside them: two sets of days, each
    with a thing of its own ("weekday pint deals 3-6 PM plus a Sunday Sad Hour with $6 pints"). "Weekend" beside the
    days it is loosely said of ("Weekend DJ nights | Fri & Sat") is one set, and days_of gives the days named."""
    kinds = " ".join(_KIND_OF_DAY.findall(line)).lower()
    if not kinds:
        return False
    meant = ({0, 1, 2, 3, 4} if "weekday" in kinds else set()) | ({5, 6} if "weekend" in kinds else set())
    return not (set(days_of(line)) & meant)


def _only_schedule(line: str) -> bool:
    """Whether the line gives days or hours and nothing else: "Monday to Friday, 1 to 6 PM", "Daily from 3-6 PM"."""
    return bool(days_of(line) or _CLOCK.search(line)) and \
        not re.search(r"[A-Za-z]", _SCHED_WORDS.sub(" ", _A_TIME.sub(" ", line)))


_SENTENCES = re.compile(r"(?<=[.!?])\s+(?=[A-Z$\d])|(?<=[a-z]{3}[.!?])(?=[A-Z][a-z])")


def lines_of(page: str) -> list[str]:
    """The page's words, a line for each block a visitor sees as one: a heading, a paragraph, a list item, a table
    row (its cells kept apart by " | ")."""
    body = re.sub(r"<!--.*?-->", " ", page, flags=re.S)
    body = re.sub(r"<(script|style|noscript|svg|template|head)\b[^>]*>.*?</\1\s*>", "\x1e", body, flags=re.S | re.I)
    body = _CELL.sub(" | ", body)
    body = re.sub(r"<[^>]+>", " ", _BLOCK.sub("\x1e", body), flags=re.S)
    body = re.sub(r"\*{2,}", "\x1e", body)         # "**$4 mimosas**": words a page sets apart are a line of their own
    blocks = [tidy(re.sub("[\u200b\u200d\ufeff\xa0]", " ", htmllib.unescape(raw))).strip(" |") for raw in body.split("\x1e")]
    blocks = [b for b in blocks if b]
    alone = lambda b: bool(_ONLY_PRICES.match(b) or _ONLY_OFFER.match(b))        # noqa: E731
    out: list[str] = []
    held, top_at = "", None      # a price waiting for the item under it; where the last such item stands in `out`
    for k, line in enumerate(blocks):
        only_price, only_offer = _ONLY_PRICES.match(line), _ONLY_OFFER.match(line)
        if only_price or only_offer:
            # A price in a block of its own is the price of the item beside it: the one before, as a menu sets it, or
            # the one after, where a box of offers puts each price on top ("Happy Hour / Daily 3-6 PM / $5 / Draught
            # Beer / Imported & domestic / 1/2 Price / Sushi"). It is on top when the first of them comes straight
            # after a line that is no item: the deal's hours, the words "happy hour", or a sentence that says when
            # the deal runs ("Every Monday to Thursday, 4-6 PM, at both taprooms") with another price a line or two
            # on. The box goes on while each next price comes after an item of a line or two.
            before = out[-1] if out else ""
            again = any(alone(b) for b in blocks[k + 2:k + 4])
            says_when = bool(days_of(before) and _CLOCK.search(before) and not _PRICE.search(before)) and again
            starts = not before or _only_schedule(before) or says_when or (bool(_A_NOTE.match(before)) and again) or \
                bool(_HAPPY.search(before) and len(before) <= 40 and not _PRICE.search(before))
            if starts or (top_at is not None and 1 <= len(out) - top_at <= 2):
                if only_price:
                    held, top_at = f"{held} {line}".strip(), len(out)
                    continue
                top_at = len(out) + 1              # "1/2 Price" stays a line; read_lines joins it to the item under it
            else:
                top_at = None
                if only_price and out:
                    out[-1] = f"{before} {line}"
                    continue
        if held:
            line, held = f"{held} {line}", ""
        # a long paragraph is taken a sentence at a time, so a deal's words stay close together: at a sentence's end
        # before a capital, a price or a number, and where a page has set two sentences together ("...tavern fare.Brick
        # House offers...")
        out += [s.strip() for s in _SENTENCES.split(line) if s.strip()] if len(line) > 240 else [line]
    return out


def _walk(node, out: list[list[str]]) -> None:
    """Lines from a page's data blocks (schema.org JSON-LD): a menu section with its items and prices, and any
    description or answer written out in words."""
    if isinstance(node, list):
        for x in node:
            _walk(x, out)
        return
    if not isinstance(node, dict):
        return
    kind = node.get("@type")
    kinds = kind if isinstance(kind, list) else [kind]
    if "MenuSection" in kinds or "Menu" in kinds:
        items = node.get("hasMenuItem") or []
        items = items if isinstance(items, list) else [items]
        lines = [tidy(str(node.get("name") or "")), tidy(str(node.get("description") or ""))]
        for it in items:
            if not isinstance(it, dict):
                continue
            offer = it.get("offers") or {}
            offer = offer[0] if isinstance(offer, list) and offer else offer
            price = str((offer.get("price") if isinstance(offer, dict) else "") or "").strip()
            price = ("" if not price else price if price.startswith("$") else "$" + price)
            name = str(it.get("name") or "")
            lines.append(tidy(name if _PRICE.search(name) else f"{name} {price}"))
        if items:
            out.append([x for x in lines if x])
    for key in ("description", "text"):
        v = node.get(key)
        if isinstance(v, str) and len(v) > 20 and "MenuSection" not in kinds and "Menu" not in kinds:
            out.append([s.strip() for s in re.split(r"(?<=[.!?])\s+|(?<=[a-z]{3}[.!?])(?=[A-Z][a-z])",
                                                   tidy(htmllib.unescape(re.sub(r"<[^>]+>", " ", v)))) if s.strip()])
    for v in node.values():
        if isinstance(v, (dict, list)):
            _walk(v, out)


def data_blocks(page: str) -> list[list[str]]:
    out: list[list[str]] = []
    for m in re.finditer(r"<script[^>]*type\s*=\s*[\"']application/ld\+json[\"'][^>]*>(.*?)</script>", page, re.S | re.I):
        try:
            _walk(json.loads(htmllib.unescape(m.group(1)).strip()), out)
        except ValueError:
            continue
    return out


@dataclass
class Found:
    days: list[int]
    time: str                    # its hours as the registry reads them ("4:00 pm - 6:00 pm"), or "" for all day
    offer: str                   # what is shown: the page's words
    quote: str                   # the lines it stands in
    rank: int = 0                # how sure the reading is: 3 a discount in words, 2 a price beside a named deal,
    #                              1 the prices listed under a happy hour's heading on its own page
    name: str = ""               # the deal's name where the page gives it one ("happy hour", "taco tuesday")

    @property
    def key(self) -> str:
        return hashlib.sha1(f"{self.days}|{self.time}|{self.offer}".lower().encode()).hexdigest()[:10]


@dataclass
class Mention:
    said: str
    why: str


_ANY_DAY = re.compile(r"\b(?:" + _DAYS + r"|" + _ABBR + r")\b\.?", re.I)


def _same_offer(offer: str) -> str:
    """An offer without the days in it, to know it again under another day."""
    return " ".join(re.findall(r"[a-z0-9$%½/]+", _ANY_DAY.sub(" ", offer.lower())))


def moving_days(old: Optional[dict], deals: dict[str, dict], now: float) -> tuple[dict[str, dict], dict[str, dict]]:
    """(the deals that stand, the offers whose day is watched). An offer that stood under one day when the site was
    last read and stands under another now has a day that moves: the page prints the day it is read ("Tuesday" over
    its kids-eat-free rules on a Tuesday, "Wednesday" over them the day after), or the place has changed the day. It
    is held back, and stands once two readings a day apart give it the same day."""
    was: dict[str, list[dict]] = {}
    for d in (old or {}).get("deals") or []:
        was.setdefault(_same_offer(d["offer"]), []).append(d)
    watched = (old or {}).get("moved") or {}
    here = {(_same_offer(d["offer"]), tuple(d["days"])) for d in deals.values()}
    stand: dict[str, dict] = {}
    moved: dict[str, dict] = {}
    for key, d in deals.items():
        what, days = _same_offer(d["offer"]), list(d["days"])
        m = watched.get(what)
        seen = {"quote": d["quote"], "url": d["url"]}
        if len(days) != 1:
            stand[key] = d
        elif m and m["days"] == days and DAY <= now - m["at"] <= 6 * DAY:
            stand[key] = d                         # the same day at two readings a day apart: it is the deal's own
        elif m and m["days"] == days:              # read again too soon to tell, or after too long: the watch goes on,
            soon = now - m["at"] < DAY             # from the start when it has been long
            moved[what] = {**m, **seen, "at": m["at"] if soon else now, "times": m.get("times", 1) if soon else 1}
        elif m:
            moved[what] = {"days": days, "at": now, "times": m.get("times", 1) + 1, **seen}
        elif any(len(o["days"]) == 1 and o["days"] != days and (what, tuple(o["days"])) not in here
                 for o in was.get(what, [])):
            moved[what] = {"days": days, "at": now, "times": 1, **seen}
        else:
            stand[key] = d
    return stand, moved


def _watching(data: dict) -> bool:
    """An offer of the site's is watched for its day: its page is read again the next day."""
    return any(m.get("times", 1) < MOVES for m in (data.get("moved") or {}).values())


def _again(deals: Iterable[dict], today: date, now: float) -> float:
    """How long until a deal's page is read again: two days; one while a deal read on the very day it names has not
    been seen on another day (a page that prints today's name over its offer shows itself then)."""
    new = any(d["days"] == [today.weekday()] and now - d.get("since", d["checked_at"]) < DAY for d in deals)
    return DAY if new else RECHECK


def _focus(line: str, limit: int) -> str:
    """The line from where it can be shown with its offer, when `limit` characters from its start would stop short of
    it: from the first sentence that reaches the offer within the limit, or the first clause of one too long itself
    ("...plus your choice of iced tea or a fountain drink, all for just $10.99."). A start right at the price is no
    start: what the price is for has to come with it ("...Secret Sauce and House Cut Fries! $8", not "...$8")."""
    found = [m for m in (_OFF.search(line), _HH_PRICE.search(line), _PRICE.search(line)) if m]
    if not found or len(line) <= limit:
        return line
    offer = min(found, key=lambda m: m.start())
    if offer.end() <= limit - 10:
        return line
    for ends in ((". ", "! ", "? "), (", ", "; ", ": ", " - ", " • ", " | ")):
        starts = sorted(i + len(e) for e in ends for i in (m.start() for m in re.finditer(re.escape(e), line[:offer.start()])))
        fits = [at for at in starts if offer.end() - at <= limit - 10 and offer.start() - at >= 12]
        if fits:
            return "…" + line[fits[0]:]
    return "…" + line[line.rfind(" ", 0, max(1, offer.end() - (limit - 10))) + 1:]


def _told(line: str, limit: int) -> str:
    """An offer's line as it is shown, in `limit` characters, its offer among them."""
    text = _plain(_focus(line, limit))
    out = _shown(text, limit)
    offer = min((m for m in (_OFF.search(text), _HH_PRICE.search(text), _PRICE.search(text)) if m), key=lambda m: m.start(),
                default=None)
    if offer and offer.end() > len(out.rstrip("…")) and offer.end() <= limit:
        out = text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"      # a cut at a sentence's end fell short of it
    return out


_PICTURES = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200b\u200d]")
_ALL_DAY = re.compile(r"\ball (?:day|night|evening)\b|\bopen to close\b|\b(?:un)?til close\b|\bto close\b", re.I)
_SPLIT_DAYS = re.compile(r"(?<=[.!?;])\s+(?=(?:" + _DAYS + r")\s*:)", re.I)


def _plain(text: str) -> str:
    """A line as it is shown: no pictures, and ordinary letters where it was set in capitals."""
    text = tidy(_PICTURES.sub(" ", text))
    letters = [c for c in text if c.isalpha()]
    if len(letters) >= 8 and sum(c.isupper() for c in letters) / len(letters) >= 0.7:
        text = re.sub(r"(^|[.!?:]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), text.lower())
    if len(letters) < 8 and text.isupper() and _only_schedule(text):
        text = text.lower()                        # "MONDAY", a day's heading
    return re.sub(r"\b" + _DAYS + r"\b", lambda m: m.group(0).capitalize() if m.group(0).islower() else m.group(0), text,
                  flags=re.I)


def _prices_by_day(line: str) -> bool:
    """A line that gives a price day by day: two prices or more, and days that differ beside them ("$16.99 Monday -
    Friday • $18.99 Saturday"). "Wednesday: $10 burgers, $5 margaritas" names one day, and is that day's line."""
    text = _A_CHARGE.sub(" ", line)
    prices = list(_PRICE.finditer(text))
    if len(prices) < 2:
        return False
    cuts = [0, *(at for m in prices for at in (m.start(), m.end())), len(text)]
    said = [tuple(days_of(text[cuts[k]:cuts[k + 1]])) for k in range(0, len(cuts), 2)]      # the words between prices
    return len({days for days in said if days}) >= 2


def _hours(text: str, happy: bool) -> Optional[str]:
    """The deal's hours in words the registry reads ("" for none stated), or None when hours are written that can't be
    read, or that differ from one day to another."""
    windows, _ = time_windows(text)
    if len(windows) > 1 or (windows and _ALL_DAY.search(text) and len(days_of(text)) > 1):
        return None                                # "Mon & Tues 4-6 PM | Wed, all day": not the same hours every day
    if windows:
        said = lambda t: f"{t.hour % 12 or 12}:{t.minute:02d} {'am' if t.hour < 12 else 'pm'}"      # noqa: E731
        start, end = windows[0]
        return f"{said(start)} - {said(end)}" if start and end else f"after {said(start)}" if start else f"until {said(end)}"
    m = _BARE_RANGE.search(text)
    if m and happy:
        a, b = int(m.group(1)), int(m.group(3))
        if 1 <= a < b <= 11:                       # "happy hour 3-6": the afternoon
            return f"{a}:{m.group(2) or '00'} pm - {b}:{m.group(4) or '00'} pm"
    return None if (m or _CLOCK.search(text)) else ""


def _dated(*lines: str, today: date) -> bool:
    text = " ".join(lines)
    return bool(_ONE_TIME.search(text) or single_dates(text, today))


_OPEN_END = re.compile(r"(?:\boff|\bpriced?|:)\s*$", re.I)
_FOR_A_PRICE = re.compile(r"(?:\b\d+ (?:[\w'&+-]+ ){0,4}for|\bfor (?:just|only))\s*$|\bfor\s*$", re.I)
_T = r"\d{1,2}(?::\d\d)?"
_AP = r"\s*(?:a\.?m\.?|p\.?m\.?)"
# hours from one time to another, said as a clock says it: "4:00 PM - 7:00 PM", "3-6:30PM", "11AM-9PM", "9 PM - close"
_TIME_RANGE = re.compile(_T + _AP + r"\s*(?:-|–|—|to|until|till?|'?til)\s*(?:" + _T + r"|close|midnight|noon)|" +
                         _T + r"\s*(?:-|–|—|to)\s*" + _T + _AP, re.I)


def _price_led(line: str) -> bool:
    """Whether the line words its price as an offer does: the price first ("$5 margaritas", "Saturdays: $5 mimosas"),
    or "for" a price ("2 tacos for $5", "a burger and fries for just $12"). A menu puts the price last."""
    m = _PRICE.search(line)
    if not m:
        return False
    before = _A_CHARGE.sub(" ", line[:m.start()])
    if not re.search(r"[A-Za-z]", _SCHED_WORDS.sub(" ", _A_TIME.sub(" ", _NAMED.sub(" ", before)))):
        return True
    return bool(_FOR_A_PRICE.search(before))


# A line that opens with a deal's or an event's own name: "Steak Frites Night - come enjoy ...", "Wine Down Wednesday: ..."
_OWN_TITLE = re.compile(r"^((?:[A-Z][\w'&%-]* ){1,5}(?:Nights?|Hours?|Specials?|Brunch|Lunch|Dinner|" + _DAYS.replace("(?:", "(?i:", 1) +
                        r"))\s*(?:-|–|—|:|!)\s+\S")
_DAY_TITLE = re.compile(r"^((?:[A-Z][\w'&%-]* ){1,4}(?i:" + _DAYS + r"))\b")       # "Irish Tuesdays, come get lucky..."
_LIST_HEAD = re.compile(r"\b(?:daily|weekly|weekday|nightly|every ?day) (?:(?:drink|food|bar|happy hour) )?"
                        r"(?:specials?|deals?)\b", re.I)


def _bare_days(line: str) -> bool:
    """Whether the line is a day's heading and nothing more: "THURSDAY", "Monday - Friday"."""
    return _only_schedule(line) and not _CLOCK.search(line) and bool(days_of(line))


def _just_hours(line: str) -> bool:
    return _only_schedule(line) and bool(_TIME_RANGE.search(line)) and not days_of(line)


def read_lines(lines: list[str], sure: bool, today: date) -> tuple[list[Found], list[Mention]]:
    """The standing deals a run of lines states. Each line that states an offer (a discount in words, or a price) is
    read with the line that names its days: itself, or the nearest one just above it. A price alone counts beside a
    deal's name ("happy hour", "Taco Tuesday"), or under a list of specials where it is worded as an offer (the price
    first); the prices listed further below a deal's name count only where `sure`: on the deal's own page, or in a
    menu section of the page's data."""
    found: list[Found] = []
    mentions: list[Mention] = []
    # The last line that names a deal: {"i", "promo", "happy", "days"}. `days` is None for a heading that stands over
    # what follows ("Happy Hour", "Daily Specials"), and the days of the block it belongs to for a name inside one
    # day's block ("THURSDAY" / "Happy Hour all day"), which names nothing for another day. A list of specials goes on
    # under its heading a day at a time: "touch" is the last line that went on with it.
    cue: Optional[dict] = None
    head: Optional[dict] = None  # the last heading: a day's own name gives way to it again when the day changes
    day: Optional[tuple[int, list[int], int, bool]] = None       # the last line that names days; its days; where its
    #                               heading ends (the line of hours under it, when there is one); whether it is a row of
    #                               a table of hours ("Mon-Thu 3pm-12am" / "Fri 3pm-2am" / "Sun 1pm-10pm")
    row = -1                     # the last line that was nothing but days and their hours
    deal: Optional[dict] = None  # the deal being read, while its offer goes on over the next lines
    happy_cues: dict[int, bool] = {}        # each happy-hour line, and whether a deal came of it
    names: list[tuple[int, str]] = []        # each line that names a deal, and the name
    joined: set[int] = set()     # lines read as the end of the line before them
    twice: set[tuple[str, frozenset]] = set()      # deals whose hours the page gives two ways: (name, days)
    reach = MAX_LINES if sure else 3

    def close() -> None:
        nonlocal deal
        d, deal = deal, None
        if not d:
            return
        if d.get("not"):
            return                                 # what its offer runs on into makes it no deal: a code, points, a sign-up
        label = lines[d["label"]]
        parts = [(k, f"{lines[k]} {lines[d['joins'][k]]}" if k in d["joins"] else lines[k]) for k in d["offer"]]
        rest = [text for k, text in parts if k != d["label"]]
        if d["label"] in d["joins"]:
            label = f"{label} {lines[d['joins'][d['label']]]}"
        elif len(label) > 70 and d["label"] not in d["offer"]:
            # a long line that names the deal: its first part where that is short and has the name ("Tuesday Specials
            # - CRISPY TACO PLATE" of "... • It's Taco Tuesday every Tuesday at Anita's!"), or the name alone
            m, first = _NAMED.search(label), re.split(r"\s+[/|•·]\s+|(?<=[.!?])\s+", label)[0]
            label = first if m and m.end() <= len(first) <= 70 else m.group(0) if m else ""
        said = " ".join(text for _, text in parts)
        when = lines[d["day"]] + " " + said
        if d.get("twice"):
            twice.add((d["name"], frozenset(d["days"])))
            mentions.append(Mention(_shown(f"{_plain(when)} / {d['twice']}", 260), "it gives the deal's hours two ways"))
            return
        if d["happy"] and d["hours"] == "" and not _ALL_DAY.search(when + " " + lines[d["label"]]):
            mentions.append(Mention(_shown(_plain(when), 260), "its hours are not given, could not be read, or differ by day"))
            return
        # what is offered has to be said: a price, or "half price", with nothing to its name but the deal's own
        # ("$5 happy hour", "lunch specials $16") is no use to a person
        what = _SCHED_WORDS.sub(" ", _A_TIME.sub(" ", _PRICE.sub(" ", _OFF.sub(" ", _NAMED.sub(" ", said)))))
        if not re.search(r"[A-Za-z]{3}", what) and not re.search(r"\bkids?\b|\bfree\b", said, re.I):
            mentions.append(Mention(_shown(_plain(when), 260), "it gives the days but not what the offer is"))
            return
        if d["label"] in d["offer"]:
            label = _focus(label, 240 if not rest else 120)
        shown = _plain(label).rstrip(" .:") + (": " if label and rest else "") + \
            "; ".join(_told(x, 110) for x in rest[:4])
        used = sorted({d["label"], d["day"], d["hours_at"], *d["offer"][:4],
                       *(d["joins"][k] for k in d["offer"][:4] if k in d["joins"])})
        quote = _plain(" / ".join(_focus(lines[k], 200) if k in d["offer"] else lines[k] for k in used))
        quote = quote if len(quote) <= 260 else quote[:260].rsplit(" ", 1)[0] + "…"      # not at a sentence's end: the line
        #                                                                                 with the offer may be the last
        found.append(Found(d["days"], d["hours"], _shown(shown, 240), quote, d["rank"], d["name"]))

    def take(i: int) -> None:
        """Line i is part of the open deal's offer; an offer the page cuts in two ("1/2 off" / "bottles of wine") runs
        on into the next line."""
        deal["offer"].append(i)
        deal["last"] = i
        if len(deal["offer"]) > 1 and deal["hours"] == "" and _TIME_RANGE.search(lines[i]):
            deal["hours"] = _hours(lines[i], deal["happy"]) or ""      # "$4.5 wells! 4 pm - 11 pm" on the offer's second line
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        cut = min((m.start() for m in (_OFF.search(lines[i]), _PRICE.search(lines[i])) if m), default=0)
        has_item = bool(re.search(r"[A-Za-z]{3}", _SCHED_WORDS.sub(" ", _A_TIME.sub(" ", _NAMED.sub(" ", lines[i][:cut])))))
        if not has_item and _OPEN_END.search(lines[i]) and nxt and len(nxt) <= 80 and not days_of(nxt) and not _NAMED.search(nxt) \
                and not _PRICE.search(nxt) and not _OFF.search(nxt) and not _FOOT.search(nxt) and not _just_hours(nxt):
            deal["joins"][i] = deal["last"] = i + 1
            joined.add(i + 1)
            deal["not"] = deal.get("not") or bool(_NOT_A_DEAL.search(nxt))      # "5% off" / "Use NINJAMEM5 on online pickup orders"
        if head and "touch" in head and deal["last"] - head["touch"] <= reach + 1:
            head["touch"] = deal["last"]

    for i, line in enumerate(lines):
        if i in joined:
            continue
        named = _NAMED.search(line)
        if _FOOT.search(line) or (len(line) <= 40 and _OTHER.search(line) and not named and not _CUE.search(line)
                                  and not days_of(line)):
            close()
            cue = head = day = None                # the foot of the page, or the start of something else
            row = -1
            continue
        strong = bool(_OFF.search(line) or _HH_PRICE.search(line))
        priced = bool(_PRICE.search(_A_CHARGE.sub(" ", line)))
        days = [] if ((_OPEN.search(line) or _IS_OPEN.search(line)) and not named) else days_of(line)
        if named and _LIST_HEAD.search(line) and not days_of(_LIST_HEAD.sub(" ", line)):
            days = []                              # "Daily Specials" heads a list: it is not the days of what follows
        if days and day and day[0] == i - 1 and len(line) > 80 and set(day[1]) < set(days) and \
                (_bare_days(lines[i - 1]) or (cue is not None and cue["i"] == i - 1)):
            days = []                              # a sentence under a heading that names its day: the other days in
            #                                        it are talk ("recover from Saturday night")
        if named and len(days) > 1:
            own, first = days_of(named.group(0)), re.split(r"\s+[/|•·]\s+|(?<=[.!?])\s+", line)[0]
            if own and set(own) < set(days) and named.end() <= len(first) and set(days_of(first)) == set(own):
                days = own                         # "Friday Special - CHALUPA PLATE • ... • Our All Day Specials are available
                #                                    Tuesday through Friday!": the deal is Friday's, by its name
        if days and _two_sets(line):
            close()                                # "weekday pint deals 3-6 PM plus a Sunday Sad Hour with $6 pints": two
            continue                               # sets of days in one line, each with its own: not one deal's line
        if not days and not named and _just_hours(line):
            if deal and i == deal["last"] + 1:     # hours on a line of their own, right under an offer: they are its
                if deal["hours"] == "" and not _ALL_DAY.search(" ".join(lines[k] for k in (deal["label"], *deal["offer"]))):
                    deal["hours"] = _hours(line, deal["happy"]) or ""
                if cue and cue["i"] in (deal["label"], *deal["offer"]):
                    cue = head                     # hours, and the next line begins another offer under another name
                close()
                continue
            if day and i == day[2] + 1 and not _PRICE.search(lines[day[0]]) and not _OFF.search(lines[day[0]]):
                said, clock = _hours(lines[day[0]], False), _hours(line, False)
                if said and clock and " - " in clock and said != clock and deal and deal["hours"] == said \
                        and set(deal["days"]) == set(day[1]):
                    deal["twice"] = line           # "Monday-Friday | 3 PM-7 PM" over a clock that says 4 to 6
                day = (day[0], day[1], i, day[3])  # ...or right under a line of days that states no offer: its hours
                continue
        if day and i == day[2] + 1 and not days and not named and _A_NOTE.match(line):
            day = (day[0], day[1], i, day[3])      # "Dine-in Only" right under the line of days: part of the heading
            continue
        if named and _HAPPY.search(line):
            happy_cues.setdefault(i, False)        # for the person's list, if no deal comes of it
        # A sentence that only mentions a deal's name ("let Happy Hour handle the rest") names nothing that follows.
        if named and (len(line) <= 45 or days or strong or priced):
            # under a day's own heading ("THURSDAY"), a name is that day's, until the next line of days
            under = day if day and 0 < i - day[0] <= 12 and _bare_days(lines[day[0]]) else None
            if _PROMO.search(line):
                names.append((i, _PROMO.search(line).group(0).lower()))
            new = {"i": i, "promo": bool(_PROMO.search(line)), "happy": bool(_HAPPY.search(line)),
                   "days": days or (under[1] if under else None),
                   "offer": strong or priced}      # its own line states the offer: the menu under it is not the deal's
            # ...and a sentence about "drink specials" inside a named deal's block, on its days, is still that deal
            inside = cue and cue["promo"] and not new["promo"] and cue["days"] and i - cue["i"] <= 3 and \
                set(new["days"] or cue["days"]) == set(cue["days"])
            if not inside:
                cue = new
                if cue["days"] is None:
                    head = cue
                    if not cue["promo"]:
                        cue["touch"] = i
        if days:
            if deal and deal["day"] != i:
                if set(days) != set(deal["days"]):
                    close()                        # another line of days begins another deal
                elif deal["hours"] == "" and not (strong or priced):
                    deal["hours"] = _hours(line, deal["happy"]) or ""      # the same days again, with the deal's hours
            if cue and cue["days"] and set(cue["days"]) != set(days):
                cue = head                         # the name stood in another day's block
            if head and "touch" in head and i - head["touch"] <= reach:
                head["touch"] = i                  # the list under the heading goes on
            # Lines of nothing but days and hours, one under another, are a table: the hours a place is open, or a
            # deal's hours that differ by day. Neither gives the days of the offer under it.
            is_row = _only_schedule(line) and bool(_TIME_RANGE.search(line))
            day = (i, days, i, is_row and row == i - 1)
            row = i if is_row else row
        elif deal and not (strong or priced) and _TIME_RANGE.search(line):
            close()                                # hours that are not the deal's own: something else begins
        if not (strong or priced) or _NOT_A_DEAL.search(line):
            continue
        led = priced and _price_led(line)
        other = _PROMO.search(line)                # "$1 Wing Night" under Friday's ladies' night is another deal
        if deal and i - deal["last"] <= 2 and not days and not (other and other.group(0).lower() != deal["name"]) and \
                (strong or led or (deal["listed"] and not deal["inline"] and not deal["led"])):
            take(i)                                # the offer goes on: more of it, or the items listed under its name
            deal["led"] = deal["led"] or (led and not strong)
            continue                               # (a menu's "Cocktails $10" does not go on from "$7 margaritas")
        close()
        if len({m.group(0).lower() for m in _NAMED.finditer(line)}) >= 2:
            continue                               # several deals told in one sentence: none can be read for its days
        near_cue = next((c for c in (cue, head) if c and i - c.get("touch", c["i"]) <= reach), None)
        near_day = day if day and (i == day[0] or i - day[2] <= (3 if near_cue and day[0] >= near_cue["i"] else 1)) else None
        if not near_day:
            continue
        if near_cue and near_cue["i"] != i and near_day[0] == i:
            # A line with days and an offer of its own, under a line that names a deal and states that deal's offer.
            # It is another deal, read and not under that name, in two cases. The name's line was read as a deal of
            # another day ("Wednesday: ..." / "Kids eat free with an adult entree" / "Thursday: $1 off drafts"). Or
            # the line tells its offer first and its days after, as a deal of its own does ("Happy Hour, $6
            # Margaritas, $6 house Wine" / "$6 house Margaritas! every Wednesday, 3-10pm"); a line that opens with
            # days and hours gives the named deal's own ("Ladies Night: $5 martinis" / "Every Thursday 6 - 10pm...").
            first = min((m.start() for m in (_OFF.search(line), _HH_PRICE.search(line), _PRICE.search(line)) if m), default=0)
            told_first = bool(_ANY_DAY.search(line)) and first < _ANY_DAY.search(line).start()
            # ...and so does a line with words of its own before its offer: a subject ("Kids eat Free! Buy One Adult
            # Entree..." / "Come on by for our All You Can Eat Salad and Pizza buffet Mon-Fri 11am-2pm for only
            # $14.95!"), or a name that opens with its day ("Happy Hour $1 off all Beers..." / "Sunday Funday
            # 11am-Close $1 off Domestics and Wells"). Days and hours alone before the offer are the named deal's.
            told_first = told_first or bool(re.search(r"[A-Za-z]{3}", _SCHED_WORDS.sub(" ", _A_TIME.sub(" ", line[:first]))))
            # ...or the line opens with a name of its own for its day ("Tequila Tuesdays" / "Irish Tuesdays, come get
            # lucky with $6 pints of Guinness").
            # Then the line is told under its own name, as a price beside a deal's name is.
            title, above_it = _DAY_TITLE.match(line), _PROMO.search(lines[near_cue["i"]])
            if title and above_it and above_it.group(0).lower() not in title.group(1).lower() and \
                    re.search(r"[A-Za-z]{3}", _SCHED_WORDS.sub(" ", title.group(1))):      # "Every Thursday" is no name
                near_cue = {"i": i, "promo": True, "happy": False, "days": near_day[1], "offer": True, "title": title.group(1)}
            elif (near_cue.get("read") is not None and set(near_cue["read"]) != set(near_day[1])) or \
                    (near_cue["offer"] and near_cue["days"] is None and told_first):
                near_cue = {**near_cue, "promo": False, "happy": False}
        if near_cue and near_cue["i"] != i and re.search(r"\ball[- ]day\b", line, re.I) and \
                " - " in (_hours(lines[near_cue["i"]], False) or ""):
            near_cue = {**near_cue, "promo": False, "happy": False}      # "Happy Hour 3PM-6PM!" / "$1 oysters all-day every
            #                                                              Tuesday": the name with hours is another deal's
        above = lines[near_day[0]]
        if near_day[0] != i and _prices_by_day(above) and not (near_cue and near_cue["i"] == near_day[0]):
            continue                               # "$16.99 Monday - Friday • $18.99 Saturday" says what a price is on
            #                                        which days: it is no heading for the line under it
        window = _hours(above, False) or ""
        if " - " in window and near_day[0] != i:
            if re.search(r"\ball[- ]day\b", line, re.I):
                continue                           # "available all day" under "4:00 to 7:00pm": not this deal's line
            if near_cue and near_cue["i"] != near_day[0] and re.search(r"\ball[- ]day\b", lines[near_cue["i"]], re.I):
                near_cue = None                    # "ALL DAY HAPPY HOUR" over "WEDNESDAY (4PM-7PM)": another block's name
        promo = bool(near_cue and near_cue["promo"])
        name = (near_cue.get("title") or _PROMO.search(lines[near_cue["i"]]).group(0)).lower() if promo else ""
        if promo and near_day[0] < near_cue["i"] and (_CLOCK.search(above) or near_day[2] != near_day[0]) and \
                not any(j < near_day[0] and near_day[0] - j <= reach and was == name for j, was in names):
            # Days with hours on a line above a deal's name are not the deal's: the hours the place is open stand
            # there as often as not ("Sunday 1pm - 10pm" / "Happy Hour- $7 fish n' chips"). They are the deal's when
            # its name stands above them too ("Main Bar Happy Hour" / "Tue - Thu | 3PM - 6PM" / "...our Happy Hour.
            # Enjoy $2 off..."). A line of days without hours over the name ("THURSDAY" / "Happy Hour all day",
            # "Friday plans? Consider them poured." / "...Ladies Night...") gives it its day.
            if near_cue["happy"]:
                happy_cues[near_cue["i"]] = True
                mentions.append(Mention(_shown(_plain(above + " " + line), 260),
                                        "its hours are not given, could not be read, or differ by day"))
            continue
        title = _OWN_TITLE.match(line)
        if title and near_day[0] != i and _NAMED.search(above) and \
                _NAMED.search(above).group(0).lower() not in title.group(1).lower():
            continue                               # "Steak Frites Night - ..." under "Weekday Lunch Special": another
            #                                        deal's line, run on from the card above it
        if near_day[3]:                            # the last row of a table of hours, right above the offer
            if near_cue and near_cue["happy"]:
                happy_cues[near_cue["i"]] = True
                mentions.append(Mention(_shown(_plain(lines[near_day[0]] + " " + line), 260),
                                        "its hours are not given, could not be read, or differ by day"))
            continue
        if strong:
            rank = 3
        elif promo and i - max(near_cue["i"], near_day[2]) <= 1 and (i == near_cue["i"] or led or not near_cue["offer"]):
            rank = 2                               # a price on the deal's own line, or the line under it
        elif near_cue and led and i - near_day[2] <= 1:
            rank = 2                               # under a list of specials, an offer by its wording: the price first
        elif promo and sure and not near_cue["offer"]:
            rank = 1                               # the prices listed under the deal's name, on the deal's own page
        else:
            continue
        label = near_cue["i"] if promo else near_day[0]    # "Happy Hour", not the "Specials" a list stands under
        head_line = lines[near_cue["i"]] if near_cue else ""
        if _dated(head_line, lines[label], lines[near_day[0]], line, today=today) or _NOT_A_DEAL.search(lines[label]):
            continue
        happy = bool(near_cue and near_cue["happy"])
        hours = _hours(lines[near_day[0]], happy)
        if hours == "" and near_day[2] != near_day[0]:
            hours = _hours(lines[near_day[2]], happy)
        if hours == "" and near_day[0] != i:
            hours = _hours(line, happy)
        if near_cue and near_cue["happy"]:
            happy_cues[near_cue["i"]] = True
        if hours is None:
            when = lines[near_day[0]] + ("" if near_day[0] == i else " " + line)
            mentions.append(Mention(_shown(_plain(when), 260), "its hours are not given, could not be read, or differ by day"))
            continue
        deal = {"label": label, "day": near_day[0], "hours_at": near_day[2], "days": near_day[1], "hours": hours,
                "offer": [], "joins": {},
                "rank": rank, "happy": happy, "last": i,
                "inline": label == i and not _HH_PRICE.search(line),   # the offer is on the deal's own line
                "led": led and not strong,         # ...and is worded as an offer, the price first
                "listed": promo or bool(_HH_PRICE.search(line)),       # prices listed below belong to it
                "name": name}
        if promo and label == i and near_day[0] != i:
            near_cue["read"] = near_day[1]         # the name's own line is this deal, on the days of a line above it
        take(i)
    close()
    found = [f for f in found if (f.name, frozenset(f.days)) not in twice]       # said once right and once not: not shown
    for i, used in happy_cues.items():
        if used:
            continue
        after = lines[i:i + 4]
        said = _shown(_plain(" ".join(after[:2])), 260)
        if _dated(*after[:2], today=today):
            continue
        when = " ".join(x for x in after[:3] if not _OPEN.search(x) or _NAMED.search(x))
        has_days = bool(days_of(when))
        # The same deal on the same days with other hours, somewhere else on the page (its foot, as often as not):
        # the page says two things, and which is right is for a person to say.
        name, hours = _PROMO.search(lines[i]).group(0).lower(), _hours(when, True)
        other = [f for f in found if has_days and hours and f.time and f.time != hours and f.name == name
                 and set(f.days) == set(days_of(when))]
        if other:
            found[:] = [f for f in found if f not in other]
            mentions.append(Mention(_shown(f"{other[0].quote} / {_plain(when)}", 260), "it gives the deal's hours two ways"))
            continue
        prices = any(_PRICE.search(x) for x in lines[i:i + MAX_LINES])
        mentions.append(Mention(said, "prices follow, but they may be the regular menu's" if prices and has_days else
                                "it gives the days but not what the offer is" if has_days else
                                "it gives neither the days nor the offer"))
    return found, mentions


_PART = re.compile(r"\s+[/|•·]\s+")              # what sets the entries of a list apart...
_CLAUSE = re.compile(r"[,;]\s+(?:and\s+)?")     # ...and the clauses of a sentence


def _statements(line: str) -> list[str]:
    """A line that lists what a place has on, day by day, is several statements, and its offer is one day's: "Hand
    tossed pizza / $2.99 Taco Tuesdays / Karaoke Tuesday / Open mic Wednesday / Live bands Thursday to Sunday", or
    "Tuesday Trivia, Open Mic & Margarita specials on Wednesday, $4 Texas Drafts & $5 Wine specials every Thursday,
    Karaoke Fridays". Its parts are each a line of their own when every part that states an offer names its own days
    and its own item, the parts name different days, and every other part that names days names a thing with them.
    The clauses of a sentence, set apart by commas, are parts only when each of them names days: an offer's own
    items are told with commas too ("$4 well drinks, Fireball shots, ...").
    What keeps together: a table's row ("Monday - Friday | 3pm - 6pm | $5 wells": the offer names no day of its
    own), a deal's days and hours with its offers ("Happy hour Monday - Thursday 3-6pm, Friday 3-7pm: $5 wells": a
    part is nothing but when), and a price given day by day ("$16.99 Monday - Friday • $18.99 Saturday": no part
    names an item)."""
    def thing(p: str, *more) -> bool:              # the part has words of its own, besides when (and what `more` takes away)
        for rx in (_SCHED_WORDS, _A_TIME, *more):
            p = rx.sub(" ", p)
        return bool(re.search(r"[A-Za-z]{3}", p))
    for apart, each in ((_PART, False), (_CLAUSE, True)):
        parts = [p.strip() for p in apart.split(line) if p.strip()]
        if len(parts) < 2 or (each and not all(days_of(p) for p in parts)):
            continue
        offers = [p for p in parts if _OFF.search(p) or _HH_PRICE.search(p) or _PRICE.search(_A_CHARGE.sub(" ", p))]
        others = [p for p in parts if p not in offers and days_of(p)]
        named = {tuple(days_of(p)) for p in parts} - {()}
        if offers and len(named) >= 2 and all(days_of(p) and thing(p, _PRICE, _OFF) for p in offers) and \
                all(thing(p, _NAMED) for p in others):
            return parts
    return [line]


def read_page(page: str, url: str, today: date) -> tuple[list[Found], list[Mention]]:
    """Every standing deal the page states, and what it says of one without stating it in full."""
    path = urlsplit(url).path.lower()
    title = " ".join(re.findall(r"<(?:title|h1)\b[^>]*>(.*?)</(?:title|h1)>", page, re.S | re.I))
    own_page = bool(re.search(r"happy.?hour|social.?hour|specials", path + " " + re.sub(r"<[^>]+>", " ", title), re.I))
    found: list[Found] = []
    mentions: list[Mention] = []
    for block in data_blocks(page):                # a menu section in the page's data: its prices are the deal's
        f, m = read_lines(block, True, today)
        found += f
        mentions += m
    lines = [piece for line in lines_of(page) for part in _SPLIT_DAYS.split(line) for piece in _statements(part)]
    f, m = read_lines(lines, own_page, today)
    # the same offer at the same hours, told a day at a time ("Monday" / "Happy Hour! ..." / "Tuesday" / the same
    # again), is one deal on those days
    one: dict[tuple[str, str], Found] = {}
    for x in found + f:
        same = one.setdefault((x.offer, x.time), x)
        if same is not x:
            same.days = sorted(set(same.days) | set(x.days))
            same.rank = max(same.rank, x.rank)
    return list(one.values()), mentions + m


_LINK = re.compile(r"<a\b[^>]*?\bhref\s*=\s*[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", re.S | re.I)
_SKIP_LINK = re.compile(r"gift|cater|private|career|job|contact|about|reserv|press|blog|shop|merch|privacy|terms|login|"
                        r"account|cart|order|delivery|newsletter|gallery|photo", re.I)
_FILE = re.compile(r"\.(?:pdf|jpe?g|png|gif|webp|docx?)(?:$|\?)", re.I)
_POSTS = re.compile(r"/(?:blog|news|latest-news|press|posts?|articles?|stories|archive)(?:/|$)", re.I)


def old_news(url: str, today: date) -> bool:
    """Whether the page was news once: a post, or an address with a past year in it. What it says may no longer hold."""
    path = urlsplit(url).path
    return bool(_POSTS.search(path)) or any(int(y) < today.year for y in re.findall(r"(?<!\d)(20\d\d)(?!\d)", path))


def _weight(words: str) -> float:
    if re.search(r"happy.?hours?|social.?hours?", words, re.I):
        return 3
    if re.search(r"\bspecials\b|\b(?:daily|weekly|drink|food|lunch|dinner) specials?\b|\bdeals\b", words, re.I):
        return 2
    if re.search(r"menus?|drinks?|cocktails?|\bbar\b|food|eat\b|offers|promotions?", words, re.I):
        return 1
    return 0


def same_site(host: str, url: str) -> bool:
    other = host_of(url)
    return other == host or other.endswith("." + host) or host.endswith("." + other)


def deal_links(page: str, base: str, host: str, today: Optional[date] = None) -> tuple[list[tuple[float, str]], list[str]]:
    """(pages of the same site that its links name as a happy hour, specials or menus, the likeliest first; files that
    are linked as one and can't be read as a page)."""
    today = today or date.today()
    best: dict[str, float] = {}
    files: list[str] = []
    for href, inner in _LINK.findall(page):
        text = tidy(htmllib.unescape(re.sub(r"<[^>]+>", " ", inner)))
        if re.match(r"(?:mailto|tel|javascript|sms):", href.strip(), re.I):
            continue
        url = urljoin(base, htmllib.unescape(href.strip()))
        parts = urlsplit(url)
        w = max(_weight(text), _weight(parts.path.replace("-", " ").replace("_", " ")))
        if not w:
            continue
        if _FILE.search(parts.path):
            if w >= 2:
                files.append(url)
            continue
        if not same_site(host, url) or (w < 2 and _SKIP_LINK.search(parts.path + " " + text)) or old_news(url, today):
            continue
        url = parts._replace(fragment="").geturl()
        if url.rstrip("/") != base.rstrip("/"):
            best[url] = max(best.get(url, 0), w)
    return sorted(((w, u) for u, w in best.items()), key=lambda x: (-x[0], len(x[1]), x[1])), files


_BRANCH = re.compile(r"/locations?/([\w-]{3,})", re.I)
# "Monday at Montrose: ...", "Tuesday at Washington: ...": a deal that says which of the site's places it is at
_AT_PLACE = re.compile(r"^(?i:" + _DAYS + r"|daily|every ?day|weekdays?|weekends?)\s+(?:at|@)\s+"
                       r"(?!Noon\b|Midnight\b|Open\b|Close\b)([A-Z][\w'&-]+)")


def several_places(page: str) -> bool:
    """Whether the site is several places' site: it links a page for each, or a page that lists them."""
    branches, cities, listed = set(), set(), False
    for href, inner in _LINK.findall(page):
        text = tidy(htmllib.unescape(re.sub(r"<[^>]+>", " ", inner)))
        m = _BRANCH.search(href)
        if m:
            branches.add(m.group(1).lower())
        if re.fullmatch(r"[A-Z][A-Za-z .'-]{2,24}, [A-Z]{2}", text):
            cities.add(text)                       # "Austin, TX" and "Chicago, IL": a link for each city it is in
        listed = listed or text.lower() in ("locations", "our locations", "all locations", "find a location")
    return len(branches) >= 2 or len(cities) >= 2 or listed


# --- the reader --------------------------------------------------------------------------------------------------
class _Stop(Exception):
    """A page that could not be read: why, how long the site is left alone if it was the first one, and whether the
    page is no more (as against one that did not answer today)."""

    def __init__(self, note: str, ttl_s: float, gone: bool = False):
        super().__init__(note)
        self.note, self.ttl_s, self.gone = note, ttl_s, gone


@dataclass
class PlacesRead:
    """What one build's reading came to."""
    sites: int = 0
    read: int = 0                                  # read over the network in this build
    waiting: int = 0                               # never read, and not reached by this build
    with_deal: int = 0
    deals: int = 0
    to_check: int = 0
    notes: Counter = field(default_factory=Counter)
    new: list[dict] = field(default_factory=list)  # what the sites read in this build said: {"place", "site", + a deal
    #                                                (days, time, offer, url) or a mention (why, url)}, for the log;
    #                                                "again" marks a site read before, under older rules
    lost: list[dict] = field(default_factory=list)  # sites that had a deal and have none after this build's reading
    stale: list[dict] = field(default_factory=list)  # sites whose deals stand as read under older rules: {"place", "site",
    #                                                  "note" (why it was not read again), "deals", "read" (when)}


class PlaceSites:
    def __init__(self, http: PoliteClient, covered: Iterable[str] = (), known: Iterable[tuple[str, float, float]] = ()):
        self.http = http
        self.covered = frozenset(covered)          # sites the registry has an entry for already
        self.known = list(known)                   # ...and the places its entries are at: (name folded, lat, lon)
        self.on_map: Optional[frozenset[str]] = None      # the sites of the places on the map, once it has been read
        self.clock = time.monotonic                # tests replace it

    async def directory(self) -> tuple[dict[str, PlaceSite], Counter, str]:
        """(the places on the map with a site of their own, by site; how the others were left out; "" or why the map
        could not be read)."""
        why = []
        for url in OVERPASS:
            server = urlsplit(url).hostname
            try:
                r = await self.http.get(url, {"data": QUERY}, ttl_s=MAP_TTL, timeout_s=900, headers=OVERPASS_HEADERS)
            except FetchError as e:
                why.append(f"{server}: {e.reason}")
                continue
            if r.status != 200:
                why.append(f"{server}: HTTP {r.status}")
                continue
            try:
                sites, left = parse_map(r.json(), self.covered, self.known)
            except ValueError:
                why.append(f"{server}: its answer could not be read")
                continue
            self.on_map = frozenset(sites)
            return sites, left, ""
        return {}, Counter(), "; ".join(why)

    # -- what is remembered --------------------------------------------------------------------------------------
    def kept(self, host: str) -> tuple[Optional[dict], Optional[CachedResponse]]:
        rec = self.http.store.cache_get(KEY + host)
        if rec is None:
            return None, None
        try:
            return json.loads(rec.body), rec
        except ValueError:
            return None, None

    def _keep(self, site: PlaceSite, data: dict, ttl_s: float) -> dict:
        now = time.time()
        data = {"name": site.name, "kind": site.kind, "lat": site.lat, "lon": site.lon, "address": site.address,
                "url": site.url, "rules": RULES, **data}
        self.http.store.cache_put(KEY + site.host, CachedResponse(site.url, 200, "application/json", site.url,
                                                                  json.dumps(data).encode(), now,
                                                                  now + _spread(site.host, ttl_s)))
        return data

    def need(self, site: PlaceSite) -> int:
        """What the site needs from this build: 0 nothing (what is kept is fresh), 1 its deal's page read again,
        2 a first read, 3 another look at a site that stated no deal or could not be read."""
        data, rec = self.kept(site.host)
        if rec is None or data is None:
            return 2
        due = bool(data.get("deals")) or _watching(data)       # its page is read again, outside the build's 150
        if data.get("rules") != RULES:             # read under older rules: its deals now, the rest as its turn comes
            if not due:
                return 3
            return 0 if data.get("tried") and rec.fresh else 1     # ...unless it did not answer: then when it may be asked
        if rec.fresh:
            return 0
        return 1 if due else 3

    # -- one site ------------------------------------------------------------------------------------------------
    async def _get(self, site: PlaceSite, url: str) -> tuple[str, str]:
        """(where the page was, its text). The page itself is not kept: what it said is, in a few lines."""
        if await self.http.turns_away_ai(url):
            raise _Stop("the site's robots.txt turns away AI assistants", FAILED_TTL)
        try:
            r = await self.http.get(url, ttl_s=60.0, html=True, use_cache=False, timeout_s=15.0)
        except Blocked:
            raise _Stop("the site answered with a bot check", FAILED_TTL)
        except Disallowed as e:
            raise _Stop(e.reason, FAILED_TTL)
        except FetchError as e:
            raise _Stop(f"the site could not be read ({e.reason})", ERROR_TTL)
        now = time.time()
        self.http.store.cache_put(r.url, CachedResponse(r.url, r.status, "text/html", r.final_url,
                                                        b"<!-- slomp: read for its standing deals, not kept -->", now, now))
        if r.status != 200:
            raise _Stop(f"the site answered HTTP {r.status}", FAILED_TTL if r.status in (202, 401, 403, 404, 410) else ERROR_TTL,
                        gone=r.status in (404, 410))
        if not same_site(site.host, r.final_url or url):
            raise _Stop("its address leads to another site", FAILED_TTL)
        if "html" not in (r.content_type or "html").lower() and not r.text.lstrip()[:200].lower().startswith(("<!doctype", "<html")):
            raise _Stop("its address is a file, not a page", FAILED_TTL)
        return r.final_url or url, r.text

    async def _listed(self, site: PlaceSite, base: str, today: date) -> Optional[str]:
        """The page the site's own sitemap lists as its happy hour or its specials, when its links name none."""
        try:
            # what a robots.txt gives as its sitemap is anything at all: an address of this site, or it is not used
            maps = [urljoin(base, m.strip()) for m in await self.http.sitemaps(base)] + [urljoin(base, "/sitemap.xml")]
            first = next(m for m in maps if urlsplit(m).scheme in ("http", "https") and same_site(site.host, m))
            if await self.http.turns_away_ai(first):
                return None
            r = await self.http.get(first, ttl_s=60.0, use_cache=False, timeout_s=15.0)
        except (FetchError, ValueError, StopIteration):
            return None
        if r.status != 200:
            return None
        urls = [htmllib.unescape(u) for u in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", r.text)]
        ranked = sorted((u for u in urls if same_site(site.host, u) and not _FILE.search(u) and not old_news(u, today)
                         and _weight(urlsplit(u).path.replace("-", " ")) >= 2),
                        key=lambda u: (-_weight(urlsplit(u).path.replace("-", " ")), len(u)))
        return ranked[0] if ranked else None

    async def read(self, site: PlaceSite, today: Optional[date] = None) -> dict:
        """Read the site for the standing deals it states, and keep what it said."""
        today = today or date.today()
        old, _ = self.kept(site.host)              # what the site said when it was last read
        found: list[tuple[Found, str]] = []
        mentions: list[dict] = []
        todo, seen, pages = [(9.0, site.url)], set(), 0
        while todo and pages < MAX_PAGES:
            weight, url = todo.pop(0)
            if url.rstrip("/") in seen or (weight < 2 and found):      # a menu is read only while no deal is found
                continue
            seen.add(url.rstrip("/"))
            try:
                at, page = await self._get(site, url)
            except _Stop as e:
                if not pages and not seen - {url.rstrip("/")}:
                    return self._keep(site, {"note": e.note, "deals": [], "mentions": [], "pages": 0, "wait": e.ttl_s}, e.ttl_s)
                continue
            pages += 1
            seen.add(at.rstrip("/"))
            got, said = read_page(page, at, today)
            found += [(f, at) for f in got]
            mentions += [{"url": at, "said": m.said, "why": m.why} for m in said]
            links, files = deal_links(page, at, site.host, today)
            mentions += [{"url": f, "said": "", "why": "its happy hour or specials menu is a file, not a page"}
                         for f in files[:1]]
            if pages == 1:
                if several_places(page):
                    if not _BRANCH.search(urlsplit(site.url).path):
                        return self._keep(site, {"note": "its site serves several places", "deals": [], "mentions": [],
                                                 "pages": 1}, NOTHING_TTL)
                    continue                       # the map gives one branch's own page: that page speaks for it
                # A place whose address is a page inside a bigger site (a hotel's restaurant, a branch): the pages
                # under that address are its own, and the rest of the site speaks for other places.
                inside = urlsplit(site.url).path.rstrip("/")
                inside = "" if re.fullmatch(r"(?:/(?:home|index(?:\.\w+)?|en|en-us))?", inside, re.I) else inside
                links = [(w, u) for w, u in links if urlsplit(u).path.startswith(inside + "/")]
                todo += links[:MAX_PAGES - 1]      # the pages its links name, the likeliest first
                if not inside and not any(w >= 2 for w, _ in links) and not found:
                    listed = await self._listed(site, at, today)
                    if listed:
                        todo.insert(0, (3.0, listed))
        # Deals that say which place each is at, and name more than one: the site is several places' after all, and
        # the map has it once.
        if len({m.group(1).lower() for f, _ in found for m in [_AT_PLACE.match(f.offer)] if m}) >= 2:
            return self._keep(site, {"note": "its site serves several places", "deals": [], "mentions": [], "pages": pages},
                              NOTHING_TTL)
        deals: dict[str, dict] = {}
        for f, at in sorted(found, key=lambda x: (-x[0].rank, -len(x[0].time), x[1])):
            same = next((d for d in deals.values() if d["days"] == f.days and (d["time"] == f.time or not f.time)), None)
            if same or len(deals) >= PER_SITE:
                continue
            deals[f.key] = {"key": f.key, "days": f.days, "time": f.time, "offer": f.offer, "quote": f.quote,
                            "url": at, "checked_at": time.time()}
        now = time.time()
        first = {d["key"]: d.get("since", d["checked_at"]) for d in (old or {}).get("deals") or []}
        for d in deals.values():
            d["since"] = first.get(d["key"], now)  # when this offer was first read on these days
        deals, moved = moving_days(old, deals, now)
        said: dict[tuple, dict] = {(WHY_MOVED, m["quote"][:60]): {"url": m["url"], "said": m["quote"], "why": WHY_MOVED}
                                   for m in moved.values()}
        # the likeliest to be settled by a look come first: three are kept
        for m in sorted(mentions, key=lambda m: ("two ways" not in m["why"], "the days but" not in m["why"],
                                                 "file" not in m["why"], len(m["said"]))):
            said.setdefault((m["why"], m["said"][:60]), m)
        note = "" if deals else WHY_MOVED if moved else "it names a deal without its days or its offer" if said else \
            "its pages state no standing deal"
        data = {"note": note, "deals": list(deals.values()), "mentions": [] if deals else list(said.values())[:3],
                "pages": pages, "moved": moved}
        return self._keep(site, data, DAY if _watching(data) else _again(deals.values(), today, now) if deals else NOTHING_TTL)

    async def recheck(self, site: PlaceSite, today: Optional[date] = None) -> dict:
        """Read a found deal's page again. The deal stands while the page still states it; when the page can't be
        read, the last reading stands until it is LIVE_DAYS old."""
        today = today or date.today()
        data, _ = self.kept(site.host)
        if (data or {}).get("rules") != RULES:     # read under older rules: the site is read afresh
            got = await self.read(site, today)
            live = [d for d in (data or {}).get("deals") or [] if time.time() - d["checked_at"] <= LIVE_DAYS * DAY]
            if live and not got.get("deals") and not got.get("pages"):
                # ...and when it does not answer today, what was read stands as it was read, for as long as it may,
                # like any deal whose page can't be read. The site is tried again in the next build, or in two days
                # when it turned the reader away (a bot check, its robots.txt).
                refused = (got.get("wait") or 0) >= FAILED_TTL
                return self._keep(site, {**data, "deals": live, "rules": data.get("rules"), "tried": True,
                                         "note": got.get("note") or "the site could not be read"},
                                  RECHECK if refused else SOON)
            return got
        deals = list((data or {}).get("deals") or [])
        if not deals or _watching(data or {}):
            return await self.read(site, today)    # an offer watched for its day: the site is read afresh
        kept, gone = [], False
        for url in dict.fromkeys(d["url"] for d in deals):
            mine = [d for d in deals if d["url"] == url]
            try:
                at, page = await self._get(site, url)
            except _Stop as e:
                if e.gone:
                    gone = True                    # the page is no more: the deal does not outlive it
                else:
                    kept += mine                   # unreadable today: what was read stands, for as long as it may
                continue
            now_there = {f.key for f in read_page(page, at, today)[0]}
            for d in mine:
                if d["key"] in now_there:
                    kept.append({**d, "since": d.get("since", d["checked_at"]), "checked_at": time.time()})
                else:
                    gone = True
        if gone:
            return await self.read(site, today)    # the page changed, or is no more: read the site afresh
        live = [d for d in kept if time.time() - d["checked_at"] <= LIVE_DAYS * DAY]
        return self._keep(site, {**(data or {}), "deals": live, "note": "" if live else "its deal's page could not be read"},
                          _again(live, today, time.time()) if live else ERROR_TTL)

    # -- a build's reading ---------------------------------------------------------------------------------------
    async def read_all(self, sites: Iterable[PlaceSite], budget: Optional[int] = None, at_once: int = 12,
                       today: Optional[date] = None) -> PlacesRead:
        """Read what this build may: every found deal that has fallen due, then at most `budget` sites never read
        (the densest places first) or due another look. The rest keep what is remembered of them."""
        sites = list(sites)
        budget = PLACES_PER_BUILD if budget is None else budget
        needs = {s.host: self.need(s) for s in sites}
        order = lambda s: (-s.around, hashlib.sha1(s.host.encode()).hexdigest())      # noqa: E731
        again = [s for s in sites if needs[s.host] == 1]
        fresh = sorted((s for s in sites if needs[s.host] == 2), key=order)
        later = sorted((s for s in sites if needs[s.host] == 3), key=order)
        todo = again + (fresh + later)[:max(0, budget)]
        gate, end = asyncio.Semaphore(at_once), self.clock() + READ_FOR_S
        out = PlacesRead(sites=len(sites))

        async def one(s: PlaceSite) -> None:
            async with gate:
                if self.clock() > end:
                    return
                try:
                    before = self.kept(s.host)[0] or {}
                    got = await (self.recheck(s, today) if needs[s.host] == 1 else self.read(s, today))
                    # a first reading, or the first under these rules (and a reading at all: the site answered)
                    if (needs[s.host] != 1 or before.get("rules") != RULES) and got.get("rules") == RULES:
                        out.new += [{"place": s.name, "site": s.host, "again": needs[s.host] == 1, **x}
                                    for x in (got.get("deals") or []) + (got.get("mentions") or [])]
                    elif got.get("rules") == RULES:        # its page was read again and states a deal it did not: that
                        known = {d["key"] for d in before.get("deals") or []}      # reading is new, and is listed too
                        out.new += [{"place": s.name, "site": s.host, "again": False, **x}
                                    for x in got.get("deals") or [] if x["key"] not in known]
                    if before.get("deals") and not got.get("deals"):
                        out.lost.append({"place": s.name, "site": s.host, "note": got.get("note") or ""})
                except Exception as e:             # a site's pages are anything at all: none of them ends a build
                    old, _ = self.kept(s.host)
                    had = (old or {}).get("deals") or []       # they stand under the rules they were read with
                    self._keep(s, {"deals": had, "mentions": [], "pages": 0, "tried": True,
                                   **({"rules": old.get("rules")} if had else {}),
                                   "note": f"the site could not be read ({type(e).__name__})"}, ERROR_TTL)
                out.read += 1
        await asyncio.gather(*(one(s) for s in todo))
        for s in sites:
            data, _ = self.kept(s.host)
            if data is None:
                out.waiting += 1
            elif data.get("deals"):
                out.with_deal += 1
                out.deals += len(data["deals"])
                if data.get("rules") != RULES:     # not read under these rules yet: its deals stand as they were read
                    out.stale.append({"place": s.name, "site": s.host, "deals": len(data["deals"]),
                                      "note": data.get("note") or "this build did not reach it",
                                      "read": min(d["checked_at"] for d in data["deals"])})
            else:
                out.to_check += bool(data.get("mentions"))
                out.notes[data.get("note") or "its pages state no standing deal"] += 1
        return out

    # -- what the reading gives --------------------------------------------------------------------------------------
    def _records(self) -> list[tuple[str, dict]]:
        """What is remembered, of the places that are on the map now: one that has left it (it closed, it became a
        chain's branch, its website changed, a person wrote it a registry entry) is not shown from memory."""
        out = []
        for key, rec in self.http.store.cache_prefix(KEY):
            host = key[len(KEY):]
            if host in self.covered or (self.on_map is not None and host not in self.on_map):
                continue
            try:
                out.append((host, json.loads(rec.body)))
            except ValueError:
                continue
        return out

    def regulars(self, venues, today: date, now: datetime) -> tuple[list[Regular], Counter]:
        """The found deals as regular deals, each with the page that states it as its evidence; and the ones that
        could not be used, by reason."""
        out: list[Regular] = []
        unused: Counter = Counter()
        for host, data in self._records():
            # A deal read under older rules stands as it was read until its site is read again, which the next build
            # does: when the site does not answer then, the reading is no worse than on any day its page can't be read.
            for d in data.get("deals") or []:
                if now.timestamp() - d["checked_at"] > LIVE_DAYS * DAY:
                    continue
                days = ["daily"] if len(d["days"]) == 7 else [DAY_KEYS[i] for i in d["days"]]
                entry = {"id": f"found-{host}-{d['key']}", "brand": data["name"], "offer": d["offer"], "days": days,
                         "time": d["time"], "kind": data.get("kind") or "restaurant", "link": d["url"], "site": host,
                         "places": [{"name": data["name"], "address": data.get("address") or "",
                                     "lat": data["lat"], "lon": data["lon"]}]}
                r = from_entry(entry, venues, "found", today)
                if isinstance(r, str):
                    unused[r] += 1
                    continue
                r.evidence.append(Evidence("official", host, d["url"], d["quote"], None,
                                           datetime.fromtimestamp(d["checked_at"]).astimezone(), True, True))
                out.append(r)
        return out, unused

    def to_check(self) -> list[dict]:
        """The pages that name a deal without stating it in full, for a person to look at."""
        return [{"place": data["name"], "site": host, "address": data.get("address") or "", "lat": data["lat"],
                 "lon": data["lon"], **m}
                for host, data in sorted(self._records()) for m in data.get("mentions") or []]
