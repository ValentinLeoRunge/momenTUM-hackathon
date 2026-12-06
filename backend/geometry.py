"""Resolve planner geometry into valid city polygons used for toolkit grading."""
import h3
from shapely import from_wkt,get_num_coordinates,union_all,make_valid
from shapely.geometry import shape,mapping,Polygon
from .geoio import metric,lonlat

def as_geometry(value):
    if hasattr(value,'geom_type'): return value
    return shape(value['geometry'] if value.get('type')=='Feature' else value)

def indexed(features):
    if isinstance(features,dict):
        return indexed(features['features']) if 'features' in features else features
    return {f['id']:f for f in features}

def parts(g):
    if g.geom_type=='Polygon': return [g] if not g.is_empty else []
    return [p for sub in getattr(g,'geoms',[]) for p in parts(sub)]

def resolve_geometry(spec,candidates,blocks,boundary):
    source=spec['source'];ids=spec.get('ids') or []
    if source in ('candidate','blocks'):
        lookup=indexed(candidates if source=='candidate' else blocks)
        if not ids or any(i not in lookup for i in ids):raise ValueError(f'Unknown or empty {source} geometry reference')
        g=union_all([make_valid(as_geometry(lookup[i])) for i in sorted(set(ids))])
    elif source=='h3':
        if not ids or not all(h3.is_valid_cell(i) for i in ids): raise ValueError('Invalid H3 cells')
        g=union_all([Polygon([(lng,lat) for lat,lng in h3.cell_to_boundary(i)]) for i in ids])
    elif source in ('line_buffer','wkt'):
        try: g=from_wkt(spec['wkt'])
        except Exception as exc: raise ValueError('Invalid WKT') from exc
        if g.is_empty or not g.is_valid:raise ValueError('Invalid WKT geometry')
        if source=='line_buffer':
            width=spec.get('buffer_m')
            if g.geom_type not in ('LineString','MultiLineString') or not width or not 0<width<=10000:
                raise ValueError('line_buffer requires a line and a positive buffer no greater than 10 km')
            g=lonlat(metric(g).buffer(width,quad_segs=4))
    else:raise ValueError('Unknown geometry source')
    if g.geom_type not in ('Polygon','MultiPolygon'):raise ValueError('Areal geometry required')
    city=as_geometry(boundary)
    if not g.is_valid:g=make_valid(g)
    if not g.intersects(city):raise ValueError('Geometry outside city: keep changes inside the rendered city area')
    # Intersect first, to avoid projecting the entire transoceanic municipality.
    m=metric(make_valid(g.intersection(city)))
    m=union_all([p for p in parts(m) if p.area>=100])
    if m.is_empty:raise ValueError('No city polygon of at least 100 m²')
    # Drop sub-decimetre vertices from buffered coastlines: the shape stored, logged and sent
    # to PangeAI stays one and the same, and stays small enough to relay.
    m=m.simplify(.1,preserve_topology=True)
    tolerance=.5
    while get_num_coordinates(m)>1950 and tolerance<100000:
        m=m.simplify(tolerance,preserve_topology=True)
        tolerance*=2
    resolved=make_valid(lonlat(m).intersection(city))
    resolved=union_all(parts(resolved))
    if resolved.is_empty or get_num_coordinates(resolved)>2000:raise ValueError('Geometry exceeds toolkit vertex limit')
    return mapping(resolved)

resolve=resolve_geometry


def validate_city_features(features, city=None):
    """Check whole footprints and every rendered structure, including unscored designs."""
    from .geoio import boundary, extent
    limits = [('official Valparaíso boundary', boundary()), ('shown city boundary', extent())] if city is None else [('city boundary', as_geometry(city))]
    for feature in features:
        ident = feature.get('id', 'unnamed intervention')
        geometries = [('footprint', feature['geometry'])]
        geometries.extend((f'structure {i}', item['geometry'])
                          for i, item in enumerate(feature.get('properties', {}).get('structures', [])))
        for label, raw in geometries:
            geom = shape(raw)
            if geom.is_empty or not geom.is_valid or geom.geom_type not in ('Polygon', 'MultiPolygon'):
                raise ValueError(f'{ident}: invalid {label} geometry')
            for label_boundary, area in limits:
                if not area.covers(geom):
                    raise ValueError(f'{ident}: {label} leaves the {label_boundary}')
