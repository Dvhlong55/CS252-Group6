"""M2 payload contract validation. No road graph or elevation acquisition."""

from .area_config import validate_geometry
from .water_depth import _number


def validate_road_input(payload, *, trusted=False):
    if not isinstance(payload, dict) or payload.get("schema_version") != "1.0":
        raise ValueError("RoadInput requires schema_version=1.0")
    if payload.get("crs") != "EPSG:4326":
        raise ValueError("RoadInput requires crs=EPSG:4326")
    if not isinstance(payload.get("graph_version"), str) or not payload["graph_version"].strip():
        raise ValueError("Missing graph_version")
    if not isinstance(payload.get("edges"), list):
        raise ValueError("RoadInput.edges must be a list")
    if not payload["edges"]:
        raise ValueError("EMPTY_ROAD_INPUT")
    if trusted:
        return payload
    errors, ids, physical = [], set(), {}
    for index, edge in enumerate(payload["edges"]):
        try:
            if not isinstance(edge, dict):
                raise ValueError("Edge must be an object")
            edge_id = edge.get("edge_id")
            if not isinstance(edge_id, str) or not edge_id.strip() or edge_id in ids:
                raise ValueError("Missing or duplicate edge_id")
            ids.add(edge_id)
            geometry = validate_geometry(edge.get("geometry"), {"LineString", "MultiLineString"})
            if not geometry.is_simple:
                raise ValueError("Road geometry must not retrace or self-intersect; split it into edges")
            if "road_elevation_m" not in edge:
                raise ValueError("Missing road_elevation_m; use null for unknown")
            if edge["road_elevation_m"] is not None:
                _number("road_elevation_m", edge["road_elevation_m"])
            if edge.get("elevation_source") not in {"measured", "estimated", "assumed", "missing"}:
                raise ValueError("Invalid elevation_source")
            if (edge["road_elevation_m"] is None) != (edge["elevation_source"] == "missing"):
                raise ValueError("Null elevation and elevation_source=missing must agree")
            if not isinstance(edge.get("vertical_datum"), str) or not edge["vertical_datum"].strip():
                raise ValueError("Missing vertical_datum; use unknown when unavailable")
            if edge.get("road_structure_class") not in {"ground", "bridge", "tunnel", "elevated", "unknown"}:
                raise ValueError("Invalid road_structure_class")
            for field in ("length_m", "elevation_uncertainty_m", "topographic_runoff_ratio"):
                if edge.get(field) is not None:
                    _number(field, edge[field], minimum=0)
            if edge.get("local_depression_m") is not None:
                _number("local_depression_m", edge["local_depression_m"])
            physical_id = edge.get("physical_segment_id")
            if physical_id is not None:
                if not isinstance(physical_id, str) or not physical_id.strip():
                    raise ValueError("Invalid physical_segment_id")
                attributes = tuple(edge.get(k) for k in ("road_elevation_m", "vertical_datum", "road_structure_class", "layer"))
                if physical_id in physical:
                    previous, previous_attributes = physical[physical_id]
                    if not previous.equals(geometry) or attributes != previous_attributes:
                        raise ValueError("Conflicting geometry/attributes for physical_segment_id")
                physical[physical_id] = (geometry, attributes)
        except (ValueError, TypeError, KeyError) as exc:
            errors.append(f"edges[{index}]: {exc}")
    if errors:
        raise ValueError("Invalid RoadInput: " + "; ".join(errors))
    return payload
