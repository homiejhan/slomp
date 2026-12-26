"""Where a city's search starts (scripts/build_texas_cities.py), and what the list of cities has to keep true.

Found on Dec 25, 2026: Corpus Christi's Census point is in the bay and Galveston's at the island's west end. Neither had
a mapped store within 5 miles, so a 10-mile search there was nearly empty.
"""
from __future__ import annotations

import asyncio
import importlib.util
from pathlib import Path

from slomp.geo import miles
from slomp.reference import cities
from slomp.site import ANCHOR_POP

spec = importlib.util.spec_from_file_location("build_texas_cities",
                                              Path(__file__).parents[1] / "scripts" / "build_texas_cities.py")
btc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(btc)


def at(north_mi: float, east_mi: float) -> tuple[float, float]:
    """A spot this many miles north and east of a point in the middle of Texas."""
    return 30.0 + north_mi / 69.0, -97.0 + east_mi / 59.9


def cluster(north_mi: float, east_mi: float, n: int) -> list[tuple[float, float]]:
    """n mapped places within a few blocks of each other."""
    lat, lon = at(north_mi, east_mi)
    return [(lat + 0.0004 * (i % 7), lon + 0.0004 * (i // 7)) for i in range(n)]


def row(area_sqmi: float | None = 400.0, **more) -> dict:
    r = {"id": "bayside", "name": "Bayside", "geoid": "4800001", "lat": 30.0, "lon": -97.0, "zip": "78000",
         "nearby_zips": ["78001"], **more}
    if area_sqmi is not None:
        r["_area_sqmi"] = area_sqmi
    return r


class Census:
    """A stand-in for the Census geocoder: cities as circles, each with a ZIP code; and what it was asked."""

    def __init__(self, *circles, answers: bool = True):
        self.circles, self.asked = circles, []          # (GEOID, north, east, radius in miles, ZIP code, square miles)
        self.answers = answers

    async def locate(self, lat: float, lon: float) -> tuple | None:
        self.asked.append((lat, lon))
        if not self.answers:
            return None
        for geoid, north, east, radius, zcta, area in self.circles:
            if miles(lat, lon, *at(north, east)) <= radius:
                return geoid, zcta, area
        return None, None, None


def run(rows: list[dict], places: list, census: Census) -> list[str]:
    return asyncio.run(btc.recenter(rows, places, census.locate))


def test_a_city_with_places_around_its_point_stays_there():
    census = Census(("4800001", 0, 6, 14, "78999", 400.0))
    r = row()
    assert run([r], cluster(1, 1, 6) + cluster(0, 12, 60), census) == []
    assert (r["lat"], r["lon"], r["zip"], r["nearby_zips"]) == (30.0, -97.0, "78000", ["78001"]) and "census_point" not in r
    assert census.asked == []                                        # and the geocoder is not asked about it


def test_a_stranded_city_starts_where_its_own_places_are():
    # the point has nothing within 5 miles; the city's own places are 12 miles east, and a bigger town's 18 miles off
    ours, theirs = cluster(0, 12, 40), cluster(15, -10, 80)
    census = Census(("4800001", 0, 6, 9, "78999", 400.0), ("4800002", 15, -10, 4, "78555", 60.0))
    r = row()
    said = run([r], ours + theirs, census)
    assert miles(r["lat"], r["lon"], *at(0, 12)) < 0.5 and (r["lat"], r["lon"]) in [(round(a, 6), round(b, 6)) for a, b in ours]
    assert r["zip"] == "78999" and r["nearby_zips"] == [] and r["census_point"] == [30.0, -97.0]
    assert len(said) == 1 and said[0].startswith("Bayside: starts 12.0 mi from its Census point") and "40 mapped places" in said[0]
    # the denser spot was asked about first and is the other town's; the 79 places beside it were not asked about
    assert len(census.asked) == 2 and miles(*census.asked[0], *at(15, -10)) < 0.5


def test_a_small_town_is_not_moved_into_its_neighbour():
    places = cluster(0, 8, 60)                                       # a neighbour's shops, 8 miles from the town's point
    census = Census(("4800001", 0, 0, 1.2, "78000", 4.0), ("4800002", 0, 8, 3, "78555", 30.0))
    r = row(area_sqmi=4.0)
    assert run([r], places, census) == [] and (r["lat"], r["lon"]) == (30.0, -97.0) and census.asked == []
    # the full build has each place's area from the Gazetteer; without it the town's own area is the one thing asked
    r = row(area_sqmi=None)
    assert run([r], places, census) == [] and (r["lat"], r["lon"]) == (30.0, -97.0) and census.asked == [(30.0, -97.0)]
    # a town so big that its limits could reach the shops is asked about them, and they are the neighbour's
    r = row(area_sqmi=64.0)
    assert run([r], places, census) == [] and (r["lat"], r["lon"]) == (30.0, -97.0) and len(census.asked) == 2


def test_a_spot_has_to_have_ten_times_as_many_places_as_the_point():
    census = Census(("4800001", 0, 5, 12, "78999", 400.0))
    near_point = cluster(2, 0, 3)                                    # three places by the point: fewer than five
    r = row()
    assert run([r], near_point + cluster(0, 10, 29), census) == [] and "census_point" not in r
    r = row()
    assert len(run([r], near_point + cluster(0, 10, 30), census)) == 1 and r["census_point"] == [30.0, -97.0]
    r = row()                                                        # and at least ten, where the point has none
    assert run([r], cluster(0, 10, 9), census) == [] and len(run([r], cluster(0, 10, 10), census)) == 1


def test_a_moved_city_is_worked_out_again_from_its_census_point():
    census = Census(("4800001", 0, 6, 9, "78999", 400.0))
    places = cluster(0, 12, 40)
    r = row()
    assert len(run([r], places, census)) == 1
    moved = dict(r)
    assert run([r], places, census) == [] and r == moved            # the same answer, and nothing to say
    # the map gains places by the Census point: the city goes back to it, with the ZIP code the geocoder gives there
    back = Census(("4800001", 0, 6, 9, "78000", 400.0))
    said = run([r], places + cluster(1, 1, 6), back)
    assert said == ["Bayside: back at its Census point (ZIP 78000)"]
    assert (r["lat"], r["lon"], r["zip"]) == (30.0, -97.0, "78000") and "census_point" not in r


def test_a_geocoder_that_does_not_answer_leaves_the_city_alone():
    down = Census(("4800001", 0, 6, 9, "78999", 400.0), answers=False)
    for r in (row(area_sqmi=None), row()):                           # asked for the city's area, or about a spot
        assert run([r], cluster(0, 12, 40), down) == []
        assert (r["lat"], r["lon"], r["zip"]) == (30.0, -97.0, "78000") and "census_point" not in r
    assert len(down.asked) == 2                                      # one question each, and no second spot tried
    # a moved city too: it is asked about again, gets no answer, and keeps the start it had
    r = row()
    assert len(run([r], cluster(0, 12, 40), Census(("4800001", 0, 6, 9, "78999", 400.0)))) == 1
    moved = dict(r)
    assert run([r], cluster(0, 12, 40), down) == [] and r == moved
    assert run([r], cluster(0, 12, 40) + cluster(1, 1, 6), down) == [] and r == moved      # nor is it sent back


def test_no_large_city_starts_its_search_where_the_map_is_empty():
    # the list as it is published, against the map as it is: true for every city, whichever they are next year
    near = btc.Near(btc.mapped_places())
    for c in cities():
        around = len(near.within(c.lat, c.lon, btc.NEAR_MI))
        if (c.population or 0) >= ANCHOR_POP:                        # these read their own weekly ads, at this ZIP code
            assert around >= btc.FEW, f"{c.name}: {around} mapped places within {btc.NEAR_MI:g} miles of where its search starts"
        if c.census_point:
            assert miles(c.lat, c.lon, *c.census_point) > btc.NEAR_MI and around >= btc.TIMES, c.name
            assert len(near.within(*c.census_point, btc.NEAR_MI)) < btc.FEW and c.nearby_zips == [], c.name
