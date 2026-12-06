"""Reconcile full-city counts and draw the inhabited mainland with the same readings."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.geoio import BASE, CACHE, DATA, ROOT, read
from backend.cache import load_cache, HAZARDS
from shapely.geometry import shape, box
from math import fsum,ceil

def comparisons(data):
    numbers=read(BASE/"numbers.json")
    for h in HAZARDS:
        if not numbers["hazard."+h+".counts"]["value"]:continue
        expected=numbers["hazard."+h+".residents_in_zone"]
        values=[]
        for block in data["blocks"].values():
            metrics=block["metrics"]
            if h+".residents_in_zone" in metrics:values.append(metrics[h+".residents_in_zone"]["value"])
            elif h+".unavailable" not in metrics:raise ValueError("Missing exposure record for "+h)
        measured=fsum(values)
        yield h,expected,measured,(measured/expected["value"]-1) if expected["value"] else float(measured!=0)

def report(data):
    rows=list(comparisons(data))
    path=ROOT/"docs/qa"
    lines=["# Block feedback consistency","",f"All {len(data['blocks'])} distinct blocks were read in both series on shapes ref `{data['blocks_ref']}`. The comparison uses the entire official comuna, including islands. Totals sum modelled block values. Offshore areas where the toolkit explicitly returned unmodelled exposure contribute no measured term. Differences can reflect independent polygon rasterization.","","| Counting hazard | Official residents | Block sum | Difference | Official receipt |","|---|---:|---:|---:|---|"]
    for h,n,total,delta in rows:
        lines.append(f"| {h} | {n['value']:,.2f} | {total:,.2f} | {delta:+.4%} | `{n['call_id']}` |")
    (path/"feedback_consistency.md").write_text("\n".join(lines)+"\n")
    return all(abs(d)<=.02 for _,_,_,d in rows)

def plot(data):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import PatchCollection
    from matplotlib.patches import Polygon
    import numpy as np
    blocks=read(DATA/"blocks.geojson")["features"]
    mainland=box(-72,-34,-71,-32)
    polygons=[]; ids=[]
    for f in blocks:
        g=shape(f["geometry"]).intersection(mainland)
        if g.is_empty:continue
        for part in getattr(g,"geoms",[g]):
            if part.geom_type=="Polygon":
                polygons.append(Polygon(list(part.exterior.coords)));ids.append(f["id"])
    fig,axes=plt.subplots(2,4,figsize=(15,7),layout="constrained")
    for h,ax in zip(HAZARDS,axes.flat):
        values=[data["blocks"][i]["metrics"].get(h+".residents_in_zone",{}).get("value",np.nan) for i in ids]
        coll=PatchCollection(polygons,cmap="YlOrBr",edgecolor="#777777",linewidth=.18)
        coll.set_array(np.array(values));coll.set_clim(0,np.nanmax(values) or 1)
        ax.add_collection(coll);ax.autoscale();ax.set_aspect(1.2)
        ax.set_title(h.replace("_"," "));ax.axis("off");ax.set_facecolor("#dcecf4")
        fig.colorbar(coll,ax=ax,shrink=.65)
    axes.flat[-1].axis("off")
    axes.flat[-1].text(.01,.75,"Residents in each zone\nper planning block\n\nMainland detail\nSeparate scales per hazard",va="top")
    fig.suptitle("Valparaíso  ·  baseline exposure",fontsize=18)
    fig.savefig(ROOT/"docs/qa/screenshots/feedback_hotspots.png",dpi=125)
    plt.close(fig)
if __name__=="__main__":
    cache=load_cache()
    ok=report(cache);plot(cache)
    if not ok:raise SystemExit("Reconciliation exceeds 2%")
