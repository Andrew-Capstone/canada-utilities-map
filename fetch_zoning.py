"""Download municipal zoning and Official Plan land use for index.html (the map), one file per city:

- data/zoning-<city>.js   ZONING_LOADED({city, source, date, zoning: GeoJSON, op: GeoJSON or null})

Every polygon gets a shared category `zcat` (res, com, ind, inst, open, agr, other) from zone_cat(), so all cities
share one legend; the popup shows the city's own zone code and designation. To add a city, add an entry to CITIES
with its ArcGIS layers and a function mapping each feature's attributes to (zcat, properties), then add the city
and its bounding box to ZONING_CITIES in index.html.

No open data (checked 2026-11): Timmins (CGIS CommunityPAL viewer only), St. Thomas (CartoVista viewer only),
Official Plans of Greater Sudbury and Milton (PDF schedules only; their zoning is here).

Run:  python fetch_zoning.py                 (all cities)
      python fetch_zoning.py welland sudbury (only these)
"""
import os
import sys
import time
import urllib.parse

from fetch_gas_regulators import get_json
from fetch_infrastructure import OUT_DIR
from fetch_telecom import write_js

TOL = 0.00003   # ~3 m: well within a lot, and keeps shoreline-following rural zones small


def layer_features(url, fields, where="1=1"):
    """GeoJSON features of an ArcGIS layer in WGS84, paging past its record limit."""
    out, offset = [], 0
    while True:
        q = urllib.parse.urlencode({"where": where, "outFields": fields, "outSR": 4326, "returnGeometry": "true",
                                    "maxAllowableOffset": TOL, "geometryPrecision": 6,
                                    "resultOffset": offset, "resultRecordCount": 1000, "f": "geojson"})
        d = get_json(f"{url}/query?{q}")
        feats = d.get("features", [])
        out += feats
        if not feats or not (d.get("exceededTransferLimit") or d.get("properties", {}).get("exceededTransferLimit")):
            return out
        offset += len(feats)


def zone_cat(name):
    """Broad class of a zone or designation name, shared by every city (first match wins)."""
    n = (name or "").lower()
    if not n or "road" in n or n == "????":
        return None   # no designation (roads, unmapped slivers): nothing to show
    for words, cat in ((("employment", "industrial", "gateway economic", "business"), "ind"),
                       (("commercial", "shopping", "downtown", "mixed use", "eastern approach", "main street", "regional centre"), "com"),
                       (("residential", "dwelling", "rise", "settlement", "seasonal"), "res"),
                       (("institutional", "wellness", "insh", "community zone"), "inst"),
                       (("open space", "natural heritage", "enviromental", "environmental", "waterway", "park", "wetland"), "open"),
                       (("agricultural", "rural"), "agr")):
        if any(w in n for w in words):
            return cat
    return "other"   # railway, landfill, airport, utilities, future development, policy areas


# --- Welland: Zoning By-law 2017-117 (with remnants of By-law 2667) and Official Plan Schedule B land use
def welland_zoning(p):
    return zone_cat(p.get("ZoneDesc")), {"zone": p.get("Zoning"), "desc": p.get("ZoneDesc"), "doc": p.get("Zone_doc")}


def welland_op(p):
    op = p.get("Adopted_OP")
    return zone_cat(op), {"desc": op, "spa": p.get("SiteSpec"), "other": p.get("Other_Use")}


# --- Greater Sudbury: Zoning By-law 2010-100Z
def sudbury_zoning(p):
    return zone_cat(p.get("ZONEDESCRIPTION")), {"zone": p.get("ZONING"), "desc": p.get("ZONEDESCRIPTION")}


# --- Thunder Bay: Zoning By-law 1/2022 and Official Plan 2019 land use (Schedules A-F in one layer)
def tb_zoning(p):
    zone = "-".join(x for x in (p.get("ZONE_ID"), p.get("ZONE_SUFFIX")) if x)
    return zone_cat(p.get("ZONE_DESC")), {"zone": zone, "desc": p.get("ZONE_DESC"), "other": p.get("Land_Use")}


def tb_op(p):
    desc = (p.get("AreaType_Desc") or p.get("LANDUSE") or "").title()
    return zone_cat(desc), {"desc": desc, "other": f"Schedule {p['Schedule']}" if p.get("Schedule") else None}


# --- London: Zoning By-law Z.-1 (zone code + the city's own generalized class) and The London Plan place types
LONDON_CLASS = {"AGRICULTURAL": "agr", "COMMERCIAL": "com", "INDUSTRIAL": "ind", "INSTITUTIONAL": "inst",
                "OPEN SPACE": "open", "RESIDENTIAL": "res", "RAILWAY": "other", "URBAN RESERVE": "other"}
LONDON_PLACE = {"Neighbourhoods": "res", "Rural Neighbourhoods": "res", "Downtown": "com", "Main Street": "com",
                "Shopping Area": "com", "Transit Village": "com", "Urban Corridors": "com", "Rapid Transit Corridors": "com",
                "Light Industrial": "ind", "Heavy Industrial": "ind", "Commercial Industrial": "ind", "Future Industrial Growth": "ind",
                "Institutional": "inst", "Green Space": "open", "Environmental Review": "open", "Farmland": "agr"}


def london_zoning(p):
    cls = p.get("GeneralizedLandUse") or ""
    return LONDON_CLASS.get(cls, "other" if cls else None), {"zone": p.get("GIS_FeatureKey"), "desc": cls.title()}


def london_op(p):
    pt = p.get("PlaceType")
    return (LONDON_PLACE.get(pt, "other") if pt else None), {"desc": pt, "doc": p.get("LondonPlanPDFLink")}


# --- Milton: urban Zoning By-law 016-2014 plus rural By-law 144-2003. Descriptions are hand-typed and
# inconsistent ("Business Commercial" is commercial, "C8 Employment" is employment), so classify by zone code.
MILTON_PREFIX = (("C8", "ind"), ("EMP", "ind"), ("MX", "ind"), ("M1", "ind"), ("M2", "ind"), ("MEV", "res"),
                 ("MC", "com"), ("MU", "com"), ("UGC", "com"), ("ID-MU", "com"), ("C", "com"), ("I", "inst"),
                 ("R", "res"), ("A", "agr"), ("G", "open"), ("OS", "open"), ("VP", "open"), ("NHS", "open"))


def milton_cat(code):
    c = (code or "").upper()
    if c in ("", "144-2003"):   # "subject to another by-law": the rural layer covers these
        return None
    return next((cat for pre, cat in MILTON_PREFIX if c.startswith(pre)), "other")


def milton_zoning(p):
    return milton_cat(p.get("ZONECODE")), {"zone": p.get("LABEL") or p.get("ZONECODE"), "desc": p.get("ZONING"), "doc": p.get("WEBSITE")}


W = "https://arcgisweb.welland.ca/serverprodpub/rest/services/OpenData"
LON = "https://maps.london.ca/server/rest/services"
MIL = "https://api.milton.ca/arcgis/rest/services/WebMaps"
TB = "https://services5.arcgis.com/h9xShea49ZANgOtx/arcgis/rest/services"
# Thunder Bay OP: "Community" (Schedule A) is the whole urban area, detailed by the residential/commercial/industrial
# schedules drawn over it; wetland buffers, flood lines and regulated areas are constraint overlays, not designations.
TB_OP_WHERE = ("LANDUSE <> 'COMMUNITY' AND (AreaType_Desc IS NULL OR (AreaType_Desc NOT LIKE '%BUFFER%' "
               "AND AreaType_Desc NOT IN ('REGULATED AREA', 'FLOOD AND FILL LINE')))")
CITIES = {   # kind -> (layer url, fields, convert[, where]), or a list of those merged into one layer
    "welland": {
        "city": "Welland", "source": "City of Welland Open Data",
        "zoning": (f"{W}/OPENDATA_Consolidated_Zoning/MapServer/2", "Zoning,ZoneDesc,Zone_doc", welland_zoning),
        "op": (f"{W}/OPENDATA_Official_Plan/MapServer/2", "Adopted_OP,SiteSpec,Other_Use", welland_op),
    },
    "sudbury": {
        "city": "Greater Sudbury", "source": "City of Greater Sudbury Open Data",
        "zoning": ("https://services.arcgis.com/q3mIlR87lZlZsds3/arcgis/rest/services/Land_Use_and_Boundaries_view/FeatureServer/1",
                   "ZONING,ZONEDESCRIPTION", sudbury_zoning),
    },
    "thunderbay": {
        "city": "Thunder Bay", "source": "City of Thunder Bay (zoning map service, Official Plan open data)",
        "zoning": ("https://ctb.gisportal.thunderbay.ca/web/rest/services/Webmaps/ZoningMap/MapServer/4",
                   "ZONE_ID,ZONE_DESC,ZONE_SUFFIX,Land_Use", tb_zoning),
        "op": (f"{TB}/Official_Plan_2019_General_Land_Use_Designations_Feature_Layer/FeatureServer/0",
               "Schedule,LANDUSE,AreaType_Desc", tb_op, TB_OP_WHERE),
    },
    "london": {
        "city": "London", "source": "City of London (maps.london.ca)",
        "zoning": (f"{LON}/Zoning_Public/MapServer/0", "GeneralizedLandUse,GIS_FeatureKey", london_zoning),
        "op": (f"{LON}/LondonPlan/MapServer/3", "PlaceType,LondonPlanPDFLink", london_op),
    },
    "milton": {
        "city": "Milton", "source": "Town of Milton (Discover Milton open data)",
        "zoning": [(f"{MIL}/UrbanZoning_202512171429/MapServer/8", "ZONECODE,ZONING,LABEL,WEBSITE", milton_zoning),
                   (f"{MIL}/RuralZoning/MapServer/9", "ZONECODE,ZONING,LABEL,WEBSITE", milton_zoning)],
    },
}


def build(spec):
    feats = []
    for url, fields, convert, *where in (spec if isinstance(spec, list) else [spec]):
        for f in layer_features(url, fields, *where):
            cat, props = convert(f.get("properties") or {})
            if cat and f.get("geometry"):
                feats.append({"type": "Feature", "geometry": f["geometry"],
                              "properties": {"zcat": cat, **{k: v for k, v in props.items() if v not in (None, "")}}})
    return {"type": "FeatureCollection", "features": feats}


if __name__ == "__main__":
    z = zone_cat
    assert z("Light Industrial") == "ind" and z("Rural Employment-SPA") == "ind" and z("Mixed Light Industrial/Service Commercial") == "ind"
    assert z("Low Density Residential-SPA") == "res" and z("Rural Residential") == "res" and z("Urban Mid-Rise Zone") == "res"
    assert z("Downtown Mixed Use Centre") == "com" and z("Rural Settlement Commercial Zone") == "com" and z("Main Street Zone") == "com"
    assert z("Health and Wellness Cluster") == "inst" and z("Community Zone") == "inst" and z("Community Commercial Zone") == "com"
    assert z("Enviromental Protection") == "open" and z("Park") == "open" and z("Provincially Significant Wetland") == "open"
    assert z("Agricultural") == "agr" and z("Rural Shoreline") == "agr" and z("Business Zone") == "ind"
    assert z("Railway") == "other" and z("Airport Zone") == "other" and z("Uroad") is None and z(None) is None
    m = milton_cat
    assert m("C8") == "ind" and m("C6") == "com" and m("CBD-A") == "com" and m("ID-MU") == "com" and m("I-B") == "inst"
    assert m("MEV-RMD1") == "res" and m("RLD3") == "res" and m("M2") == "ind" and m("GA") == "open" and m("NHS") == "open"
    assert m("A2") == "agr" and m("FD") == "other" and m("T16-FD") == "other" and m("144-2003") is None and m("") is None
    os.makedirs(OUT_DIR, exist_ok=True)
    for key in sys.argv[1:] or CITIES:
        c = CITIES[key]
        d = {"city": c["city"], "source": c["source"], "date": time.strftime("%Y-%m-%d"),
             "zoning": build(c["zoning"]), "op": build(c["op"]) if "op" in c else None}
        name = f"zoning-{key}.js"
        write_js(name, "ZONING_LOADED", d)
        print(f"{name}: {len(d['zoning']['features']):,} zoning + {len((d['op'] or {}).get('features', [])):,} OP polygons, "
              f"{os.path.getsize(os.path.join(OUT_DIR, name)) / 1e6:.1f} MB", flush=True)
