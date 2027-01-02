"""Independent places' own sites and the standing deals they state (sources/places.py).

The page shapes here are the ones real sites showed when the reader was first run (Dec 26-27, 2026): 30 places drawn
at random near downtown Austin, the registry's own places, and places a person had looked at and left out.
"""
from __future__ import annotations

import asyncio
import json
import time
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from slomp.config import DAY, Settings
from slomp.db import CachedResponse, Store as DB
from slomp.http import Blocked, PoliteClient, Response, cache_key
from slomp.regulars import Regulars, status_text
from slomp.sources import places as P
from slomp.sources.places import PlaceSite, PlaceSites, deal_links, lines_of, parse_map, read_page, several_places

TODAY = date(2026, 12, 28)                                    # a Monday


def deals(html: str, url: str = "https://tavern.example/") -> list[tuple]:
    return [(f.days, f.time, f.offer) for f in read_page(html, url, TODAY)[0]]


def said(html: str, url: str = "https://tavern.example/") -> list[str]:
    return [m.why for m in read_page(html, url, TODAY)[1]]


WEEKDAYS, DAILY = [0, 1, 2, 3, 4], [0, 1, 2, 3, 4, 5, 6]


# --- reading a page ----------------------------------------------------------------------------------------------
def test_a_deal_is_its_name_its_days_and_its_offer_close_together():
    # all on one line
    assert deals("<p>Happy Hour Specials: $7 Signature Cocktails Every Day from 4:00 PM to 6:00 PM.</p>") == \
        [(DAILY, "4:00 pm - 6:00 pm", "Happy Hour Specials: $7 Signature Cocktails Every Day from 4:00 PM to 6:00 PM")]
    # a heading, the line with its days and hours, and what is offered: the offer goes on over the next lines, to the
    # start of something else
    page = """<h2>HAPPY HOUR</h2><p>Monday - Friday
        3pm - 6pm</p><ul><li>Half off all wines by the glass</li><li>Half off all house cocktails</li>
        <li>Cold snack - $3</li></ul><h3>Dinner</h3><p>Ribeye $42</p>"""
    assert deals(page) == [(WEEKDAYS, "3:00 pm - 6:00 pm",
                            "Happy hour: Half off all wines by the glass; Half off all house cocktails; Cold snack - $3")]
    # a discount in words under a line of days, with no name at all
    assert deals("<p>Join us and see why Tuesdays are made for tequila!</p><p>30% OFF AGAVE SPIRITS ALL DAY LONG</p>") == \
        [([1], "", "Join us and see why Tuesdays are made for tequila!: 30% off agave spirits all day long")]
    # a table of regular and happy-hour prices
    table = """<h3>Happy Hour Monday - Friday 4 to 7 PM</h3><table><tr><th>REG</th><th>HH Price</th></tr>
        <tr><td>CLASSIC BURGER*</td><td>$15.00</td><td>$12.00</td></tr><tr><td>Well Drinks</td><td>$8.00</td><td>$7.00</td></tr></table>"""
    assert deals(table) == [(WEEKDAYS, "4:00 pm - 7:00 pm",
                             "Happy Hour Monday - Friday 4 to 7 PM: REG | HH Price; Classic burger* | $15.00 | $12.00; "
                             "Well Drinks | $8.00 | $7.00")]


def test_prices_listed_under_a_happy_hour_count_on_its_own_page_only():
    page = """<title>{}</title><h2>Happy Hour</h2><p>Monday – Thursday · 4 PM – 6 PM</p><h3>Small Plates</h3>
        <div>Crunchy Salad</div><div>$8</div><div>Pepper Salmon</div><div>$9</div>"""
    assert deals(page.format("Social Hour Menu"), "https://tavern.example/happy-hour") == \
        [([0, 1, 2, 3], "4:00 pm - 6:00 pm", "Happy Hour: Crunchy Salad $8; Pepper Salmon $9")]
    # on the menu page the same lines may be the regular menu's: nothing is read, and a person is asked to look
    assert deals(page.format("Menu"), "https://tavern.example/menu") == []
    assert said(page.format("Menu"), "https://tavern.example/menu") == ["prices follow, but they may be the regular menu's"]
    # the price on the line under the deal's own line is the deal's, wherever the page
    assert deals("<p>Wednesday Happy Hour | all day</p><p>$3 select draft beer, $3 tacos, $6 wells</p>") == \
        [([2], "", "Wednesday Happy Hour | all day: $3 select draft beer, $3 tacos, $6 wells")]


def test_each_day_of_a_list_of_specials_is_its_own_deal():
    one_line = """<h2>Weekly Specials</h2><p>Mondays: Half-Price Wine, all day, all bottles. Thursdays: Half-Price House
        Margaritas. Saturdays: $5 Mimosas.</p><p>Bourbon Smash $12</p>"""
    # ... and under a list of specials a price is an offer where it is worded as one: the price first
    assert deals(one_line) == [([0], "", "Mondays: Half-Price Wine, all day, all bottles"),
                               ([3], "", "Thursdays: Half-Price House Margaritas"), ([5], "", "Saturdays: $5 Mimosas")]
    blocks = """<h2>WEEKLY SPECIALS</h2><p>Monday &amp; Tuesday Happy Hour | 4:00 PM-6:00 PM</p>
        <p>Wednesday Happy Hour | all day</p><p>$3 select draft beer, $3 birria tacos</p>
        <p>Game Night on Thursday | 4:00 PM-6:00 PM</p><p>$3 canned beer, 1/2 off ranch water &amp; queso</p>
        <p>Froggy Friday | 4:00 PM-7:00 PM</p><p>$25 beer buckets</p><p>Sunday - Wednesday: $50 per bay per hour</p>"""
    assert deals(blocks) == [
        ([2], "", "Wednesday Happy Hour | all day: $3 select draft beer, $3 birria tacos"),
        ([3], "4:00 pm - 6:00 pm", "Game Night on Thursday | 4:00 PM-6:00 PM: $3 canned beer, 1/2 off ranch water & queso"),
        ([4], "4:00 pm - 7:00 pm", "Froggy Friday | 4:00 PM-7:00 PM: $25 beer buckets")]       # ...and never the price of a lane
    assert said(blocks) == ["prices follow, but they may be the regular menu's"]    # Monday and Tuesday's: none of its own
    # a line cut in two by the page: "1/2 off" runs into the next line
    assert deals("<h3>Specials</h3><p>wednesdays: 1/2 off</p><p>oyster platters and sparkling wine</p>") == \
        [([2], "", "Wednesdays: 1/2 off oyster platters and sparkling wine")]


def test_a_list_of_specials_a_day_at_a_time_under_each_days_heading():
    # The shapes the unseen sites showed (Dec 27). A day's heading and its offer; a price where it is worded as an
    # offer ("2 tacos for $5", "$7 nachos"); and a name inside one day's block names nothing for the next day.
    page = """<h2>Daily Specials</h2><h3>MONDAY</h3><p>25% OFF Military Discount</p><h3>TUESDAY</h3>
        <p>2 Tacos for $5 (picadillo or carnitas) ⦿ $2.50 Tecates</p><h3>WEDNESDAY</h3><p>$7 Classic Nachos</p>
        <h3>THURSDAY</h3><p>HAPPY HOUR All Day ⦿ 25% Off for Teachers</p><h3>FRIDAY</h3><p>$2 OFF Margaritas</p>
        <h3>SATURDAY</h3><p>Happy Hour 11am - 6pm ⦿ $7 Classic Nachos</p><h2>Quick &amp; easy</h2><p>Order online</p>"""
    assert deals(page) == [
        ([0], "", "Monday: 25% OFF Military Discount"),
        ([1], "", "Tuesday: 2 Tacos for $5 (picadillo or carnitas) ⦿ $2.50 Tecates"),
        ([2], "", "Wednesday: $7 Classic Nachos"),
        ([3], "", "HAPPY HOUR All Day ⦿ 25% Off for Teachers"),
        ([4], "", "Friday: $2 OFF Margaritas"),                # not "Happy hour: $2 off margaritas": that name was Thursday's
        ([5], "11:00 am - 6:00 pm", "Happy Hour 11am - 6pm ⦿ $7 Classic Nachos")]
    # "<day> Specials" over a few priced lines, a block for each day, and a happy hour whose hours are a line of their own
    page = """<h2>Daily Specials</h2><h3>Monday Specials</h3><p>$1 Rolled Tacos</p><p>$2.50 Mini Beers</p>
        <p>All food specials are valid with purchase of beverage</p><h3>Tuesday Specials</h3><p>5 Wings for $5</p><p>BOGO Tacos</p>
        <h3>Happy Hour</h3><p>Monday thru Friday:</p><p>11am - 6pm</p><p>$5 House Margaritas</p><p>$4 Paletas</p><p>Get Directions</p>"""
    assert deals(page) == [([0], "", "Monday Specials: $1 Rolled Tacos; $2.50 Mini Beers"),
                           ([1], "", "Tuesday Specials: 5 Wings for $5; BOGO Tacos"),
                           (WEEKDAYS, "11:00 am - 6:00 pm", "Happy Hour: $5 House Margaritas; $4 Paletas")]
    # a dish with its price after it is the menu's wording, under any heading
    assert deals("<h2>Daily Specials</h2><h3>FRIDAY</h3><p>Fish &amp; chips, beer-battered cod with fries $21</p>") == []
    # the name of the deal and its hours, then the hours of the next one, each over its own offer
    page = """<h2>Specials</h2><h3>EVERYDAY HAPPY HOUR - Dine-In &amp; Take-Out</h3><p>3-6:30PM</p><p>$1 Off Beer</p>
        <p>$6 Frozen Cocktails</p><p>$3 Off Appetizers</p><h3>EVERY MONDAY</h3><p>11AM-9PM</p><p>Half off all burgers - Dine-In Only</p>
        <h3>EVERY TUESDAY</h3><p>Half off all bottles of wine</p>"""
    assert deals(page) == [
        (DAILY, "3:00 pm - 6:30 pm", "Everyday happy hour - dine-in & take-out: $1 Off Beer; $6 Frozen Cocktails; $3 Off Appetizers"),
        ([0], "11:00 am - 9:00 pm", "Every Monday: Half off all burgers - Dine-In Only"),
        ([1], "", "Every Tuesday: Half off all bottles of wine")]


def test_a_page_of_cards_each_offer_with_its_own_hours_under_it():
    page = """<h2>Specials</h2><h3>Monday</h3><p>Happy Hour! $2.00 Off House Cocktails • $1.00 Off All Drafts</p><p>04:00 PM - 07:00 PM</p>
        <p>$5 Pitchers! (Any Draft Beer)</p><p>04:00 PM - 02:00 AM</p><p>Steak Night! $20 Steak (Until Sold Out)</p><p>07:00 PM - 11:00 PM</p>
        <h3>Tuesday</h3><p>Happy Hour! $2.00 Off House Cocktails • $1.00 Off All Drafts</p><p>04:00 PM - 07:00 PM</p>
        <p>Texas Country Tuesdays! $5 Ranch Waters • $3 Jell-O Shots</p><p>04:00 PM - 02:00 AM</p>
        <h3>Friday</h3><p>Happy Hour! $2.00 Off House Cocktails • $1.00 Off All Drafts</p><p>02:00 PM - 07:00 PM</p>"""
    # each card's hours are its own, and end it: the pitchers are not the happy hour's, and "Steak Night" is not
    # Tuesday's name. The same offer at the same hours on two days is one deal.
    assert deals(page, "https://tavern.example/specials") == [
        ([0, 1], "4:00 pm - 7:00 pm", "Happy Hour! $2.00 Off House Cocktails • $1.00 Off All Drafts"),
        ([4], "2:00 pm - 7:00 pm", "Happy Hour! $2.00 Off House Cocktails • $1.00 Off All Drafts")]
    # the words say one thing and the clock under them another: a person is asked which
    two = """<h3>WEEKDAY HAPPY HOUR!</h3><p>Enjoy half-price well drinks and half-price wine.</p><p>Monday-Friday | 3 PM-7 PM</p>
        <p>04:00 PM - 06:00 PM</p>"""
    assert deals(two) == [] and said(two) == ["it gives the deal's hours two ways"]
    assert deals(two.replace("04:00 PM - 06:00 PM", "03:00 PM - 07:00 PM")) == \
        [(WEEKDAYS, "3:00 pm - 7:00 pm", "Weekday happy hour!: Enjoy half-price well drinks and half-price wine.")]


def test_a_price_set_above_its_item_is_that_items():
    # a box of offers with each price on top; the menu under it sets its prices after the item, as menus do
    page = """<h2>Happy Hour</h2><p>Monday to Friday, 1 to 6 PM</p><div>$8</div><h4>Cocktails</h4><p>House signature cocktails</p>
        <div>$2</div><h4>Featured pints</h4><p>The bar picks the pints</p><div>$1 off</div><h4>Beer</h4><p>All draft selections</p>
        <div>$4</div><h4>Wells</h4><p>House spirits</p><h2>The Menu</h2><h4>Queso Fundido</h4><div>$11</div><h4>Birria Nachos</h4><div>$16</div>"""
    assert lines_of(page)[2:] == ["$8 Cocktails", "House signature cocktails", "$2 Featured pints", "The bar picks the pints", "$1 off",
                                  "Beer", "All draft selections", "$4 Wells", "House spirits", "The Menu", "Queso Fundido $11",
                                  "Birria Nachos $16"]
    assert deals(page) == [(WEEKDAYS, "1:00 pm - 6:00 pm", "Happy Hour: $8 Cocktails; $2 Featured pints; $1 off Beer; $4 Wells")]
    page = """<h3>Happy Hour</h3><p>Daily from 3-6 PM</p><div>$5</div><p>Draught Beer</p><p>Imported &amp; Domestic</p>
        <div>1/2 Price</div><p>Sushi</p><p>All Rolls</p><div>1/2 Price</div><p>Oysters</p><p>On the Half Shell</p>"""
    assert deals(page) == [(DAILY, "3:00 pm - 6:00 pm", "Happy Hour: $5 Draught Beer; 1/2 Price Sushi; 1/2 Price Oysters")]
    # Build 249 (Dec 28): the first price stood after a sentence that says when the deal runs, and each item had been
    # given the next item's price ("Bean and cheese tostada $6" at a "3-6-9" happy hour)
    page = """<h2>The 3-6-9 Happy Hour</h2><p>Every Monday to Thursday, 4-6 PM, at both taprooms in Austin: East 6th and Airport
        Blvd.</p><div>$3</div><p>Bean and cheese tostada</p><div>$6</div><p>Chips and dips: salsa, queso and guac</p><div>$9</div>
        <p>Smash burger</p>"""
    assert deals(page, "https://brew.example/happy-hour/") == [
        ([0, 1, 2, 3], "4:00 pm - 6:00 pm",
         "The 3-6-9 Happy Hour: $3 Bean and cheese tostada; $6 Chips and dips: salsa, queso and guac; $9 Smash burger")]
    # ...but one price after such a sentence is that line's own
    assert lines_of("<p>Weekend Brunch Buffet, Saturday &amp; Sunday 10am-2pm</p><div>$25</div><p>Bottomless mimosas</p>") == \
        ["Weekend Brunch Buffet, Saturday & Sunday 10am-2pm $25", "Bottomless mimosas"]
    # a price with nothing to its name but the deal's own is no offer a person can use
    assert deals("<h3>Happy Hour</h3><p>Daily from 3-6 PM</p><p>$5</p>") == []
    assert deals("<p>Lunch specials $16</p><p>*available Mon-Fri from 11 AM - 3 PM</p><p>$5 Happy Hour • Mon-Fri • 4-6 PM •</p>") == []


def test_the_days_a_line_names_and_the_days_it_only_talks_of():
    from slomp.sources.places import days_of
    assert days_of("Weekend DJ Nights | Fri & Sat, 8:00 PM-11:00 PM") == [4, 5]          # not Saturday and Sunday
    assert days_of("Mon & Tues, 4:00 PM-6:00 PM | Wed, All Day") == [0, 1, 2] and days_of("Spurs on Thurs | 4:00 PM-6:00 PM") == [3]
    assert days_of("Mon, Wed, Fri") == [0, 2, 4] and days_of("Weekend brunch") == [5, 6]
    assert days_of("Sun-dried tomato & sat fat") == [] and days_of("Wed") == []
    # hours that are not the same on every day of the line are not guessed at
    assert deals("<p>Happy Hour | Mon &amp; Tues, 4:00 PM-6:00 PM | Wed, All Day</p><p>$3 select draft beer</p>") == []
    # under a heading that names the day, a sentence that brings up other days is talk
    page = """<h3>SUNDAY HAPPY HOUR - ALL DAY!</h3><p>Keep Sunday going with all-day drink specials at the Tavern!
        **$4 Bloody Marys | $4 Mimosas | $1 Off Cans** Whether you are recovering from Saturday night, watching the game, or just
        avoiding Monday, we have your Sunday covered.</p><p>11:00 AM - 02:00 AM</p>
        <h3>Thursday</h3><p>$4 THURSDAY DRINK SPECIALS! Thursdays are easy at the Tavern with $4 well drinks and $4 drafts. Cold
        beer and prices that make Friday feel closer.</p>"""
    assert deals(page) == [
        ([6], "", "Sunday happy hour - all day!: $4 Bloody Marys | $4 Mimosas | $1 Off Cans"),
        ([3], "", "Thursday: $4 THURSDAY DRINK SPECIALS! Thursdays are easy at the Tavern with $4 well drinks and $4 drafts.")]
    # a sentence that only brings up a deal's name gives no name to what follows it
    page = """<p>Leave work behind, grab a cold drink, and let Happy Hour handle the rest of your long day.</p>
        <h3>Wednesday</h3><p>WHISKEY WEDNESDAY! Make it through the middle of the week with 1/2 price whiskey.</p>"""
    assert deals(page) == [([2], "", "WHISKEY WEDNESDAY! Make it through the middle of the week with 1/2 price whiskey")]


def test_what_the_first_build_showed_a_table_of_hours_and_a_menu_under_an_offer():
    # Build 246 (Dec 27), the first with the reader, on sites it had not seen. The hours a place is open, a row for each
    # run of days, stood right above its happy hour's line: the last row is not the happy hour's days.
    page = """<p>Monday - Thursday 3pm - 12am</p><p>Friday 3pm - 2am</p><p>Sunday 1pm - 10pm</p>
        <p>Happy Hour- $7 Fish n' Chips, $6 Rosé,</p><p>$6 Mule and $4 Select Draft</p><p>Plates for sharing $ 15</p>"""
    assert deals(page) == [] and said(page) == ["its hours are not given, could not be read, or differ by day"]
    # with its own days, the offer is read, and stops where the menu begins: "Plates for sharing $15" is the menu's
    page = """<p>Happy Hour- $7 Fish n' Chips, $6 Rosé, Monday - Friday 3pm - 6pm</p><p>$6 Mule and $4 Select Draft</p>
        <p>Plates for sharing $ 15</p><p>Fries tossed with braised beef $ 12</p>"""
    assert deals(page) == [(WEEKDAYS, "3:00 pm - 6:00 pm",
                            "Happy Hour- $7 Fish n' Chips, $6 Rosé, Monday - Friday 3pm - 6pm: $6 Mule and $4 Select Draft")]
    page = """<p>Happy hour tues-fri 4pm-7pm: $7 margaritas, $6 micheladas</p><h3>Cocktails</h3><p>$ 10</p>
        <p>El Jimador Reposado Tequila, orange liqueur</p>"""
    assert deals(page) == [([1, 2, 3, 4], "4:00 pm - 7:00 pm", "Happy hour tues-fri 4pm-7pm: $7 margaritas, $6 micheladas")]
    # a deal's hours that differ by day are a table too, and are not guessed at
    page = "<h3>Happy Hour</h3><p>Monday - Friday 4:30pm - 6pm</p><p>Saturday 5pm - 6pm</p><p>$5 Elk Slider</p>"
    assert deals(page) == [] and said(page) == ["its hours are not given, could not be read, or differ by day"]


def test_what_the_second_build_showed_hours_above_a_name_and_another_deals_line(tmp_path):
    # Build 247 (Dec 27). Its log gives each reading, not the page, so these pages are the shapes the readings imply.
    # The first fix for the pub's happy hour "on Sunday from 1 to 10 pm" did not take: its hours are not rows of one
    # line each. Days with hours above a deal's name are not the deal's, however the table is set.
    for hours in ("<p>Saturday</p><p>1pm - 2am</p><p>Sunday</p><p>1pm - 10pm</p>", "<p>Sunday 1pm - 10pm</p>",
                  "<p>Open Saturday 1pm - 2am and Sunday 1pm - 10pm</p>"):
        page = hours + "<p>Happy Hour- $7 Fish n' Chips, $6 Rosé,</p><p>$6 Mule and $4 Select Draft</p>"
        assert deals(page) == [], hours
    assert "its hours are not given, could not be read, or differ by day" in said(
        "<p>Sunday 1pm - 10pm</p><p>Happy Hour- $7 Fish n' Chips, $6 Rosé,</p>")
    # ...unless the deal's name stands above them too: then they are its hours
    page = """<h3>Main Bar Happy Hour</h3><p>$2 Off Select Cocktails and Appetizers</p>
        <p>Tuesday - Thursday | 3PM - 6PM | Inside the Main Bar</p>
        <p>Step into our main bar for a vibrant and inviting Happy Hour. Enjoy $2 off select cocktails and appetizers.</p>"""
    assert [(d, t) for d, t, _ in deals(page)] == [([1, 2, 3], "3:00 pm - 6:00 pm")]
    # an offer worded price-first under the deal's name ends where the menu's wording begins
    page = """<p>Happy hour tues-fri 4pm-7pm</p><p>$7 margaritas, $6 micheladas, $5 tequila spiked jarritos</p>
        <h3>Cocktails</h3><p>$ 10</p><p>El Jimador Reposado Tequila, orange liqueur, lime $12</p>"""
    assert deals(page) == [([1, 2, 3, 4], "4:00 pm - 7:00 pm",
                            "Happy hour tues-fri 4pm-7pm: $7 margaritas, $6 micheladas, $5 tequila spiked jarritos")]
    # a line that opens with another deal's own name is that deal's, run on from the card above it
    page = """<h3>Weekday Lunch Special</h3><p>12pm - 3pm</p>
        <p>Steak Frites Night - come enjoy an 8 oz steak, fries and a house martini for $35</p>"""
    assert deals(page) == []
    assert deals("<h3>Weekday Lunch Special</h3><p>12pm - 3pm</p><p>A burger, fries and a drink for $12</p>") == \
        [(WEEKDAYS, "12:00 pm - 3:00 pm", "Weekday Lunch Special: A burger, fries and a drink for $12")]
    # deals that say which place each is at, and name two: the site is several places', though the map has it once
    home = """<h1>Pizza Bar</h1><h2>Weekly Specials</h2><p>Monday at Montrose: a large pizza and a bottle of wine for $35</p>
        <p>Tuesday at Washington: two burgers and two tall boys for $20</p><p>Half off a large pizza on Wednesdays</p>"""
    net = _Net(tmp_path, {"https://pizzabar.example/": home})
    got = asyncio.run(PlaceSites(net.client).read(_site("pizzabar.example", name="Pizza Bar"), TODAY))
    assert (got["note"], got["deals"]) == ("its site serves several places", [])
    net = _Net(tmp_path / "one", {"https://pizzabar.example/": home.replace("at Washington", "at Montrose")})
    got = asyncio.run(PlaceSites(net.client).read(_site("pizzabar.example", name="Pizza Bar"), TODAY))
    assert sorted(d["days"] for d in got["deals"]) == [[0], [1], [2]]


def test_what_the_full_list_showed_another_deals_line_and_hours_on_a_second_line():
    # Build 251 (Dec 29), the first whose log listed every deal with its lines.
    # "$1 Wing Night" is another deal: it does not go on from Friday's ladies' night
    page = """<p>Friday plans? Consider them poured.</p><p>Grab your girls and join us for Ladies Night at the Park! $8 Espresso
        Martinis $8 Traditional Martinis</p><p>$1 Wing Night</p><p>Wings by the pound, while they last</p>"""
    assert deals(page) == [([4], "", "Grab your girls and join us for Ladies Night at the Park! $8 Espresso Martinis $8 "
                                     "Traditional Martinis")]
    # an offer told over two lines, its hours on the second
    page = "<h2>Weekly Specials</h2><p>Mondays: $3 Miller Lite Drafts and</p><p>$4.5 Wells! 4 pm - 11 pm</p><p>Tuesdays: $4.50 All Drafts!</p>"
    assert deals(page) == [([0], "4:00 pm - 11:00 pm", "Mondays: $3 Miller Lite Drafts and: $4.5 Wells! 4 pm - 11 pm"),
                           ([1], "", "Tuesdays: $4.50 All Drafts!")]


def test_what_build_253_showed_on_150_more_sites():
    # Dec 30. Each page is shaped like the lines the build's log gave for a reading that was wrong.
    # a line that says what a price is on which days is no heading for the line under it
    page = """<h3>Lunch Buffet</h3><p>$16.99 Monday - Friday • $18.99 Saturday</p>
        <p>Are you a healthcare worker? Show us your badge and you'll receive 10% off your order.</p>"""
    assert deals(page) == []
    # ...and that is a line of prices day by day, two prices or more beside days that differ. A day's own line in a
    # list of specials has a price too, and the line under it is still that day's
    assert P._prices_by_day("$16.99 Monday - Friday • $18.99 Saturday") and P._prices_by_day("Monday - Friday $16.99 • Saturday $18.99")
    assert not P._prices_by_day("Wednesday: $10 burgers, $5 margaritas") and not P._prices_by_day("Wednesday: $10 burgers")
    page = "<h2>Daily Specials</h2><p>Wednesday: $10 burgers</p><p>Kids eat free with an adult entree</p>"
    assert deals(page) == [([2], "", "Wednesday: $10 burgers"), ([2], "", "Kids eat free with an adult entree")]
    # prices set above their items, after a note and not the hours: each item had been given the next item's price
    page = """<h2>Happy Hour</h2><p>Mon - Fri · 3 - 6 PM</p><p>Dine-in Only</p><div>$6</div><p>Select Tapas</p><div>$9</div>
        <p>Premium Tapas</p><div>$5</div><p>Draft Beer</p><div>$6</div><p>House Wine</p>"""
    assert deals(page) == [(WEEKDAYS, "3:00 pm - 6:00 pm", "Happy Hour: $6 Select Tapas; $9 Premium Tapas; $5 Draft Beer; $6 House Wine")]
    # "all day" against the deal's own hours: another block's name, or a line about something else
    page = "<p>ALL DAY HAPPY HOUR</p><p>WEDNESDAY (4PM-7PM):</p><p>50% off Select Whiskey / Bourbon</p>"
    assert deals(page) == [([2], "4:00 pm - 7:00 pm", "Wednesday (4pm-7pm): 50% off Select Whiskey / Bourbon")]
    page = """<p>Happy Hour Tuesday through Friday, 4:00 to 7:00pm</p>
        <p>available all day, exclusively in the Tied Fly Bar and on our Patio</p><div>$ 9</div><p>Smoked trout dip</p>"""
    assert deals(page) == []
    # an offer that has its item is whole: the heading under it is not run on into it
    page = """<h3>Happy Hour</h3><p>3:00pm - 6:30pm, Monday - Friday</p><p>Draft &amp; Bottle Beer - $1 off</p>
        <p>Wine by the Glass - $1 off</p><h3>Specials</h3><p>Burger basket</p>"""
    assert deals(page) == [(WEEKDAYS, "3:00 pm - 6:30 pm", "Happy Hour: Draft & Bottle Beer - $1 off; Wine by the Glass - $1 off")]


def test_what_build_255_showed_a_line_that_lists_several_things():
    # Dec 30. A bistro's page runs a line of what it has on, the parts set apart by slashes. It was read as one deal on
    # every day the line names: "Tuesday to Sunday: Hand tossed pizza / $2.99 Taco Tuesdays / Karaoke Tuesday / ...".
    # Its one offer names its own day, so each part is a line of its own, and Tuesday's offer keeps to Tuesday.
    ticker = ("Hand tossed pizza / $2.99 Taco Tuesdays / Karaoke Tuesday / Open mic Wednesday / Live bands Thursday to Sunday / "
              "Rotating craft beer / Outdoor patio / Scratch kitchen / ")
    page = f"<p>{ticker}{ticker}Hand tossed pizza</p><p>$2.99 Taco Tuesday all day. Our popular karaoke show.</p>"
    assert deals(page) == [([1], "", "$2.99 Taco Tuesday all day. Our popular karaoke show")]
    # a line of whole statements, a day and an offer in each, is as many deals
    page = "<h2>Weekly Specials</h2><p>Monday: $5 burgers | Tuesday: $2 tacos | Wednesday: half off bottles of wine</p>"
    assert deals(page) == [([0], "", "Monday: $5 burgers"), ([1], "", "Tuesday: $2 tacos"),
                           ([2], "", "Wednesday: half off bottles of wine")]
    # What keeps together: a table's row (the offer names no day of its own), an offer with a slash in it, a deal's
    # name with its offers after bars, and a price given day by day (no part names an item)
    for line in ("Monday - Friday | 3pm - 6pm | $5 wells", "Thirsty Thursday: All Draft and Can / Bottle Beers $2 Off 1/2 off Apps",
                 "Wine Down Wednesday! 1/2 off Bottles of Wine | $2 off Wine by the Glass | $2 off Flatbreads",
                 "$16.99 Monday - Friday • $18.99 Saturday", "Monday $5 burgers | Monday $2 fries"):
        assert P._statements(line) == [line]
    page = "<h2>Happy Hour</h2><table><tr><td>Monday - Friday</td><td>3pm - 6pm</td><td>$5 wells</td></tr></table>"
    assert deals(page) == [(WEEKDAYS, "3:00 pm - 6:00 pm", "Happy Hour: Monday - Friday | 3pm - 6pm | $5 wells")]
    # Build 256 (Dec 31): the same in a sentence, its parts set apart by commas. A patio bar's front page was read as
    # one deal from Tuesday to Saturday. Its priced part is Thursday's alone, and the deal is read from the specials
    # page, where it has a name.
    weekly = ("Enjoy our dog friendly patio everyday, Tuesday Trivia, Open Mic &amp; Margarita specials on Wednesday, $4 Texas "
              "Drafts &amp; $5 Wine specials every Thursday, Karaoke Fridays and Live Music paired with Keep the Pint Nights on "
              "Saturday.")
    assert P._statements(weekly.replace("&amp;", "&"))[3] == "$4 Texas Drafts & $5 Wine specials every Thursday"
    assert deals(f"<p>{weekly}</p>") == []
    assert deals(f"<p>{weekly}</p><p>Thirsty Thursday at the Patio! $5 select Texas Drafts 3-10pm.</p>") == \
        [([3], "3:00 pm - 10:00 pm", "Thirsty Thursday at the Patio! $5 select Texas Drafts 3-10pm")]
    assert deals("<p>Half off bottles of wine on Mondays, and $5 martinis on Tuesdays.</p>") == \
        [([0], "", "Half off bottles of wine on Mondays")]
    # What keeps together in a sentence: an offer's own items, told with commas too (a tavern's Thursday line, which
    # goes on to talk of the weekend), a deal's days and hours with its offers, a list of prices, the terms of an offer
    for line in ("$4 Thursday drink specials! Thursdays are easy at the Tavern with $4 well drinks, Fireball shots, and "
                 "Miller Lite drafts all night, so kick off the weekend early.",
                 "Happy hour Monday - Thursday 3-6pm, Friday 3-7pm: $5 wells",
                 "Industry Tuesday: $7 Fireball, $7 Espolon, $7 Deep Eddy, $8 Rumple, $8 Jameson, & $9 Shifty",
                 "Kids eat free Monday through Wednesday, 4:00 PM - 7:00 PM! Valid for children 10 and under. Dine-in only.",
                 "Every Monday through Friday from 3 to 6 pm, join us for Southern favorites, handcrafted cocktails, and a cold "
                 "beer. Appetizers start at $5.95 and beer starts at $3!"):
        assert P._statements(line) == [line]


def test_what_build_257_showed_a_deal_named_after_the_card_above_it():
    # Dec 31. A patio bar's specials page gives each deal as a card. The happy hour's card states its offers, and the
    # card under it was shown as "Happy Hour: $6 house Margaritas! every Wednesday, 3-10pm...". A line that tells its
    # offer first and its days after is a deal of its own.
    page = ("<p>Happy Hour, $6 Margaritas, $6 house Wine, $5 Well Drinks, $4 Domestic Beer</p>"
            "<p>$6 house Margaritas! every Wednesday, 3-10pm. Add a flavor for only $2 more.</p>")
    assert deals(page) == [([2], "3:00 pm - 10:00 pm", "$6 house Margaritas! every Wednesday, 3-10pm. Add a flavor for only $2 more")]
    # ...and so is a day's line under a name whose own line was read as a deal of another day
    page = "<h2>Daily Specials</h2><p>Wednesday: $10 burgers</p><p>Kids eat free with an adult entree</p><p>Thursday: $1 off drafts</p>"
    assert deals(page) == [([2], "", "Wednesday: $10 burgers"), ([2], "", "Kids eat free with an adult entree"),
                           ([3], "", "Thursday: $1 off drafts")]
    page = """<p>Friday plans? Consider them poured.</p><p>Grab your girls and join us for Ladies Night at the Park! $8 Espresso
        Martinis</p><p>Saturday: $5 mimosas until 3pm</p>"""
    assert deals(page)[1] == ([5], "until 3:00 pm", "Saturday: $5 mimosas until 3pm")
    # What keeps its name: a line that opens with days and hours gives the named deal's own, and a name that states no
    # offer of its own stands over each day's line
    page = "<p>Ladies Night: $5 martinis</p><p>Every Thursday 6pm - 10pm, $2 off wine too</p>"
    assert deals(page) == [([3], "6:00 pm - 10:00 pm", "Ladies Night: $5 martinis: Every Thursday 6pm - 10pm, $2 off wine too")]
    page = "<p>Happy Hour $5 wells</p><p>Monday - Friday 3-6pm: $2 off drafts</p>"
    assert deals(page) == [(WEEKDAYS, "3:00 pm - 6:00 pm", "Happy Hour $5 wells: Monday - Friday 3-6pm: $2 off drafts")]
    page = "<h2>Happy Hour</h2><p>Monday: $2 off drafts 3-6pm</p><p>Tuesday: $3 wells 3-6pm</p>"
    assert [d[2] for d in deals(page)] == ["Happy Hour: Monday: $2 off drafts 3-6pm", "Happy Hour: Tuesday: $3 wells 3-6pm"]


def test_what_builds_258_and_259_showed_two_sets_of_days_and_a_line_cut_before_its_offer():
    # Jan 1, 2027. A brewery's page sums up its happy hours in a sentence, and the weekdays' hours were read as the
    # Sunday deal's: "Sunday, 3 - 6 pm". A line that speaks of weekdays and names a day outside them tells of two sets
    # of days, and is not one deal's line. The page's own Sunday line stands.
    page = """<p>See 3rd Level Brewing's Round Rock happy hour lineup: weekday pint deals 3-6 PM plus a Sunday Sad Hour with $6
        pints and sad movies.</p><h3>Which happy hour specials can I get?</h3><p>Yes. Our Sunday Sad Hour runs from 7:00 pm
        to 9:00 pm with most pints at $6</p>"""
    assert deals(page) == [([6], "7:00 pm - 9:00 pm", "Which happy hour specials can I get?: Yes. Our Sunday Sad Hour runs from "
                                                     "7:00 pm to 9:00 pm with most pints at $6")]
    assert P._two_sets("Happy hour weekdays 3-6pm and all day Sunday")
    # "weekend" beside the days it is loosely said of, or "weekday" beside the weekdays, is one set of days
    assert not any(P._two_sets(x) for x in ("Weekend DJ nights | Fri & Sat", "Weekday happy hour Monday - Friday 3-6pm",
                                            "Weekdays | 2:00 pm - 6:00 pm", "Happy Hour Monday - Friday 3pm - 6pm"))
    # A smokehouse's happy hour is a long sentence with its prices at the end, and what was shown stopped before them
    # ("...handcrafted cocktails, and a cold…"). A line is shown from where it states its offer.
    page = """<h2>Smokin' Happy Hour</h2><p>Every Monday through Friday from 3 to 6 pm, join us for Southern favorites,
        handcrafted cocktails, and a cold beer. Appetizers start at $5.95 and beer starts at $3!</p>"""
    assert deals(page, "https://tavern.example/promotion/happyhour/") == \
        [(WEEKDAYS, "3:00 pm - 6:00 pm", "Smokin' Happy Hour: …Appetizers start at $5.95 and beer starts at $3!")]
    assert P._focus("$5 wells and half off drafts, every day of the week, for as long as the patio is open and the sun is "
                    "up, and then some more words to make it long", 110).startswith("$5 wells")      # the offer comes first
    # A tavern's page sets two sentences together with no space ("...tavern fare.Brick House..."), and the paragraph was
    # one line of 400 characters, shown from its start. A long paragraph is taken a sentence at a time there too.
    para = ("While enjoying a cold beverage we offer our guests a true next generation experience with our inventive menu of "
            "American tavern fare.Brick House Tavern + Tap offers a large selection of your favorite brews with over 30 "
            "selections on tap and a full bar.Join us for happy hour Monday - Friday 3pm - 6pm with $8 snacks and $1 off drafts.")
    assert [x[:12] for x in lines_of(f"<p>{para}</p>")] == ["While enjoyi", "Brick House ", "Join us for "]
    assert deals(f"<p>{para}</p>") == [(WEEKDAYS, "3:00 pm - 6:00 pm", "Join us for happy hour Monday - Friday 3pm - 6pm with "
                                                                      "$8 snacks and $1 off drafts")]


def test_what_build_260_showed_a_deals_day_its_own_title_and_what_is_shown_of_a_long_line():
    # Jan 1, 2027. Each page is shaped like the lines the build's log gave.
    # A restaurant's specials: each day's special is named for its day, and Friday's line ends with a word about all of
    # them. It was read as "Tuesday to Friday", and both were shown as "...all for just $10.99." with no word of what.
    served = ("Each one is served with a side of rice and refried beans, plus your choice of sweet or unsweet iced tea or a "
              "fountain drink, all for just $10.99.")
    page = f"""<p>Tuesday Specials - CRISPY TACO PLATE • It's Taco Tuesday every Tuesday at Anita's!</p><p>{served}</p>
        <p>Friday Special - CHALUPA PLATE • Enjoy two bean and cheese chalupas topped with lettuce and tomatoes • Our All Day
        Specials are available Tuesday through Friday!</p><p>{served}</p>"""
    tail = "…plus your choice of sweet or unsweet iced tea or a fountain drink, all for just $10.99."
    assert deals(page) == [([1], "", "Tuesday Specials - CRISPY TACO PLATE: " + tail),
                           ([4], "", "Friday Special - CHALUPA PLATE: " + tail)]
    # a deal named for two days is both days', and a name with no day in it takes the line's days
    assert deals("<p>Taco Tuesday and Thursday: $2 tacos</p>") == [([1, 3], "", "Taco Tuesday and Thursday: $2 tacos")]
    # A pub's specials are cards, and one card's title stood over the next card's words: "Tequila Tuesdays: Irish
    # Tuesdays, come get lucky...". A line that opens with a name of its own for its day is told under that name.
    page = """<p>Tequila Tuesdays</p><p>Irish Tuesdays, come get lucky with $6 20oz pints of Guinness, $5.50 carbombs and $5
        shots of Jameson.</p>"""
    assert deals(page) == [([1], "", "Irish Tuesdays, come get lucky with $6 20oz pints of Guinness, $5.50 carbombs and $5 "
                                     "shots of Jameson")]
    # An oyster bar: "Happy Hour 3PM-6PM!: $1 gulf oyster all-day every Tuesday!!!". A line that says all day is not told
    # under a name that has hours.
    page = "<p>Happy Hour 3PM-6PM!</p><p>$1 gulf oyster all-day every Tuesday!!!</p><p>11:30 AM - 9:00 PM</p>"
    assert deals(page) == [([1], "11:30 am - 9:00 pm", "$1 gulf oyster all-day every Tuesday!!!")]
    # A tavern's words about itself stand in the page's data, its sentences set together with no space. They are taken a
    # sentence at a time there too, and the site's buttons ("View Menus Book an Event Happy Hour") name no deal of a
    # sentence before them. (Its brunch with $4 mimosas had been read only because "Happy Hour" stood in the same run.)
    about = ("While enjoying a cold beverage we offer our guests a true next generation experience with our inventive menu of "
             "American tavern fare.Brick House Tavern + Tap offers a large selection of your favorite brews, so visit anytime "
             "or bring the crew for brunch every Saturday and Sunday until 2pm featuring $4 mimosas!We are open for dine-in, "
             "pick-up, and delivery.View Menus Book an Event Happy Hour Virtual Tour")
    page = '<script type="application/ld+json">' + json.dumps({"@type": "Restaurant", "description": about}) + "</script>"
    assert [x[:11] for x in P.data_blocks(page)[0]] == ["While enjoy", "Brick House", "We are open", "View Menus "]
    assert deals(page) == []
    # what is shown of a long line starts at the first clause that still holds its offer, not at the last
    assert P._focus(served, 110) == "…plus your choice of sweet or unsweet iced tea or a fountain drink, all for just $10.99."
    assert P._focus("$5 wells, $3 drafts and a long list of other things that goes on well past the hundred and ten characters "
                    "a line may take up on the page", 110).startswith("$5 wells")


def test_what_builds_261_and_262_showed_a_line_of_its_own_under_another_deals_card():
    # Jan 2, 2027. Each page is shaped like the lines the builds' logs gave.
    # A pizza place's cards: the lunch buffet was shown as "Kids eat Free: Come on by for our ... buffet Mon-Fri 11am-2pm
    # for only $14.95!". A line with days of its own and a subject of its own before its offer is told by itself.
    page = """<p>Kids eat Free! Buy One Adult Italian Entree receive One Kids Menu Item Free!</p><p>Come on by for our All You
        Can Eat Salad and Pizza buffet Mon-Fri 11am-2pm for only $14.95!</p>"""
    assert deals(page) == [(WEEKDAYS, "11:00 am - 2:00 pm", "Come on by for our All You Can Eat Salad and Pizza buffet Mon-Fri "
                                                           "11am-2pm for only $14.95!")]
    # ...and so is a line that opens with a name of its own for its day: "Happy Hour $1 off all Beers and Seltzers $2 off all
    # Liquor Drinks: Sunday Funday 11am-Close $1 off Domestics and Wells" gave Sunday the happy hour's offers
    page = "<p>Happy Hour $1 off all Beers and Seltzers $2 off all Liquor Drinks</p><p>Sunday Funday 11am-Close $1 off Domestics and Wells</p>"
    assert deals(page) == [([6], "after 11:00 am", "Sunday Funday 11am-Close $1 off Domestics and Wells")]
    # days and hours alone before the offer are still the named deal's own
    page = "<p>Ladies Night: $5 martinis</p><p>Every Thursday 6pm - 10pm, $2 off wine too</p>"
    assert deals(page) == [([3], "6:00 pm - 10:00 pm", "Ladies Night: $5 martinis: Every Thursday 6pm - 10pm, $2 off wine too")]
    # A ramen shop: "Friday to Sunday, until 1:30 am: 5% off Use NINJAMEM5 on online pickup orders". The days were the
    # kitchen's hours, in a sentence about when it is open, and the offer a code for ordering online, on the line the
    # offer runs on into.
    page = """<p>Arlington's first traditional ramen shop. Every bowl made to order, and the kitchen stays open until 1:30 AM
        Friday through Sunday.</p><p>5% off</p><p>Use NINJAMEM5 on online pickup orders, pay at the store.</p>"""
    assert deals(page) == []
    assert deals("<h2>Specials</h2><p>Friday</p><p>5% off</p><p>Use NINJAMEM5 on online pickup orders, pay at the store.</p>") == []
    assert deals("<h2>Specials</h2><p>Friday</p><p>Half off</p><p>bottles of wine</p>") == [([4], "", "Friday: Half off bottles of wine")]
    # A steakhouse's happy hour: the lines quoted for it stopped at the first sentence's end, before the line with the offer
    page = """<h2>Happy hour</h2><p>Happy hour at Knife runs Monday through Friday from 4 to 6pm, at the bar and on the patio at
        The District at Willow Bend.</p><p>The bar opens at 4pm every day - come for $5 drafts, $10 craft cocktails, $9
        wines, and small bites from the kitchen.</p>"""
    quote = read_page(page, "https://tavern.example/happy-hour", TODAY)[0][0].quote
    assert "come for $5 drafts" in quote and len(quote) <= 261
    # A tavern's Tuesday burger was shown as "Smash burger Tuesday: …$8": what the price is for comes with it
    page = """<p>SMASH BURGER TUESDAY</p><p>6 oz Single Patty All Beef Hand formed Patty, Brioche Bun, Cheddar Cheese, Secret
        Sauce and House Cut Fries! $8</p>"""
    assert deals(page) == [([1], "", "Smash burger Tuesday: …Brioche Bun, Cheddar Cheese, Secret Sauce and House Cut Fries! $8")]
    assert P._told("Every Monday through Friday from 3 to 6 pm, join us for Southern favorites, handcrafted cocktails, and a cold "
                   "beer. Appetizers start at $5.95 and beer starts at $3!", 110) == "…Appetizers start at $5.95 and beer starts at $3!"


def test_what_is_not_a_standing_deal_is_not_read_as_one():
    for page in (
            # points and sign-ups; a hotel's room rate; a code for ordering online
            "<p>Points on every tab, double points Monday through Wednesday before 8 PM, and $5 off just for joining.</p>",
            "<p>Texas residents enjoy 15% off the best available rate, perfect for a weekend escape.</p>",
            "<p>Taco Tuesday online: 20% off with code TACO at checkout</p>",
            # a dish of the day, a set lunch, the price of a lane
            "<h2>Specials</h2><p>FRIDAY SPECIAL: FISH &amp; CHIPS beer-battered cod with fries $21</p>",
            "<p>Lunch Special. Served Monday through Friday until 3pm: salad, pizza and a drink $16</p>",
            "<h2>Weekly Specials</h2><p>Thursday - Saturday: $100 per bay per hour</p>",
            # an offer for one date
            "<p>New Year's Eve Happy Hour: half off champagne all night, Thursday</p>",
            "<p>Happy Hour this Friday, Jan 8: $5 wells from 4pm to 7pm</p>",
            # several deals told in one sentence: none can be read for its days
            "<p>Yes - $5 happy hour margaritas, Tequila Tuesday (50% off select pours), Wine Wednesday (50% off bottles) "
            "and $1 margaritas at Friday brunch.</p>"):
        assert deals(page) == [], page
    # the hours a place is open are not the days of its deal
    assert deals("<p>Happy Hour: $5 wells</p><p>Hours: Monday - Sunday 11am - 2am</p>") == []


def test_a_happy_hour_needs_its_hours_and_a_person_is_told_what_is_missing():
    assert deals("<p>Happy Hour Sips (Tue-Fri)</p><p>House wine bottles 1/2 price</p>") == []
    assert said("<p>Happy Hour Sips (Tue-Fri)</p><p>House wine bottles 1/2 price</p>") == \
        ["its hours are not given, could not be read, or differ by day"]
    assert deals("<p>Happy Hour all night on Mondays: 25% off bar food</p>") == \
        [([0], "", "Happy Hour all night on Mondays: 25% off bar food")]
    assert deals("<p>Happy hour 3-6 daily: half off drafts</p>")[0][1] == "3:00 pm - 6:00 pm"      # the afternoon
    assert deals("<p>Mondays, 5pm-Close: 50% Off Sparkling Wine</p>") == \
        [([0], "after 5:00 pm", "Mondays, 5pm-Close: 50% Off Sparkling Wine")]
    two = "<p>Daily Happy Hour Specials: Monday - Thursday 5 pm - 6 pm Friday - Sunday 12 pm - 5 pm</p><p>$5 wells</p>"
    assert deals(two) == [] and said(two) == ["its hours are not given, could not be read, or differ by day"]
    # the page gives the same deal's hours two ways (beside the offer, and at its foot): a person is asked which
    twice = """<h2>Happy Hour</h2><p>Monday, Wednesday-Friday · 2PM - 6PM</p><p>Cocktails $10</p><p>Bar Bites: 3 for $10</p>
        <h2>Come hang with us</h2><p>Happy Hour</p><p>Monday, Wednesday - Friday</p><p>4-6 PM</p>
        <p>Reverse Happy Hour</p><p>Thursday · 9 PM - Close</p>"""
    assert deals(twice) == [] and "it gives the deal's hours two ways" in said(twice)
    assert deals(twice.replace("<p>4-6 PM</p>", "<p>2-6 PM</p>")) == \
        [([0, 2, 3, 4], "2:00 pm - 6:00 pm", "Happy Hour: Cocktails $10; Bar Bites: 3 for $10")]
    assert said("<p>Happy Hour Mon-Fri until 7 PM</p><p>See the menu</p>") == ["it gives the days but not what the offer is"]
    assert said("<p>Join us for happy hour, late night, or brunch. Cheers!</p>") == ["it gives neither the days nor the offer"]
    assert said("<h2>Our Story</h2><p>We opened in 2014.</p>") == []


def test_a_deal_in_the_pages_data_is_read_too():
    # a page that is empty until a script runs, with its questions and answers in its data
    faq = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": "Do you serve cocktails?",
           "acceptedAnswer": {"@type": "Answer", "text": "Yes, we have a full cocktail menu. Happy Hour Specials: $7 Signature "
                              "Cocktails Every Day from 4:00 PM to 6:00 PM."}}]}
    page = f'<div id="root"></div><script type="application/ld+json">{json.dumps(faq)}</script>'
    assert deals(page) == [(DAILY, "4:00 pm - 6:00 pm", "Happy Hour Specials: $7 Signature Cocktails Every Day from 4:00 PM to 6:00 PM")]
    # a menu section named for the deal: the prices in it are the deal's, whatever the page
    menu = {"@type": "Menu", "hasMenuSection": [
        {"@type": "MenuSection", "name": "Social Hour", "description": "Monday - Thursday, 4 PM - 6 PM",
         "hasMenuItem": [{"@type": "MenuItem", "name": "Crunchy Salad", "offers": {"@type": "Offer", "price": "8"}},
                         {"@type": "MenuItem", "name": "Pepper Salmon", "offers": {"@type": "Offer", "price": "$9"}}]},
        {"@type": "MenuSection", "name": "Dinner", "hasMenuItem": [{"@type": "MenuItem", "name": "Ribeye", "offers": {"price": "42"}}]}]}
    page = f'<script type="application/ld+json">{json.dumps(menu)}</script><h1>Menus</h1>'
    assert deals(page, "https://tavern.example/menus") == \
        [([0, 1, 2, 3], "4:00 pm - 6:00 pm", "Social Hour: Crunchy Salad $8; Pepper Salmon $9")]
    assert deals('<script type="application/ld+json">{not json</script><p>Our story</p>') == []
    # an item whose name carries its price is not given the price twice
    menu = {"@type": "MenuSection", "name": "Monday Specials", "hasMenuItem": [
        {"@type": "MenuItem", "name": "$1 Rolled Tacos", "offers": {"price": "1"}}, {"@type": "MenuItem", "name": "Mini Beers", "offers": {"price": "2.50"}}]}
    assert P.data_blocks(f'<script type="application/ld+json">{json.dumps(menu)}</script>') == \
        [["Monday Specials", "$1 Rolled Tacos", "Mini Beers $2.50"]]


def test_a_pages_words_a_line_for_each_block():
    page = """<html><head><title>T</title><style>p{}</style></head><body><!-- $5 off --><nav><a
        href="/menu" class="x">Menu</a></nav><div>Crunchy Salad</div><div> $8 </div><p>\u200b</p>
        <table><tr><td>Wells</td><td>$8.00</td><td>$7.00</td></tr></table><script>var a = "$1 off";</script>
        <p>Happy&nbsp;Hour &amp; more<br>every day</p></body></html>"""
    assert lines_of(page) == ["Menu", "Crunchy Salad $8", "Wells | $8.00 | $7.00", "Happy Hour & more", "every day"]


def test_the_pages_a_site_links_as_its_deals_and_a_site_of_several_places():
    page = """<a href="/happy-hour">Happy Hour</a> <a href="/menus/">Menus</a> <a href="/special-orders">Special orders</a>
        <a href="https://elsewhere.example/specials">Specials</a> <a href="/s/happy-hour-menu.pdf">Happy hour menu</a>
        <a href="/latest-news/2018/happy-hour">Happy hour news</a> <a href="/gift-cards">Gift cards</a>
        <a href="/drinks#beer">Drinks</a> <a href="mailto:a@tavern.example">Specials by mail</a> <a href="/">Home</a>"""
    links, files = deal_links(page, "https://www.tavern.example/", "tavern.example")
    assert links == [(3, "https://www.tavern.example/happy-hour"), (1, "https://www.tavern.example/drinks"),
                     (1, "https://www.tavern.example/menus/")]
    assert files == ["https://www.tavern.example/s/happy-hour-menu.pdf"]
    dated = '<a href="/2025/happy-hour">Happy Hour</a> <a href="/event/happy-hour-2026-12-26-16-00">Happy Hour</a>'
    assert [u for _, u in deal_links(dated, "https://tavern.example/", "tavern.example", TODAY)[0]] == \
        ["https://tavern.example/event/happy-hour-2026-12-26-16-00"]                # this year's page, not last year's
    assert deal_links(dated, "https://tavern.example/", "tavern.example", date(2027, 1, 4))[0] == []
    assert not several_places(page)
    assert several_places('<a href="/locations/downtown">Downtown</a><a href="/locations/north">North</a>')
    assert several_places('<a href="/austin">Austin, TX</a> <a href="/chicago">Chicago, IL</a>')
    assert several_places('<a href="/find-us">Locations</a>') and not several_places('<a href="/location">Location</a>')


# --- the map -----------------------------------------------------------------------------------------------------
def _place(i, website, name="The Tavern", kind="bar", lat=30.27, lon=-97.74, **tags):
    return {"type": "node", "id": i, "lat": lat, "lon": lon,
            "tags": {"amenity": kind, "name": name, "website": website, "addr:housenumber": "12",
                     "addr:street": "Main St", "addr:city": "Austin", **tags}}


def test_the_places_on_the_map_with_a_site_of_their_own():
    data = {"elements": [
        _place(1, "https://www.tavern.example/happy"),
        _place(2, "http://chain.example/austin", name="Big Chain", **{"brand:wikidata": "Q1"}),
        _place(3, "https://www.facebook.com/somebar", name="Some Bar"),
        _place(4, "twobranch.example", name="Two Branch", lat=30.30), _place(5, "twobranch.example", name="Two Branch", lat=30.40),
        _place(6, "https://known.example/", name="Known Cafe", kind="cafe"),
        _place(7, "https://diner.example", name="Lone Diner", kind="restaurant", lat=31.5, lon=-100.0),
        _place(8, "https://shop.example", name="A Shop", kind="fuel"),
        {"type": "way", "id": 9, "center": {"lat": 30.2702, "lon": -97.7402}, "tags": {"amenity": "pub", "name": "No Site Pub"}}]}
    sites, left = parse_map(data, covered={"known.example"})
    assert sorted(sites) == ["diner.example", "tavern.example"]
    t = sites["tavern.example"]
    assert (t.url, t.name, t.kind, t.address, t.ref) == ("https://www.tavern.example/happy", "The Tavern", "bar",
                                                         "12 Main St, Austin", "osm:node/1")
    assert t.around > sites["diner.example"].around == 1              # downtown, among the others; alone on its road
    assert dict(left) == {"a chain's branch": 1, "its website is a page on another site": 1,
                          "its site serves several places": 2, "the registry has it already": 1}
    # a place the registry has under another address (its hotel's site), on the map with a site of its own: the same
    # name at the same spot is the same place, and the person's entry stands
    sites, left = parse_map(data, covered={"known.example"}, known=[("thetavern", 30.2701, -97.7401), ("lonediner", 29.0, -95.0)])
    assert sorted(sites) == ["diner.example"] and left["the registry has it already"] == 2


# --- the reader --------------------------------------------------------------------------------------------------
class _Net:
    """A PoliteClient whose network is a dict: address -> a page, a status, an exception, or (where it leads, a page)."""

    def __init__(self, tmp_path, pages):
        self.client = PoliteClient(DB(tmp_path / "c.db"), Settings(cache_dir=tmp_path, assistant=False))
        self.pages, self.calls = pages, []

        async def fetch(url, params, headers, html, timeout_s):
            key = cache_key(url, params)
            self.calls.append(key)
            got = self.pages.get(key, "" if key.endswith("/robots.txt") else 404)
            if isinstance(got, Exception):
                raise got
            final, got = got if isinstance(got, tuple) else (key, got)
            status, body = (got, b"") if isinstance(got, int) else (200, got.encode())
            return Response(key, final, status, "text/html", body, time.time())
        self.client._fetch = fetch


HOME = '<h1>The Tavern</h1><a href="/happy-hour">Happy Hour</a> <a href="/menu">Menu</a><p>Open daily 11am - 2am</p>'
HAPPY = "<h1>Happy Hour</h1><p>Monday - Friday 3pm - 6pm</p><p>$5 wells and half off drafts</p>"


def _site(host="tavern.example", url=None, name="The Tavern", around=5):
    return PlaceSite(host, url or f"https://{host}/", name, "bar", 30.27, -97.74, "12 Main St, Austin", "osm:node/1", around)


def test_reading_a_site_finds_its_deal_page_and_remembers_what_it_said(tmp_path):
    net = _Net(tmp_path, {"https://tavern.example/": HOME, "https://tavern.example/happy-hour": HAPPY,
                          "https://tavern.example/menu": "<p>Burger $14</p>"})
    ps = PlaceSites(net.client)
    got = asyncio.run(ps.read(_site(), TODAY))
    deal, = got["deals"]
    assert (deal["days"], deal["time"], deal["offer"], deal["url"]) == \
        (WEEKDAYS, "3:00 pm - 6:00 pm", "Happy Hour: $5 wells and half off drafts", "https://tavern.example/happy-hour")
    assert got["pages"] == 2 and "https://tavern.example/menu" not in net.calls       # a deal is found: no menu is read
    assert ps.need(_site()) == 0 and ps.kept("tavern.example")[0]["deals"] == got["deals"]
    # the pages themselves are not kept: a build reads thousands of them
    assert net.client.store.cache_get("https://tavern.example/happy-hour").body.startswith(b"<!-- slomp:")
    # as a regular deal: the registry's kind of entry, with the page as its evidence
    (r,), unused = ps.regulars(Regulars(net.client, net.client.store).venues, TODAY, datetime.now(timezone.utc))
    assert (r.origin, r.brand, r.offer, r.schedule.days, r.status) == \
        ("found", "The Tavern", "Happy Hour: $5 wells and half off drafts", WEEKDAYS, "confirmed") and not unused
    assert status_text(r) == "Read on tavern.example" and r.evidence[0].url == "https://tavern.example/happy-hour"
    assert r.places == [{"name": "The Tavern", "address": "12 Main St, Austin", "lat": 30.27, "lon": -97.74}]
    assert [str(w[0])[:5] + "-" + str(w[1])[:5] for w in r.schedule.windows] == ["15:00-18:00"]


def test_what_stops_a_site_from_being_read(tmp_path):
    pages = {
        "https://walled.example/": Blocked("https://walled.example/", "the site served a bot check"),
        "https://shut.example/robots.txt": "User-agent: *\nDisallow: /",
        "https://noai.example/robots.txt": "User-agent: *\nAllow: /\n\nUser-agent: ClaudeBot\nDisallow: /",
        "https://noai.example/": HAPPY,
        "https://moved.example/": ("https://casino.example/", HAPPY),
        "https://group.example/": '<a href="/austin">Austin, TX</a><a href="/chicago">Chicago, IL</a>' + HAPPY,
        "https://gone.example/": 404, "https://down.example/": 503,
        "https://plain.example/": "<h1>Plain Cafe</h1><p>Coffee and pie.</p>",
        "https://shy.example/": "<p>Happy Hour Mon-Fri until 7 PM</p>"}
    net = _Net(tmp_path, pages)
    ps = PlaceSites(net.client)
    note = lambda host: asyncio.run(ps.read(_site(host), TODAY))["note"]      # noqa: E731
    assert note("walled.example") == "the site answered with a bot check"
    assert note("shut.example") == "disallowed by robots.txt"
    assert note("noai.example") == "the site's robots.txt turns away AI assistants" and "https://noai.example/" not in net.calls
    assert note("moved.example") == "its address leads to another site"
    assert note("group.example") == "its site serves several places"
    assert note("gone.example") == "the site answered HTTP 404" and note("down.example") == "the site answered HTTP 503"
    assert note("plain.example") == "its pages state no standing deal"
    assert note("shy.example") == "it names a deal without its days or its offer"
    assert all(not ps.kept(h)[0]["deals"] for h in ("walled.example", "noai.example", "moved.example", "group.example"))
    assert [(m["place"], m["site"], m["why"]) for m in ps.to_check()] == \
        [("The Tavern", "shy.example", "it gives the days but not what the offer is")]
    # how long each is left alone: a failure that passes is tried again sooner
    left = lambda host: (ps.kept(host)[1].expires_at - time.time()) / DAY      # noqa: E731
    assert 3 <= left("down.example") <= 4.5 < 14 <= left("walled.example") <= 21 < 30 <= left("plain.example") <= 45


def test_a_place_inside_a_bigger_site_is_read_from_its_own_pages(tmp_path):
    # a hotel's restaurant: the map gives its page, and the hotel's other restaurants have happy hours of their own
    mine = "https://hotel.example/austin/dining/the-grill"
    pages = {mine: '<h1>The Grill</h1><a href="/austin/dining/the-grill/drinks-menu">Drinks</a> '
                   '<a href="/houston/dining/monarch/happy-hour">Happy Hour</a> <a href="/austin/offers">Specials</a>',
             mine + "/drinks-menu": "<p>Old Fashioned $14</p>",
             "https://hotel.example/houston/dining/monarch/happy-hour": HAPPY,
             "https://hotel.example/sitemap.xml": "<urlset><url><loc>https://hotel.example/houston/happy-hour</loc></url></urlset>"}
    net = _Net(tmp_path, pages)
    got = asyncio.run(PlaceSites(net.client).read(_site("hotel.example", mine, "The Grill"), TODAY))
    assert got["deals"] == [] and got["pages"] == 2
    assert [c for c in net.calls if "robots" not in c] == [mine, mine + "/drinks-menu"]
    # a branch's own page speaks for the branch, though the site is several places'
    branch = "https://cafes.example/locations/downtown"
    pages = {branch: '<a href="/locations/north">North</a><a href="/locations/downtown">Downtown</a>'
                     "<p>Happy Hour Specials: $7 cocktails every day from 4:00 PM to 6:00 PM</p>"}
    got = asyncio.run(PlaceSites(_Net(tmp_path / "b", pages).client).read(_site("cafes.example", branch), TODAY))
    assert [d["days"] for d in got["deals"]] == [DAILY] and got["pages"] == 1


def test_a_sitemap_names_the_deal_page_when_no_link_does(tmp_path):
    pages = {"https://tavern.example/robots.txt": "Sitemap: /sitemap.xml\nSitemap: ftp://nowhere\nUser-agent: *\nAllow: /",
             "https://tavern.example/": "<h1>The Tavern</h1><p>Welcome.</p>",
             "https://tavern.example/sitemap.xml": "<urlset><url><loc>https://tavern.example/about</loc></url>"
                                                   "<url><loc>https://tavern.example/latest-news/2019/happy-hour</loc></url>"
                                                   "<url><loc>https://tavern.example/happy-hour</loc></url></urlset>",
             "https://tavern.example/happy-hour": HAPPY}
    net = _Net(tmp_path, pages)
    got = asyncio.run(PlaceSites(net.client).read(_site(), TODAY))
    assert [d["url"] for d in got["deals"]] == ["https://tavern.example/happy-hour"]
    # what a robots.txt gives as its sitemap can be anything: it is never followed off the site, and never ends a read
    pages["https://tavern.example/robots.txt"] = "Sitemap: http://[bad\nSitemap: https://elsewhere.example/sitemap.xml"
    del pages["https://tavern.example/sitemap.xml"]
    net = _Net(tmp_path / "b", pages)
    got = asyncio.run(PlaceSites(net.client).read(_site(), TODAY))
    assert got["note"] == "its pages state no standing deal" and not any("elsewhere" in c for c in net.calls)


def test_a_build_reads_the_densest_places_first_and_no_more_than_it_may(tmp_path):
    pages = {f"https://p{i}.example/": "<h1>A Cafe</h1><p>Coffee and pie.</p>" for i in range(6)}
    pages["https://p4.example/"] = HAPPY
    net = _Net(tmp_path, pages)
    ps = PlaceSites(net.client)
    sites = [_site(f"p{i}.example", around=i) for i in range(6)]                 # p5 is where places are densest
    got = asyncio.run(ps.read_all(sites, budget=2, today=TODAY))
    assert (got.sites, got.read, got.waiting, got.with_deal, got.deals) == (6, 2, 4, 1, 1)
    assert [c.split("/")[2] for c in net.calls if c.endswith(".example/")] == ["p5.example", "p4.example"]
    assert got.notes == {"its pages state no standing deal": 1}
    # the next build goes on where this one stopped, and reads nothing twice
    net.calls.clear()
    got = asyncio.run(ps.read_all(sites, budget=3, today=TODAY))
    assert (got.read, got.waiting) == (3, 1) and sorted(c.split("/")[2] for c in net.calls if c.endswith(".example/")) == \
        ["p1.example", "p2.example", "p3.example"]
    # a page that is anything at all does not end a build's reading
    async def broken(site, today=None):
        raise ValueError("a page no rule foresaw")
    ps.read = broken
    got = asyncio.run(ps.read_all(sites, budget=5, today=TODAY))
    assert got.read == 1 and ps.kept("p0.example")[0]["note"] == "the site could not be read (ValueError)"


def test_a_found_deal_stands_only_while_its_page_states_it(tmp_path):
    pages = {"https://tavern.example/": HOME, "https://tavern.example/happy-hour": HAPPY}
    net = _Net(tmp_path, pages)
    ps = PlaceSites(net.client)
    site = _site()
    asyncio.run(ps.read(site, TODAY))
    venues, now = Regulars(net.client, net.client.store).venues, datetime.now(timezone.utc)

    def age(days: float) -> None:                  # the record as it will be, this many days on
        data, rec = ps.kept(site.host)
        for d in data["deals"]:
            d["checked_at"] -= days * DAY
        net.client.store.cache_put(P.KEY + site.host, CachedResponse(rec.url, 200, "application/json", rec.url,
                                                                    json.dumps(data).encode(), rec.fetched_at, time.time() - 1))
    age(3)
    assert ps.need(site) == 1                      # due: its page is read again, and still says it
    asyncio.run(ps.read_all([site], budget=0, today=TODAY))
    assert time.time() - ps.kept(site.host)[0]["deals"][0]["checked_at"] < 60 and len(ps.regulars(venues, TODAY, now)[0]) == 1
    # the page can't be read for a while: what was read stands, until it is a week old
    pages["https://tavern.example/happy-hour"] = 503
    age(3)
    asyncio.run(ps.read_all([site], budget=0, today=TODAY))
    assert len(ps.kept(site.host)[0]["deals"]) == 1 and len(ps.regulars(venues, TODAY, now)[0]) == 1
    age(5)
    assert ps.regulars(venues, TODAY, now)[0] == []                               # eight days old: not shown
    asyncio.run(ps.read_all([site], budget=0, today=TODAY))
    assert ps.kept(site.host)[0]["deals"] == []
    # the page changes its offer: the new one is read in its place; it drops the offer: the deal goes at once
    pages["https://tavern.example/happy-hour"] = HAPPY.replace("$5 wells", "$6 wells")
    net.client.store.cache_put(P.KEY + site.host, CachedResponse("", 200, "", "", b"{}", 0, 0))
    asyncio.run(ps.read(site, TODAY))
    pages["https://tavern.example/happy-hour"] = HAPPY.replace("$5 wells", "$7 wells")
    age(3)
    asyncio.run(ps.read_all([site], budget=0, today=TODAY))
    assert [d["offer"] for d in ps.kept(site.host)[0]["deals"]] == ["Happy Hour: $7 wells and half off drafts"]
    # ...and the build's log lists the new reading, like a first one: nothing is shown that no log has given with its lines
    pages["https://tavern.example/happy-hour"] = HAPPY.replace("$5 wells", "$8 wells")
    age(3)
    got = asyncio.run(ps.read_all([site], budget=0, today=TODAY))
    assert [(x["offer"], x["again"]) for x in got.new] == [("Happy Hour: $8 wells and half off drafts", False)]
    age(3)
    assert asyncio.run(ps.read_all([site], budget=0, today=TODAY)).new == []      # read again and unchanged: not listed
    pages["https://tavern.example/happy-hour"] = "<h1>Happy Hour</h1><p>Back soon.</p>"
    age(3)
    asyncio.run(ps.read_all([site], budget=0, today=TODAY))
    assert ps.kept(site.host)[0]["deals"] == [] and ps.regulars(venues, TODAY, now)[0] == []
    # the page is no more (as against not answering today): the deal goes at once, and the site is read afresh, where
    # the deal is found again if another page states it now
    pages["https://tavern.example/happy-hour"] = HAPPY
    net.client.store.cache_put(P.KEY + site.host, CachedResponse("", 200, "", "", b"{}", 0, 0))
    asyncio.run(ps.read(site, TODAY))
    pages["https://tavern.example/happy-hour"] = 404
    pages["https://tavern.example/"] = HOME.replace("/happy-hour", "/hh")
    pages["https://tavern.example/hh"] = "<title>Happy Hour</title>" + HAPPY
    age(3)
    asyncio.run(ps.read_all([site], budget=0, today=TODAY))
    assert [d["url"] for d in ps.kept(site.host)[0]["deals"]] == ["https://tavern.example/hh"]
    del pages["https://tavern.example/hh"]
    pages["https://tavern.example/"] = "<h1>The Tavern</h1><p>Closed.</p>"
    age(3)
    asyncio.run(ps.read_all([site], budget=0, today=TODAY))
    assert ps.kept(site.host)[0]["deals"] == [] and ps.regulars(venues, TODAY, now)[0] == []


def test_what_was_read_under_older_rules_is_read_again(tmp_path):
    pages = {"https://tavern.example/": HOME, "https://tavern.example/happy-hour": HAPPY,
             "https://plain.example/": "<h1>Plain Cafe</h1><p>Coffee and pie.</p>"}
    net = _Net(tmp_path, pages)
    ps = PlaceSites(net.client)
    tavern, plain = _site(), _site("plain.example", name="Plain Cafe")
    asyncio.run(ps.read_all([tavern, plain], today=TODAY))
    venues, now = Regulars(net.client, net.client.store).venues, datetime.now(timezone.utc)
    assert (ps.need(tavern), ps.need(plain)) == (0, 0) and len(ps.regulars(venues, TODAY, now)[0]) == 1
    # the rules change (a build showed a wrong reading): the deals read under the old ones are read again in the next
    # build whatever its budget, and stand as they were read until then; the sites that stated none wait their turn
    for site in (tavern, plain):
        data, rec = ps.kept(site.host)
        data["rules"] = P.RULES - 1
        net.client.store.cache_put(P.KEY + site.host, CachedResponse(rec.url, 200, "application/json", rec.url,
                                                                    json.dumps(data).encode(), rec.fetched_at, rec.expires_at))
    assert (ps.need(tavern), ps.need(plain)) == (1, 3) and len(ps.regulars(venues, TODAY, now)[0]) == 1
    net.calls.clear()
    got = asyncio.run(ps.read_all([tavern, plain], budget=0, today=TODAY))
    assert got.read == 1 and "https://tavern.example/" in net.calls and "https://plain.example/" not in net.calls
    assert [(x["offer"], x["again"]) for x in got.new] == [("Happy Hour: $5 wells and half off drafts", True)]   # in the log again
    assert ps.kept(tavern.host)[0]["rules"] == P.RULES and len(ps.regulars(venues, TODAY, now)[0]) == 1
    assert got.lost == [] and got.stale == []

    def older(days: float = 0.0, due: bool = False) -> None:       # the record as read under the rules before, so long ago
        data, rec = ps.kept(tavern.host)
        data["rules"] = P.RULES - 1
        data.pop("moved", None)                    # ...and as the reader before Dec 30 wrote it
        for d in data["deals"]:
            d["checked_at"] -= days * DAY
            d.pop("since", None)
        net.client.store.cache_put(P.KEY + tavern.host, CachedResponse(
            rec.url, 200, "application/json", rec.url, json.dumps(data).encode(), rec.fetched_at,
            time.time() - 1 if due else rec.expires_at))
    # Build 254 (Dec 30): five sites with eleven right deals did not answer in the build that read them again, and
    # their deals were hidden until they would. What was read stands as it was read, like any deal whose page can't be
    # read today; the build names the site and why; and the next build tries again.
    older()
    pages["https://tavern.example/"] = 503
    got = asyncio.run(ps.read_all([tavern], budget=0, today=TODAY))
    kept, rec = ps.kept(tavern.host)
    assert (len(kept["deals"]), kept["rules"], kept["note"]) == (1, P.RULES - 1, "the site answered HTTP 503")
    assert len(ps.regulars(venues, TODAY, now)[0]) == 1 and got.lost == [] and got.new == []
    assert [(x["place"], x["site"], x["deals"], x["note"]) for x in got.stale] == \
        [("The Tavern", "tavern.example", 1, "the site answered HTTP 503")]
    assert rec.expires_at - time.time() <= 1.5 * 3600 and (got.with_deal, got.deals) == (1, 1)
    # ...unless the site turned the reader away (a bot check, its robots.txt): then in two days, as any deal's page is
    older(due=True)
    assert ps.need(tavern) == 1
    data, rec = ps.kept(tavern.host)               # what build 254 left of such a site: no word that it was tried
    net.client.store.cache_put(P.KEY + tavern.host, CachedResponse(rec.url, 200, "application/json", rec.url, json.dumps(
        {k: v for k, v in data.items() if k != "tried"}).encode(), rec.fetched_at, time.time() + 2 * DAY))
    assert ps.need(tavern) == 1 and len(ps.regulars(venues, TODAY, now)[0]) == 1      # tried in the next build, and shown
    pages["https://tavern.example/"] = Blocked("https://tavern.example/", "the site served a bot check")
    asyncio.run(ps.read_all([tavern], budget=0, today=TODAY))
    kept, rec = ps.kept(tavern.host)
    assert kept["note"] == "the site answered with a bot check" and len(kept["deals"]) == 1 and ps.need(tavern) == 0
    assert 2 * DAY - 60 <= rec.expires_at - time.time() <= 3 * DAY and len(ps.regulars(venues, TODAY, now)[0]) == 1
    # a week after its words were last seen the reading stands no longer, and the site is left alone for as long as
    # any that turns the reader away: it is not asked again build after build
    older(days=8, due=True)
    got = asyncio.run(ps.read_all([tavern], budget=0, today=TODAY))
    kept, rec = ps.kept(tavern.host)
    assert kept["deals"] == [] and ps.regulars(venues, TODAY, now)[0] == [] and got.stale == [] and ps.need(tavern) == 0
    assert got.lost == [{"place": "The Tavern", "site": "tavern.example", "note": "the site answered with a bot check"}]
    assert rec.expires_at - time.time() >= 14 * DAY - 60
    # a page the reader trips over ends no build: what was read stands under the rules it was read with
    pages["https://tavern.example/"] = HOME
    net.client.store.cache_put(P.KEY + tavern.host, CachedResponse("", 200, "", "", b"{}", 0, 0))
    asyncio.run(ps.read(tavern, TODAY))
    older()

    async def trips(site, today=None):
        raise TypeError("a page like no other")
    ps.read = trips
    got = asyncio.run(ps.read_all([tavern], budget=0, today=TODAY))
    del ps.read
    kept = ps.kept(tavern.host)[0]
    assert (len(kept["deals"]), kept["rules"], kept["note"]) == (1, P.RULES - 1, "the site could not be read (TypeError)")
    assert len(got.stale) == 1 and len(ps.regulars(venues, TODAY, now)[0]) == 1 and ps.need(tavern) == 0
    # ...and a deal the new rules no longer read is said to be gone
    older(due=True)
    pages["https://tavern.example/happy-hour"] = "<h1>Happy Hour</h1><p>Back soon.</p>"
    got = asyncio.run(ps.read_all([tavern], budget=0, today=TODAY))
    assert got.lost == [{"place": "The Tavern", "site": "tavern.example", "note": "it names a deal without its days or its offer"}]


KIDS = ("<h1>Specials</h1><p>{day}</p><p>Kids Eat Free Program Rules &amp; Regulations: The Offer: One free kids meal from the "
        "children's menu with each adult entrée purchased.</p>")


def test_a_day_that_moves_from_one_reading_to_the_next_is_not_the_deals(tmp_path):
    # Build 254 (Dec 30): a pub's page prints the day it is read over its kids-eat-free rules. Build 253 read "Tuesday"
    # there and build 254 "Wednesday", and the deal was shown for each day in turn.
    pages = {"https://pub.example/": KIDS.format(day="Tuesday"), "https://bar.example/": KIDS.format(day="Tuesday"),
             "https://both.example/": "<h2>Specials</h2><p>Tuesday: half off bottles of wine</p>"}
    net = _Net(tmp_path, pages)
    ps = PlaceSites(net.client)
    pub, bar, both = _site("pub.example", name="The Pub"), _site("bar.example", name="The Bar"), _site("both.example", name="Both")
    venues, now = Regulars(net.client, net.client.store).venues, datetime.now(timezone.utc)
    shown = lambda site: [(r.schedule.days, r.offer[:13]) for r in ps.regulars(venues, TODAY, now)[0] if r.site == site.host]  # noqa: E731

    def later(site, days: float) -> None:          # what is remembered of the site, this many days on, and due
        data, rec = ps.kept(site.host)
        for d in data["deals"]:
            d["checked_at"], d["since"] = d["checked_at"] - days * DAY, d["since"] - days * DAY
        for m in data["moved"].values():
            m["at"] -= days * DAY
        net.client.store.cache_put(P.KEY + site.host, CachedResponse(rec.url, 200, "application/json", rec.url,
                                                                    json.dumps(data).encode(), rec.fetched_at, time.time() - 1))
    for site in (pub, bar, both):
        asyncio.run(ps.read(site, TODAY))
    assert [d["days"] for d in ps.kept(pub.host)[0]["deals"]] == [[1]] and len(shown(pub)) == 1
    # the next reading finds the same offer under another day: it is held back, and a person is told
    pages["https://pub.example/"] = KIDS.format(day="Wednesday")
    later(pub, 1)
    got = asyncio.run(ps.read_all([pub], budget=0, today=TODAY))
    kept = ps.kept(pub.host)[0]
    assert kept["deals"] == [] and kept["note"] == P.WHY_MOVED and shown(pub) == []
    assert got.lost == [{"place": "The Pub", "site": "pub.example", "note": P.WHY_MOVED}]
    assert [(m["site"], m["why"], m["said"][:9]) for m in ps.to_check()] == [("pub.example", P.WHY_MOVED, "Wednesday")]
    # it is looked at again a day later, and a day after that: the day moves each time, and the offer is not shown
    for day in ("Thursday", "Friday"):
        pages["https://pub.example/"] = KIDS.format(day=day)
        later(pub, 1)
        assert ps.need(pub) == 1
        asyncio.run(ps.read_all([pub], budget=0, today=TODAY))
        assert ps.kept(pub.host)[0]["deals"] == [] and shown(pub) == []
    # ...by then the day is the page's own for sure: the site waits its turn like any that states no deal
    assert ps.need(pub) == 0 and ps.kept(pub.host)[1].expires_at - time.time() >= 30 * DAY - 60
    later(pub, 31)
    assert ps.need(pub) == 3
    # A place that moves its deal to another day for good: held back when the day changes, and shown again once a
    # reading a day later gives the same day. A reading the same day says nothing: the page would print the same name.
    pages["https://bar.example/"] = KIDS.format(day="Wednesday")
    later(bar, 2)
    asyncio.run(ps.read_all([bar], budget=0, today=TODAY))
    assert shown(bar) == [] and ps.need(bar) == 0
    later(bar, 0.4)
    asyncio.run(ps.read_all([bar], budget=0, today=TODAY))
    assert shown(bar) == []
    later(bar, 0.7)
    asyncio.run(ps.read_all([bar], budget=0, today=TODAY))
    assert [d["days"] for d in ps.kept(bar.host)[0]["deals"]] == [[2]] and len(shown(bar)) == 1 and ps.kept(bar.host)[0]["moved"] == {}
    # What build 254 left of the pub: "Wednesday", under the rules before, with none of the fields this watch keeps.
    # Read again the same day it stands, and is looked at again a day later; that reading finds "Thursday".
    wed = _site("wed.example", name="The Wed")
    pages["https://wed.example/"] = KIDS.format(day="Wednesday")
    asyncio.run(ps.read(wed, date(2026, 12, 30)))
    data, rec = ps.kept(wed.host)
    data = {**{k: v for k, v in data.items() if k != "moved"}, "rules": P.RULES - 1,
            "deals": [{k: v for k, v in d.items() if k != "since"} | {"checked_at": d["checked_at"] - 0.4 * DAY} for d in data["deals"]]}
    net.client.store.cache_put(P.KEY + wed.host, CachedResponse(rec.url, 200, "application/json", rec.url,
                                                               json.dumps(data).encode(), rec.fetched_at, rec.expires_at))
    got = asyncio.run(ps.read_all([wed], budget=0, today=date(2026, 12, 30)))
    assert [x["days"] for x in got.new] == [[2]] and len(shown(wed)) == 1
    assert (ps.kept(wed.host)[1].expires_at - time.time()) / DAY <= 1.5            # a Wednesday deal read on a Wednesday
    pages["https://wed.example/"] = KIDS.format(day="Thursday")
    later(wed, 1.1)
    got = asyncio.run(ps.read_all([wed], budget=0, today=date(2026, 12, 31)))
    assert shown(wed) == [] and got.lost == [{"place": "The Wed", "site": "wed.example", "note": P.WHY_MOVED}]
    # an offer that stands on two days at once has not moved when the site is read afresh and the page has both
    pages["https://both.example/"] = ("<h2>Specials</h2><p>Tuesday: half off bottles of wine</p>"
                                      "<p>Thursday: half off bottles of wine</p>")
    later(both, 2)
    asyncio.run(ps.read(both, TODAY))
    assert sorted(d["days"] for d in ps.kept(both.host)[0]["deals"]) == [[1], [3]] and ps.kept(both.host)[0]["moved"] == {}


def test_a_deal_read_on_the_very_day_it_names_is_looked_at_again_the_next_day(tmp_path):
    # ...which is when a page that prints today's name shows itself. TODAY is a Monday.
    pages = {"https://mon.example/": "<h2>Specials</h2><p>Monday: half off bottles of wine</p>",
             "https://tue.example/": "<h2>Specials</h2><p>Tuesday: half off bottles of wine</p>"}
    net = _Net(tmp_path, pages)
    ps = PlaceSites(net.client)
    mon, tue = _site("mon.example", name="Mon"), _site("tue.example", name="Tue")
    asyncio.run(ps.read_all([mon, tue], today=TODAY))
    left = lambda site: (ps.kept(site.host)[1].expires_at - time.time()) / DAY      # noqa: E731
    assert 1 - 0.01 <= left(mon) <= 1.5 and 2 - 0.01 <= left(tue) <= 3
    # seen on its day again a day later, it is a deal like any other: read again in two days
    data, rec = ps.kept(mon.host)
    for d in data["deals"]:
        d["checked_at"], d["since"] = d["checked_at"] - 1.1 * DAY, d["since"] - 1.1 * DAY
    net.client.store.cache_put(P.KEY + mon.host, CachedResponse(rec.url, 200, "application/json", rec.url,
                                                               json.dumps(data).encode(), rec.fetched_at, time.time() - 1))
    asyncio.run(ps.read_all([mon], budget=0, today=TODAY))
    assert 2 - 0.01 <= left(mon) <= 3 and len(ps.kept(mon.host)[0]["deals"]) == 1


def test_found_deals_join_the_regular_deals(tmp_path):
    net = _Net(tmp_path, {"https://tavern.example/": HOME, "https://tavern.example/happy-hour": HAPPY})
    registry = tmp_path / "regulars.json"
    registry.write_text(json.dumps({"regulars": [
        {"id": "known", "brand": "Known Cafe", "offer": "Half-price pie on Mondays", "days": ["mon"], "kind": "cafe",
         "link": "https://www.known.example/pie", "site": "known.example", "places": [{"name": "Known Cafe", "lat": 30.3, "lon": -97.7}],
         "evidence": [{"kind": "official", "url": "https://www.known.example/pie", "find": ["Half-price pie"]}]}]}))
    assert P.registry_hosts(registry) == {"known.example"}
    ps = PlaceSites(net.client, covered=P.registry_hosts(registry))
    asyncio.run(ps.read(_site(), TODAY))
    regs = Regulars(net.client, net.client.store, Settings(cache_dir=tmp_path, regulars_path=tmp_path / "none.json"),
                    registry=registry)
    regs.roundups.read = lambda use_cache: asyncio.sleep(0, ([], []))            # no weekday roundups in this test
    regs.also = ps.regulars
    rset = asyncio.run(regs._build(True, datetime(2026, 12, 28, 18, tzinfo=timezone.utc)))
    assert [(r.origin, r.brand, r.status) for r in rset.regulars] == [("found", "The Tavern", "confirmed")]
    assert {"name": "Places' own sites", "ok": True, "entries": 1} in rset.sources
    # the page's own file for the site: the same row a registry entry gets
    from slomp.site import _regular
    row = _regular(rset.regulars[0], TODAY)
    assert (row["origin"], row["status_text"], row["source_url"], row["days_text"]) == \
        ("found", "Read on tavern.example", "https://tavern.example/happy-hour", "Monday to Friday")
    assert row["places"] == [[30.27, -97.74, "The Tavern", "12 Main St, Austin"]]
    assert net.client.store.cache_prefix(P.KEY)[0][0] == "places:tavern.example"
    # the reader is an extra: when it fails, the regular deals are built without it, and the answer says so
    def broken(venues, today, now):
        raise KeyError("lat")
    regs.also = broken
    rset = asyncio.run(regs._build(True, datetime(2026, 12, 28, 18, tzinfo=timezone.utc)))
    assert rset.regulars == [] and {"name": "Places' own sites", "ok": False, "entries": 0, "error": "KeyError: 'lat'"} in rset.sources


def test_a_build_says_what_the_reading_came_to(tmp_path):
    from types import SimpleNamespace
    from slomp.site import place_deals
    the_map = {"elements": [_place(1, "https://tavern.example/"), _place(2, "https://shy.example/", name="Shy Bar", lat=30.3),
                            _place(3, "https://chain.example/", name="Big Chain", brand="Big Chain"),
                            _place(4, "https://later.example/", name="Later Cafe", kind="cafe", lat=31.0)]}
    pages = {cache_key(P.OVERPASS[0], {"data": P.QUERY}): json.dumps(the_map),
             "https://tavern.example/": HOME, "https://tavern.example/happy-hour": HAPPY,
             "https://shy.example/": "<p>Happy Hour Mon-Fri until 7 PM</p><h3>Visit</h3><p>Happy Hour Mon-Fri until 7 PM, see the bar</p>"}
    net = _Net(tmp_path, pages)
    ps = PlaceSites(net.client)
    log = []
    real, P.PLACES_PER_BUILD = P.PLACES_PER_BUILD, 2
    try:
        out = asyncio.run(place_deals(SimpleNamespace(places=ps), datetime(2026, 12, 28, 18, tzinfo=timezone.utc), log.append))
    finally:
        P.PLACES_PER_BUILD = real
    assert log[0].startswith("places' own sites: 3 independent places on the map with a site of their own; 2 known (2 read in "
                             "this build, the rest remembered), 1 wait for a later build; 1 state a standing deal (1 deals), "
                             "1 name one without its days or its offer (")
    assert log[1:] == ["  no deal read: it names a deal without its days or its offer 1", "  places left out: a chain's branch 1",
                       "  found: The Tavern (tavern.example): mon tue wed thu fri, 3:00 pm - 6:00 pm | Happy Hour: $5 wells and "
                       "half off drafts | https://tavern.example/happy-hour",
                       "      its lines: Happy Hour / Monday - Friday 3pm - 6pm / $5 wells and half off drafts",
                       "  to check: Shy Bar (shy.example): it gives the days but not what the offer is | https://shy.example/"]
    # two lines of the page for one reason: both in the file for a person, one line in the log
    assert [(x["place"], x["why"]) for x in out["pages"]] == [("Shy Bar", "it gives the days but not what the offer is")] * 2
    # the map can't be read: the build goes on with what is remembered
    net.pages.pop(cache_key(P.OVERPASS[0], {"data": P.QUERY}))
    net.client.store.cache_put(cache_key(P.OVERPASS[0], {"data": P.QUERY}), CachedResponse("", 500, "", "", b"", 0, 0))
    log.clear()
    out = asyncio.run(place_deals(SimpleNamespace(places=ps), datetime(2026, 12, 28, 18, tzinfo=timezone.utc), log.append))
    assert log[0].startswith("places' own sites: the map of places could not be read (") and len(out["pages"]) == 2
    # after a change of rules: the sites with a deal are read again and listed as such, and a deal that is gone is named
    net.pages[cache_key(P.OVERPASS[0], {"data": P.QUERY})] = json.dumps(the_map)
    net.client.store.cache_put(cache_key(P.OVERPASS[0], {"data": P.QUERY}), CachedResponse("", 200, "", "", b"", 0, 0))
    data, rec = ps.kept("tavern.example")
    net.client.store.cache_put(P.KEY + "tavern.example", CachedResponse(rec.url, 200, "application/json", rec.url, json.dumps(
        {**data, "rules": P.RULES - 1}).encode(), rec.fetched_at, rec.expires_at))
    log.clear()
    P.PLACES_PER_BUILD = 0
    try:
        asyncio.run(place_deals(SimpleNamespace(places=ps), datetime(2026, 12, 28, 18, tzinfo=timezone.utc), log.append))
        assert [x for x in log if x.startswith("  found")] == [
            "  found again: The Tavern (tavern.example): mon tue wed thu fri, 3:00 pm - 6:00 pm | Happy Hour: $5 wells and "
            "half off drafts | https://tavern.example/happy-hour"]
        net.client.store.cache_put(P.KEY + "tavern.example", CachedResponse(rec.url, 200, "application/json", rec.url, json.dumps(
            {**data, "rules": P.RULES - 1}).encode(), rec.fetched_at, rec.expires_at))
        net.pages["https://tavern.example/happy-hour"] = "<h1>Happy Hour</h1><p>Back soon.</p>"
        log.clear()
        asyncio.run(place_deals(SimpleNamespace(places=ps), datetime(2026, 12, 28, 18, tzinfo=timezone.utc), log.append))
        assert "  no longer read: The Tavern (tavern.example): it names a deal without its days or its offer" in log
        # ...and a site that did not answer when it was due under the new rules is named, with why: its deals stand as
        # they were read, and the first line counts them apart
        net.pages["https://tavern.example/happy-hour"] = HAPPY
        asyncio.run(ps.read(_site(), TODAY))
        data, rec = ps.kept("tavern.example")
        net.client.store.cache_put(P.KEY + "tavern.example", CachedResponse(rec.url, 200, "application/json", rec.url, json.dumps(
            {**data, "rules": P.RULES - 1}).encode(), rec.fetched_at, rec.expires_at))
        net.pages["https://tavern.example/"] = 503
        log.clear()
        asyncio.run(place_deals(SimpleNamespace(places=ps), datetime(2026, 12, 28, 18, tzinfo=timezone.utc), log.append))
        read_on = datetime.fromtimestamp(data["deals"][0]["checked_at"], ZoneInfo("America/Chicago"))
        assert "1 state a standing deal (1 deals, 1 of them at 1 sites not read again yet), " in log[0]
        assert f"  not read again: The Tavern (tavern.example): the site answered HTTP 503; 1 deal as read on {read_on:%b} {read_on.day}" in log
        assert not [x for x in log if x.startswith(("  found", "  no longer read"))]
    finally:
        P.PLACES_PER_BUILD = real


def test_a_build_lists_every_deal_it_read():
    # Build 259 (Jan 1, 2027) read 160 deals again and its log listed 150: the last ten by name had no line, and a
    # reading no log has given is a reading nobody has held against its page.
    from collections import Counter
    from types import SimpleNamespace
    from slomp.site import place_deals
    deal = lambda n: {"place": f"Place {n:03}", "site": f"p{n}.example", "again": True, "days": [0], "time": "",     # noqa: E731
                      "offer": "Half off wine", "url": f"https://p{n}.example/", "quote": "Monday / Half off wine"}
    got = P.PlacesRead(sites=400, read=400, with_deal=400, deals=400, new=[deal(n) for n in range(400)])

    async def directory():
        return {"p": None}, Counter(), ""

    async def read_all(sites, today=None):
        return got
    log = []
    asyncio.run(place_deals(SimpleNamespace(places=SimpleNamespace(directory=directory, read_all=read_all, to_check=list)),
                            datetime(2027, 1, 1, 4, tzinfo=timezone.utc), log.append))
    assert len([x for x in log if x.startswith("  found again: ")]) == 400 == len([x for x in log if "its lines:" in x])
    assert not [x for x in log if x.startswith("  ...and")]


def test_a_build_counts_the_deals_read_on_places_own_sites_apart():
    # Build 255 (Dec 30) logged "regular deals: 404" where the places reader counted 107 deals and the builds before had
    # 299 others: which share had moved, the log did not say.
    from slomp.site import regulars_count
    regs = {"regulars": [{"origin": "registry"}, {"origin": "found"}, {"origin": "list"}, {"origin": "found"}]}
    assert regulars_count(regs) == "4, 2 of them read on places' own sites"
    assert regulars_count({"regulars": [{"origin": "registry"}]}) == "1"


def test_a_build_says_what_was_left_out_of_the_regular_deals():
    # Builds 255 to 260 (Dec 30 to Jan 1): the regular deals that are not from places' own sites went from 299 to 290, and
    # no line of the log said why.
    from collections import Counter
    from types import SimpleNamespace
    from slomp.regulars import RegularSet
    from slomp.site import regulars_file, regulars_left_out
    left = Counter({"regular deal: no concrete offer stated": 40, "regular deal: no evidence recent enough to rely on": 9,
                    "regular deal (registry): needs the days it runs on": 1, "regular deal (yours): needs a brand and an offer": 2,
                    "regular deal (a place's own site): no mapped place": 3})
    assert regulars_left_out(left) == ("no evidence recent enough to rely on 9; no concrete offer stated 40; a place's own "
                                       "site: no mapped place 3; registry: needs the days it runs on 1")
    assert regulars_left_out(Counter({f"regular deal: reason {n}": 9 - n for n in range(7)})).endswith("; and 2 more reasons")

    class Regs:
        async def check(self, spec, *args, **kwargs):
            return None

        async def all(self, now=None):
            return RegularSet(excluded=left)
    log = []
    out = asyncio.run(regulars_file(SimpleNamespace(regulars=Regs()), datetime(2027, 1, 1, 14, tzinfo=timezone.utc), log.append))
    assert log == ["regular deals left out: " + regulars_left_out(left)] and out["regulars"] == []


def test_a_build_goes_on_when_the_places_reader_fails(monkeypatch):
    import slomp.site as site

    async def broken(svc, now, log):
        raise RuntimeError("a map no rule foresaw")

    async def regulars(svc, now, log):
        return {"regulars": []}
    monkeypatch.setattr(site, "place_deals", broken)
    monkeypatch.setattr(site, "regulars_file", regulars)
    log = []
    assert asyncio.run(site.regulars_with_places(None, None, log.append)) == ({"regulars": []}, {"pages": []})
    assert log == ["places' own sites: not read in this build (RuntimeError: a map no rule foresaw)"]


def test_what_is_remembered_counts_for_the_places_on_the_map_now(tmp_path):
    the_map = {"elements": [_place(1, "https://tavern.example/"), _place(2, "https://shy.example/", name="Shy Bar", lat=30.3)]}
    key = cache_key(P.OVERPASS[0], {"data": P.QUERY})
    pages = {key: json.dumps(the_map), "https://tavern.example/": HOME, "https://tavern.example/happy-hour": HAPPY,
             "https://shy.example/": "<p>Happy Hour Mon-Fri until 7 PM</p>"}
    net = _Net(tmp_path, pages)
    ps = PlaceSites(net.client)
    sites, _, _ = asyncio.run(ps.directory())
    asyncio.run(ps.read_all(sites.values(), today=TODAY))
    venues, now = Regulars(net.client, net.client.store).venues, datetime.now(timezone.utc)
    assert len(ps.regulars(venues, TODAY, now)[0]) == 1 and len(ps.to_check()) == 1
    # the tavern leaves the map (it closed, or its website changed), and a person writes the shy bar a registry entry:
    # neither is shown from memory any more
    later = PlaceSites(net.client, covered={"shy.example"})
    assert len(later.regulars(venues, TODAY, now)[0]) == 1 and later.to_check() == []      # before the map is read: memory
    pages[key] = json.dumps({"elements": the_map["elements"][1:]})
    net.client.store.cache_put(key, CachedResponse("", 200, "", "", b"", 0, 0))
    sites, left, _ = asyncio.run(later.directory())
    assert sites == {} and dict(left) == {"the registry has it already": 1}
    assert later.regulars(venues, TODAY, now)[0] == [] and later.to_check() == []
