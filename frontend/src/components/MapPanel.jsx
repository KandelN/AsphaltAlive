import { CircleMarker, MapContainer, Polyline, TileLayer, Tooltip } from 'react-leaflet';

export default function MapPanel({ start, end, stations = [], hotspots = [] }) {
  const center = [(start.lat + end.lat) / 2, (start.lon + end.lon) / 2];
  const hotspotSet = new Set((hotspots || []).map((item) => item.station_id));

  return (
    <section className="panel map-panel">
      <div className="panel-header">
        <h2>Road segment map</h2>
        <p>Start-end segment, generated sensor stations, and hotspot candidates along the corridor.</p>
      </div>
      <div className="map-wrap">
        <MapContainer center={center} zoom={12} scrollWheelZoom={false} style={{ height: '100%', width: '100%' }}>
          <TileLayer
            attribution='&copy; OpenStreetMap contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />

          <CircleMarker
            center={[start.lat, start.lon]}
            radius={8}
            pathOptions={{ color: '#16a34a', fillColor: '#16a34a', fillOpacity: 0.85 }}
          >
            <Tooltip>
              <strong>Start</strong>
              <div>{start.lat.toFixed(5)}, {start.lon.toFixed(5)}</div>
            </Tooltip>
          </CircleMarker>

          <CircleMarker
            center={[end.lat, end.lon]}
            radius={8}
            pathOptions={{ color: '#dc2626', fillColor: '#dc2626', fillOpacity: 0.85 }}
          >
            <Tooltip>
              <strong>End</strong>
              <div>{end.lat.toFixed(5)}, {end.lon.toFixed(5)}</div>
            </Tooltip>
          </CircleMarker>

          <Polyline positions={[[start.lat, start.lon], [end.lat, end.lon]]} pathOptions={{ color: '#1d4ed8', weight: 5 }} />

          {stations.map((station) => (
            <CircleMarker
              key={station.station_id}
              center={[station.lat, station.lon]}
              radius={hotspotSet.has(station.station_id) ? 10 : 7}
              pathOptions={{
                color: hotspotSet.has(station.station_id) ? '#dc2626' : '#0f766e',
                fillColor: hotspotSet.has(station.station_id) ? '#dc2626' : '#0f766e',
                fillOpacity: 0.8,
              }}
            >
              <Tooltip>
                <strong>{station.station_id}</strong>
                <div>{station.label}</div>
              </Tooltip>
            </CircleMarker>
          ))}
        </MapContainer>
      </div>
    </section>
  );
}
