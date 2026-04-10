# AsphaltAlive

**AsphaltAlive** is a hackathon-ready web dashboard for analyzing road-segment condition from three input streams:

1. **Road-sensor waveform data**
   - paired sensors per station
   - vehicle count, speed, approximate length, and class inferred from the waveform
   - local distress and pothole hotspot indicators estimated from vibration signatures

2. **Weather and meteorological context**
   - nearest weather station found automatically from the selected segment location
   - temperature, precipitation, and humidity pulled online
   - weather conditions summarized for the data-collection date

3. **Government / maintenance context**
   - road segment age
   - last maintained date
   - entered manually in the dashboard when no general online source is available

The project is designed for a coding-first hackathon: it has a **real full-stack workflow**, **synthetic data generation**, **signal processing**, **location-based weather retrieval**, and a **multi-screen dashboard** that tells a coherent story from raw inputs to maintenance recommendation.

> Note: the repo now includes an **interactive map-based point picker** for selecting the segment. It uses Leaflet/OpenStreetMap by default so the repository runs without a paid key. If you want a true Google Maps base layer later, you can swap the picker component to Google Maps with your own API key.

---

## What the dashboard does

### Screen 1 – Segment Setup
- choose a road segment using an interactive map picker for start/end points
- optionally use the browser’s current location, then refine the points on the map
- latitude/longitude fields remain available as a fallback manual entry mode
- upload a sensor CSV **or** generate a synthetic sensor CSV
- choose collection date, traffic mix, speed, and sensor settings for synthetic data generation

### Screen 2 – Data Check
- preview the selected road segment on a map
- automatically resolve nearest weather station
- preview sensor waveform data
- enter road age and last-maintained date

### Screen 3 – Traffic Analytics
- detect vehicle passages from waveform peaks
- estimate speed from the time lag between the two sensors at a station
- estimate vehicle length from occupancy time
- classify vehicles into **small**, **mid**, and **heavy**
- compute a simplified ESAL-like loading proxy

### Screen 4 – Weather & Context
- show temperature, precipitation, and humidity near the selected date
- show station-level local distress along the segment
- display road age / maintenance context

### Screen 5 – Road Condition
- compute health score
- compute damage score
- estimate fatigue scenario
- estimate pothole risk
- flag local hotspot stations
- recommend a maintenance action

---

## Repository structure

```text
asphaltalive/
├── backend/
│   ├── app/
│   │   ├── services/
│   │   │   ├── pavement_analysis.py
│   │   │   ├── segment.py
│   │   │   ├── sensor_analysis.py
│   │   │   ├── sensor_simulator.py
│   │   │   └── weather.py
│   │   ├── main.py
│   │   └── schemas.py
│   ├── requirements.txt
│   └── tests/
├── docs/
│   ├── ARCHITECTURE.md
│   └── MODEL_ASSUMPTIONS.md
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── MapPanel.jsx
│   │   │   ├── MetricCard.jsx
│   │   │   ├── PreviewTable.jsx
│   │   │   └── TopBar.jsx
│   │   ├── App.jsx
│   │   ├── api.js
│   │   ├── main.jsx
│   │   └── styles.css
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── sample_data/
│   ├── asphaltalive_demo_sensor_data.csv
│   └── government_context_example.json
└── README.md
```

---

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

The dashboard will run at:

```text
http://localhost:5173
```


The frontend now defaults to calling relative `/api` routes. In normal local development, Vite proxies those routes to `http://127.0.0.1:8000`, so the setup is simpler and the dashboard buttons work without extra environment variables.

If you want to override that behavior, set:

```bash
VITE_API_BASE_URL=http://localhost:8000
```

---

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
