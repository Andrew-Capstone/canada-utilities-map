"""Download municipal zoning and Official Plan land use for index.html (the map), one file per city:

- data/zoning-<city>.js   ZONING_LOADED({city, source, date, zoning: GeoJSON, op: GeoJSON})

Every polygon gets a shared category `zcat` (res, com, ind, inst, open, agr, other) so all cities share one legend;
the popup shows the city's own zone code and designation. To add a city, add an entry to CITIES with its two
ArcGIS layers and a function mapping each feature's attributes to (zcat, properties), then add the file to
ZONING_FILES in index.html.

Run:  python fetch_zoning.py            (all cities)
      python fetch_zoning.py welland    (only these)
"""
import os
import sys
import time
import urllib.parse

from fetch_gas_regulators import get_json
from fetch_infrastructure import OUT_DIR
from fetch_telecom import write_js

TOL = 0.00001   # ~1 m: parcel-derived polygons stay true to their lot lines


def layer_features(url, fields):
    """GeoJSON features of an ArcGIS layer in WGS84, paging past its record limit."""
    out, offset = [], 0
    while True:
        q = urllib.parse.urlencode({"where": "1=1", "outFields": fields, "outSR": 4326, "returnGeometry": "true",
                                    "maxAllowableOffset": TOL, "geometryPrecision": 6,
                                    "resultOffset": offset, "resultRecordCount": 1000, "f": "geojson"})
        d = get_json(f"{url}/query?{q}")
        feats = d.get("features", [])
        out += feats
        if not feats or not (d.get("exceededTransferLimit") or d.get("properties", {}).get("exceededTransferLimit")):
            return out
        offset += len(feats)


# --- Welland: Zoning By-law 2017-117 (with remnants of By-law 2667) and Official Plan Schedule B land use
def welland_cat(name):
    n = (name or "").lower()
    if not n or "road" in n or n == "????":
        return None   # no designation (roads, unmapped slivers): nothing to show
    for words, cat in ((("employment", "industrial", "gateway economic"), "ind"),
                       (("residential", "dwelling"), "res"),
                       (("commercial", "shopping", "downtown", "mixed use", "eastern approach"), "com"),
                       (("institutional", "wellness", "insh"), "inst"),
                       (("open space", "natural heritage", "enviromental", "environmental", "waterway"), "open"),
                       (("agricultural", "rural"), "agr")):
        if any(w in n for w in words):
            return cat
    return "other"   # railway, landfill, appealed, policy areas


def welland_zoning(p):
    return welland_cat(p.get("ZoneDesc")), {"zone": p.get("Zoning"), "desc": p.get("ZoneDesc"), "doc": p.get("Zone_doc")}


def welland_op(p):
    op = p.get("Adopted_OP")
    return welland_cat(op), {"desc": op, "spa": p.get("SiteSpec"), "other": p.get("Other_Use")}


W = "https://arcgisweb.welland.ca/serverprodpub/rest/services/OpenData"
CITIES = {
    "welland": {
        "city": "Welland", "source": "City of Welland Open Data",
        "zoning": (f"{W}/OPENDATA_Consolidated_Zoning/MapServer/2", "Zoning,ZoneDesc,Zone_doc", welland_zoning),
        "op": (f"{W}/OPENDATA_Official_Plan/MapServer/2", "Adopted_OP,SiteSpec,Other_Use", welland_op),
    },
}


def build(url, fields, convert):
    feats = []
    for f in layer_features(url, fields):
        cat, props = convert(f.get("properties") or {})
        if cat and f.get("geometry"):
            feats.append({"type": "Feature", "geometry": f["geometry"],
                          "properties": {"zcat": cat, **{k: v for k, v in props.items() if v not in (None, "")}}})
    return {"type": "FeatureCollection", "features": feats}


if __name__ == "__main__":
    assert welland_cat("Light Industrial") == "ind" and welland_cat("Rural Employment-SPA") == "ind"
    assert welland_cat("Low Density Residential-SPA") == "res" and welland_cat("Rural Residential") == "res"
    assert welland_cat("Downtown Mixed Use Centre") == "com" and welland_cat("Health and Wellness Cluster") == "inst"
    assert welland_cat("Enviromental Protection") == "open" and welland_cat("Agricultural") == "agr"
    assert welland_cat("Railway") == "other" and welland_cat("Uroad") is None and welland_cat(None) is None
    os.makedirs(OUT_DIR, exist_ok=True)
    for key in sys.argv[1:] or CITIES:
        c = CITIES[key]
        d = {"city": c["city"], "source": c["source"], "date": time.strftime("%Y-%m-%d"),
             "zoning": build(*c["zoning"]), "op": build(*c["op"])}
        name = f"zoning-{key}.js"
        write_js(name, "ZONING_LOADED", d)
        print(f"{name}: {len(d['zoning']['features']):,} zoning + {len(d['op']['features']):,} OP polygons, "
              f"{os.path.getsize(os.path.join(OUT_DIR, name)) / 1e6:.1f} MB", flush=True)
