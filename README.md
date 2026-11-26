# Canada Utilities Map

One map combining:

- **OEB Centralized Capacity Information Map (CCIM):** available load and DER hosting capacity by feeder area, loaded live from the OEB's public ArcGIS service.
- **Fibre & telecom:** CN/CP mainline railways as a stand-in for long-haul fibre corridors (no public route data exists); Alberta SuperNet sites (Edmonton region); OpenStreetMap telecom lines, data centres and exchanges; official Northwestel and N.W.T. fibre routes (live from the N.W.T. government); ISED-flagged communities without a fibre backbone or that rely on satellite.
- **Zoning & Official Plan land use**, city by city (so far: Welland, Greater Sudbury, Thunder Bay, London and Milton), grouped into broad classes with the exact zone in each parcel's popup.
- **Power and gas infrastructure across Canada** from OpenStreetMap, the same data shown on [Open Infrastructure Map](https://openinframap.org). Each province loads when you pan to it (zoom 5 or closer).

Open `index.html` (or the published GitHub Pages link). Tick or untick legend rows to filter capacity ranges, voltage classes and gas facility types.

- **Search** an address or place (Esri World Geocoder); picking a result opens a site report for it.
- **Highways:** OpenStreetMap motorways and trunk roads in bright yellow, drawn above every other layer (clicks pass through).
- **Check a site:** click the button, then the map, for a Google Street View link, the zone and Official Plan designation (where available), the nearest substation, power line, gas line, rail corridor, data centre and exchange, plus Ontario capacity at that point.
- **Copy link:** the address bar keeps the view, basemap, layers and any site report, so a copied link reopens exactly what you see.

## Refresh the infrastructure data

```
python fetch_infrastructure.py
```

This rewrites `data/CA-XX.js` (one file per province/territory) and `data/index.js` from OpenStreetMap. To refresh only some, list their codes, e.g. `python fetch_infrastructure.py CA-AB CA-BC`. The capacity data is always live and needs no refresh.

For the fibre & telecom data (OpenStreetMap telecom and mainline railways, ISED National Broadband Data, PeeringDB data centres; `python fetch_telecom.py peeringdb` refreshes just the data centres):

```
python fetch_telecom.py
```

For Alberta's gas pipelines (AER Enhanced Pipeline file, ~170 MB download; needs `python -m pip install --user pyshp`):

```
python fetch_aer_gas.py
```

For BC, Saskatchewan and Ontario gas pipelines (provincial regulators):

```
python fetch_gas_regulators.py
```

For the highways layer (OpenStreetMap motorways and trunk roads):

```
python fetch_highways.py
```

For municipal zoning and Official Plan land use (add a city in `CITIES` in the script and `ZONING_CITIES` in `index.html`):

```
python fetch_zoning.py
```

## Data and licences

- Capacity: Ontario Energy Board CCIM. Values are indicative; confirm with the local distributor. No reuse licence is stated, so check with the OEB before commercial use.
- Infrastructure and telecom: © OpenStreetMap contributors, ODbL.
- Community backbone flags: ISED National Broadband Data, Open Government Licence – Canada.
- Data centres: PeeringDB facility records (operator-maintained), merged with OpenStreetMap data centres.
- Data centre sizes (MW): hand-curated in `datacentre-mw.csv` from operator datasheets, press and industry directories; each row records its basis (official / reported / directory) and source link. Edit the CSV, then run `python fetch_telecom.py mw` to apply it.
- Northwestel / N.W.T. fibre routes: Government of the Northwest Territories ArcGIS service.
- Alberta gas pipelines: Alberta Energy Regulator Enhanced Pipeline file; informational use, no commercial reproduction.
- BC pipelines: BC Energy Regulator permitted pipeline segments (DataBC), Open Government Licence – BC.
- Saskatchewan gas pipelines and flowlines: Ministry of Energy and Resources, Government of Saskatchewan.
- Ontario gas pipelines: MNRF Utility Line (Ontario GeoHub), Open Government Licence – Ontario.
- TC Canadian Mainline and other federal gas systems: Canada Energy Regulator pipeline map service, personal and non-commercial use only.
- Welland zoning (By-law 2017-117) and Official Plan Schedule B land use: City of Welland Open Data (open.welland.ca terms of use). Use with the by-law text; not a legal zoning confirmation.
- Greater Sudbury zoning: City of Greater Sudbury Open Data. Its Official Plan is published only as PDF schedules.
- Thunder Bay zoning (By-law 1/2022, city map service) and Official Plan 2019 land use (City of Thunder Bay Open Data).
- London zoning (By-law Z.-1) and The London Plan place types: City of London (maps.london.ca).
- Milton urban (016-2014) and rural (144-2003) zoning: Town of Milton, Discover Milton open data. Its Official Plan is published only as PDF schedules.
- Timmins and St. Thomas publish zoning only in web viewers, with no downloadable data, so they aren't on the map.
- Basemaps: Esri Light/Dark Gray Canvas, World Imagery (satellite), World Hillshade and World Topographic.
- Contour lines: generated in the browser from AWS Terrain Tiles (NRCan CDEM, SRTM), accurate to a few metres.
