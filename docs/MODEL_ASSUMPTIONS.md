# Model Assumptions and Engineering References

This document explains the core assumptions used in AsphaltAlive.

The formulas here are intentionally **simplified and transparent**. They are meant to make the prototype credible and explainable during a hackathon, not to replace a calibrated pavement-management workflow.

---

## 1. Traffic from paired sensors

Each station has two sensors with a known gap `d`.

If a vehicle reaches the two sensors at times `t_A` and `t_B`, then the estimated speed is:

```text
v = d / (t_B - t_A)
```

This is a standard time-of-flight concept.

A vehicle’s apparent length is estimated from occupancy time `T_occ`:

```text
L ≈ v × T_occ
```

That estimated length is combined with waveform amplitude to classify vehicles:

- **small** → passenger car scale
- **mid** → bus / RV / light commercial scale
- **heavy** → large truck / semi scale

---

## 2. Simplified loading proxy

The dashboard uses a simplified **ESAL-like** load proxy based on representative category axle loads.

Representative axle loads used in the prototype:

- small: 2 kip
- mid: 8 kip
- heavy: 16 kip

Relative damage proxy:

```text
load_proxy = (W / 18)^4
```

where `W` is the representative axle load in kip.

This follows the classical **fourth-power-law** intuition used as a rule-of-thumb for flexible-pavement load damage relationships.

Important:
- this is a **relative scoring proxy**
- it is **not** a final design ESAL calculation
- it is rescaled for dashboard stability

---

## 3. Weather stress

Weather stress is based on:
- precipitation
- humidity
- temperature extremes
- freeze-thaw flag
- heat flag

This is motivated by the fact that moisture and environmental exposure materially affect pavement performance and can accelerate local distress, roughness growth, and pothole formation.

The prototype combines these terms as a weighted index rather than a formal mechanistic-empirical model.

---

## 4. Age and maintenance stress

The dashboard uses:
- road age in years
- years since last maintenance

These are entered manually in the UI because there is no generic national API that consistently exposes those values for all road segments.

---

## 5. Local distress and pothole hotspot logic

For each station, the waveform is summarized using:
- RMS level
- variance
- peak count
- high-frequency energy ratio

A local pothole index is then computed from those distress-sensitive waveform features.

Interpretation:
- higher impulsiveness
- more energetic peaks
- larger high-frequency content

These are used as a **local failure / hotspot proxy**, not as a direct pothole detector from field-calibrated ground truth.

---

## 6. Segment condition score

The final segment score combines:

```text
damage_score =
    0.42 × traffic_stress
  + 0.20 × weather_stress
  + 0.20 × age_stress
  + 0.18 × local_distress
```

The health score is then:

```text
health_score = 100 - damage_score
```

The state label is assigned from threshold bands:
- Healthy
- Fatigue
- Crack Initiation
- Crack Growth
- Pothole Risk

This thresholding is used for interpretability during the demo.

---

## 7. Why these assumptions are reasonable

These choices are reasonable for a hackathon because they:
- reflect real engineering ideas
- are simple enough to explain to judges
- are strong enough to demonstrate nontrivial coding work
- avoid pretending to be a fully calibrated DOT pavement model

---

## References

### Weather and station retrieval
- Meteostat Python docs:
  - https://dev.meteostat.net/python/api
  - https://dev.meteostat.net/python/api/meteostat.stations.nearby
  - https://dev.meteostat.net/python/api/meteostat.hourly

### Reverse geocoding / road labeling
- Nominatim reverse geocoding:
  - https://nominatim.org/release-docs/latest/api/Reverse/
- Nominatim usage policy:
  - https://operations.osmfoundation.org/policies/nominatim/

### Pavement loading concept
- Pavement Interactive, Equivalent Single Axle Load:
  - https://pavementinteractive.org/reference-desk/design/design-parameters/equivalent-single-axle-load/

### Environmental effects on pavements
- FHWA TechBrief:
  - Impact of Environmental Factors on Pavement Performance in the Absence of Heavy Loads
  - https://www.fhwa.dot.gov/publications/research/infrastructure/pavements/ltpp/16078/index.cfm

- FHWA Geotechnical Aspects of Pavements:
  - https://www.fhwa.dot.gov/engineering/geotech/pubs/05037/03a.cfm
