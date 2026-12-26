"""robots.txt rules as Slomp reads them (slomp/robots.py): RFC 9309, the same on every Python.

Found on Dec 26, 2026: the scheduled build runs Python 3.12, whose own parser read "*" and "$" as plain characters and
took the first rule that matched; the tests ran on 3.13, whose parser follows the RFC. A test of a rule with "*" passed
here and the build did not honor the rule.
"""
from __future__ import annotations

import time

from slomp.robots import Robots


def may(rules: str, path: str, agent: str = "Slomp") -> bool:
    return Robots(rules).allows(agent, "https://shop.example" + path)


def test_a_star_stands_for_any_run_of_characters_and_a_closing_dollar_for_the_end():
    # the rule the build did not honor: Slickdeals keeps its search feeds out with a "*" (Dec 2026)
    feeds = "User-agent: *\nDisallow: /newsearch.php?*rss=*\n"
    assert not may(feeds, "/newsearch.php?mode=frontpage&rss=1&q=restaurant")
    assert may(feeds, "/newsearch.php?mode=frontpage") and may(feeds, "/deals/restaurant/")
    # Squarespace closes the JSON view of every page this way, and Shopify its sorted listings
    json_view = "User-agent: *\nDisallow: /*?format=json\n"
    assert not may(json_view, "/menus?format=json") and may(json_view, "/menus")
    shopify = "User-agent: *\nDisallow: /collections/*sort_by*\nDisallow: /*/collections/*sort_by*\n"
    assert not may(shopify, "/collections/all?sort_by=price") and not may(shopify, "/en/collections/sale?sort_by=best")
    assert may(shopify, "/collections/all?page=2") and may(shopify, "/products.json?limit=250&page=1")
    pdf = "User-agent: *\nDisallow: /*.pdf$\n"
    assert not may(pdf, "/files/menu.pdf") and may(pdf, "/files/menu.pdf?v=2") and may(pdf, "/files/menu.pdfs")
    assert not may("User-agent: *\nDisallow: *\n", "/anything") and not may("User-agent: *\nDisallow: /*\n", "/")


def test_paths_match_as_the_published_examples_say():
    # the table in Google's "How Google interprets the robots.txt specification", which RFC 9309 put into a standard
    def hits(rule: str, path: str) -> bool:
        return not may(f"User-agent: *\nDisallow: {rule}\n", path)
    for rule in ("/fish", "/fish*"):
        assert all(hits(rule, p) for p in ("/fish", "/fish.html", "/fish/salmon.html", "/fishheads", "/fishheads/yummy.html",
                                           "/fish.php?id=anything"))
        assert not any(hits(rule, p) for p in ("/Fish.asp", "/catfish", "/?id=fish", "/desert/fish"))
    assert all(hits("/fish/", p) for p in ("/fish/", "/fish/?id=anything", "/fish/salmon.htm"))
    assert not any(hits("/fish/", p) for p in ("/fish", "/fish.html", "/animals/fish/", "/Fish/Salmon.asp"))
    assert all(hits("/*.php", p) for p in ("/index.php", "/filename.php", "/folder/filename.php", "/folder/filename.php?parameters",
                                           "/folder/any.php.file.html", "/filename.php/"))
    assert not any(hits("/*.php", p) for p in ("/", "/windows.PHP"))
    assert all(hits("/*.php$", p) for p in ("/filename.php", "/folder/filename.php"))
    assert not any(hits("/*.php$", p) for p in ("/filename.php?parameters", "/filename.php/", "/filename.php5", "/windows.PHP"))
    assert all(hits("/fish*.php", p) for p in ("/fish.php", "/fishheads/catfish.php?parameters"))
    assert not hits("/fish*.php", "/Fish.PHP")
    assert hits("/", "/anything") and hits("/", "/")


def test_the_longest_rule_that_matches_decides_and_an_allow_wins_a_tie():
    # Python up to 3.12 took the first rule that matched: "Allow: /" on the first line let every page through
    assert not may("User-agent: *\nAllow: /\nDisallow: /private/\n", "/private/x")
    assert may("User-agent: *\nAllow: /\nDisallow: /private/\n", "/open")
    # ... and a Disallow on the first line kept out what a longer Allow opens (WordPress writes these two lines)
    wordpress = "User-agent: *\nDisallow: /wp-admin/\nAllow: /wp-admin/admin-ajax.php\n"
    assert may(wordpress, "/wp-admin/admin-ajax.php") and not may(wordpress, "/wp-admin/options.php")
    one_open = "User-agent: *\nDisallow: /\nAllow: /public/\n"
    assert may(one_open, "/public/x") and not may(one_open, "/other")
    # the published order-of-precedence examples
    assert may("User-agent: *\nAllow: /p\nDisallow: /\n", "/page")
    assert may("User-agent: *\nAllow: /folder\nDisallow: /folder\n", "/folder/page")              # as long: the Allow
    assert not may("User-agent: *\nAllow: /page\nDisallow: /*.htm\n", "/page.htm")                # the longer rule
    assert may("User-agent: *\nAllow: /page\nDisallow: /*.ph\n", "/page.php5")                    # as long: the Allow
    home_only = "User-agent: *\nAllow: /$\nDisallow: /\n"
    assert may(home_only, "/") and not may(home_only, "/page.htm")
    # RFC 9309, 5.2
    rfc = "User-Agent: foobot\nAllow: /example/page/\nDisallow: /example/page/disallowed.gif\n"
    assert may(rfc, "/example/page/index.html", "foobot") and not may(rfc, "/example/page/disallowed.gif", "foobot")


RFC_5_1 = """
User-Agent: *
Disallow: *.gif$
Disallow: /example/
Allow: /publications/

User-Agent: foobot
Disallow:/
Allow:/example/page.html
Allow:/example/allowed.gif

User-Agent: barbot
User-Agent: bazbot
Disallow: /example/page.html

User-Agent: quxbot

EOF
"""


def test_groups_as_rfc_9309_reads_them():
    assert may(RFC_5_1, "/example/page.html", "foobot") and may(RFC_5_1, "/example/allowed.gif", "foobot")
    assert not may(RFC_5_1, "/", "foobot") and not may(RFC_5_1, "/publications/x", "foobot")     # its own group only
    for bot in ("barbot", "bazbot"):                                                                # two names, one group
        assert not may(RFC_5_1, "/example/page.html", bot) and may(RFC_5_1, "/example/other.gif", bot)
    assert may(RFC_5_1, "/example/page.html", "quxbot") and may(RFC_5_1, "/x.gif", "quxbot")       # named, with no rule
    assert not may(RFC_5_1, "/x.gif") and not may(RFC_5_1, "/example/a") and may(RFC_5_1, "/publications/a")
    # every group that names the reader counts, wherever it stands (Python up to 3.12 read the first one only)
    twice = "User-agent: Slomp\nDisallow: /a/\n\nUser-agent: *\nDisallow: /b/\n\nUser-agent: Slomp\nDisallow: /c/\n"
    assert not may(twice, "/a/x") and not may(twice, "/c/x") and may(twice, "/b/x")
    # "Disallow:" with nothing after it keeps nothing out, and still ends its group's names
    assert may("User-agent: a\nDisallow:\nUser-agent: b\nDisallow: /x\n", "/x", "a")
    assert not may("User-agent: a\nDisallow:\nUser-agent: b\nDisallow: /x\n", "/x", "b")
    assert may("Disallow: /\nUser-agent: other\nDisallow: /\n", "/x")                              # a rule before any name


def test_a_reader_is_named_as_before():
    # a group that named a reader under Python's parser still names it
    assert not may("User-agent: Claude\nDisallow: /\n", "/x", "ClaudeBot")                         # part of the name
    assert may("User-agent: ClaudeBot\nDisallow: /\n", "/x", "Claude-User")
    assert not may("USER-AGENT: SLOMP\nDISALLOW: /x\n", "/x")
    assert not may("User-agent: slomp/1.0\nDisallow: /x\n", "/x", "Slomp/1.0")     # stricter: Python read no such name
    # Squarespace names the AI agents beside "*" and closes a few paths: the page is open to them, /config is not
    squarespace = "User-agent: GPTBot\nUser-agent: ClaudeBot\nUser-agent: *\nDisallow: /config\nDisallow: /search\nDisallow: /api/\n"
    assert may(squarespace, "/menus", "ClaudeBot") and not may(squarespace, "/config", "ClaudeBot")
    # a site that turns AI agents away and lets everyone else in
    shut = "User-agent: *\nAllow: /\n\nUser-agent: ClaudeBot\nUser-agent: anthropic-ai\nDisallow: /\n"
    assert may(shut, "/menus") and not may(shut, "/menus", "ClaudeBot") and not may(shut, "/menus", "anthropic-ai")


def test_spelling_of_a_path_and_of_a_file():
    assert not may("User-agent: *\nDisallow: /caf%C3%A9\n", "/café") and not may("User-agent: *\nDisallow: /café\n", "/caf%c3%a9/menu")
    assert not may("User-agent: *\nDisallow: /a%7Eb\n", "/a~b") and not may("User-agent: *\nDisallow: /a b\n", "/a%20b")
    assert may("User-agent: *\nDisallow: /Admin\n", "/admin") and not may("User-agent: *\nDisallow: /Admin\n", "/Admin")
    assert not may("User-agent: *\nDisallow: private\n", "/private/x")                             # no leading slash
    assert not may("User-agent: *\nDisallow: /search?q=\n", "/search?q=tacos") and may("User-agent: *\nDisallow: /search?q=\n", "/search")
    messy = "\ufeff# a comment\r\n\r\nUser-agent: *   # everyone\r\n\r\nDisallow: /cart   # no carts\r\nSitemap: https://shop.example/sitemap.xml\r\n"
    assert not may(messy, "/cart") and may(messy, "/") and Robots(messy).sitemaps == ["https://shop.example/sitemap.xml"]
    assert may("User-agent: *\nDisallow: /\n", "/robots.txt")                                      # always readable
    assert may("<!DOCTYPE html><html><head><title>Not found</title></head></html>", "/x") and may("", "/x")
    assert Robots("User-agent: *\nDisallow: /\n").allows("Slomp", "https://shop.example") is False  # no path is "/"


def test_many_stars_do_not_slow_the_match():
    rule = "User-agent: *\nDisallow: /" + "*a" * 40 + "$\n"
    start = time.perf_counter()
    assert may(rule, "/" + "a" * 5000 + "b")
    assert time.perf_counter() - start < 0.5
