from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Dict, List, Tuple

import numpy as np

from app.schemas import DemoSensorRequest, SegmentContext, SensorDataset


VEHICLE_LIBRARY = {
    "small": {"length_m": 4.5, "axle_load_kip": 2.0, "base_amp": 1.0},
    "mid": {"length_m": 9.0, "axle_load_kip": 8.0, "base_amp": 1.9},
    "heavy": {"length_m": 16.0, "axle_load_kip": 16.0, "base_amp": 3.3},
}


@dataclass
class VehiclePass:
    vehicle_type: str
    entry_time_s: float
    speed_kph: float
    length_m: float
    axle_load_kip: float
    amplitude: float


def _poisson_arrivals(rate_per_sec: float, duration_seconds: int, rng: np.random.Generator) -> List[float]:
    if rate_per_sec <= 0:
        return []
    t = 0.0
    arrivals = []
    while t < duration_seconds:
        t += float(rng.exponential(1.0 / rate_per_sec))
        if t < duration_seconds:
            arrivals.append(t)
    return arrivals


def _generate_vehicle_stream(request: DemoSensorRequest, rng: np.random.Generator) -> List[VehiclePass]:
    vehicles: List[VehiclePass] = []
    mixes = {
        "small": request.small_per_min / 60.0,
        "mid": request.mid_per_min / 60.0,
        "heavy": request.heavy_per_min / 60.0,
    }
    for vehicle_type, rate in mixes.items():
        base = VEHICLE_LIBRARY[vehicle_type]
        for entry_time in _poisson_arrivals(rate, request.duration_seconds, rng):
            speed_kph = max(20.0, float(rng.normal(request.avg_speed_kph, 8.0 if vehicle_type == "small" else 6.0)))
            length_m = max(3.0, float(rng.normal(base["length_m"], 0.6 if vehicle_type == "small" else 1.2)))
            axle_load = max(1.0, float(rng.normal(base["axle_load_kip"], 0.5 if vehicle_type == "small" else 1.3)))
            amplitude = max(0.35, float(rng.normal(base["base_amp"], 0.08 if vehicle_type == "small" else 0.18)))
            vehicles.append(
                VehiclePass(
                    vehicle_type=vehicle_type,
                    entry_time_s=float(entry_time),
                    speed_kph=speed_kph,
                    length_m=length_m,
                    axle_load_kip=axle_load,
                    amplitude=amplitude,
                )
            )
    vehicles.sort(key=lambda item: item.entry_time_s)
    return vehicles


def _station_distress_profile(station_count: int, rng: np.random.Generator) -> np.ndarray:
    x = np.linspace(0.0, 1.0, station_count)
    hotspot_center = float(rng.uniform(0.2, 0.85))
    hotspot_width = float(rng.uniform(0.08, 0.2))
    gaussian = np.exp(-((x - hotspot_center) ** 2) / max(hotspot_width**2, 1e-4))
    drift = 0.2 + 0.25 * x
    profile = np.clip(0.2 + 0.65 * gaussian + drift + rng.normal(0, 0.03, station_count), 0.12, 1.0)
    return profile


def _vehicle_pulse(t: np.ndarray, event_time: float, vehicle: VehiclePass, distress_factor: float) -> np.ndarray:
    rel = t - event_time
    mask = rel >= 0.0
    if not np.any(mask):
        return np.zeros_like(t)

    rel_pos = rel[mask]
    speed_mps = vehicle.speed_kph / 3.6
    occupancy = max(0.08, vehicle.length_m / max(speed_mps, 1e-6))
    sigma = 0.03 + occupancy / 5.5

    primary = vehicle.amplitude * np.exp(-((rel_pos - occupancy / 2.3) ** 2) / (2.0 * sigma**2))
    ring_freq = 8.5 - 3.0 * distress_factor + (0.5 if vehicle.vehicle_type == "small" else -0.3)
    ring_decay = 6.0 - 2.8 * distress_factor
    ringing = 0.22 * vehicle.amplitude * np.exp(-ring_decay * rel_pos) * np.sin(2.0 * np.pi * ring_freq * rel_pos)
    roughness_bump = distress_factor * 0.12 * np.exp(-((rel_pos - occupancy * 0.75) ** 2) / (2.0 * (sigma * 0.6) ** 2))
    out = np.zeros_like(t)
    out[mask] = primary + ringing + roughness_bump
    return out


def build_sensor_dataset(request: DemoSensorRequest, segment: SegmentContext) -> Tuple[SensorDataset, Dict[str, object]]:
    rng = np.random.default_rng(request.seed)
    vehicles = _generate_vehicle_stream(request, rng)

    station_count = len(segment.station_layout)
    distress_profile = _station_distress_profile(station_count, rng)
    timestamps = np.arange(0.0, request.duration_seconds, 1.0 / request.sampling_hz)

    sensor_ids = []
    sensors = {}
    station_offsets_m = np.array([station.milepost * 1609.34 for station in segment.station_layout])

    for station in segment.station_layout:
        for suffix in ("A", "B"):
            sensor_id = f"{station.station_id}_{suffix}"
            sensor_ids.append(sensor_id)
            sensors[sensor_id] = np.zeros_like(timestamps)

    for vehicle in vehicles:
        speed_mps = vehicle.speed_kph / 3.6
        for idx, station in enumerate(segment.station_layout):
            base_arrival = vehicle.entry_time_s + station_offsets_m[idx] / max(speed_mps, 1e-6)
            if base_arrival > request.duration_seconds:
                continue
            distress = float(distress_profile[idx])

            a_id = f"{station.station_id}_A"
            b_id = f"{station.station_id}_B"

            sensors[a_id] += _vehicle_pulse(timestamps, base_arrival, vehicle, distress)
            sensors[b_id] += _vehicle_pulse(
                timestamps,
                base_arrival + request.sensor_gap_m / max(speed_mps, 1e-6),
                vehicle,
                distress * 1.02,
            )

    for idx, station in enumerate(segment.station_layout):
        distress = float(distress_profile[idx])
        for suffix in ("A", "B"):
            sensor_id = f"{station.station_id}_{suffix}"
            baseline = 0.04 * np.sin(2.0 * np.pi * (0.07 + 0.01 * idx) * timestamps)
            micro = 0.02 * np.sin(2.0 * np.pi * (1.2 + 0.2 * idx) * timestamps + 0.8 * idx)
            noise = rng.normal(0.0, 0.035 + 0.055 * distress, size=timestamps.shape)
            sensors[sensor_id] = sensors[sensor_id] + baseline + micro + noise

    csv_header = ["timestamp_s"] + sensor_ids
    csv_rows = [",".join(csv_header)]
    preview_rows = []
    for i, ts in enumerate(timestamps):
        row_values = [f"{ts:.4f}"] + [f"{sensors[sid][i]:.6f}" for sid in sensor_ids]
        csv_rows.append(",".join(row_values))
        if i < 12:
            preview_row = {"timestamp_s": round(float(ts), 4)}
            for sid in sensor_ids[: min(6, len(sensor_ids))]:
                preview_row[sid] = round(float(sensors[sid][i]), 4)
            preview_rows.append(preview_row)

    dataset = SensorDataset(
        meta={
            "duration_seconds": request.duration_seconds,
            "sampling_hz": request.sampling_hz,
            "sensor_gap_m": request.sensor_gap_m,
            "sensor_ids": sensor_ids,
            "station_layout": [station.model_dump() for station in segment.station_layout],
        },
        timestamps=[round(float(v), 4) for v in timestamps.tolist()],
        sensors={sid: [round(float(v), 6) for v in values.tolist()] for sid, values in sensors.items()},
        csv_text="\n".join(csv_rows),
        csv_filename="asphaltalive_demo_sensor_data.csv",
        preview_rows=preview_rows,
    )

    truth = {
        "vehicle_truth_count": len(vehicles),
        "vehicle_mix": {
            "small": sum(1 for v in vehicles if v.vehicle_type == "small"),
            "mid": sum(1 for v in vehicles if v.vehicle_type == "mid"),
            "heavy": sum(1 for v in vehicles if v.vehicle_type == "heavy"),
        },
        "distress_profile": [round(float(x), 4) for x in distress_profile.tolist()],
        "vehicles": [asdict(v) for v in vehicles[:50]],
    }
    return dataset, truth
