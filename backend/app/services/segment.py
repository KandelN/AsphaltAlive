from __future__ import annotations

import math
from typing import List

import requests

from app.schemas import SegmentContext, SegmentRequest, StationPoint


NOMINATIM_URL = "https://nominatim.openstreetmap.org/reverse"
USER_AGENT = "AsphaltAliveHackathonPrototype/1.0 (educational prototype)"


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius_km = 6371.0088
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = math.sin(d_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    return radius_km * 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a)) * 0.621371


def interpolate_point(lat1: float, lon1: float, lat2: float, lon2: float, fraction: float) -> tuple[float, float]:
    return (
        lat1 + (lat2 - lat1) * fraction,
        lon1 + (lon2 - lon1) * fraction,
    )


def build_station_layout(
    start_lat: float,
    start_lon: float,
    end_lat: float,
    end_lon: float,
    length_miles: float,
) -> List[StationPoint]:
    station_count = max(2, min(8, int(math.ceil(length_miles)) + 1))
    if station_count == 2:
        fractions = [0.0, 1.0]
    else:
        fractions = [i / (station_count - 1) for i in range(station_count)]

    layout: List[StationPoint] = []
    for i, frac in enumerate(fractions):
        lat, lon = interpolate_point(start_lat, start_lon, end_lat, end_lon, frac)
        layout.append(
            StationPoint(
                station_id=f"MP{i}",
                label=f"Milepost {round(length_miles * frac, 2)}",
                lat=round(lat, 6),
                lon=round(lon, 6),
                milepost=round(length_miles * frac, 2),
            )
        )
    return layout


def reverse_road_label(lat: float, lon: float) -> str:
    try:
        response = requests.get(
            NOMINATIM_URL,
            params={"lat": lat, "lon": lon, "format": "jsonv2"},
            headers={"User-Agent": USER_AGENT},
            timeout=12,
        )
        response.raise_for_status()
        payload = response.json()
        address = payload.get("address", {})
        road = address.get("road") or address.get("highway") or address.get("pedestrian")
        county = address.get("county")
        state = address.get("state")
        if road and county:
            return f"{road}, {county}"
        if road and state:
            return f"{road}, {state}"
        if road:
            return str(road)
        return payload.get("display_name", "Selected road segment").split(",")[0]
    except Exception:
        return "Selected road segment"


def resolve_segment_context(request: SegmentRequest, sensor_gap_m: float = 3.0) -> SegmentContext:
    midpoint_lat = (request.start_lat + request.end_lat) / 2.0
    midpoint_lon = (request.start_lon + request.end_lon) / 2.0
    length_miles = max(0.15, haversine_miles(request.start_lat, request.start_lon, request.end_lat, request.end_lon))
    road_label = reverse_road_label(midpoint_lat, midpoint_lon)
    layout = build_station_layout(
        request.start_lat,
        request.start_lon,
        request.end_lat,
        request.end_lon,
        length_miles,
    )
    return SegmentContext(
        road_label=road_label,
        midpoint_lat=round(midpoint_lat, 6),
        midpoint_lon=round(midpoint_lon, 6),
        length_miles=round(length_miles, 3),
        sensor_gap_m=sensor_gap_m,
        station_layout=layout,
    )
