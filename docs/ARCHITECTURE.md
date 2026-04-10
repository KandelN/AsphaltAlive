# Architecture

## Overview

AsphaltAlive is organized as a thin full-stack application with a clean split between:

- **frontend presentation + workflow**
- **backend data generation, processing, and scoring**

## Frontend responsibilities
- collect user inputs
- upload or generate sensor CSV
- show map and workflow screens
- preview waveform data
- call backend APIs
- visualize traffic, weather, and condition outputs

## Backend responsibilities
- resolve road segment geometry
- find weather context
- generate synthetic paired-sensor waveforms
- analyze waveform peaks
- estimate traffic metrics
- compute segment-level and station-level condition indicators

## Main backend services

### `segment.py`
- haversine segment length
- station layout every ~1 mile
- reverse lookup of road label using Nominatim

### `weather.py`
- nearest weather station lookup
- weather retrieval from Meteostat
- compact weather summary for the collection date

### `sensor_simulator.py`
- synthetic vehicle stream generation
- paired-sensor waveform construction
- local distress profile along the segment
- CSV generation for demo use

### `sensor_analysis.py`
- waveform peak detection
- sensor A / sensor B event pairing
- speed estimation from time lag
- vehicle length proxy from occupancy width
- class assignment
- local distress / pothole hotspot metrics per station

### `pavement_analysis.py`
- combines:
  - traffic stress
  - weather stress
  - age / maintenance stress
  - local distress
- returns:
  - health score
  - damage score
  - fatigue score
  - pothole risk
  - maintenance recommendation

## Why this architecture is good for a hackathon
- easy to demo
- enough coding depth
- easy to explain
- enough engineering credibility without overbuilding infrastructure
- can be extended later into a streaming or cloud system

## Suggested production-scale extension
If you later want a stronger “real deployment” story, the architecture can become:

```text
edge sensors -> message broker / bucket -> backend ingestion API -> database / object store
-> analytics workers -> dashboard API -> frontend
```

For the hackathon, the current repository intentionally keeps that part conceptual and focuses on the part that judges can see and test directly.
