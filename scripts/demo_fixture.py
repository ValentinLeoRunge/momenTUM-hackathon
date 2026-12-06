"""Offline toolkit transport and screening inputs for the demo command."""
import json
import shutil
import subprocess
import sys

from shapely.geometry import box, mapping, shape

from backend.files import FIXTURES, ROOT, load
from backend.geoio import metric
from backend.pangeai import PangeAI, fingerprint
from backend.rounds import HAZARDS, NUMBERS
from backend.store import Store


class FixtureToolkit:
    def __init__(self, log):
        self.snapshots = {}
        if log.exists():
            for row in map(json.loads, log.read_text().splitlines()):
                if row.get("mode") == "fixture" and row.get("tool") == "save_shapes":
                    ref = load(log.parent/"responses"/row["response"])["payload"]["ref"]
                    self.save(row["args"], ref)

    def save(self, args, ref):
        prior = self.snapshots[args["append_to"]] if args.get("append_to") else []
        self.snapshots[ref] = prior + args["features"]

    async def __call__(self, tool, args):
        signature = fingerprint(args)
        if tool == "save_shapes":
            ref = "fixture-shapes-" + signature[:16]
            self.save(args, ref)
            payload = {"ref": ref}
        elif tool == "read_sites":
            sites = self.snapshots[args["sites_ref"]] if "sites_ref" in args else args["sites"]
            offset = args.get("offset", 0)
            payload = {"sites": [self.read(feature, args["layers"]) for feature in sites[offset:offset+1]],
                       "next_offset": offset+1 if offset+1 < len(sites) else None,
                       "total_units": {"population": "people", "built_surface": "m²"}}
        else:
            raise ValueError(f"No demo fixture for {tool}")
        return {"ok": True, "call_id": "fixture-" + signature, "payload": payload, "data_version": "fixture"}

    @staticmethod
    def read(feature, layers):
        props = feature["properties"]
        clear = props.get("effect_class") == "relocate_out"
        population = 75 if clear else 0
        values = {"population": {"mean": population}, "built_surface": {"mean": 1000 if clear else 0},
                  "greenness": {"mean": .2}, "land_cover": {"shares": {"bare": 1}},
                  "solar_pvout": {"mean": 5}}
        exposure = {h: {"modelled": True, "residents_in_zone": population if h in ("wildfire", "quake_pga") else 0,
                        "zone_share": 1 if h == "quake_pga" or clear and h == "wildfire" else 0}
                    for h in HAZARDS}
        return {"id": feature["id"], "geometry": feature["geometry"], "area_m2": metric(shape(feature["geometry"])).area,
                "outside_boundary": False, "values": {k: values[k] for k in layers if k in values},
                "exposure": exposure, "residents": props.get("residents"), "built_m2": props.get("built_m2")}


def setup(workspace, resume):
    if not resume and workspace.exists():
        raise ValueError("The isolated fixture workspace already exists. Use --continue or a different slug.")
    subprocess.run([sys.executable, str(ROOT/"scripts/cache_blocks.py"), "--offline"], cwd=ROOT, check=True)
    client = PangeAI(mode="fixture", root=workspace)
    client.responses.mkdir(parents=True, exist_ok=True)
    if not resume:
        ids = {entry["call_id"] for k, entry in NUMBERS.items()
               if k.endswith(".residents_in_zone") or k == "city.residents_2025"}
        for rid in ids:
            shutil.copyfile(ROOT/"log/responses"/(rid+".json"), client.responses/(rid+".json"))
        entries = [line for line in (ROOT/"log/calls.jsonl").read_text().splitlines()
                   if json.loads(line).get("call_id") in ids]
        client.log.write_text("\n".join(entries)+"\n")
    client.transport = FixtureToolkit(client.log)
    store = Store(workspace/"twin/public/data/utopias", workspace/"log/utopia-work", client.responses)
    candidates = load(FIXTURES/"candidates.geojson")["features"]
    clear = shape(candidates[0]["geometry"])
    candidates.append({"type": "Feature", "id": "solar-fixture", "geometry": mapping(box(-71.606, -33.065, -71.604, -33.063)),
                       "properties": {"kind": "energy", "resource": "solar_pvout", "capacity": 0}})
    city = shape(load(FIXTURES/"boundary.geojson")["geometry"])
    issues = load(ROOT/"data/derived/issues.json")
    layers = sorted({layer for issue in issues for layer in issue["layers"]})
    context = ({"layers": layers, "blocks": {}}, [], candidates, city, issues)

    def screen(geometry):
        return {"population": 75 if clear.covers(geometry.representative_point()) else 0,
                "built_m2": 0, "capacity": 100}

    def overrides(request):
        issue = request["issue"]
        fixture = "valid_safety" if issue in ("wildfire", "quake_pga", "landslide") else (
            "valid_quality" if request["goal"] == "quality" else "valid_novel")
        plan = load(FIXTURES/"proposals"/(fixture+".json"))
        for intervention in plan["interventions"]:
            intervention["answers_findings"] = ["safe_land"]
        if fixture == "valid_safety":
            plan["accepted_risks"] = [{"intervention_id": "homes", "hazard": "quake_pga",
                                       "reason": "The fixture sites share the shaking class."}]
        if issue == "solar":
            plan["interventions"][0].update(type="Solar siting", effect_class="energy_site", addresses=["solar"],
                                            geometry={"source": "candidate", "ids": ["solar-fixture"],
                                                      "wkt": None, "buffer_m": None})
        return {"context_override": context, "planner_fixture": plan, "site_screen": screen}

    return client, store, overrides
