import { useMemo, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import MapPanel from './components/MapPanel';
import MetricCard from './components/MetricCard';
import PreviewTable from './components/PreviewTable';
import SegmentPickerMap from './components/SegmentPickerMap';
import TopBar from './components/TopBar';
import { generateDemoDataset, resolveContext, runAnalysis } from './api';

const tabs = [
  { id: 'setup', label: 'Segment Setup' },
  { id: 'confirm', label: 'Data Check' },
  { id: 'traffic', label: 'Traffic Analytics' },
  { id: 'weather', label: 'Weather & Context' },
  { id: 'analysis', label: 'Road Condition' },
];

const defaultForm = {
  start_lat: 32.3199,
  start_lon: -106.7637,
  end_lat: 32.334,
  end_lon: -106.7,
  collection_datetime: '2026-04-10T09:00:00',
  duration_seconds: 120,
  sampling_hz: 25,
  sensor_gap_m: 3,
  small_per_min: 8,
  mid_per_min: 2.5,
  heavy_per_min: 1.5,
  avg_speed_kph: 72,
  seed: 7,
  road_age_years: 8,
  last_maintained_date: '2023-07-01',
  weather_mode: 'auto',
  manual_avg_temp_c: 24,
  manual_precipitation_mm: 0,
  manual_avg_humidity_pct: 40,
};

const pieColors = ['#1d4ed8', '#0f766e', '#dc2626'];

function parseNumericCsv(text) {
  const lines = text.split(/\r?\n/).filter(Boolean);
  if (lines.length < 2) {
    throw new Error('CSV file is empty or invalid.');
  }
  const headers = lines[0].split(',').map((item) => item.trim());
  if (headers[0] !== 'timestamp_s') {
    throw new Error('CSV must start with a timestamp_s column.');
  }

  const timestamps = [];
  const sensors = Object.fromEntries(headers.slice(1).map((header) => [header, []]));

  for (const line of lines.slice(1)) {
    const cells = line.split(',');
    if (cells.length !== headers.length) continue;
    timestamps.push(Number(cells[0]));
    headers.slice(1).forEach((header, idx) => {
      sensors[header].push(Number(cells[idx + 1]));
    });
  }

  const previewRows = timestamps.slice(0, 12).map((timestamp, idx) => {
    const row = { timestamp_s: Number(timestamp.toFixed(4)) };
    headers.slice(1, 7).forEach((header) => {
      row[header] = Number((sensors[header]?.[idx] ?? 0).toFixed(4));
    });
    return row;
  });

  return {
    meta: {
      duration_seconds: timestamps[timestamps.length - 1] || 0,
      sampling_hz: null,
      sensor_gap_m: null,
      sensor_ids: headers.slice(1),
    },
    timestamps,
    sensors,
    preview_rows: previewRows,
    csv_filename: 'uploaded_sensor_data.csv',
  };
}

function downloadText(filename, text) {
  const blob = new Blob([text], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.setAttribute('download', filename);
  link.click();
  URL.revokeObjectURL(url);
}

function makeWeatherPayload(form) {
  return {
    weather_mode: form.weather_mode,
    manual_weather:
      form.weather_mode === 'manual'
        ? {
            avg_temp_c: form.manual_avg_temp_c === '' ? null : Number(form.manual_avg_temp_c),
            precipitation_mm: form.manual_precipitation_mm === '' ? null : Number(form.manual_precipitation_mm),
            avg_humidity_pct: form.manual_avg_humidity_pct === '' ? null : Number(form.manual_avg_humidity_pct),
          }
        : null,
  };
}

function WeatherModeBlock({ form, setField }) {
  return (
    <section className="panel compact-panel">
      <div className="panel-header">
        <h2>Weather mode</h2>
        <p>Use online weather automatically, switch to manual entry, or disable weather if online data is unavailable.</p>
      </div>

      <div className="weather-mode-row">
        <label className="mode-option">
          <input
            type="radio"
            checked={form.weather_mode === 'auto'}
            onChange={() => setField('weather_mode', 'auto')}
          />
          <span>Auto online</span>
        </label>
        <label className="mode-option">
          <input
            type="radio"
            checked={form.weather_mode === 'manual'}
            onChange={() => setField('weather_mode', 'manual')}
          />
          <span>Manual</span>
        </label>
        <label className="mode-option">
          <input
            type="radio"
            checked={form.weather_mode === 'disabled'}
            onChange={() => setField('weather_mode', 'disabled')}
          />
          <span>Disabled</span>
        </label>
      </div>

      {form.weather_mode === 'manual' ? (
        <div className="form-grid compact-grid">
          <label>
            <span>Manual avg temp (°C)</span>
            <input type="number" step="0.1" value={form.manual_avg_temp_c} onChange={(e) => setField('manual_avg_temp_c', e.target.value)} />
          </label>
          <label>
            <span>Manual precipitation (mm)</span>
            <input type="number" step="0.1" value={form.manual_precipitation_mm} onChange={(e) => setField('manual_precipitation_mm', e.target.value)} />
          </label>
          <label>
            <span>Manual avg humidity (%)</span>
            <input type="number" step="0.1" value={form.manual_avg_humidity_pct} onChange={(e) => setField('manual_avg_humidity_pct', e.target.value)} />
          </label>
        </div>
      ) : null}
    </section>
  );
}

export default function App() {
  const [activeTab, setActiveTab] = useState('setup');
  const [form, setForm] = useState(defaultForm);
  const [context, setContext] = useState(null);
  const [dataset, setDataset] = useState(null);
  const [truth, setTruth] = useState(null);
  const [analysis, setAnalysis] = useState(null);
  const [selectedSensor, setSelectedSensor] = useState('');
  const [status, setStatus] = useState('');
  const [error, setError] = useState('');
  const [pickPointTarget, setPickPointTarget] = useState('start');

  const setField = (name, value) => setForm((prev) => ({ ...prev, [name]: value }));

  const handleMapPick = ({ lat, lng }) => {
    if (pickPointTarget === 'start') {
      setForm((prev) => ({
        ...prev,
        start_lat: Number(lat.toFixed(6)),
        start_lon: Number(lng.toFixed(6)),
      }));
      setPickPointTarget('end');
      return;
    }
    setForm((prev) => ({
      ...prev,
      end_lat: Number(lat.toFixed(6)),
      end_lon: Number(lng.toFixed(6)),
    }));
  };

  const useBrowserLocation = () => {
    if (!navigator.geolocation) {
      setError('Geolocation is not available in this browser.');
      return;
    }
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        setForm((prev) => ({
          ...prev,
          start_lat: Number(coords.latitude.toFixed(6)),
          start_lon: Number(coords.longitude.toFixed(6)),
          end_lat: Number((coords.latitude + 0.015).toFixed(6)),
          end_lon: Number((coords.longitude + 0.015).toFixed(6)),
        }));
        setStatus('Current location loaded. Now click the map to refine the segment if needed.');
        setError('');
      },
      () => setError('Unable to read your current location.'),
      { enableHighAccuracy: true }
    );
  };

  const handleGenerateDemo = async () => {
    setStatus('Generating synthetic road-sensor waveform data...');
    setError('');
    try {
      const response = await generateDemoDataset({
        start_lat: Number(form.start_lat),
        start_lon: Number(form.start_lon),
        end_lat: Number(form.end_lat),
        end_lon: Number(form.end_lon),
        collection_datetime: form.collection_datetime,
        duration_seconds: Number(form.duration_seconds),
        sampling_hz: Number(form.sampling_hz),
        sensor_gap_m: Number(form.sensor_gap_m),
        small_per_min: Number(form.small_per_min),
        mid_per_min: Number(form.mid_per_min),
        heavy_per_min: Number(form.heavy_per_min),
        avg_speed_kph: Number(form.avg_speed_kph),
        seed: Number(form.seed),
      });
      setDataset(response.dataset);
      setSelectedSensor(response.dataset.meta.sensor_ids[0]);
      setTruth(response.truth);
      setStatus('Synthetic dataset created.');
      setContext((prev) => ({ ...(prev || {}), segment: response.segment }));
      setActiveTab('confirm');
    } catch (err) {
      setError(err.message || 'Unable to generate synthetic data.');
    }
  };

  const handleContextResolve = async () => {
    setStatus('Resolving road segment and weather context...');
    setError('');
    try {
      const payload = await resolveContext({
        start_lat: Number(form.start_lat),
        start_lon: Number(form.start_lon),
        end_lat: Number(form.end_lat),
        end_lon: Number(form.end_lon),
        collection_datetime: form.collection_datetime,
        ...makeWeatherPayload(form),
      });
      setContext(payload);
      setStatus(
        payload.weather?.available
          ? 'Segment and weather context loaded.'
          : payload.weather?.message || 'Segment loaded, but weather was unavailable.'
      );
      setActiveTab('confirm');
    } catch (err) {
      setError(err.message || 'Unable to resolve weather and road context.');
    }
  };

  const handleRunAnalysis = async () => {
    if (!dataset) {
      setError('Load or generate a sensor dataset first.');
      return;
    }
    setStatus('Analyzing traffic from waveforms and computing road-condition metrics...');
    setError('');
    try {
      const payload = await runAnalysis({
        start_lat: Number(form.start_lat),
        start_lon: Number(form.start_lon),
        end_lat: Number(form.end_lat),
        end_lon: Number(form.end_lon),
        collection_datetime: form.collection_datetime,
        sensor_gap_m: Number(form.sensor_gap_m),
        road_age_years: form.road_age_years === '' ? null : Number(form.road_age_years),
        last_maintained_date: form.last_maintained_date || null,
        dataset,
        ...makeWeatherPayload(form),
      });
      setAnalysis(payload);
      setContext({ segment: payload.segment, weather: payload.weather });
      setStatus(
        payload.weather?.available
          ? 'AsphaltAlive analysis complete.'
          : `Analysis complete. ${payload.weather?.message || 'Weather input was not available.'}`
      );
      setActiveTab('analysis');
    } catch (err) {
      setError(err.message || 'Analysis failed.');
    }
  };

  const handleCsvUpload = async (event) => {
    const [file] = event.target.files || [];
    if (!file) return;
    setStatus(`Reading ${file.name}...`);
    setError('');
    try {
      const text = await file.text();
      const parsed = parseNumericCsv(text);
      parsed.csv_filename = file.name;
      parsed.meta.sensor_gap_m = Number(form.sensor_gap_m);
      setDataset(parsed);
      setSelectedSensor(parsed.meta.sensor_ids[0] || '');
      setStatus('CSV uploaded and parsed. Continue to context resolution and analysis.');
      setActiveTab('confirm');
    } catch (err) {
      setError(err.message || 'Unable to read the uploaded CSV.');
    }
  };

  const waveformData = useMemo(() => {
    if (!dataset || !selectedSensor) return [];
    const signal = dataset.sensors[selectedSensor] || [];
    const timestamps = dataset.timestamps || [];
    const stride = Math.max(1, Math.floor(timestamps.length / 500));
    return timestamps.filter((_, idx) => idx % stride === 0).map((timestamp, idx) => ({
      timestamp_s: Number(timestamp.toFixed(3)),
      value: Number((signal[idx * stride] ?? 0).toFixed(4)),
    }));
  }, [dataset, selectedSensor]);

  const trafficPie = useMemo(() => {
    if (!analysis?.traffic) return [];
    return Object.entries(analysis.traffic.counts_by_type).map(([name, value]) => ({ name, value }));
  }, [analysis]);

  const currentSegment = analysis?.segment || context?.segment;
  const currentWeather = analysis?.weather || context?.weather;

  return (
    <div className="app-shell">
      <TopBar tabs={tabs} activeTab={activeTab} onChange={setActiveTab} />

      {(status || error) && <div className={error ? 'banner error' : 'banner'}>{error || status}</div>}

      {activeTab === 'setup' && (
        <div className="page-grid wide">
          <div className="stack">
            <section className="panel form-panel">
              <div className="panel-header">
                <h2>1. Choose road segment and sensor source</h2>
                <p>Use the interactive map to choose the road segment, then upload a CSV or generate a demo dataset.</p>
              </div>

              <div className="button-row">
                <button className="secondary-button" onClick={useBrowserLocation}>Use current location</button>
                <button className={pickPointTarget === 'start' ? 'primary-button' : 'secondary-button'} onClick={() => setPickPointTarget('start')}>Pick start point</button>
                <button className={pickPointTarget === 'end' ? 'primary-button' : 'secondary-button'} onClick={() => setPickPointTarget('end')}>Pick end point</button>
              </div>

              <div className="form-grid">
                <label>
                  <span>Start latitude</span>
                  <input type="number" step="0.000001" value={form.start_lat} onChange={(e) => setField('start_lat', e.target.value)} />
                </label>
                <label>
                  <span>Start longitude</span>
                  <input type="number" step="0.000001" value={form.start_lon} onChange={(e) => setField('start_lon', e.target.value)} />
                </label>
                <label>
                  <span>End latitude</span>
                  <input type="number" step="0.000001" value={form.end_lat} onChange={(e) => setField('end_lat', e.target.value)} />
                </label>
                <label>
                  <span>End longitude</span>
                  <input type="number" step="0.000001" value={form.end_lon} onChange={(e) => setField('end_lon', e.target.value)} />
                </label>
                <label>
                  <span>Collection datetime</span>
                  <input type="datetime-local" value={form.collection_datetime} onChange={(e) => setField('collection_datetime', e.target.value)} />
                </label>
                <label>
                  <span>Sensor gap (m)</span>
                  <input type="number" step="0.1" value={form.sensor_gap_m} onChange={(e) => setField('sensor_gap_m', e.target.value)} />
                </label>
                <label>
                  <span>Duration (s)</span>
                  <input type="number" value={form.duration_seconds} onChange={(e) => setField('duration_seconds', e.target.value)} />
                </label>
                <label>
                  <span>Sampling (Hz)</span>
                  <input type="number" value={form.sampling_hz} onChange={(e) => setField('sampling_hz', e.target.value)} />
                </label>
                <label>
                  <span>Small vehicles / min</span>
                  <input type="number" step="0.1" value={form.small_per_min} onChange={(e) => setField('small_per_min', e.target.value)} />
                </label>
                <label>
                  <span>Mid vehicles / min</span>
                  <input type="number" step="0.1" value={form.mid_per_min} onChange={(e) => setField('mid_per_min', e.target.value)} />
                </label>
                <label>
                  <span>Heavy vehicles / min</span>
                  <input type="number" step="0.1" value={form.heavy_per_min} onChange={(e) => setField('heavy_per_min', e.target.value)} />
                </label>
                <label>
                  <span>Average speed (kph)</span>
                  <input type="number" step="0.1" value={form.avg_speed_kph} onChange={(e) => setField('avg_speed_kph', e.target.value)} />
                </label>
              </div>

              <div className="button-row">
                <button className="primary-button" onClick={handleGenerateDemo}>Generate demo sensor CSV</button>
                <button className="secondary-button" onClick={handleContextResolve}>Resolve weather context</button>
              </div>

              <div className="upload-box">
                <strong>Upload road-sensor CSV</strong>
                <p>Expected format: timestamp_s plus wide sensor columns such as MP0_A, MP0_B, MP1_A, MP1_B, ...</p>
                <input type="file" accept=".csv" onChange={handleCsvUpload} />
              </div>
            </section>

            <WeatherModeBlock form={form} setField={setField} />
          </div>

          <div className="stack">
            <SegmentPickerMap
              start={{ lat: Number(form.start_lat), lon: Number(form.start_lon) }}
              end={{ lat: Number(form.end_lat), lon: Number(form.end_lon) }}
              pickingTarget={pickPointTarget}
              onPick={handleMapPick}
            />

            <section className="panel info-panel">
              <div className="panel-header">
                <h2>What this screen sets up</h2>
                <p>The repository simulates or ingests waveform data from paired sensors placed at each mile-level station.</p>
              </div>
              <ol className="explain-list">
                <li>Two sensors per station are used to infer vehicle speed from the time lag.</li>
                <li>Pulse width and amplitude are used to estimate vehicle length and loading class.</li>
                <li>The segment midpoint is used to find online weather automatically when Auto mode is enabled.</li>
                <li>If weather fails, you can switch to Manual or Disabled mode without breaking the dashboard flow.</li>
              </ol>
              {truth ? (
                <div className="truth-box">
                  <div className="truth-title">Generated demo mix</div>
                  <div>Vehicles in synthetic truth set: {truth.vehicle_truth_count}</div>
                  <div>Small: {truth.vehicle_mix.small}</div>
                  <div>Mid: {truth.vehicle_mix.mid}</div>
                  <div>Heavy: {truth.vehicle_mix.heavy}</div>
                </div>
              ) : null}
            </section>
          </div>
        </div>
      )}

      {activeTab === 'confirm' && (
        <div className="page-grid wide">
          <div className="stack">
            <section className="panel form-panel">
              <div className="panel-header">
                <h2>2. Confirm location, weather station, and sensor data preview</h2>
                <p>Preview the segment map, nearest weather context, and waveform samples before analysis.</p>
              </div>

              <div className="form-grid compact-grid">
                <label>
                  <span>Road age (years)</span>
                  <input type="number" step="0.1" value={form.road_age_years} onChange={(e) => setField('road_age_years', e.target.value)} />
                </label>
                <label>
                  <span>Last maintained date</span>
                  <input type="date" value={form.last_maintained_date} onChange={(e) => setField('last_maintained_date', e.target.value)} />
                </label>
              </div>

              <div className="button-row">
                <button className="secondary-button" onClick={handleContextResolve}>Refresh weather + road lookup</button>
                <button className="primary-button" onClick={handleRunAnalysis}>Run AsphaltAlive analysis</button>
                {dataset?.csv_text ? (
                  <button className="secondary-button" onClick={() => downloadText(dataset.csv_filename || 'asphaltalive_sensor_data.csv', dataset.csv_text)}>
                    Download CSV
                  </button>
                ) : null}
              </div>
            </section>

            <WeatherModeBlock form={form} setField={setField} />

            {currentWeather && !currentWeather.available ? (
              <section className="panel warning-panel">
                <div className="panel-header">
                  <h2>Weather not loaded</h2>
                  <p>{currentWeather.message || 'Online weather was not available for this request.'}</p>
                </div>
                <div className="button-row">
                  <button className="secondary-button" onClick={() => setField('weather_mode', 'manual')}>Switch to manual weather</button>
                  <button className="secondary-button" onClick={() => setField('weather_mode', 'disabled')}>Disable weather input</button>
                </div>
              </section>
            ) : null}

            <section className="panel">
              <div className="panel-header">
                <h2>Sensor CSV preview</h2>
                <p>{dataset?.csv_filename || 'No file loaded yet.'}</p>
              </div>
              <PreviewTable rows={dataset?.preview_rows || []} />
            </section>

            <section className="panel">
              <div className="panel-header">
                <h2>Waveform preview</h2>
                <p>Select any sensor to inspect the raw waveform that feeds the analytics.</p>
              </div>
              <div className="sensor-select-row">
                <select value={selectedSensor} onChange={(e) => setSelectedSensor(e.target.value)}>
                  {(dataset?.meta?.sensor_ids || []).map((sensorId) => (
                    <option key={sensorId} value={sensorId}>{sensorId}</option>
                  ))}
                </select>
              </div>
              <div className="chart-box">
                <ResponsiveContainer width="100%" height={300}>
                  <LineChart data={waveformData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="timestamp_s" />
                    <YAxis />
                    <Tooltip />
                    <Line type="monotone" dataKey="value" stroke="#0f766e" dot={false} strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </section>
          </div>

          <div className="stack">
            {currentSegment ? (
              <MapPanel
                start={{ lat: Number(form.start_lat), lon: Number(form.start_lon) }}
                end={{ lat: Number(form.end_lat), lon: Number(form.end_lon) }}
                stations={currentSegment.station_layout || []}
                hotspots={analysis?.analysis?.local_hotspots || []}
              />
            ) : null}

            <section className="panel">
              <div className="panel-header">
                <h2>Resolved context</h2>
                <p>Roadway and weather context used by the dashboard.</p>
              </div>
              <div className="key-value-grid">
                <div><span>Road label</span><strong>{currentSegment?.road_label || '—'}</strong></div>
                <div><span>Segment length</span><strong>{currentSegment ? `${currentSegment.length_miles} mi` : '—'}</strong></div>
                <div><span>Weather source</span><strong>{currentWeather?.source || '—'}</strong></div>
                <div><span>Weather mode</span><strong>{form.weather_mode}</strong></div>
                <div><span>Nearest station</span><strong>{currentWeather?.station?.name || '—'}</strong></div>
                <div><span>Station distance</span><strong>{currentWeather?.station ? `${currentWeather.station.distance_km} km` : '—'}</strong></div>
                <div><span>Avg temp</span><strong>{currentWeather?.summary?.avg_temp_c ?? '—'} °C</strong></div>
                <div><span>Precipitation</span><strong>{currentWeather?.summary?.precipitation_mm ?? '—'} mm</strong></div>
                <div><span>Humidity</span><strong>{currentWeather?.summary?.avg_humidity_pct ?? '—'} %</strong></div>
                <div><span>Status</span><strong>{currentWeather?.message || 'Ready'}</strong></div>
              </div>
            </section>
          </div>
        </div>
      )}

      {activeTab === 'traffic' && (
        <div className="stack">
          <section className="metrics-grid">
            <MetricCard title="Vehicle count" value={analysis?.traffic?.vehicle_count ?? '—'} subtitle="Detected from waveform peaks" />
            <MetricCard title="Average speed" value={analysis?.traffic ? `${analysis.traffic.avg_speed_kph} kph` : '—'} subtitle="Time-lag based estimate" />
            <MetricCard title="Average length" value={analysis?.traffic ? `${analysis.traffic.avg_length_m} m` : '—'} subtitle="Occupancy-based estimate" />
            <MetricCard title="Peak flow" value={analysis?.traffic ? `${analysis.traffic.peak_flow_veh_per_hour} veh/h` : '—'} subtitle="Observed in sampled window" />
            <MetricCard title="Daily ESAL-like" value={analysis?.traffic?.daily_esal_like ?? '—'} subtitle="Relative loading proxy" />
            <MetricCard title="Observed window" value={analysis?.traffic ? `${analysis.traffic.observed_window_minutes} min` : '—'} subtitle="Sensor analysis duration" />
          </section>

          <div className="page-grid wide">
            <div className="stack">
              <section className="panel">
                <div className="panel-header">
                  <h2>Vehicle class mix</h2>
                  <p>Class distribution inferred from waveform amplitude and occupancy width.</p>
                </div>
                <div className="chart-box">
                  <ResponsiveContainer width="100%" height={320}>
                    <PieChart>
                      <Pie data={trafficPie} dataKey="value" nameKey="name" outerRadius={110} label>
                        {trafficPie.map((entry, idx) => <Cell key={entry.name} fill={pieColors[idx % pieColors.length]} />)}
                      </Pie>
                      <Tooltip />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              </section>

              <section className="panel">
                <div className="panel-header">
                  <h2>Detected vehicles</h2>
                  <p>The first set of inferred vehicle passages from the uploaded or generated waveform file.</p>
                </div>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>ID</th>
                        <th>Time (s)</th>
                        <th>Speed</th>
                        <th>Length</th>
                        <th>Type</th>
                        <th>Load proxy</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(analysis?.traffic?.vehicles || []).slice(0, 18).map((vehicle) => (
                        <tr key={vehicle.vehicle_id}>
                          <td>{vehicle.vehicle_id}</td>
                          <td>{vehicle.timestamp_s}</td>
                          <td>{vehicle.speed_kph}</td>
                          <td>{vehicle.estimated_length_m}</td>
                          <td>{vehicle.vehicle_type}</td>
                          <td>{vehicle.load_proxy}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            </div>

            <section className="panel">
              <div className="panel-header">
                <h2>Sensor waveform overview</h2>
                <p>Downsampled waveform values from the first few sensors for quick inspection.</p>
              </div>
              <div className="chart-box">
                <ResponsiveContainer width="100%" height={340}>
                  <LineChart data={analysis?.traffic?.waveform_preview || []}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="timestamp_s" />
                    <YAxis />
                    <Tooltip />
                    <Legend />
                    {(analysis?.traffic?.sensor_catalog || []).slice(0, 4).map((sensorId) => (
                      <Line key={sensorId} type="monotone" dataKey={sensorId} dot={false} strokeWidth={2} />
                    ))}
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </section>
          </div>
        </div>
      )}

      {activeTab === 'weather' && (
        <div className="stack">
          <section className="metrics-grid">
            <MetricCard title="Average temperature" value={currentWeather?.summary?.avg_temp_c != null ? `${currentWeather.summary.avg_temp_c} °C` : '—'} subtitle="Near collection date" />
            <MetricCard title="Precipitation" value={currentWeather?.summary?.precipitation_mm != null ? `${currentWeather.summary.precipitation_mm} mm` : '—'} subtitle="Accumulated over focus period" />
            <MetricCard title="Average humidity" value={currentWeather?.summary?.avg_humidity_pct != null ? `${currentWeather.summary.avg_humidity_pct} %` : '—'} subtitle="Weather context average" />
            <MetricCard title="Weather mode" value={form.weather_mode} subtitle="Auto, manual, or disabled" />
            <MetricCard title="Road age" value={analysis?.government?.road_age_years ?? form.road_age_years ?? '—'} subtitle="Manual government/context entry" />
            <MetricCard title="Years since maintenance" value={analysis?.government?.years_since_last_maintenance ?? '—'} subtitle="Derived from entered maintenance date" />
          </section>

          <div className="page-grid">
            <section className="panel">
              <div className="panel-header">
                <h2>Weather time series</h2>
                <p>Temperature, humidity, and precipitation around the selected collection date.</p>
              </div>
              {currentWeather?.series?.length ? (
                <div className="chart-box">
                  <ResponsiveContainer width="100%" height={320}>
                    <LineChart data={currentWeather.series}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="timestamp" hide />
                      <YAxis />
                      <Tooltip />
                      <Legend />
                      <Line type="monotone" dataKey="temp_c" name="Temp (°C)" dot={false} strokeWidth={2} />
                      <Line type="monotone" dataKey="humidity_pct" name="Humidity (%)" dot={false} strokeWidth={2} />
                      <Line type="monotone" dataKey="precip_mm" name="Precip (mm)" dot={false} strokeWidth={2} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="empty-state">No hourly weather series is available in the current mode.</div>
              )}
            </section>

            <section className="panel">
              <div className="panel-header">
                <h2>Station-level local distress</h2>
                <p>Each station summarizes segment-scale variation and hotspot potential.</p>
              </div>
              <div className="chart-box">
                <ResponsiveContainer width="100%" height={320}>
                  <BarChart data={analysis?.traffic?.station_metrics || []}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="station_id" />
                    <YAxis />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="local_health" name="Local health" fill="#0f766e" />
                    <Bar dataKey="local_pothole_index" name="Pothole index" fill="#dc2626" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>
          </div>
        </div>
      )}

      {activeTab === 'analysis' && (
        <div className="stack">
          <section className="metrics-grid">
            <MetricCard title="Health score" value={analysis?.analysis ? `${analysis.analysis.health_score}` : '—'} subtitle="Higher is better" />
            <MetricCard title="Damage score" value={analysis?.analysis?.damage_score ?? '—'} subtitle="Prototype segment distress index" />
            <MetricCard title="Fatigue score" value={analysis?.analysis?.fatigue_score ?? '—'} subtitle="Traffic-weighted fatigue proxy" />
            <MetricCard title="Pothole risk" value={analysis?.analysis ? `${analysis.analysis.pothole_risk}` : '—'} subtitle="Local failure risk indicator" />
            <MetricCard title="Estimated state" value={analysis?.analysis?.state ?? '—'} subtitle="Dashboard classification" />
            <MetricCard title="Recommended action" value={analysis?.analysis?.action ?? '—'} subtitle="Maintenance decision support" />
          </section>

          <div className="page-grid wide">
            <div className="stack">
              <section className="panel">
                <div className="panel-header">
                  <h2>AsphaltAlive analysis</h2>
                  <p>{analysis?.analysis?.explanation || 'Run the analysis to populate this screen.'}</p>
                </div>
                <div className="chart-box">
                  <ResponsiveContainer width="100%" height={300}>
                    <BarChart
                      data={[
                        { name: 'Traffic', value: analysis?.analysis?.traffic_stress || 0 },
                        { name: 'Weather', value: analysis?.analysis?.weather_stress || 0 },
                        { name: 'Age', value: analysis?.analysis?.age_stress || 0 },
                        { name: 'Local', value: analysis?.analysis?.local_distress || 0 },
                      ]}
                    >
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="name" />
                      <YAxis />
                      <Tooltip />
                      <Bar dataKey="value" fill="#1d4ed8" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </section>

              <section className="panel">
                <div className="panel-header">
                  <h2>Why the tool reached this condition</h2>
                  <p>Main contributing factors behind the health score and hotspot flagging.</p>
                </div>
                <ul className="factor-list">
                  {(analysis?.analysis?.contributing_factors || []).map((factor) => <li key={factor}>{factor}</li>)}
                </ul>
              </section>
            </div>

            <div className="stack">
              {currentSegment ? (
                <MapPanel
                  start={{ lat: Number(form.start_lat), lon: Number(form.start_lon) }}
                  end={{ lat: Number(form.end_lat), lon: Number(form.end_lon) }}
                  stations={currentSegment.station_layout || []}
                  hotspots={analysis?.analysis?.local_hotspots || []}
                />
              ) : null}

              <section className="panel">
                <div className="panel-header">
                  <h2>Hotspot candidates</h2>
                  <p>Stations with the highest local pothole index from impulsive vibration signatures.</p>
                </div>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Station</th>
                        <th>Milepost</th>
                        <th>Local health</th>
                        <th>Pothole index</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(analysis?.analysis?.local_hotspots || []).map((item) => (
                        <tr key={item.station_id}>
                          <td>{item.station_id}</td>
                          <td>{item.milepost}</td>
                          <td>{item.local_health}</td>
                          <td>{item.local_pothole_index}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
