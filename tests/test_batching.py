import asyncio
import math

from shapely import get_num_coordinates
from shapely.geometry import Polygon, mapping, shape

from backend.rounds import save_shapes


def test_save_shapes_batches_5000_vertices_and_chains():
    features = []
    for i in range(120):
        points = 41 if i < 80 else 40
        ring = [(math.cos(j * math.tau / points), math.sin(j * math.tau / points))
                for j in range(points)]
        features.append({"id": str(i), "type": "Feature", "geometry": mapping(Polygon(ring)),
                         "properties": {}})

    class Toolkit:
        def __init__(self):
            self.calls = []

        async def call(self, tool, args, *, rerun=False):
            assert tool == "save_shapes"
            index = len(self.calls)
            assert args.get("append_to") == (f"ref-{index}" if index else None)
            self.calls.append(args["features"])
            return [{"payload": {"ref": f"ref-{index+1}"}, "call_id": f"call-{index+1}"}]

    toolkit = Toolkit()
    ref, ids = asyncio.run(save_shapes(toolkit, features))
    assert len(toolkit.calls) == 3
    assert ref == "ref-3" and len(ids) == 3
    assert sum(toolkit.calls, []) == features
    sizes = [sum(get_num_coordinates(shape(f["geometry"])) for f in batch) for batch in toolkit.calls]
    assert sum(sizes) == 5000 and max(sizes) <= 2000
    assert max(map(len, toolkit.calls)) <= 50
