# AsphaltAlive

## Stack

### Backend
- Python 3.10+
- FastAPI
- NumPy
- Pandas
- Meteostat
- Requests

### Frontend
- React + Vite
- Recharts
- React Leaflet / Leaflet

---

## Core engineering logic

### 1. Paired-sensor traffic inference
Each station has two sensors separated by a known gap.

If a vehicle reaches sensor A at time `t_A` and sensor B at time `t_B`, then:

```text
speed = sensor_gap / (t_B - t_A)
```

The waveform width around sensor A gives an **occupancy time**, which is used to estimate a vehicle-length proxy:

```text
vehicle_length ≈ speed × occupancy_time
```

This allows the dashboard to infer:
- vehicle count
- vehicle speed
- approximate vehicle size
- class: small / mid / heavy

### 2. Loading proxy
A simplified **ESAL-like** relative loading proxy is used. It is not intended for final pavement design. It is used to create a realistic hackathon-scale condition score.

### 3. Weather retrieval
The dashboard uses the midpoint of the selected segment to:
- look up nearby station metadata when available
- fetch hourly weather online for the chosen date
- fall back cleanly to manual weather mode or disabled mode if online weather is unavailable
- summarize:
  - average temperature
  - precipitation
  - average humidity
  - wet-hours, freeze-thaw flag, and heat flag

### 4. Condition score
The road condition is computed from four groups of signals:
- traffic stress
- weather stress
- age / maintenance stress
- local distress from waveform behavior

This produces:
- health score
- damage score
- fatigue score
- pothole risk
- hotspot stations

---

## Quick start

## 1) Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

The API will be available at:

```text
http://localhost:8000
```

Swagger docs:

```text
http://localhost:8000/docs
```

---

## 2) Frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```


## API summary

### `GET /api/health`
Returns backend status.

### `POST /api/context/resolve`
Resolves:
- road segment summary
- midpoint
- station layout
- nearest weather context

Example:
```json
{
  "start_lat": 32.3199,
  "start_lon": -106.7637,
  "end_lat": 32.3340,
  "end_lon": -106.7000,
  "collection_datetime": "2026-04-10T09:00:00"
}
```

### `POST /api/mock-sensor/generate`
Generates synthetic multi-station, paired-sensor waveform data and returns both:
- JSON dataset for the dashboard
- downloadable CSV text

### `POST /api/analysis/run`
Runs the end-to-end pipeline:
- segment context
- weather lookup
- traffic inference from sensor waveform
- road-condition analysis
- hotspot identification
- maintenance recommendation

---

## CSV format

The dashboard accepts a **wide sensor CSV** like this:

```csv
timestamp_s,MP0_A,MP0_B,MP1_A,MP1_B
0.0000,0.0123,-0.0041,0.0032,0.0011
0.0400,0.0131,-0.0030,0.0038,0.0005
...
```

Requirements:
- first column must be `timestamp_s`
- all remaining columns are numeric sensor channels
- recommended naming:
  - `MP0_A`, `MP0_B`, `MP1_A`, `MP1_B`, ...

You can use the built-in **Generate demo sensor CSV** button to create a valid example.

---

## Sample files

### Demo sensor CSV
`sample_data/asphaltalive_demo_sensor_data.csv`

Use this directly in the upload flow.

### Government data example
`sample_data/government_context_example.json`

Example:
```json
{
  "road_age_years": 8,
  "last_maintained_date": "2023-07-01"
}
```

---

## How the synthetic sensor data is created

The backend creates a traffic stream of:
- small vehicles
- mid-size vehicles
- heavy vehicles

For each vehicle it assigns:
- entry time
- speed
- representative length
- representative axle-load class
- response amplitude

Then for each station:
- a waveform pulse is added to sensor A
- a delayed version is added to sensor B
- local roughness and noise are added
- a spatial distress profile creates variation along the segment

This gives realistic enough waveform behavior for:
- signal preview
- vehicle detection
- speed estimation
- local hotspot identification

---

## How to run a typical demo

1. Start backend and frontend.
2. Open the dashboard.
3. On **Segment Setup**:
   - keep default coordinates or use current location
   - click **Generate demo sensor CSV**
4. Click **Resolve weather context**
5. Move to **Data Check**
   - confirm the map and weather station
   - keep or edit road age and last-maintained date
6. Click **Run AsphaltAlive analysis**
7. Go through:
   - **Traffic Analytics**
   - **Weather & Context**
   - **Road Condition**

This gives a complete hackathon story from input to actionable output.

---

## Important interpretation note

This repository is a **prototype decision-support tool**. The condition metrics are **engineering-inspired heuristic indices** and are **not** a replacement for a DOT pavement-management system, instrumented field calibration campaign, or formal pavement design / rehabilitation analysis.

That is okay for the hackathon:
- it is credible,
- it is computationally interesting,
- and it demonstrates a complete software product.

---

## Future extensions

Good next steps if you want to make it even stronger:
- connect the CSV ingestion to a cloud bucket or message queue
- add user login + project saving
- add segment history and trend plots across multiple dates
- integrate DOT-specific asset databases where APIs exist
- add a true road-snapped route instead of a straight start-end segment line
- add camera / mobile input for surface images
- add a maintenance-cost model by agency or road type

---

## References and assumptions

See:
- `docs/MODEL_ASSUMPTIONS.md`
- `docs/ARCHITECTURE.md`

Those files explain the modeling assumptions and why the formulas are reasonable for a hackathon prototype.
