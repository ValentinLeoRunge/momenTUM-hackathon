"""Build the mainland part of the official Valparaíso boundary (OSM relation 110808).
The official boundary (PangeAI ref 3f0ba727d07dd132) also holds Pacific islands; we keep it
as the judged boundary and use only its mainland polygons for masking and display."""
import json
from shapely.geometry import shape, mapping, box
from shapely.ops import unary_union

d = json.load(open("data/raw/nominatim_valparaiso.json"))[0]
g = shape(d["geojson"])
mainland = unary_union([p for p in g.geoms if p.intersects(box(-71.76, -33.23, -71.37, -33.01))])
print("all area deg2", g.area, "mainland polys", len(getattr(mainland, "geoms", [mainland])))
json.dump({"type": "FeatureCollection", "features": [
    {"type": "Feature", "properties": {"name": "Valparaíso (mainland part of OSM relation 110808)"},
     "geometry": mapping(mainland)}]}, open("data/boundary_mainland.geojson", "w"))
