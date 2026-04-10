from __future__ import annotations

from datetime import date, datetime
from typing import Dict, List, Optional

from app.schemas import SegmentAssessment, TrafficMetrics, WeatherContext


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def _years_since_maintenance(last_maintained_date: Optional[str], collection_datetime: str) -> Optional[float]:
    if not last_maintained_date:
        return None
    try:
        maintained = date.fromisoformat(last_maintained_date)
        collected = datetime.fromisoformat(collection_datetime.replace("Z", "")).date()
        return max(0.0, (collected - maintained).days / 365.25)
    except Exception:
        return None


def assess_segment_condition(
    traffic: TrafficMetrics,
    weather: WeatherContext,
    road_age_years: Optional[float],
    last_maintained_date: Optional[str],
    collection_datetime: str,
) -> SegmentAssessment:
    road_age_years = float(road_age_years or 0.0)
    years_since_maint = _years_since_maintenance(last_maintained_date, collection_datetime) or min(road_age_years, 8.0)

    total_count = max(traffic.vehicle_count, 1)
    heavy_share = traffic.counts_by_type.get("heavy", 0) / total_count
    mid_share = traffic.counts_by_type.get("mid", 0) / total_count

    traffic_stress = _clamp(
        100.0
        * (
            0.48 * min(traffic.daily_esal_like / 900.0, 1.0)
            + 0.24 * min(heavy_share / 0.22, 1.0)
            + 0.16 * min(mid_share / 0.35, 1.0)
            + 0.12 * min(traffic.peak_flow_veh_per_hour / 1800.0, 1.0)
        )
    )

    temp = weather.summary.avg_temp_c or 0.0
    humidity = weather.summary.avg_humidity_pct or 0.0
    precip = weather.summary.precipitation_mm or 0.0
    weather_stress = _clamp(
        100.0
        * (
            0.38 * min(precip / 18.0, 1.0)
            + 0.27 * min(humidity / 88.0, 1.0)
            + 0.15 * (1.0 if weather.summary.freeze_thaw_flag else 0.0)
            + 0.10 * (1.0 if weather.summary.heat_flag else 0.0)
            + 0.10 * min(abs(temp - 20.0) / 20.0, 1.0)
        )
    )

    age_stress = _clamp(
        100.0 * (0.65 * min(road_age_years / 20.0, 1.0) + 0.35 * min(years_since_maint / 8.0, 1.0))
    )

    worst_station = None
    if traffic.station_metrics:
        worst_station = max(traffic.station_metrics, key=lambda item: item["local_pothole_index"])
        local_distress = float(sum(item["local_pothole_index"] for item in traffic.station_metrics) / len(traffic.station_metrics))
    else:
        local_distress = 0.0

    damage_score = _clamp(
        0.42 * traffic_stress
        + 0.20 * weather_stress
        + 0.20 * age_stress
        + 0.18 * local_distress
    )
    health_score = round(100.0 - damage_score, 1)
    fatigue_score = round(_clamp(0.58 * traffic_stress + 0.22 * age_stress + 0.20 * weather_stress), 1)
    pothole_risk = round(_clamp(0.45 * local_distress + 0.22 * weather_stress + 0.18 * age_stress + 0.15 * traffic_stress), 1)

    if damage_score < 20:
        state = "Healthy"
        action = "Continue monitoring"
    elif damage_score < 40:
        state = "Fatigue"
        action = "Inspect and seal early distress"
    elif damage_score < 60:
        state = "Crack Initiation"
        action = "Schedule crack sealing and localized patching"
    elif damage_score < 80:
        state = "Crack Growth"
        action = "Prioritize maintenance in hotspot sections"
    else:
        state = "Pothole Risk"
        action = "Urgent intervention on hotspot locations"

    factors: List[str] = []
    if heavy_share > 0.15:
        factors.append("Heavy-vehicle share is high, increasing load-related damage accumulation.")
    if precip > 0:
        factors.append("Observed precipitation adds moisture-driven weakening risk.")
    if humidity > 75:
        factors.append("High humidity suggests a wetter pavement system and slower drying.")
    if road_age_years >= 8:
        factors.append("The segment age suggests cumulative structural wear.")
    if years_since_maint >= 4:
        factors.append("Time since last maintenance is long relative to preventive schedules.")
    if worst_station is not None and worst_station["local_pothole_index"] >= 55:
        factors.append(
            f"Local hotspot detected near {worst_station['label']} with elevated impulsive vibration signatures."
        )

    if not factors:
        factors.append("No dominant risk driver was observed; the segment currently appears stable.")

    explanation = (
        f"The dashboard combines traffic loading, environmental exposure, age/maintenance context, and local vibration "
        f"distress to estimate a segment-level condition score. This segment is currently classified as {state.lower()}."
    )

    hotspots = sorted(
        traffic.station_metrics,
        key=lambda item: item["local_pothole_index"],
        reverse=True,
    )[:3]

    return SegmentAssessment(
        health_score=health_score,
        damage_score=round(damage_score, 1),
        fatigue_score=fatigue_score,
        pothole_risk=pothole_risk,
        state=state,
        action=action,
        explanation=explanation,
        traffic_stress=round(traffic_stress, 1),
        weather_stress=round(weather_stress, 1),
        age_stress=round(age_stress, 1),
        local_distress=round(local_distress, 1),
        contributing_factors=factors,
        local_hotspots=hotspots,
    )


def build_government_context(road_age_years: Optional[float], last_maintained_date: Optional[str], collection_datetime: str) -> Dict[str, object]:
    years_since_maint = _years_since_maintenance(last_maintained_date, collection_datetime)
    return {
        "road_age_years": road_age_years,
        "last_maintained_date": last_maintained_date,
        "years_since_last_maintenance": round(years_since_maint, 2) if years_since_maint is not None else None,
    }
