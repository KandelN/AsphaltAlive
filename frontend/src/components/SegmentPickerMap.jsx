import { CircleMarker, MapContainer, Polyline, TileLayer, Tooltip, useMapEvents } from 'react-leaflet';

function ClickHandler({ onPick }) {
  useMapEvents({
    click(event) {
      onPick(event.latlng);
    },
  });
  return null;
}

export default function SegmentPickerMap({
  start,
  end,
  pickingTarget,
  onPick,
}) {
  const center = start?.lat && start?.lon
    ? [start.lat, start.lon]
    : [32.3199, -106.7637];

  return (
    <section className="panel map-panel picker-panel">
      <div className="panel-header">
        <h2>Choose start and end points on the map</h2>
        <p>
          Click the map to set the <strong>{pickingTarget}</strong> point. This is the map-based selector for the road segment.
        </p>
      </div>
      <div className="picker-instructions">
        <span className={pickingTarget === 'start' ? 'picker-chip active' : 'picker-chip'}>Picking start</span>
        <span className={pickingTarget === 'end' ? 'picker-chip active' : 'picker-chip'}>Picking end</span>
      </div>
      <div className="map-wrap large">
        <MapContainer center={center} zoom={11} scrollWheelZoom style={{ height: '100%', width: '100%' }}>
          <TileLayer
            attribution='&copy; OpenStreetMap contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          <ClickHandler onPick={onPick} />

          {start ? (
            <CircleMarker
              center={[start.lat, start.lon]}
              radius={9}
              pathOptions={{ color: '#16a34a', fillColor: '#16a34a', fillOpacity: 0.85 }}
            >
              <Tooltip permanent direction="top" offset={[0, -8]}>
                Start
              </Tooltip>
            </CircleMarker>
          ) : null}

          {end ? (
            <CircleMarker
              center={[end.lat, end.lon]}
              radius={9}
              pathOptions={{ color: '#dc2626', fillColor: '#dc2626', fillOpacity: 0.85 }}
            >
              <Tooltip permanent direction="top" offset={[0, -8]}>
                End
              </Tooltip>
            </CircleMarker>
          ) : null}

          {start && end ? (
            <Polyline
              positions={[[start.lat, start.lon], [end.lat, end.lon]]}
              pathOptions={{ color: '#1d4ed8', weight: 5 }}
            />
          ) : null}
        </MapContainer>
      </div>
    </section>
  );
}
