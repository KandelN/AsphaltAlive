from app.schemas import DemoSensorRequest, SegmentRequest
from app.services.pavement_analysis import assess_segment_condition
from app.services.segment import resolve_segment_context
from app.services.sensor_analysis import analyze_sensor_dataset
from app.services.sensor_simulator import build_sensor_dataset
from app.services.weather import WeatherContext, WeatherSummary


def test_end_to_end_without_external_weather():
    segment = resolve_segment_context(
        SegmentRequest(
            start_lat=32.3199,
            start_lon=-106.7637,
            end_lat=32.3340,
            end_lon=-106.7000,
            collection_datetime="2026-04-10T09:00:00",
        ),
        sensor_gap_m=3.0,
    )

    dataset, truth = build_sensor_dataset(
        DemoSensorRequest(
            start_lat=32.3199,
            start_lon=-106.7637,
            end_lat=32.3340,
            end_lon=-106.7000,
            collection_datetime="2026-04-10T09:00:00",
            duration_seconds=90,
            sampling_hz=20,
            small_per_min=6,
            mid_per_min=2,
            heavy_per_min=1,
            avg_speed_kph=70,
            seed=10,
        ),
        segment,
    )

    traffic = analyze_sensor_dataset(dataset, sensor_gap_m=3.0)

    weather = WeatherContext(
        source="test",
        station=None,
        summary=WeatherSummary(
            avg_temp_c=24.0,
            max_temp_c=28.0,
            min_temp_c=18.0,
            precipitation_mm=0.0,
            avg_humidity_pct=40.0,
            wet_hours=0,
            freeze_thaw_flag=False,
            heat_flag=False,
        ),
        series=[],
    )

    assessment = assess_segment_condition(
        traffic=traffic,
        weather=weather,
        road_age_years=8.0,
        last_maintained_date="2022-03-01",
        collection_datetime="2026-04-10T09:00:00",
    )

    assert truth["vehicle_truth_count"] > 0
    assert len(dataset.timestamps) > 100
    assert traffic.vehicle_count > 0
    assert 0 <= assessment.health_score <= 100
    assert 0 <= assessment.pothole_risk <= 100
