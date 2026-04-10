from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

import math
import requests

try:
    from meteostat import Point, Stations
except Exception:  # pragma: no cover
    Point = None
    Stations = None

from app.schemas import (
    ManualWeatherInput,
    WeatherContext,
    WeatherMode,
    WeatherSeriesPoint,
    WeatherStation,
    WeatherSummary,
)

OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"


def _safe_float(value: object) -> Optional[float]:
    if value is None:
        return None
    try:
        value = float(value)
    except Exception:
        return None
    if math.isnan(value):
        return None
    return round(value, 3)


def _empty_summary(
    avg_temp_c: Optional[float] = None,
    precipitation_mm: Optional[float] = None,
    avg_humidity_pct: Optional[float] = None,
) -> WeatherSummary:
    temp = _safe_float(avg_temp_c)
    precip = _safe_float(precipitation_mm)
    humidity = _safe_float(avg_humidity_pct)
    max_temp = temp
    min_temp = temp
    freeze_thaw = bool(temp is not None and temp < 0)
    heat_flag = bool(temp is not None and temp >= 35)
    return WeatherSummary(
        avg_temp_c=temp,
        max_temp_c=max_temp,
        min_temp_c=min_temp,
        precipitation_mm=precip,
        avg_humidity_pct=humidity,
        wet_hours=1 if (precip or 0) > 0 else 0,
        freeze_thaw_flag=freeze_thaw,
        heat_flag=heat_flag,
    )


def _weather_unavailable(mode: WeatherMode, message: str, source: str = "unavailable") -> WeatherContext:
    return WeatherContext(
        source=source,
        station=None,
        summary=_empty_summary(),
        series=[],
        mode=mode,
        available=False,
        message=message,
    )


def manual_weather_context(manual_weather: Optional[ManualWeatherInput]) -> WeatherContext:
    manual_weather = manual_weather or ManualWeatherInput()
    return WeatherContext(
        source="manual",
        station=None,
        summary=_empty_summary(
            avg_temp_c=manual_weather.avg_temp_c,
            precipitation_mm=manual_weather.precipitation_mm,
            avg_humidity_pct=manual_weather.avg_humidity_pct,
        ),
        series=[],
        mode=WeatherMode.manual,
        available=True,
        message="Using manually entered weather values.",
    )


def disabled_weather_context() -> WeatherContext:
    return WeatherContext(
        source="disabled",
        station=None,
        summary=_empty_summary(avg_temp_c=20.0, precipitation_mm=0.0, avg_humidity_pct=50.0),
        series=[],
        mode=WeatherMode.disabled,
        available=False,
        message="Weather input was disabled. Analysis continues with neutral weather stress values.",
    )


def _parse_collection_datetime(collection_datetime: str) -> datetime:
    try:
        return datetime.fromisoformat(collection_datetime.replace("Z", ""))
    except Exception:
        return datetime.utcnow()


def _fetch_nearest_station(lat: float, lon: float) -> Optional[WeatherStation]:
    if Stations is None:
        return None

    try:
        stations = Stations().nearby(lat, lon).fetch(1)
        if stations is None or stations.empty:
            return None
        row = stations.iloc[0]
        distance_m = row.get("distance")
        distance_km = 0.0
        if distance_m is not None:
            try:
                distance_km = float(distance_m) / 1000.0
            except Exception:
                distance_km = 0.0
        return WeatherStation(
            station_id=str(row.name),
            name=str(row.get("name", "Nearest station")),
            distance_km=round(distance_km, 3),
            latitude=round(float(row.get("latitude", lat)), 5),
            longitude=round(float(row.get("longitude", lon)), 5),
            elevation_m=_safe_float(row.get("elevation")),
            timezone=str(row.get("timezone")) if row.get("timezone") else None,
        )
    except Exception:
        return None


def _build_open_meteo_url_and_params(lat: float, lon: float, dt: datetime) -> tuple[str, dict[str, object]]:
    today = datetime.utcnow().date()
    focus_date = dt.date()
    is_past = focus_date < today
    url = OPEN_METEO_ARCHIVE_URL if is_past else OPEN_METEO_FORECAST_URL
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "temperature_2m,relative_humidity_2m,precipitation",
        "timezone": "auto",
        "start_date": focus_date.isoformat(),
        "end_date": focus_date.isoformat(),
    }
    return url, params


def _fetch_open_meteo_weather(lat: float, lon: float, collection_datetime: str, station: Optional[WeatherStation]) -> WeatherContext:
    dt = _parse_collection_datetime(collection_datetime)
    url, params = _build_open_meteo_url_and_params(lat, lon, dt)
    response = requests.get(url, params=params, timeout=20)
    response.raise_for_status()
    payload = response.json()

    hourly = payload.get("hourly") or {}
    times = hourly.get("time") or []
    temps = hourly.get("temperature_2m") or []
    humidity = hourly.get("relative_humidity_2m") or []
    precip = hourly.get("precipitation") or []

    if not times:
        raise RuntimeError("No hourly weather records were returned for the selected date.")

    series: list[WeatherSeriesPoint] = []
    temp_values: list[float] = []
    humidity_values: list[float] = []
    precip_values: list[float] = []

    for idx, timestamp in enumerate(times):
        temp_val = _safe_float(temps[idx]) if idx < len(temps) else None
        humidity_val = _safe_float(humidity[idx]) if idx < len(humidity) else None
        precip_val = _safe_float(precip[idx]) if idx < len(precip) else None
        if temp_val is not None:
            temp_values.append(temp_val)
        if humidity_val is not None:
            humidity_values.append(humidity_val)
        if precip_val is not None:
            precip_values.append(precip_val)
        series.append(
            WeatherSeriesPoint(
                timestamp=str(timestamp),
                temp_c=temp_val,
                humidity_pct=humidity_val,
                precip_mm=precip_val,
            )
        )

    avg_temp = round(sum(temp_values) / len(temp_values), 3) if temp_values else None
    max_temp = round(max(temp_values), 3) if temp_values else None
    min_temp = round(min(temp_values), 3) if temp_values else None
    avg_humidity = round(sum(humidity_values) / len(humidity_values), 3) if humidity_values else None
    total_precip = round(sum(precip_values), 3) if precip_values else 0.0

    summary = WeatherSummary(
        avg_temp_c=avg_temp,
        max_temp_c=max_temp,
        min_temp_c=min_temp,
        precipitation_mm=total_precip,
        avg_humidity_pct=avg_humidity,
        wet_hours=sum(1 for item in precip_values if item > 0),
        freeze_thaw_flag=bool(temp_values and max(temp_values) > 0.5 and min(temp_values) < 0.0),
        heat_flag=bool(temp_values and max(temp_values) >= 35.0),
    )

    station_note = " using nearest-station metadata" if station else " using point-based location lookup"

    return WeatherContext(
        source="open-meteo",
        station=station,
        summary=summary,
        series=series,
        mode=WeatherMode.auto,
        available=True,
        message=f"Weather was resolved from online hourly data{station_note}.",
    )


def fetch_weather_context(
    lat: float,
    lon: float,
    collection_datetime: str,
    weather_mode: WeatherMode = WeatherMode.auto,
    manual_weather: Optional[ManualWeatherInput] = None,
) -> WeatherContext:
    if weather_mode == WeatherMode.disabled:
        return disabled_weather_context()
    if weather_mode == WeatherMode.manual:
        return manual_weather_context(manual_weather)

    dt = _parse_collection_datetime(collection_datetime)
    if dt.date() > (datetime.utcnow().date() + timedelta(days=15)):
        return _weather_unavailable(
            WeatherMode.auto,
            "The selected collection date is too far in the future for online hourly weather. Switch to manual or disabled weather mode.",
        )

    station = _fetch_nearest_station(lat, lon)

    try:
        return _fetch_open_meteo_weather(lat, lon, collection_datetime, station)
    except Exception as exc:
        return _weather_unavailable(
            WeatherMode.auto,
            f"Online weather could not be loaded ({exc}). You can switch to manual or disabled weather mode.",
        )
