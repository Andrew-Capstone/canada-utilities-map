"""Download Canada's highways (OpenStreetMap motorways and trunk roads) for index.html's Highways layer:

- data/highways.js   HIGHWAYS_LOADED({date, motorway: [[[lat, lon], ...], ...], trunk: [...]})

Ramps (*_link) are left out: at the zooms where they'd matter, the basemap shows them.
Run:  python fetch_highways.py
"""
import os
import sys
import time

from fetch_infrastructure import OUT_DIR, fetch
from fetch_telecom import simplify, write_js

QUERY = """[out:json][timeout:900];
area["ISO3166-1"="CA"][admin_level=2]->.c;
way["highway"~"^(motorway|trunk)$"](area.c);
out geom tags;"""
TOL = 0.0001   # ~10 m: stays on the road at street zoom


def lines(elements):
    out = {"motorway": [], "trunk": []}
    for el in elements:
        cls, geom = el.get("tags", {}).get("highway"), el.get("geometry")
        if cls in out and geom and len(geom) >= 2:
            pts = simplify([[g["lon"], g["lat"]] for g in geom], TOL)
            out[cls].append([[round(y, 5), round(x, 5)] for x, y in pts])
    return out


if __name__ == "__main__":
    sys.setrecursionlimit(100000)
    demo = lines([{"type": "way", "tags": {"highway": "motorway"}, "geometry": [{"lon": -79.0, "lat": 43.0}, {"lon": -79.1, "lat": 43.1}]},
                  {"type": "way", "tags": {"highway": "motorway_link"}, "geometry": [{"lon": 0, "lat": 0}, {"lon": 1, "lat": 1}]}])
    assert demo == {"motorway": [[[43.0, -79.0], [43.1, -79.1]]], "trunk": []}, demo
    elements = fetch("CA", QUERY)
    if elements is None:
        sys.exit("Overpass failed for highway data; re-run later.")
    d = {"date": time.strftime("%Y-%m-%d"), **lines(elements)}
    write_js("highways.js", "HIGHWAYS_LOADED", d)
    print(f"highways.js: {len(d['motorway']):,} motorway + {len(d['trunk']):,} trunk segments, "
          f"{os.path.getsize(os.path.join(OUT_DIR, 'highways.js')) / 1e6:.1f} MB")
