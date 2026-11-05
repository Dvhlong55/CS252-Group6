"""Explicit network builder: geocode → historic Overpass → GADM 4.1, then OSM river mask.

Run only by the graph builder with --refresh-boundary. Runtime/tests stay offline.
"""

import io
import json
import zipfile

import osmnx as ox
import requests
from shapely.geometry import LineString, mapping, shape
from shapely.ops import polygonize, unary_union

from smartroute.routing.boundary import BOUNDARY, validate_boundary

GADM = "https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_VNM_2.json.zip"


def acquire():
    attempts = []
    polygon = None
    source = ""
    method = ""
    for query in (
        "Quận Bình Thạnh, Thành phố Hồ Chí Minh, Việt Nam",
        "Binh Thanh District, Ho Chi Minh City, Vietnam",
    ):
        try:
            candidate = ox.geocode_to_gdf(query).geometry.iloc[0]
            validate_boundary(candidate)
            polygon, method, source = candidate, "geocode", query
            break
        except Exception as error:
            attempts.append(f"{query}: {type(error).__name__}: {error}")
    if polygon is None:
        for endpoint in (
            "https://overpass-api.de/api/interpreter",
            "https://overpass.kumi.systems/api/interpreter",
        ):
            try:
                response = requests.get(
                    endpoint,
                    params={
                        "data": '[out:json][date:"2024-01-01T00:00:00Z"][timeout:30];relation["boundary"="administrative"]["admin_level"="6"]["name"~"Bình Thạnh"];out geom;'
                    },
                    timeout=45,
                )
                response.raise_for_status()
                lines = [
                    LineString([(p["lon"], p["lat"]) for p in m["geometry"]])
                    for e in response.json()["elements"]
                    for m in e.get("members", [])
                    if m.get("role") == "outer" and "geometry" in m
                ]
                candidate = unary_union(list(polygonize(lines)))
                validate_boundary(candidate)
                polygon, method, source = candidate, "overpass", endpoint
                break
            except Exception as error:
                attempts.append(f"{endpoint}: {type(error).__name__}: {error}")
    response = requests.get(GADM, timeout=60)
    response.raise_for_status()
    archive = zipfile.ZipFile(io.BytesIO(response.content))
    records = json.loads(archive.read("gadm41_VNM_2.json"))["features"]
    if polygon is None:
        district = next(
            f
            for f in records
            if f["properties"]["NAME_2"].replace(" ", "") == "BìnhThạnh"
            and f["properties"]["NAME_1"].replace(" ", "") == "HồChíMinh"
        )
        polygon, method, source = shape(district["geometry"]), "gadm", GADM
    meta = validate_boundary(polygon)
    projected, crs = ox.projection.project_geometry(polygon)
    buffered, _ = ox.projection.project_geometry(
        projected.buffer(400), crs=crs, to_latlong=True
    )
    # GADM neighbours occupy the opposite bank, including land behind the water mask.
    east_bank = unary_union(
        [
            shape(f["geometry"])
            for f in records
            if f["properties"]["NAME_1"].replace(" ", "") == "HồChíMinh"
            and f["properties"]["NAME_2"].replace(" ", "") in {"Quận2", "ThủĐức"}
        ]
    )
    buffered = buffered.difference(east_bank)
    features = [
        dict(
            type="Feature",
            properties=dict(
                role="district",
                area_method=method,
                source=source,
                buffer_m=400,
                attempts=attempts,
                **meta,
            ),
            geometry=mapping(polygon),
        ),
        dict(
            type="Feature",
            properties=dict(
                role="acquisition",
                note="400 m buffer clipped at GADM opposite-bank boundary; OSM river checked separately",
            ),
            geometry=mapping(buffered),
        ),
        dict(
            type="Feature",
            properties=dict(role="east_bank", source=GADM),
            geometry=mapping(east_bank),
        ),
    ]
    BOUNDARY.write_text(
        json.dumps(
            dict(type="FeatureCollection", features=features), ensure_ascii=False
        )
        + "\n"
    )
    print(meta, flush=True)


if __name__ == "__main__":
    acquire()
