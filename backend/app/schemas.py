from __future__ import annotations

from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class WeatherMode(str, Enum):
    auto = "auto"
    manual = "manual"
    disabled = "disabled"


class ManualWeatherInput(BaseModel):
    avg_temp_c: Optional[float] = None
    precipitation_mm: Optional[float] = None
    avg_humidity_pct: Optional[float] = None


class SegmentRequest(BaseModel):
    start_lat: float
    start_lon: float
    end_lat: float
    end_lon: float
    collection_datetime: str
    weather_mode: WeatherMode = WeatherMode.auto
    manual_weather: Optional[ManualWeatherInput] = None


class StationPoint(BaseModel):
    station_id: str
    label: str
    lat: float
    lon: float
    milepost: float


class SegmentContext(BaseModel):
    road_label: str
    midpoint_lat: float
    midpoint_lon: float
    length_miles: float
    sensor_gap_m: float
    station_layout: List[StationPoint]


class WeatherSeriesPoint(BaseModel):
    timestamp: str
    temp_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    precip_mm: Optional[float] = None


class WeatherStation(BaseModel):
    station_id: str
    name: str
    distance_km: float
    latitude: float
    longitude: float
    elevation_m: Optional[float] = None
    timezone: Optional[str] = None


class WeatherSummary(BaseModel):
    avg_temp_c: Optional[float] = None
    max_temp_c: Optional[float] = None
    min_temp_c: Optional[float] = None
    precipitation_mm: Optional[float] = None
    avg_humidity_pct: Optional[float] = None
    wet_hours: int = 0
    freeze_thaw_flag: bool = False
    heat_flag: bool = False


class WeatherContext(BaseModel):
    source: str
    station: Optional[WeatherStation] = None
    summary: WeatherSummary
    series: List[WeatherSeriesPoint]
    mode: WeatherMode = WeatherMode.auto
    available: bool = True
    message: Optional[str] = None


class ContextResponse(BaseModel):
    segment: SegmentContext
    weather: WeatherContext


class DemoSensorRequest(BaseModel):
    start_lat: float
    start_lon: float
    end_lat: float
    end_lon: float
    collection_datetime: str
    duration_seconds: int = Field(default=120, ge=30, le=600)
    sampling_hz: int = Field(default=25, ge=5, le=100)
    sensor_gap_m: float = Field(default=3.0, ge=0.5, le=20.0)
    small_per_min: float = Field(default=8.0, ge=0.0, le=100.0)
    mid_per_min: float = Field(default=2.5, ge=0.0, le=60.0)
    heavy_per_min: float = Field(default=1.5, ge=0.0, le=60.0)
    avg_speed_kph: float = Field(default=72.0, ge=10.0, le=140.0)
    seed: int = Field(default=7, ge=0, le=999999)


class SensorDataset(BaseModel):
    meta: Dict[str, object]
    timestamps: List[float]
    sensors: Dict[str, List[float]]
    csv_text: Optional[str] = None
    csv_filename: Optional[str] = None
    preview_rows: Optional[List[Dict[str, float]]] = None


class RunAnalysisRequest(BaseModel):
    start_lat: float
    start_lon: float
    end_lat: float
    end_lon: float
    collection_datetime: str
    sensor_gap_m: float = Field(default=3.0, ge=0.5, le=20.0)
    road_age_years: Optional[float] = Field(default=None, ge=0.0, le=80.0)
    last_maintained_date: Optional[str] = None
    weather_mode: WeatherMode = WeatherMode.auto
    manual_weather: Optional[ManualWeatherInput] = None
    dataset: SensorDataset


class DetectedVehicle(BaseModel):
    vehicle_id: int
    timestamp_s: float
    speed_kph: float
    estimated_length_m: float
    amplitude: float
    vehicle_type: str
    load_proxy: float


class TrafficMetrics(BaseModel):
    vehicle_count: int
    counts_by_type: Dict[str, int]
    avg_speed_kph: float
    avg_length_m: float
    peak_flow_veh_per_hour: float
    observed_window_minutes: float
    daily_esal_like: float
    vehicles: List[DetectedVehicle]
    waveform_preview: List[Dict[str, float]]
    station_metrics: List[Dict[str, object]]
    sensor_catalog: List[str]


class SegmentAssessment(BaseModel):
    health_score: float
    damage_score: float
    fatigue_score: float
    pothole_risk: float
    state: str
    action: str
    explanation: str
    traffic_stress: float
    weather_stress: float
    age_stress: float
    local_distress: float
    contributing_factors: List[str]
    local_hotspots: List[Dict[str, object]]


class AnalysisResponse(BaseModel):
    segment: SegmentContext
    weather: WeatherContext
    government: Dict[str, object]
    traffic: TrafficMetrics
    analysis: SegmentAssessment
