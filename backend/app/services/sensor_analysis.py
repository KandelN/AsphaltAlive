from __future__ import annotations

from typing import Dict, List, Tuple

import numpy as np

from app.schemas import DetectedVehicle, SensorDataset, TrafficMetrics


def _find_peaks(signal: np.ndarray, threshold: float) -> np.ndarray:
    core = signal[1:-1]
    mask = (core > signal[:-2]) & (core > signal[2:]) & (core > threshold)
    return np.where(mask)[0] + 1


def _category_from_estimates(length_m: float, amplitude: float) -> str:
    if length_m >= 12.0 or amplitude >= 2.7:
        return "heavy"
    if length_m >= 6.5 or amplitude >= 1.5:
        return "mid"
    return "small"


def _load_proxy_from_category(category: str) -> float:
    rep_axle_kip = {"small": 2.0, "mid": 8.0, "heavy": 16.0}[category]
    return (rep_axle_kip / 18.0) ** 4


def _pair_events(
    timestamps: np.ndarray,
    signal_a: np.ndarray,
    signal_b: np.ndarray,
    sensor_gap_m: float,
) -> List[DetectedVehicle]:
    abs_a = np.abs(signal_a)
    abs_b = np.abs(signal_b)
    threshold_a = max(0.3, float(np.percentile(abs_a, 95)))
    threshold_b = max(0.3, float(np.percentile(abs_b, 95)))

    peaks_a = _find_peaks(abs_a, threshold_a)
    peaks_b = _find_peaks(abs_b, threshold_b)

    vehicles: List[DetectedVehicle] = []
    used_b = set()

    for vehicle_id, idx_a in enumerate(peaks_a, start=1):
        t_a = timestamps[idx_a]
        candidate = None
        best_gap = 999.0
        for idx_b in peaks_b:
            if idx_b in used_b:
                continue
            dt = timestamps[idx_b] - t_a
            if 0.03 <= dt <= 1.0 and dt < best_gap:
                best_gap = dt
                candidate = idx_b
        if candidate is None:
            continue

        used_b.add(candidate)
        dt = float(timestamps[candidate] - t_a)
        speed_mps = sensor_gap_m / max(dt, 1e-6)
        speed_kph = speed_mps * 3.6

        peak_val = float(abs_a[idx_a])
        local_threshold = max(threshold_a * 0.5, 0.15)
        left = idx_a
        while left > 0 and abs_a[left] > local_threshold:
            left -= 1
        right = idx_a
        while right < len(abs_a) - 1 and abs_a[right] > local_threshold:
            right += 1
        occupancy = max(float(timestamps[right] - timestamps[left]), 0.05)
        est_length = speed_mps * occupancy

        category = _category_from_estimates(est_length, peak_val)
        load_proxy = _load_proxy_from_category(category)

        vehicles.append(
            DetectedVehicle(
                vehicle_id=vehicle_id,
                timestamp_s=round(float(t_a), 3),
                speed_kph=round(float(speed_kph), 2),
                estimated_length_m=round(float(est_length), 2),
                amplitude=round(peak_val, 3),
                vehicle_type=category,
                load_proxy=round(float(load_proxy), 4),
            )
        )

    return vehicles


def _local_station_metrics(
    timestamps: np.ndarray,
    sensor_a: np.ndarray,
    sensor_b: np.ndarray,
    station_meta: Dict[str, object],
) -> Dict[str, object]:
    merged = (np.abs(sensor_a) + np.abs(sensor_b)) / 2.0
    variance = float(np.var(merged))
    rms = float(np.sqrt(np.mean(merged**2)))
    threshold = max(0.25, float(np.percentile(merged, 96)))
    peak_count = int(len(_find_peaks(merged, threshold)))

    fft = np.fft.rfft(merged - np.mean(merged))
    mags = np.abs(fft)
    high_freq_ratio = float(np.sum(mags[-max(5, len(mags) // 5) :]) / (np.sum(mags) + 1e-6))

    local_distress = min(100.0, 100.0 * (0.42 * min(rms / 1.8, 1.0) + 0.28 * min(variance / 0.9, 1.0) + 0.30 * min(high_freq_ratio / 0.33, 1.0)))
    pothole_index = min(100.0, local_distress * 0.82 + peak_count * 0.5)

    return {
        "station_id": station_meta["station_id"],
        "label": station_meta["label"],
        "lat": station_meta["lat"],
        "lon": station_meta["lon"],
        "milepost": station_meta["milepost"],
        "rms": round(rms, 3),
        "variance": round(variance, 3),
        "peak_count": peak_count,
        "high_frequency_ratio": round(high_freq_ratio, 3),
        "local_health": round(max(0.0, 100.0 - local_distress), 1),
        "local_pothole_index": round(min(100.0, pothole_index), 1),
    }


def analyze_sensor_dataset(dataset: SensorDataset, sensor_gap_m: float) -> TrafficMetrics:
    timestamps = np.array(dataset.timestamps, dtype=float)
    sensor_ids = list(dataset.sensors.keys())
    sensor_catalog = sorted(sensor_ids)

    if len(sensor_catalog) < 2:
        raise ValueError("At least two sensors are required for speed estimation.")

    primary_a = np.array(dataset.sensors[sensor_catalog[0]], dtype=float)
    primary_b = np.array(dataset.sensors[sensor_catalog[1]], dtype=float)
    vehicles = _pair_events(timestamps, primary_a, primary_b, sensor_gap_m)

    counts_by_type = {
        "small": sum(1 for item in vehicles if item.vehicle_type == "small"),
        "mid": sum(1 for item in vehicles if item.vehicle_type == "mid"),
        "heavy": sum(1 for item in vehicles if item.vehicle_type == "heavy"),
    }

    observed_minutes = max(float(timestamps[-1] - timestamps[0]) / 60.0, 1e-6)
    peak_flow_vph = float(len(vehicles) / observed_minutes * 60.0)
    avg_speed = float(np.mean([item.speed_kph for item in vehicles])) if vehicles else 0.0
    avg_length = float(np.mean([item.estimated_length_m for item in vehicles])) if vehicles else 0.0
    total_load = float(np.sum([item.load_proxy for item in vehicles]))
    daily_esal_like = total_load * (1440.0 / observed_minutes)

    station_layout = dataset.meta.get("station_layout", [])
    station_metrics = []
    for station in station_layout:
        station_id = station["station_id"]
        a_id = f"{station_id}_A"
        b_id = f"{station_id}_B"
        if a_id in dataset.sensors and b_id in dataset.sensors:
            station_metrics.append(
                _local_station_metrics(
                    timestamps,
                    np.array(dataset.sensors[a_id], dtype=float),
                    np.array(dataset.sensors[b_id], dtype=float),
                    station,
                )
            )

    stride = max(1, len(timestamps) // 450)
    waveform_preview = []
    preview_sensors = sensor_catalog[: min(4, len(sensor_catalog))]
    for i in range(0, len(timestamps), stride):
        row = {"timestamp_s": round(float(timestamps[i]), 3)}
        for sensor_id in preview_sensors:
            row[sensor_id] = round(float(dataset.sensors[sensor_id][i]), 4)
        waveform_preview.append(row)

    return TrafficMetrics(
        vehicle_count=len(vehicles),
        counts_by_type=counts_by_type,
        avg_speed_kph=round(avg_speed, 2),
        avg_length_m=round(avg_length, 2),
        peak_flow_veh_per_hour=round(peak_flow_vph, 2),
        observed_window_minutes=round(observed_minutes, 2),
        daily_esal_like=round(daily_esal_like, 3),
        vehicles=vehicles[:150],
        waveform_preview=waveform_preview,
        station_metrics=station_metrics,
        sensor_catalog=sensor_catalog,
    )
