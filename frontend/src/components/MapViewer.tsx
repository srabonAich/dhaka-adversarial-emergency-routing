import React, { useMemo } from 'react';
import {
  MapContainer,
  TileLayer,
  Marker,
  Popup,
  Polyline,
  CircleMarker,
  ZoomControl,
  useMapEvents,
} from 'react-leaflet';
import L from 'leaflet';
import {
  EmergencyIncident,
  ResourceCenter,
  RouteInfo,
  CSPTraceEvent,
  ClickMode,
  RoadBlockConstraint,
} from '../types';

interface MapViewerProps {
  incidents: EmergencyIncident[];
  centers: ResourceCenter[];
  activeRoutes: RouteInfo[];
  currentTraceEvent: CSPTraceEvent | null;
  animationCompleted: boolean;
  clickMode: ClickMode;
  onMapClick: (lat: number, lng: number) => void;
  onIncidentClick: (incident: EmergencyIncident) => void;
  onCenterClick: (center: ResourceCenter) => void;
  roadblocks: RoadBlockConstraint[];
  onApplyRoadConstraint: (params: {
    u?: number;
    v?: number;
    lat?: number;
    lng?: number;
    action: string;
  }) => void;
}

// Map Click Handler for Map Click Modes
function MapClickHandler({
  onClick,
  clickMode,
}: {
  onClick: (lat: number, lng: number) => void;
  clickMode: ClickMode;
}) {
  useMapEvents({
    click(e) {
      if (clickMode === 'add_incident' || clickMode === 'constrain_road') {
        onClick(e.latlng.lat, e.latlng.lng);
      }
    },
  });
  return null;
}

export const MapViewer: React.FC<MapViewerProps> = ({
  incidents,
  centers,
  activeRoutes,
  currentTraceEvent,
  animationCompleted,
  clickMode,
  onMapClick,
  onIncidentClick,
  onCenterClick,
  roadblocks,
  onApplyRoadConstraint,
}) => {
  // Center of Dhaka City
  const defaultCenter: [number, number] = [23.777176, 90.399452];

  // Map of centers by id for coordinate resolution
  const centerMap = useMemo(() => {
    const map = new Map<string, ResourceCenter>();
    centers.forEach((c) => map.set(c.id, c));
    return map;
  }, [centers]);

  // Map of incidents by id
  const incidentMap = useMemo(() => {
    const map = new Map<string, EmergencyIncident>();
    incidents.forEach((i) => map.set(i.id, i));
    return map;
  }, [incidents]);

  const getIncidentIdFromVar = (varId?: string): string | null => {
    if (!varId) return null;
    const parts = varId.split('_');
    if (parts.length >= 3) {
      return `${parts[1]}_${parts[2]}`;
    }
    return null;
  };

  // Color generator for Resource Types
  const getResourceColor = (rType: string) => {
    switch (rType) {
      case 'Ambulance':
        return '#38bdf8'; // Sky blue
      case 'Fire Brigade':
        return '#f87171'; // Red
      case 'Rescue Team':
        return '#fb923c'; // Orange
      case 'Police Personnel':
        return '#a855f7'; // Purple
      case 'Relief Team':
        return '#4ade80'; // Emerald
      default:
        return '#94a3b8';
    }
  };

  // Incident Priority Colors
  const getPriorityColor = (priority: number, escalated: boolean) => {
    if (escalated) return '#ef4444';
    switch (priority) {
      case 5:
        return '#ef4444';
      case 4:
        return '#f97316';
      case 3:
        return '#eab308';
      case 2:
      case 1:
      default:
        return '#3b82f6';
    }
  };

  // 30 Real Dhaka Resource Centers - Category-based Distinct Styling
  const createCenterIcon = (center: ResourceCenter) => {
    const isOff = !center.operational;
    const totalAvail = Object.values(center.inventory).reduce(
      (acc, curr) => acc + curr.available_units,
      0
    );

    const isConflictCenter =
      currentTraceEvent?.center_id === center.id &&
      (currentTraceEvent?.event_type === 'CONFLICT' ||
        currentTraceEvent?.event_type === 'LOCAL_PICK_CONFLICTED');

    // Categorical styling: Hospital = Red/White Cross, Fire = Orange, Police = Blue, Relief = Green
    let categoryBg = '#10b981';
    let iconChar = '+';

    const cat = center.category_type || '';
    if (cat.includes('Hospital') || center.name.includes('Hospital') || center.name.includes('BSMMU')) {
      categoryBg = '#dc2626'; // Red Hospital
      iconChar = '✚';
    } else if (cat.includes('Fire') || center.name.includes('Fire')) {
      categoryBg = '#ea580c'; // Orange Fire
      iconChar = '🔥';
    } else if (cat.includes('Police') || center.name.includes('Police') || center.name.includes('RAB')) {
      categoryBg = '#2563eb'; // Blue Police
      iconChar = '🛡️';
    } else if (cat.includes('Relief') || center.name.includes('Relief') || center.name.includes('Red Crescent')) {
      categoryBg = '#059669'; // Emerald Relief
      iconChar = '📦';
    }

    if (isOff) {
      categoryBg = '#4b5563';
    } else if (isConflictCenter) {
      categoryBg = '#991b1b';
    }

    const svgHtml = `
      <div style="position: relative; display: flex; align-items: center; justify-content: center; cursor: pointer;">
        ${
          isConflictCenter
            ? `
          <div style="
            position: absolute;
            width: 44px;
            height: 44px;
            border-radius: 50%;
            background-color: #ef4444;
            opacity: 0.5;
            animation: ping 1s cubic-bezier(0, 0, 0.2, 1) infinite;
          "></div>
        `
            : ''
        }
        <div style="
          width: 32px;
          height: 32px;
          border-radius: 8px;
          background-color: ${categoryBg};
          border: 2px solid #ffffff;
          box-shadow: 0 4px 12px rgba(0,0,0,0.7);
          display: flex;
          flex-direction: column;
          align-items: center;
          justify-content: center;
          color: white;
          font-weight: bold;
          font-size: 10px;
          line-height: 1;
        ">
          <span style="font-size: 11px;">${isOff ? 'OFF' : iconChar}</span>
          ${!isOff ? `<span style="font-size: 9px; font-family: monospace;">${totalAvail}</span>` : ''}
        </div>
        <div style="
          position: absolute;
          bottom: -18px;
          background: rgba(15, 23, 42, 0.9);
          padding: 1px 4px;
          border-radius: 4px;
          font-size: 8px;
          white-space: nowrap;
          color: #e2e8f0;
          border: 1px solid #334155;
          pointer-events: none;
          max-width: 90px;
          overflow: hidden;
          text-overflow: ellipsis;
        ">
          ${center.name.split(' ')[0]}
        </div>
      </div>
    `;

    return L.divIcon({
      html: svgHtml,
      className: 'custom-center-marker',
      iconSize: [32, 32],
      iconAnchor: [16, 16],
      popupAnchor: [0, -18],
    });
  };

  // Custom Icon for Incidents
  const createIncidentIcon = (incident: EmergencyIncident) => {
    const color = getPriorityColor(incident.priority, incident.escalated);
    const isEscalated = incident.escalated;
    const isCurrentActive =
      currentTraceEvent?.incident_id === incident.id ||
      getIncidentIdFromVar(currentTraceEvent?.var_id) === incident.id;

    const svgHtml = `
      <div style="position: relative; display: flex; align-items: center; justify-content: center; cursor: pointer;">
        ${
          isCurrentActive || isEscalated
            ? `
          <div style="
            position: absolute;
            width: 36px;
            height: 36px;
            border-radius: 50%;
            background-color: ${color};
            opacity: 0.45;
            animation: ${isCurrentActive ? 'ping 1.3s infinite' : 'pulse 1.2s infinite'};
          "></div>
        `
            : ''
        }
        <div style="
          width: 22px;
          height: 22px;
          border-radius: 50%;
          background-color: ${color};
          border: 2px solid #ffffff;
          box-shadow: 0 0 12px ${color};
          display: flex;
          align-items: center;
          justify-content: center;
          color: #ffffff;
          font-size: 10px;
          font-weight: 800;
        ">
          ${isEscalated ? '!' : incident.priority}
        </div>
        ${
          incident.status === 'ASSIGNED'
            ? `
          <div style="
            position: absolute;
            top: -6px;
            right: -6px;
            width: 10px;
            height: 10px;
            background: #10b981;
            border-radius: 50%;
            border: 1.5px solid #ffffff;
          "></div>
        `
            : ''
        }
      </div>
    `;

    return L.divIcon({
      html: svgHtml,
      className: 'custom-incident-marker',
      iconSize: [22, 22],
      iconAnchor: [11, 11],
      popupAnchor: [0, -12],
    });
  };

  return (
    <div className="relative w-full h-full">
      <MapContainer
        center={defaultCenter}
        zoom={12}
        preferCanvas={true}
        zoomControl={false}
        className="w-full h-full dark-tiles"
      >
        <ZoomControl position="bottomright" />

        {/* Free, Keyless OpenStreetMap Tiles */}
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          maxZoom={19}
        />

        {/* Map Click Listener */}
        <MapClickHandler onClick={onMapClick} clickMode={clickMode} />

        {/* 1. Roadblock & Traffic Delay Constraints (Rendered with real street curves) */}
        {roadblocks.map((rb, i) => {
          const isBlocked = rb.blocked || rb.hazard_zone;
          const isHeavyTraffic = rb.traffic_factor >= 3.5;
          const color = isBlocked ? '#ef4444' : '#f59e0b';

          return (
            <React.Fragment key={`rb-${rb.u}-${rb.v}-${i}`}>
              {rb.geometry_coords && rb.geometry_coords.length >= 2 ? (
                <Polyline
                  positions={rb.geometry_coords}
                  pathOptions={{
                    color: color,
                    weight: 6,
                    dashArray: isBlocked ? '6, 6' : undefined,
                    opacity: 0.95,
                  }}
                >
                  <Popup>
                    <div className="text-xs p-1.5 space-y-1.5 min-w-[210px]">
                      <div className="flex items-center justify-between border-b border-gray-700 pb-1">
                        <span className="font-bold text-red-400">
                          {isBlocked ? 'ROAD CLOSED / COLLAPSED' : 'TRAFFIC DELAY CONGESTION'}
                        </span>
                        <span className="font-mono text-[10px] bg-red-950 px-1.5 py-0.5 rounded text-red-300">
                          {rb.traffic_factor}x Delay
                        </span>
                      </div>
                      <div className="text-gray-300">{rb.name || 'Dhaka Arterial Road'}</div>
                      <div className="text-[11px] text-gray-400">
                        Affected segment: Node {rb.u} ↔ {rb.v}
                      </div>
                      <button
                        onClick={() =>
                          onApplyRoadConstraint({ u: rb.u, v: rb.v, action: 'clear' })
                        }
                        className="w-full bg-slate-800 hover:bg-slate-700 text-white font-semibold py-1 px-2 rounded text-[11px] shadow transition mt-1"
                      >
                        Clear Road Constraint
                      </button>
                    </div>
                  </Popup>
                </Polyline>
              ) : (
                <CircleMarker
                  center={[rb.lat || 23.75, rb.lng || 90.39]}
                  radius={isBlocked ? 28 : 16}
                  pathOptions={{
                    color: color,
                    fillColor: color,
                    fillOpacity: 0.5,
                    dashArray: isBlocked ? '4, 4' : undefined,
                  }}
                >
                  <Popup>
                    <div className="text-xs p-1 space-y-1">
                      <span className="font-bold text-red-400">
                        {isBlocked ? 'ROAD CLOSED' : 'TRAFFIC JAM'}
                      </span>
                      <p>Traffic Factor: {rb.traffic_factor}x</p>
                      <button
                        onClick={() =>
                          onApplyRoadConstraint({ u: rb.u, v: rb.v, action: 'clear' })
                        }
                        className="w-full bg-slate-800 hover:bg-slate-700 text-white font-semibold py-1 px-2 rounded text-[10px]"
                      >
                        Clear Constraint
                      </button>
                    </div>
                  </Popup>
                </CircleMarker>
              )}
            </React.Fragment>
          );
        })}

        {/* 2. Dispatch Routes (STRICTLY Following Real Dhaka Streets) */}
        {activeRoutes.map((route, idx) => {
          const color = getResourceColor(route.resource_type);
          // Midpoint of route coordinates for road constraint application
          const midIdx = Math.floor(route.path_coords.length / 2);
          const midCoord = route.path_coords[midIdx] || route.path_coords[0];

          return (
            <Polyline
              key={`route-${route.var_id}-${idx}`}
              positions={route.path_coords}
              pathOptions={{
                color: color,
                weight: 4,
                opacity: 0.9,
                lineCap: 'round',
                lineJoin: 'round',
              }}
            >
              <Popup>
                <div className="text-xs p-2 space-y-2 min-w-[240px]">
                  <div className="flex items-center justify-between border-b border-gray-700 pb-1">
                    <span className="font-bold text-cyan-300">
                      {route.resource_type} Dispatch
                    </span>
                    <span className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-slate-800 text-emerald-300">
                      {route.unit_id}
                    </span>
                  </div>

                  <div className="text-gray-300 space-y-0.5 text-[11px]">
                    <div>
                      From: <span className="font-semibold text-white">{route.center_name}</span>
                    </div>
                    <div>
                      Target: <span className="font-semibold text-white">{route.incident_id}</span>
                    </div>
                    <div>
                      Travel Time:{' '}
                      <span className="text-amber-300 font-bold">{route.travel_time_min} mins</span>
                    </div>
                    <div>Distance: {route.distance_km} km</div>
                    <div>Cost: ${route.cost}</div>
                  </div>

                  {/* Interactive Road Closure Controls directly on this route */}
                  <div className="border-t border-gray-700 pt-1.5 space-y-1">
                    <span className="font-semibold text-gray-400 text-[10px] uppercase tracking-wider block">
                      Simulate Road Closure / Jam on this Corridor:
                    </span>
                    <div className="grid grid-cols-2 gap-1 pt-0.5">
                      <button
                        onClick={() =>
                          onApplyRoadConstraint({
                            lat: midCoord[0],
                            lng: midCoord[1],
                            action: 'block',
                          })
                        }
                        className="bg-red-900/60 hover:bg-red-800 text-red-200 border border-red-700/50 py-1 px-1.5 rounded text-[10px] font-semibold transition"
                      >
                        Block Road (Closed)
                      </button>
                      <button
                        onClick={() =>
                          onApplyRoadConstraint({
                            lat: midCoord[0],
                            lng: midCoord[1],
                            action: 'heavy_traffic',
                          })
                        }
                        className="bg-amber-900/60 hover:bg-amber-800 text-amber-200 border border-amber-700/50 py-1 px-1.5 rounded text-[10px] font-semibold transition"
                      >
                        4x Traffic Jam
                      </button>
                      <button
                        onClick={() =>
                          onApplyRoadConstraint({
                            lat: midCoord[0],
                            lng: midCoord[1],
                            action: 'severe_congestion',
                          })
                        }
                        className="bg-yellow-900/60 hover:bg-yellow-800 text-yellow-200 border border-yellow-700/50 py-1 px-1.5 rounded text-[10px] font-semibold transition"
                      >
                        2.5x Congestion
                      </button>
                      <button
                        onClick={() =>
                          onApplyRoadConstraint({
                            lat: midCoord[0],
                            lng: midCoord[1],
                            action: 'hazard',
                          })
                        }
                        className="bg-purple-900/60 hover:bg-purple-800 text-purple-200 border border-purple-700/50 py-1 px-1.5 rounded text-[10px] font-semibold transition"
                      >
                        Flooded Zone
                      </button>
                    </div>
                  </div>
                </div>
              </Popup>
            </Polyline>
          );
        })}

        {/* 3. All 30 Real Dhaka Emergency Resource Centers */}
        {centers.map((center) => (
          <Marker
            key={center.id}
            position={[center.lat, center.lng]}
            icon={createCenterIcon(center)}
            eventHandlers={{
              click: () => onCenterClick(center),
            }}
          >
            <Popup>
              <div className="text-xs space-y-1.5 p-1 min-w-[230px]">
                <div className="flex items-center justify-between border-b border-gray-700 pb-1">
                  <span className="font-bold text-white text-xs">{center.name}</span>
                  <span
                    className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${
                      center.operational
                        ? 'bg-emerald-900/60 text-emerald-300 border border-emerald-700'
                        : 'bg-red-900/60 text-red-300 border border-red-700'
                    }`}
                  >
                    {center.operational ? 'OPERATIONAL' : 'OFFLINE'}
                  </span>
                </div>
                <div className="text-gray-400 text-[11px]">
                  Area: <span className="text-gray-200 font-medium">{center.area}</span>
                </div>
                <div className="text-gray-400 text-[11px]">
                  Category:{' '}
                  <span className="text-cyan-300 font-medium">
                    {center.category_type || 'Emergency Facility'}
                  </span>
                </div>

                <div className="border-t border-gray-700 pt-1 mt-1">
                  <span className="font-semibold text-gray-200 text-[11px]">
                    Live Inventory Status:
                  </span>
                  <div className="space-y-1 mt-1">
                    {Object.entries(center.inventory).map(([rType, inv]) => (
                      <div
                        key={rType}
                        className="flex justify-between items-center text-[11px] bg-slate-900/60 p-1 rounded"
                      >
                        <span style={{ color: getResourceColor(rType) }} className="font-medium">
                          {rType}:
                        </span>
                        <span className="font-mono font-bold text-white">
                          {inv.available_units} / {inv.total_capacity} available
                        </span>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="pt-2">
                  <button
                    onClick={() => onCenterClick(center)}
                    className={`w-full py-1 px-2 rounded text-[11px] font-semibold transition ${
                      center.operational
                        ? 'bg-red-800/80 hover:bg-red-700 text-white'
                        : 'bg-emerald-800/80 hover:bg-emerald-700 text-white'
                    }`}
                  >
                    {center.operational ? 'Toggle Offline (C7 Test)' : 'Restore Operational'}
                  </button>
                </div>
              </div>
            </Popup>
          </Marker>
        ))}

        {/* 4. Emergency Incidents Snapped to Dhaka Road Nodes */}
        {incidents.map((inc) => (
          <Marker
            key={inc.id}
            position={[inc.lat, inc.lng]}
            icon={createIncidentIcon(inc)}
            eventHandlers={{
              click: () => onIncidentClick(inc),
            }}
          >
            <Popup>
              <div className="text-xs space-y-1.5 p-1 min-w-[210px]">
                <div className="flex items-center justify-between border-b border-gray-700 pb-1">
                  <span className="font-bold text-gray-100">{inc.id}</span>
                  <span
                    className="px-1.5 py-0.5 rounded text-[10px] font-bold"
                    style={{
                      backgroundColor: `${getPriorityColor(inc.priority, inc.escalated)}33`,
                      color: getPriorityColor(inc.priority, inc.escalated),
                    }}
                  >
                    Priority {inc.priority} {inc.escalated ? '(ESCALATED)' : ''}
                  </span>
                </div>
                <div className="font-semibold text-amber-300">{inc.title}</div>
                <div className="text-gray-300">
                  Category: <span className="font-bold text-white">{inc.category}</span>
                </div>
                <div className="text-gray-300">
                  Max Response Time:{' '}
                  <span className="font-bold text-sky-300">{inc.time_max_minutes} min</span>
                </div>
                <div className="text-gray-300">Budget Limit: ${inc.budget_max}</div>
                <div className="text-gray-300">
                  Status: <span className="font-bold text-white">{inc.status}</span>
                </div>

                <div className="border-t border-gray-700 pt-1 mt-1">
                  <span className="font-semibold text-gray-200">Required Resources:</span>
                  <div className="grid grid-cols-2 gap-1 mt-1">
                    {Object.entries(inc.required_resources).map(([rt, cnt]) => (
                      <span
                        key={rt}
                        className="text-[10px] px-1 py-0.5 rounded bg-gray-800"
                        style={{ color: getResourceColor(rt) }}
                      >
                        {rt}: {cnt}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="pt-1.5">
                  <button
                    onClick={() => onIncidentClick(inc)}
                    className="w-full bg-red-600 hover:bg-red-500 text-white font-bold py-1 px-2 rounded text-[11px] shadow transition"
                  >
                    Escalate / Worsen Situation
                  </button>
                </div>
              </div>
            </Popup>
          </Marker>
        ))}
      </MapContainer>
    </div>
  );
};
