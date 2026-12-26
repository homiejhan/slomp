"""Build slomp/data/texas_cities.json: the fixed list of Texas cities users choose from.

Sources (US Census Bureau, public, keyless):
  * 2026 Gazetteer, Texas places: every incorporated place and CDP with its internal point
  * Vintage 2025 population estimates: incorporated places, with their county parts
  * ACS 2024 5-year table B01003: total population for every place, including CDPs
  * 2026 Gazetteer ZCTAs: ZIP code tabulation area centroids, for each city's representative ZIP
  * 2026 Gazetteer counties and the 2020 ZCTA-to-county relationship file: county names, and counties for CDPs

Kept: every incorporated city, town and village, plus CDPs with at least 10,000 people.

A city's search starts at its Census internal point, unless that point has next to nothing of the city around it
(Corpus Christi's is in the bay). Then it starts where the city's mapped places are: see "where a search starts" below.
That step reads Slomp's own map (the files scripts/build_stores.py writes) and asks the Census geocoder which city a
spot is in. `--recenter` runs that step alone on the list as it stands, when the map has changed and the Census
files have not.

    python scripts/build_texas_cities.py [--cache DIR] [--recenter]
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import io
import json
import math
import re
import sys
import urllib.request
import zipfile
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from slomp.config import TTL, Settings  # noqa: E402
from slomp.db import Store  # noqa: E402
from slomp.http import FetchError, PoliteClient  # noqa: E402

GAZ = "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2026_Gazetteer"
URLS = {
    "places": f"{GAZ}/2026_gaz_place_48.txt",
    "counties": f"{GAZ}/2026_gaz_counties_48.txt",
    "zctas": f"{GAZ}/2026_Gaz_zcta_national.zip",
    "pep": "https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/cities/totals/sub-est2025_48.csv",
    "acs": "https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/"
           "acsdt5y2024-b01003.dat",
    "zcta_county": "https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_county20_natl.txt",
}
OUT = Path(__file__).resolve().parents[1] / "slomp" / "data" / "texas_cities.json"
KINDS = {"25": "city", "43": "town", "47": "village", "57": "cdp"}
CDP_MIN_POP = 10_000
MOUNTAIN_COUNTIES = {"48141", "48229"}      # El Paso and Hudspeth observe Mountain time; the rest of Texas is Central
NEARBY_MI = 5.0


def fetch(name: str, cache: Path) -> bytes:
    path = cache / URLS[name].rsplit("/", 1)[1]
    if not path.exists():
        print(f"downloading {URLS[name]}")
        req = urllib.request.Request(URLS[name], headers={"User-Agent": "Mozilla/5.0 (compatible; Slomp/1.0)"})
        with urllib.request.urlopen(req, timeout=300) as r:
            path.write_bytes(r.read())
    return path.read_bytes()


def table(raw: bytes, delimiter: str) -> list[dict]:
    text = raw.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    return [{(k or "").strip(): (v or "").strip() for k, v in row.items()} for row in reader]


def miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(a))


def display_name(census_name: str) -> str:
    """'Austin city' -> 'Austin', 'Hilshire Village city' -> 'Hilshire Village', 'The Woodlands CDP' -> 'The Woodlands'."""
    return re.sub(r"\s+(city|town|village|CDP)$", "", census_name).strip()


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower().replace("'", "")).strip("-")


def texas_zcta(code: str) -> bool:
    return code[:2] in {"75", "76", "77", "78", "79"} or code.startswith("885")


def build(cache: Path) -> list[dict]:
    cache.mkdir(parents=True, exist_ok=True)
    places = table(fetch("places", cache), "|")
    counties = {r["GEOID"]: r["NAME"] for r in table(fetch("counties", cache), "|")}

    with zipfile.ZipFile(io.BytesIO(fetch("zctas", cache))) as z:
        zctas = [r for r in table(z.read(z.namelist()[0]), "|") if texas_zcta(r["GEOID"])]
    zpts = [(r["GEOID"], float(r["INTPTLAT"]), float(r["INTPTLONG"])) for r in zctas]

    # Population: Vintage 2025 estimates for incorporated places; ACS 2024 5-year for CDPs and any gaps.
    pep_total, pep_parts = {}, defaultdict(list)
    for r in table(fetch("pep", cache), ","):
        if r["SUMLEV"] == "162":
            pep_total[r["PLACE"]] = int(r["POPESTIMATE2025"])
        elif r["SUMLEV"] == "157" and r["PLACE"] != "00000":
            pep_parts[r["PLACE"]].append((int(r["POPESTIMATE2025"]), "48" + r["COUNTY"]))
    acs = {}
    for line in fetch("acs", cache).decode("utf-8", errors="replace").splitlines():
        if line.startswith("1600000US48"):
            geo, est, *_ = line.split("|")
            acs[geo[-5:]] = int(est) if est.lstrip("-").isdigit() and int(est) >= 0 else None

    # County for places without estimate parts (CDPs): the county holding most of the nearest ZCTA's land.
    zcta_county: dict[str, tuple[int, str]] = {}
    for r in table(fetch("zcta_county", cache), "|"):
        z, c = r.get("GEOID_ZCTA5_20", ""), r.get("GEOID_COUNTY_20", "")
        if z and c.startswith("48"):
            land = int(r.get("AREALAND_PART") or 0)
            if land > zcta_county.get(z, (-1, ""))[0]:
                zcta_county[z] = (land, c)

    rows = []
    for p in places:
        kind = KINDS.get(p["LSAD"])
        if not kind:
            continue
        place = p["GEOID"][2:]
        pop = pep_total.get(place) if kind != "cdp" else None
        pop = pop if pop is not None else acs.get(place)
        if kind == "cdp" and (pop or 0) < CDP_MIN_POP:
            continue
        lat, lon = float(p["INTPTLAT"]), float(p["INTPTLONG"])
        ranked = sorted((miles(lat, lon, zl, zo), z) for z, zl, zo in zpts)
        zip_code = ranked[0][1]
        nearby = [z for d, z in ranked[1:4] if d <= NEARBY_MI]
        parts = sorted(pep_parts.get(place, []), reverse=True)
        county_fips = parts[0][1] if parts else zcta_county.get(zip_code, (0, ""))[1]
        rows.append({
            # land and water, for "where a search starts"; a file without the column leaves it to the geocoder
            "_area_sqmi": (float(p["ALAND"]) + float(p.get("AWATER") or 0)) / SQ_M_PER_SQ_MI if p.get("ALAND") else None,
            "name": display_name(p["NAME"]), "state": "TX", "kind": kind, "geoid": p["GEOID"],
            "lat": round(lat, 6), "lon": round(lon, 6), "population": pop,
            "county": counties.get(county_fips, ""), "county_fips": county_fips,
            "zip": zip_code, "nearby_zips": nearby,
            "tz": "America/Denver" if county_fips in MOUNTAIN_COUNTIES else "America/Chicago",
        })

    # Ids: name slugs, disambiguated by county when two places share a name (Texas has two Renos).
    by_slug = defaultdict(list)
    for r in rows:
        by_slug[slug(r["name"])].append(r)
    for s, group in by_slug.items():
        for r in group:
            r["id"] = s if len(group) == 1 else f"{s}-{slug(r['county'])}"
    rows.sort(key=lambda r: (-(r["population"] or 0), r["name"]))
    return [{"id": r.pop("id"), **r} for r in rows]


# --- where a search starts ---------------------------------------------------------------------------------------------
# A city's Census internal point is the middle of its limits, and for nearly every city that is the middle of town. Not
# where the limits take in a bay or run the length of an island: Corpus Christi's point is in Corpus Christi Bay and
# Galveston's at the island's thinly built west end. On Dec 25, 2026 neither had a mapped store within 5 miles, so a
# 10-mile search there was nearly empty, and Corpus Christi's weekly ads were read at Port Aransas's ZIP code
# (docs/RESEARCH-outward-search.md). The rule is for any city like them, now or later:
#
#   Fewer than FEW mapped places lie within NEAR_MI miles of the Census point, and the map has a place inside the
#   city's limits, further than NEAR_MI from the point, with at least TIMES as many places within NEAR_MI of it (and at
#   least TIMES). Then the search starts at the one such place with the most around it, and its ZIP code is the city's.
#
# "Inside the city's limits" is the Census geocoder's answer for that spot, so a town beside a big city is not moved
# into its neighbour. How far to look depends on the city's size: twice the side of a square of its area, land and water,
# and REACH_MI at most. A small town's limits end before NEAR_MI, so nothing is asked about it.
NEAR_MI = 5.0
FEW = 5
TIMES = 10
REACH_MI = 30.0
TESTS = 25                  # the spots asked about for one city, at most
CLEAR_MI = 2.0              # a spot in another city rules out the spots this near it: they are that city's too
SQ_M_PER_SQ_MI = 2_589_988.11
UNKNOWN = "unknown"         # the geocoder did not answer: the city keeps the start it had
GEOGRAPHIES = "https://geocoding.geo.census.gov/geocoder/geographies/coordinates"
LAYERS = "Incorporated Places,Census Designated Places,2020 Census ZIP Code Tabulation Areas"


def mapped_places() -> list[tuple[float, float]]:
    """Every chain store, chain restaurant and venue on Slomp's map: the three files scripts/build_stores.py writes."""
    data = OUT.parent
    stores = json.loads((data / "stores_tx.json").read_text())["merchants"]
    restaurants = json.loads((data / "restaurants_tx.json").read_text())["brands"]
    venues = json.loads((data / "venues_tx.json").read_text())["venues"]
    rows = [r for v in stores.values() for r in v]
    rows += [r for b in [*restaurants.values(), *venues.values()] for r in b["locations"]]
    return [(float(r[0]), float(r[1])) for r in rows]


class Near:
    """The mapped places by tenth-of-a-degree cell, to find the ones within a distance of a point."""

    def __init__(self, places: list[tuple[float, float]]):
        self.cells: dict[tuple[int, int], list[tuple[float, float]]] = defaultdict(list)
        self.counted: dict[tuple[float, float], int] = {}
        for lat, lon in places:
            self.cells[(math.floor(lat * 10), math.floor(lon * 10))].append((lat, lon))

    def within(self, lat: float, lon: float, mi: float) -> list[tuple[float, float]]:
        up, across = int(mi / 6.9) + 1, int(mi / 5.5) + 1     # a cell is 6.9 miles tall and, in Texas, 5.5 to 6.2 wide
        y0, x0 = math.floor(lat * 10), math.floor(lon * 10)
        return [p for y in range(y0 - up, y0 + up + 1) for x in range(x0 - across, x0 + across + 1)
                for p in self.cells.get((y, x), ()) if miles(lat, lon, p[0], p[1]) <= mi]

    def around(self, place: tuple[float, float]) -> int:
        """How many mapped places lie within NEAR_MI of this one, itself included. Counted once: every city near a
        metro asks about the same places."""
        if place not in self.counted:
            self.counted[place] = len(self.within(place[0], place[1], NEAR_MI))
        return self.counted[place]


async def better_spot(r: dict, near: Near, locate) -> tuple | str | None:
    """The place where this city's search should start instead of its point (lat, lon, ZIP code, places near it, places
    near the point); None when the point stands; UNKNOWN when the geocoder would not say."""
    lat, lon = r["lat"], r["lon"]
    at_point = len(near.within(lat, lon, NEAR_MI))
    if at_point >= FEW:
        return None
    need = max(TIMES, TIMES * at_point)
    spots = []
    for p in set(near.within(lat, lon, REACH_MI)):
        d = miles(lat, lon, p[0], p[1])
        if d > NEAR_MI and near.around(p) >= need:
            spots.append((-near.around(p), d, p))
    if not spots:
        return None                                         # nowhere better within reach of any city: nothing to ask
    area = r.get("_area_sqmi")
    if area is None:
        answer = await locate(lat, lon)
        if answer is None:
            return UNKNOWN
        geoid, _, area = answer
        if geoid != r["geoid"]:
            return None                                     # the geocoder does not put the point in this city
    reach = min(REACH_MI, 2 * math.sqrt(area or 0))
    elsewhere: list[tuple[float, float]] = []
    asked = 0
    for neg_around, d, p in sorted(spots):
        if d > reach or any(miles(p[0], p[1], q[0], q[1]) <= CLEAR_MI for q in elsewhere):
            continue
        if asked == TESTS:
            break
        asked += 1
        answer = await locate(p[0], p[1])
        if answer is None:
            return UNKNOWN
        if answer[0] == r["geoid"]:
            return p[0], p[1], answer[1], -neg_around, at_point
        elsewhere.append(p)
    return None


async def recenter(rows: list[dict], places: list[tuple[float, float]], locate) -> list[str]:
    """Apply the rule above to `rows`, in place. Returns a line about each city whose start changed.

    `locate(lat, lon)` answers for one spot: the GEOID of the Census place it is in, its ZIP code area, and that place's
    area in square miles (None for a spot in no place or no ZIP code area), or None when it has no answer. A row's
    "_area_sqmi", which the full build has from the Gazetteer, saves asking for the city's own area. A row moved by an earlier run starts from its Census point again,
    so a city whose point has gained places of its own goes back to it."""
    near = Near(places)
    points = [r.pop("census_point", None) for r in rows]
    before = [(r["lat"], r["lon"], r["zip"]) for r in rows]
    for r, point in zip(rows, points):
        if point:
            r["lat"], r["lon"] = point
    spots = await asyncio.gather(*(better_spot(r, near, locate) for r in rows))     # the reader paces what is asked
    said = []
    for r, was, old, spot in zip(rows, points, before, spots):
        answer = await locate(r["lat"], r["lon"]) if was and spot is None else ()     # back at its point: its ZIP code
        if spot == UNKNOWN or answer is None:
            r["lat"], r["lon"] = old[0], old[1]             # no answer: as it was, a start away from its point included
            if was:
                r["census_point"] = was
        elif spot:
            point = [r["lat"], r["lon"]]
            lat, lon, zcta, around, at_point = spot
            r.update(lat=round(lat, 6), lon=round(lon, 6), zip=zcta or r["zip"], nearby_zips=[], census_point=point)
            if (r["lat"], r["lon"], r["zip"]) != old:
                said.append(f"{r['name']}: starts {miles(point[0], point[1], lat, lon):.1f} mi from its Census point, at "
                            f"{r['lat']}, {r['lon']} (ZIP {r['zip']}): {around} mapped places within {NEAR_MI:g} mi, "
                            f"{at_point} at the point")
        elif was:
            r["zip"] = answer[1] or r["zip"]
            said.append(f"{r['name']}: back at its Census point (ZIP {r['zip']})")
    return said


async def place_centers(rows: list[dict]) -> list[str]:
    """recenter(), asking the Census geocoder through Slomp's own reader: robots.txt checked, paced, and remembered."""
    settings = Settings()
    unanswered = []
    async with PoliteClient(Store(settings.db_path), settings) as http:
        async def locate(lat: float, lon: float) -> tuple | None:
            try:
                resp = await http.get(GEOGRAPHIES, {"x": f"{lon:.6f}", "y": f"{lat:.6f}", "benchmark": "Public_AR_Current",
                                                    "vintage": "Current_Current", "layers": LAYERS, "format": "json"},
                                      ttl_s=TTL["geocode"])
                found = resp.json()["result"]["geographies"]
            except (FetchError, ValueError, KeyError, TypeError):
                unanswered.append((lat, lon))
                return None
            place = (found.get("Incorporated Places") or found.get("Census Designated Places") or [{}])[0]
            zcta = (found.get("2020 Census ZIP Code Tabulation Areas") or [{}])[0]
            area = (float(place.get("AREALAND") or 0) + float(place.get("AREAWATER") or 0)) / SQ_M_PER_SQ_MI
            return place.get("GEOID"), zcta.get("GEOID"), area if place else None
        said = await recenter(rows, mapped_places(), locate)
    if unanswered:
        said.append(f"the Census geocoder did not answer about {len(unanswered)} spots: those cities stay as they were")
    return said


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cache", type=Path, default=Path.home() / ".cache" / "slomp" / "census")
    ap.add_argument("--recenter", action="store_true",
                    help="keep the list as it is and only work out again where each city's search starts")
    args = ap.parse_args()
    rows = json.loads(OUT.read_text()) if args.recenter else build(args.cache)
    moved = asyncio.run(place_centers(rows))
    for r in rows:
        r.pop("_area_sqmi", None)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n]\n")   # one city per line
    kinds = defaultdict(int)
    for r in rows:
        kinds[r["kind"]] += 1
    print(f"wrote {len(rows)} places to {OUT}: {dict(kinds)}")
    print(f"searches that start away from the Census point: {sum(1 for r in rows if r.get('census_point'))}")
    for line in moved:
        print("  " + line)
    missing = [r["id"] for r in rows if r["population"] is None]
    print(f"without population: {len(missing)} {missing[:10]}")


if __name__ == "__main__":
    main()
