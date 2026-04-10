from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.schemas import AnalysisResponse, ContextResponse, DemoSensorRequest, RunAnalysisRequest, SegmentRequest
from app.services.pavement_analysis import assess_segment_condition, build_government_context
from app.services.segment import resolve_segment_context
from app.services.sensor_analysis import analyze_sensor_dataset
from app.services.sensor_simulator import build_sensor_dataset
from app.services.weather import fetch_weather_context


app = FastAPI(title="AsphaltAlive API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/context/resolve", response_model=ContextResponse)
def context_resolve(request: SegmentRequest) -> ContextResponse:
    segment = resolve_segment_context(request)
    weather = fetch_weather_context(
        segment.midpoint_lat,
        segment.midpoint_lon,
        request.collection_datetime,
        weather_mode=request.weather_mode,
        manual_weather=request.manual_weather,
    )
    return ContextResponse(segment=segment, weather=weather)


@app.post("/api/mock-sensor/generate")
def generate_sensor_data(request: DemoSensorRequest) -> dict[str, object]:
    segment = resolve_segment_context(
        SegmentRequest(
            start_lat=request.start_lat,
            start_lon=request.start_lon,
            end_lat=request.end_lat,
            end_lon=request.end_lon,
            collection_datetime=request.collection_datetime,
        ),
        sensor_gap_m=request.sensor_gap_m,
    )
    dataset, truth = build_sensor_dataset(request, segment)
    return {"segment": segment.model_dump(), "dataset": dataset.model_dump(), "truth": truth}


@app.post("/api/analysis/run", response_model=AnalysisResponse)
def run_analysis(request: RunAnalysisRequest) -> AnalysisResponse:
    segment = resolve_segment_context(
        SegmentRequest(
            start_lat=request.start_lat,
            start_lon=request.start_lon,
            end_lat=request.end_lat,
            end_lon=request.end_lon,
            collection_datetime=request.collection_datetime,
        ),
        sensor_gap_m=request.sensor_gap_m,
    )
    weather = fetch_weather_context(
        segment.midpoint_lat,
        segment.midpoint_lon,
        request.collection_datetime,
        weather_mode=request.weather_mode,
        manual_weather=request.manual_weather,
    )
    traffic = analyze_sensor_dataset(request.dataset, request.sensor_gap_m)
    analysis = assess_segment_condition(
        traffic=traffic,
        weather=weather,
        road_age_years=request.road_age_years,
        last_maintained_date=request.last_maintained_date,
        collection_datetime=request.collection_datetime,
    )
    government = build_government_context(
        request.road_age_years,
        request.last_maintained_date,
        request.collection_datetime,
    )

    return AnalysisResponse(
        segment=segment,
        weather=weather,
        government=government,
        traffic=traffic,
        analysis=analysis,
    )
