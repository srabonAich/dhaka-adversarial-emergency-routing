import React, { useEffect, useMemo, useState } from 'react';
import {
  MapContainer,
  TileLayer,
  Polyline,
  CircleMarker,
  Marker,
  Popup,
  Tooltip,
  ZoomControl,
  useMap,
} from 'react-leaflet';
import L from 'leaflet';
import {
  BarChart3,
  Cpu,
  GitCompare,
  MapPin,
  Navigation,
  Play,
  ShieldAlert,
  Sliders,
} from 'lucide-react';
import { SimpleBarChart, SimpleLineChart } from './Lab3Charts';

interface RoadEdge {
  u: number;
  v: number;
  name: string;
  highway: string;
  length_m: number;
  speed_kph: number;
  coords: [number, number][];
  safety: number;
  congestion: number;
  waterlogging: number;
  damage: number;
  blocked: boolean;
}

interface FacilityItem {
  id: string;
  name: string;
  category_type: string;
  area: string;
  lat: number;
  lng: number;
  node_id: number;
  resources: Record<string, number>;
}

interface StartCandidate {
  node_id: number;
  label: string;
  lat: number;
  lng: number;
}

interface Lab3NetworkData {
  network_size: number;
  edges_count: number;
  hospitals_count: number;
  scenario: string;
  center: [number, number];
  default_start: number;
  default_target: number;
  facilities: FacilityItem[];
  start_candidates: StartCandidate[];
  road_edges: RoadEdge[];
  sample_nodes: { node_id: number; lat: number; lng: number }[];
}

interface EpisodeEvent {
  step: number;
  player: string;
  action_type: string;
  action_label: string;
  from_node?: number;
  to_node?: number;
  road_name?: string;
  perceived_utility: number;
  true_utility: number;
  details: string;
  spoof_info?: {
    reported_congestion: number;
    actual_congestion: number;
    reported_safety: number;
    actual_safety: number;
  };
}

interface EpisodeData {
  algorithm: string;
  scenario: string;
  vehicle_type: string;
  network_size: number;
  adversary_enabled: boolean;
  disruption_mode: string;
  reached_goal: boolean;
  start_node: number;
  initial_target: number;
  final_target: number;
  path: number[];
  path_coords: [number, number][];
  initial_planned_coords: [number, number][];
  alternative_routes: { label: string; path: number[]; coords: [number, number][]; distance_m: number }[];
  total_distance_m: number;
  avg_road_safety: number;
  true_cost: number;
  perceived_cost: number;
  final_utility: number;
  true_utility: number;
  perceived_utility: number;
  reroute_count: number;
  total_nodes_visited: number;
  total_nodes_expanded: number;
  total_nodes_pruned: number;
  exact_nodes_avoided: number;
  pruning_pct: number;
  max_depth_reached: number;
  avg_layers_expanded: number;
  total_rollouts: number;
  avg_mcts_reward: number;
  total_runtime_ms: number;
  disrupted_edges: any[];
  spoofed_edges: any[];
  events: EpisodeEvent[];
}

function RecenterMap({ center, zoom }: { center: [number, number]; zoom: number }) {
  const map = useMap();
  useEffect(() => {
    map.setView(center, zoom);
  }, [center, zoom, map]);
  return null;
}

export const Lab3Workspace: React.FC = () => {
  const [subTab, setSubTab] = useState<'simulation' | 'comparison' | 'benchmarks'>('simulation');

  // Config & Network state
  const [networkSize, setNetworkSize] = useState<number>(500);
  const [vehicleType, setVehicleType] = useState<string>('Ambulance');
  const [scenario, setScenario] = useState<string>('Normal Traffic');
  const [networkData, setNetworkData] = useState<Lab3NetworkData | null>(null);
  const [startNode, setStartNode] = useState<number>(0);
  const [targetNode, setTargetNode] = useState<number>(0);

  // Disruption config
  const [adversaryEnabled, setAdversaryEnabled] = useState<boolean>(true);
  const [disruptionMode, setDisruptionMode] = useState<string>('MIXED');
  const [trafficIncreasePct, setTrafficIncreasePct] = useState<number>(25);
  const [waterloggingIncreasePct, setWaterloggingIncreasePct] = useState<number>(20);
  const [allowRoadBlock, setAllowRoadBlock] = useState<boolean>(true);
  const [allowFalseInfo, setAllowFalseInfo] = useState<boolean>(true);
  const [seed, setSeed] = useState<number>(42);

  // Algorithm & Objective config
  const [algorithm, setAlgorithm] = useState<string>('alphabeta');
  const [depth, setDepth] = useState<number>(3);
  const [rollouts, setRollouts] = useState<number>(100);
  const [moveOrdering, setMoveOrdering] = useState<boolean>(true);
  const [weights, setWeights] = useState({
    w_distance: 1.0,
    w_traffic: 1.45,
    w_waterlogging: 1.35,
    w_damage: 1.15,
    w_safety: 1.7,
  });

  // Simulation outputs
  const [isRunning, setIsRunning] = useState<boolean>(false);
  const [simStatus, setSimStatus] = useState<string>('Ready');
  const [episode, setEpisode] = useState<EpisodeData | null>(null);
  const [comparisons, setComparisons] = useState<EpisodeData[] | null>(null);
  const [rootCheck, setRootCheck] = useState<any>(null);
  const [selectedRoad, setSelectedRoad] = useState<RoadEdge | null>(null);
  const [selectedNodeInfo, setSelectedNodeInfo] = useState<{ node_id: number; lat: number; lng: number } | null>(null);

  // Tab 2: Decision Inspector
  const [inspectData, setInspectData] = useState<any>(null);
  const [isInspecting, setIsInspecting] = useState<boolean>(false);

  // Tab 3: Precomputed Benchmarks
  const [benchmarkData, setBenchmarkData] = useState<{ charts: any[]; pruning: any[]; episodes: any[] } | null>(null);

  // Load network whenever size, scenario, or vehicle changes
  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const res = await fetch(
          `/api/lab3/network?size=${networkSize}&scenario=${encodeURIComponent(scenario)}&vehicle_type=${encodeURIComponent(vehicleType)}`
        );
        if (!res.ok) return;
        const data: Lab3NetworkData = await res.json();
        if (!active) return;
        setNetworkData(data);
        setStartNode(data.default_start);
        setTargetNode(data.default_target);
        setEpisode(null);
        setComparisons(null);
        setSimStatus('Network Ready');
      } catch (e) {
        console.error('Failed to load Lab 3 network:', e);
      }
    })();
    return () => {
      active = false;
    };
  }, [networkSize, scenario, vehicleType]);

  // Load precomputed benchmarks on mount & tab open
  const loadBenchmarks = async () => {
    try {
      const res = await fetch('/api/lab3/benchmarks');
      if (res.ok) {
        setBenchmarkData(await res.json());
      }
    } catch (e) {
      console.error('Failed to load Lab 3 benchmarks:', e);
    }
  };

  useEffect(() => {
    loadBenchmarks();
  }, []);

  const runSimulation = async (overrideAlg?: string) => {
    const algToRun = overrideAlg || algorithm;
    setIsRunning(true);
    setSimStatus(`Running ${algToRun.toUpperCase()}...`);
    try {
      const res = await fetch('/api/lab3/simulate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          network_size: networkSize,
          start_node: startNode,
          target_node: targetNode,
          vehicle_type: vehicleType,
          scenario,
          algorithm: algToRun,
          depth,
          move_ordering: moveOrdering,
          rollouts,
          adversary_enabled: adversaryEnabled && disruptionMode !== 'NO_DISRUPTION',
          disruption_mode: disruptionMode,
          traffic_increase_pct: trafficIncreasePct,
          waterlogging_increase_pct: waterloggingIncreasePct,
          allow_road_block: allowRoadBlock,
          allow_false_info: allowFalseInfo,
          seed,
          weights,
        }),
      });
      const data = await res.json();
      setEpisode(data.primary);
      setComparisons(data.comparisons || null);
      setRootCheck(data.root_pruning_check || null);
      setSimStatus(data.primary?.reached_goal ? 'Goal Reached' : 'Step Cutoff');
    } catch (e) {
      console.error('Lab 3 simulation error:', e);
      setSimStatus('Error');
    } finally {
      setIsRunning(false);
    }
  };

  const runTreeInspector = async () => {
    setIsInspecting(true);
    try {
      const res = await fetch('/api/lab3/inspect-decision', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          network_size: networkSize,
          start_node: startNode,
          target_node: targetNode,
          vehicle_type: vehicleType,
          scenario,
          depth,
          rollouts,
          adversary_enabled: adversaryEnabled && disruptionMode !== 'NO_DISRUPTION',
          disruption_mode: disruptionMode,
          traffic_increase_pct: trafficIncreasePct,
          waterlogging_increase_pct: waterloggingIncreasePct,
          seed,
          weights,
        }),
      });
      if (res.ok) {
        setInspectData(await res.json());
      }
    } catch (e) {
      console.error('Decision inspect failed:', e);
    } finally {
      setIsInspecting(false);
    }
  };

  const createFacilityIcon = (f: FacilityItem) => {
    const cat = f.category_type || '';
    let bg = '#059669';
    let iconChar = '📦';
    if (cat.includes('Hospital')) {
      bg = '#dc2626';
      iconChar = '✚';
    } else if (cat.includes('Fire')) {
      bg = '#ea580c';
      iconChar = '🔥';
    } else if (cat.includes('Police')) {
      bg = '#2563eb';
      iconChar = '🛡️';
    }
    return L.divIcon({
      html: `<div style="width:26px;height:26px;border-radius:7px;background:${bg};border:2px solid #fff;box-shadow:0 3px 10px rgba(0,0,0,0.7);display:flex;align-items:center;justify-content:center;color:#fff;font-size:12px;font-weight:bold;">${iconChar}</div>`,
      className: 'lab3-facility-icon',
      iconSize: [26, 26],
      iconAnchor: [13, 13],
    });
  };

  const mapZoom = networkSize <= 500 ? 15 : networkSize <= 1000 ? 14 : 13;

  const targetLabel = useMemo(() => {
    const fac = networkData?.facilities.find((f) => f.node_id === targetNode);
    return fac ? fac.name : `Node #${targetNode}`;
  }, [networkData, targetNode]);

  // Derived Precomputed Benchmark Series
  const benchScalability = useMemo(
    () => (benchmarkData?.episodes || []).filter((e) => e.benchmark_group === 'scalability'),
    [benchmarkData]
  );
  const benchMcts = useMemo(
    () => (benchmarkData?.episodes || []).filter((e) => e.benchmark_group === 'mcts_rollouts'),
    [benchmarkData]
  );
  const benchPruningD4 = useMemo(
    () => (benchmarkData?.pruning || []).filter((p) => p.depth === 4),
    [benchmarkData]
  );

  return (
    <div className="flex-1 flex flex-col bg-[#0b0f19] text-gray-100 overflow-hidden">
      {/* Main Dashboard Status Bar & Sub-Navigation */}
      <div className="bg-[#0f172a]/90 border-b border-gray-800 px-4 py-2 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2 text-[11px]">
          <span className="px-2 py-1 rounded bg-gray-800 border border-gray-700 font-mono">
            Nodes: <strong className="text-cyan-300">{networkData?.network_size ?? '—'}</strong>
          </span>
          <span className="px-2 py-1 rounded bg-gray-800 border border-gray-700 font-mono">
            Edges: <strong className="text-cyan-300">{networkData?.edges_count ?? '—'}</strong>
          </span>
          <span className="px-2 py-1 rounded bg-gray-800 border border-gray-700 font-mono">
            Hospitals: <strong className="text-red-300">{networkData?.hospitals_count ?? '—'}</strong>
          </span>
          <span className="px-2 py-1 rounded bg-gray-800 border border-gray-700">
            Source: <strong className="text-emerald-300">#{startNode}</strong> → Dest:{' '}
            <strong className="text-amber-300 truncate max-w-[180px] inline-block align-bottom">{targetLabel}</strong>
          </span>
          <span className="px-2 py-1 rounded bg-gray-800 border border-gray-700">
            Algo: <strong className="text-sky-300 uppercase">{algorithm}</strong>
          </span>
          <span className="px-2 py-1 rounded bg-gray-800 border border-gray-700">
            Disruption: <strong className="text-rose-300">{adversaryEnabled ? disruptionMode : 'NO_DISRUPTION'}</strong>
          </span>
          <span
            className={`px-2 py-1 rounded border font-semibold ${
              simStatus === 'Goal Reached'
                ? 'bg-emerald-950/70 border-emerald-700 text-emerald-300'
                : isRunning
                ? 'bg-cyan-950/70 border-cyan-700 text-cyan-300 animate-pulse'
                : 'bg-gray-800 border-gray-700 text-gray-300'
            }`}
          >
            {simStatus}
          </span>
        </div>

        <div className="flex items-center gap-1.5">
          <button
            onClick={() => setSubTab('simulation')}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition ${
              subTab === 'simulation'
                ? 'bg-cyan-600 text-white'
                : 'bg-gray-800 text-gray-300 hover:bg-gray-700'
            }`}
          >
            <Navigation className="w-3.5 h-3.5" />
            Live Simulation & Map
          </button>
          <button
            onClick={() => setSubTab('comparison')}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition ${
              subTab === 'comparison'
                ? 'bg-cyan-600 text-white'
                : 'bg-gray-800 text-gray-300 hover:bg-gray-700'
            }`}
          >
            <GitCompare className="w-3.5 h-3.5" />
            Algorithm Comparison
          </button>
          <button
            onClick={() => {
              setSubTab('benchmarks');
              loadBenchmarks();
            }}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition ${
              subTab === 'benchmarks'
                ? 'bg-cyan-600 text-white'
                : 'bg-gray-800 text-gray-300 hover:bg-gray-700'
            }`}
          >
            <BarChart3 className="w-3.5 h-3.5" />
            Precomputed Benchmarks (200–3000)
          </button>
        </div>
      </div>

      {/* SUB-TAB 1: LIVE SIMULATION & INTERACTIVE DHAKA MAP */}
      {subTab === 'simulation' && (
        <div className="flex flex-1 overflow-hidden">
          {/* Left Configuration Sidebar */}
          <aside className="w-80 bg-[#111827] border-r border-gray-800 p-3.5 overflow-y-auto space-y-3.5 text-xs">
            <div>
              <div className="text-[11px] font-bold uppercase tracking-wider text-cyan-400 mb-2 flex items-center gap-1.5">
                <MapPin className="w-3.5 h-3.5" /> 1. Emergency Configuration
              </div>
              <div className="space-y-2 bg-[#0b0f19] p-2.5 rounded-lg border border-gray-800">
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="text-[10px] text-gray-400 block mb-0.5">Subgraph Size</label>
                    <select
                      value={networkSize}
                      onChange={(e) => setNetworkSize(Number(e.target.value))}
                      className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs"
                    >
                      <option value={200}>200 Nodes</option>
                      <option value={500}>500 Nodes</option>
                      <option value={1000}>1000 Nodes</option>
                      <option value={3000}>3000 Nodes</option>
                    </select>
                  </div>
                  <div>
                    <label className="text-[10px] text-gray-400 block mb-0.5">Emergency Type</label>
                    <select
                      value={vehicleType}
                      onChange={(e) => setVehicleType(e.target.value)}
                      className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs"
                    >
                      <option value="Ambulance">Ambulance</option>
                      <option value="Fire Brigade">Fire Service</option>
                    </select>
                  </div>
                </div>

                <div>
                  <label className="text-[10px] text-gray-400 block mb-0.5">Environment Profile</label>
                  <select
                    value={scenario}
                    onChange={(e) => setScenario(e.target.value)}
                    className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs"
                  >
                    <option value="Normal Traffic">Normal Traffic</option>
                    <option value="Heavy Traffic">Heavy Traffic</option>
                    <option value="Heavy Rainfall">Heavy Rainfall</option>
                  </select>
                </div>

                <div>
                  <label className="text-[10px] text-gray-400 block mb-0.5">Source Location (or click map node)</label>
                  <select
                    value={startNode}
                    onChange={(e) => setStartNode(Number(e.target.value))}
                    className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs"
                  >
                    {(networkData?.start_candidates || []).map((c) => (
                      <option key={c.node_id} value={c.node_id}>
                        {c.label}
                      </option>
                    ))}
                    {!(networkData?.start_candidates || []).some((c) => c.node_id === startNode) && (
                      <option value={startNode}>Selected Map Node #{startNode}</option>
                    )}
                  </select>
                </div>

                <div>
                  <label className="text-[10px] text-gray-400 block mb-0.5">Destination Hospital / Target</label>
                  <select
                    value={targetNode}
                    onChange={(e) => setTargetNode(Number(e.target.value))}
                    className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs"
                  >
                    {(networkData?.facilities || [])
                      .filter((f) => f.category_type === 'Hospital' || f.node_id === networkData?.default_target)
                      .map((f) => {
                        const resStr = Object.entries(f.resources || {})
                          .map(([k, v]) => `${k}: ${v}`)
                          .join(', ');
                        return (
                          <option key={f.id} value={f.node_id}>
                            {f.name} {resStr ? `(${resStr})` : ''}
                          </option>
                        );
                      })}
                    {!(networkData?.facilities || []).some((f) => f.node_id === targetNode) && (
                      <option value={targetNode}>Incident Target Node #{targetNode}</option>
                    )}
                  </select>
                </div>
              </div>
            </div>

            {/* 2. Disruption Configuration */}
            <div>
              <div className="text-[11px] font-bold uppercase tracking-wider text-rose-400 mb-2 flex items-center gap-1.5">
                <ShieldAlert className="w-3.5 h-3.5" /> 2. Disruption Configuration (MIN)
              </div>
              <div className="space-y-2 bg-[#0b0f19] p-2.5 rounded-lg border border-gray-800">
                <div>
                  <label className="text-[10px] text-gray-400 block mb-0.5">Disruption Mode</label>
                  <select
                    value={disruptionMode}
                    onChange={(e) => {
                      setDisruptionMode(e.target.value);
                      setAdversaryEnabled(e.target.value !== 'NO_DISRUPTION');
                    }}
                    className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs"
                  >
                    <option value="MIXED">Mixed All 5 Actions (Recommended)</option>
                    <option value="RANDOM">Randomized Disruption (Seeded)</option>
                    <option value="CONGESTION_SPIKE">1. Traffic Congestion Spike</option>
                    <option value="WATERLOGGING_SURGE">2. Waterlogging Surge</option>
                    <option value="ROAD_BLOCK">3. Complete Road Blocking</option>
                    <option value="FALSE_INFO">4. False Information / Spoofing</option>
                    <option value="NO_DISRUPTION">5. No Disruption (Baseline)</option>
                  </select>
                </div>

                <div>
                  <div className="flex justify-between text-[10px] text-gray-400">
                    <span>Traffic Increase %</span>
                    <span className="font-mono text-amber-300">+{trafficIncreasePct}%</span>
                  </div>
                  <input
                    type="range"
                    min={5}
                    max={60}
                    step={5}
                    value={trafficIncreasePct}
                    onChange={(e) => setTrafficIncreasePct(Number(e.target.value))}
                    className="w-full accent-amber-500"
                  />
                </div>

                <div>
                  <div className="flex justify-between text-[10px] text-gray-400">
                    <span>Waterlogging Increase %</span>
                    <span className="font-mono text-sky-300">+{waterloggingIncreasePct}%</span>
                  </div>
                  <input
                    type="range"
                    min={5}
                    max={60}
                    step={5}
                    value={waterloggingIncreasePct}
                    onChange={(e) => setWaterloggingIncreasePct(Number(e.target.value))}
                    className="w-full accent-sky-500"
                  />
                </div>

                <div className="grid grid-cols-2 gap-1.5 pt-1">
                  <label className="flex items-center gap-1.5 text-[11px] text-gray-300 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={allowRoadBlock}
                      onChange={(e) => setAllowRoadBlock(e.target.checked)}
                      className="rounded bg-gray-800 border-gray-600"
                    />
                    Road Blocks
                  </label>
                  <label className="flex items-center gap-1.5 text-[11px] text-gray-300 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={allowFalseInfo}
                      onChange={(e) => setAllowFalseInfo(e.target.checked)}
                      className="rounded bg-gray-800 border-gray-600"
                    />
                    False Info
                  </label>
                </div>

                <div className="flex items-center justify-between">
                  <span className="text-[10px] text-gray-400">Reproducible Seed</span>
                  <input
                    type="number"
                    value={seed}
                    onChange={(e) => setSeed(Number(e.target.value))}
                    className="w-20 bg-gray-800 border border-gray-700 rounded px-2 py-0.5 text-xs font-mono"
                  />
                </div>
              </div>
            </div>

            {/* 3. Algorithm Selection & Objective Weights */}
            <div>
              <div className="text-[11px] font-bold uppercase tracking-wider text-emerald-400 mb-2 flex items-center gap-1.5">
                <Cpu className="w-3.5 h-3.5" /> 3. Algorithm & Objective Weights
              </div>
              <div className="space-y-2 bg-[#0b0f19] p-2.5 rounded-lg border border-gray-800">
                <div>
                  <label className="text-[10px] text-gray-400 block mb-0.5">Search Algorithm</label>
                  <select
                    value={algorithm}
                    onChange={(e) => setAlgorithm(e.target.value)}
                    className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs"
                  >
                    <option value="alphabeta">Alpha-Beta Pruning</option>
                    <option value="minimax">Minimax (Two-Agent DFS)</option>
                    <option value="mcts">Monte Carlo Tree Search (MCTS)</option>
                    <option value="compare">Compare All 3 Algorithms</option>
                  </select>
                </div>

                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="text-[10px] text-gray-400 block mb-0.5">Search Depth (d)</label>
                    <select
                      value={depth}
                      onChange={(e) => setDepth(Number(e.target.value))}
                      className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs"
                    >
                      <option value={2}>Depth 2</option>
                      <option value={3}>Depth 3</option>
                      <option value={4}>Depth 4</option>
                    </select>
                  </div>
                  <div>
                    <label className="text-[10px] text-gray-400 block mb-0.5">MCTS Iterations</label>
                    <select
                      value={rollouts}
                      onChange={(e) => setRollouts(Number(e.target.value))}
                      className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs"
                    >
                      <option value={50}>50 Iter</option>
                      <option value={100}>100 Iter</option>
                      <option value={200}>200 Iter</option>
                      <option value={500}>500 Iter</option>
                    </select>
                  </div>
                </div>

                <label className="flex items-center gap-1.5 text-[11px] text-gray-300 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={moveOrdering}
                    onChange={(e) => setMoveOrdering(e.target.checked)}
                    className="rounded bg-gray-800 border-gray-600"
                  />
                  Alpha-Beta Move Ordering
                </label>

                <details className="pt-1 border-t border-gray-800">
                  <summary className="text-[10px] text-gray-400 cursor-pointer flex items-center gap-1 hover:text-gray-200">
                    <Sliders className="w-3 h-3" /> Objective Weights (w1..w5)
                  </summary>
                  <div className="grid grid-cols-2 gap-1.5 mt-2 text-[10px]">
                    {(
                      [
                        ['w_distance', 'w1 Distance'],
                        ['w_traffic', 'w2 Traffic'],
                        ['w_waterlogging', 'w3 Waterlog'],
                        ['w_damage', 'w4 Damage'],
                        ['w_safety', 'w5 SafetyRisk'],
                      ] as const
                    ).map(([k, lbl]) => (
                      <div key={k}>
                        <span className="text-gray-400 block">{lbl}</span>
                        <input
                          type="number"
                          step="0.1"
                          min="0"
                          max="5"
                          value={weights[k]}
                          onChange={(e) => setWeights((prev) => ({ ...prev, [k]: Number(e.target.value) }))}
                          className="w-full bg-gray-800 border border-gray-700 rounded px-1.5 py-0.5 font-mono"
                        />
                      </div>
                    ))}
                  </div>
                </details>
              </div>
            </div>

            <button
              onClick={() => runSimulation()}
              disabled={isRunning}
              className="w-full py-2.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 disabled:bg-gray-700 text-white font-bold text-xs flex items-center justify-center gap-2 shadow-lg shadow-cyan-950/50 transition"
            >
              <Play className="w-3.5 h-3.5" />
              {isRunning ? 'Executing Adversarial Search...' : 'Run Adversarial Simulation'}
            </button>
          </aside>

          {/* Center Interactive Dhaka Map */}
          <div className="flex-1 relative bg-[#0d131f]">
            {networkData ? (
              <MapContainer
                center={networkData.center}
                zoom={mapZoom}
                zoomControl={false}
                className="w-full h-full dark-tiles"
              >
                <RecenterMap center={networkData.center} zoom={mapZoom} />
                <ZoomControl position="bottomright" />
                <TileLayer
                  attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
                  url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                  maxZoom={19}
                />

                {/* Clickable Road Network Edges (colored by baseline condition / safety) */}
                {networkData.road_edges.map((e) => {
                  const color = e.blocked
                    ? '#ef4444'
                    : e.safety < 45
                    ? '#92400e'
                    : e.congestion > 65
                    ? '#ca8a04'
                    : '#334155';
                  return (
                    <Polyline
                      key={`${e.u}-${e.v}`}
                      positions={e.coords}
                      pathOptions={{ color, weight: 2, opacity: 0.6 }}
                      eventHandlers={{
                        click: () => setSelectedRoad(e),
                      }}
                    >
                      <Tooltip sticky>
                        <div className="text-xs">
                          <strong>{e.name}</strong> ({e.highway})<br />
                          Length: {e.length_m}m • Safety: {e.safety}/100<br />
                          Congestion: {e.congestion}% • Waterlog: {e.waterlogging}% • Damage: {e.damage}%
                        </div>
                      </Tooltip>
                    </Polyline>
                  );
                })}

                {/* Clickable Intersection Nodes (sample/all nodes for inspection or setting source) */}
                {networkData.sample_nodes.map((nd) => (
                  <CircleMarker
                    key={nd.node_id}
                    center={[nd.lat, nd.lng]}
                    radius={3}
                    pathOptions={{ color: '#475569', fillColor: '#64748b', fillOpacity: 0.6, weight: 1 }}
                    eventHandlers={{
                      click: () => setSelectedNodeInfo(nd),
                    }}
                  >
                    <Popup>
                      <div className="text-xs text-gray-900 space-y-1">
                        <div><strong>Intersection #{nd.node_id}</strong></div>
                        <div>Lat: {nd.lat.toFixed(5)}, Lng: {nd.lng.toFixed(5)}</div>
                        <button
                          onClick={() => setStartNode(nd.node_id)}
                          className="px-2 py-1 bg-sky-600 text-white rounded text-[11px] font-semibold"
                        >
                          Set as Emergency Source
                        </button>
                      </div>
                    </Popup>
                  </CircleMarker>
                ))}

                {/* Alternative Routes */}
                {(episode?.alternative_routes || []).map((alt, idx) => (
                  <Polyline
                    key={`alt-${idx}`}
                    positions={alt.coords}
                    pathOptions={{ color: '#38bdf8', weight: 3.5, opacity: 0.65, dashArray: '6, 8' }}
                  >
                    <Tooltip sticky>
                      {alt.label} ({alt.distance_m} m)
                    </Tooltip>
                  </Polyline>
                ))}

                {/* Initial Planned Route (Perceived) */}
                {episode?.initial_planned_coords && episode.initial_planned_coords.length > 1 && (
                  <Polyline
                    positions={episode.initial_planned_coords}
                    pathOptions={{ color: '#a855f7', weight: 3.5, opacity: 0.75, dashArray: '5, 5' }}
                  >
                    <Tooltip sticky>Initial Planned Route (Before Disruptions)</Tooltip>
                  </Polyline>
                )}

                {/* Selected / Actual Executed Route */}
                {episode?.path_coords && episode.path_coords.length > 1 && (
                  <Polyline
                    positions={episode.path_coords}
                    pathOptions={{ color: '#10b981', weight: 5, opacity: 0.95 }}
                  >
                    <Tooltip sticky>
                      Selected Route ({episode.algorithm.toUpperCase()}): {episode.total_distance_m} m
                    </Tooltip>
                  </Polyline>
                )}

                {/* Disrupted, Blocked & Spoofed Roads */}
                {(episode?.disrupted_edges || []).map((d, i) => {
                  const color = d.blocked ? '#ef4444' : d.spoofed ? '#e879f9' : '#f97316';
                  return (
                    <Polyline
                      key={`dis-${i}`}
                      positions={d.coords}
                      pathOptions={{ color, weight: 6, opacity: 0.92 }}
                    >
                      <Tooltip sticky>
                        <div className="text-xs">
                          <strong>{d.action}</strong> — {d.road_name}<br />
                          Reported Cong: {d.perceived_congestion}% | Actual Cong: {d.true_congestion}%<br />
                          Reported Safety: {d.perceived_safety} | Actual Safety: {d.true_safety}<br />
                          Waterlog: {d.true_waterlogging}% • Blocked: {d.blocked ? 'YES' : 'NO'}
                        </div>
                      </Tooltip>
                    </Polyline>
                  );
                })}

                {/* Emergency Facilities (Hospitals, Fire, Police, Relief) */}
                {networkData.facilities.map((f) => (
                  <Marker key={f.id} position={[f.lat, f.lng]} icon={createFacilityIcon(f)}>
                    <Tooltip>
                      <strong>{f.name}</strong> ({f.category_type} — {f.area})
                    </Tooltip>
                  </Marker>
                ))}

                {/* Source & Destination Markers */}
                {episode && episode.path_coords.length > 0 && (
                  <>
                    <CircleMarker
                      center={episode.path_coords[0]}
                      radius={9}
                      pathOptions={{ color: '#ffffff', fillColor: '#22c55e', fillOpacity: 1, weight: 2 }}
                    >
                      <Tooltip permanent direction="top">
                        Start #{episode.start_node}
                      </Tooltip>
                    </CircleMarker>
                    <CircleMarker
                      center={episode.path_coords[episode.path_coords.length - 1]}
                      radius={9}
                      pathOptions={{ color: '#ffffff', fillColor: '#facc15', fillOpacity: 1, weight: 2 }}
                    >
                      <Tooltip>Final Node #{episode.path[episode.path.length - 1]}</Tooltip>
                    </CircleMarker>
                  </>
                )}
              </MapContainer>
            ) : (
              <div className="flex items-center justify-center h-full text-sm text-gray-400">
                Loading Dhaka OpenStreetMap Road Network...
              </div>
            )}

            {/* Floating Map Legend */}
            <div className="absolute bottom-4 left-4 z-[1000] bg-[#0f172a]/90 border border-gray-700 rounded-lg p-2.5 text-[11px] space-y-1 backdrop-blur">
              <div className="font-bold text-gray-200 mb-1">Map Legend</div>
              <div className="flex items-center gap-2"><span className="w-4 h-1 bg-emerald-500 inline-block" /> Selected Route</div>
              <div className="flex items-center gap-2"><span className="w-4 h-1 bg-sky-400 inline-block" /> Alternative Routes</div>
              <div className="flex items-center gap-2"><span className="w-4 h-1 bg-red-500 inline-block" /> Blocked Road</div>
              <div className="flex items-center gap-2"><span className="w-4 h-1 bg-orange-500 inline-block" /> Disrupted Road (Spike)</div>
              <div className="flex items-center gap-2"><span className="w-4 h-1 bg-fuchsia-400 inline-block" /> False Info (Spoofed)</div>
            </div>
          </div>

          {/* Right Results & Event Log Panel */}
          <aside className="w-96 bg-[#111827] border-l border-gray-800 p-3.5 overflow-y-auto space-y-3 text-xs">
            <h3 className="text-xs font-bold uppercase tracking-wider text-cyan-400">Simulation Results</h3>

            {episode ? (
              <>
                <div className="grid grid-cols-2 gap-2">
                  <div className="bg-[#0b0f19] border border-gray-800 rounded-lg p-2.5">
                    <div className="text-[10px] text-gray-400">Actual vs Reported Cost</div>
                    <div className="text-sm font-bold text-amber-300 font-mono">
                      {episode.true_cost} <span className="text-gray-500 text-xs">/ {episode.perceived_cost}</span>
                    </div>
                  </div>
                  <div className="bg-[#0b0f19] border border-gray-800 rounded-lg p-2.5">
                    <div className="text-[10px] text-gray-400">Final Utility (-Cost)</div>
                    <div className="text-sm font-bold text-emerald-400 font-mono">{episode.final_utility}</div>
                  </div>
                  <div className="bg-[#0b0f19] border border-gray-800 rounded-lg p-2.5">
                    <div className="text-[10px] text-gray-400">Visited / Expanded Nodes</div>
                    <div className="text-sm font-bold text-white font-mono">
                      {episode.total_nodes_visited.toLocaleString()} / {episode.total_nodes_expanded.toLocaleString()}
                    </div>
                  </div>
                  <div className="bg-[#0b0f19] border border-gray-800 rounded-lg p-2.5">
                    <div className="text-[10px] text-gray-400">Pruned Nodes / Depth</div>
                    <div className="text-sm font-bold text-sky-300 font-mono">
                      {episode.algorithm === 'alphabeta' && rootCheck
                        ? `${rootCheck.exact_nodes_avoided} (${rootCheck.pruning_pct}%)`
                        : episode.total_nodes_pruned}{' '}
                      • d={episode.algorithm === 'mcts' ? episode.avg_layers_expanded : episode.max_depth_reached}
                    </div>
                  </div>
                  <div className="bg-[#0b0f19] border border-gray-800 rounded-lg p-2.5">
                    <div className="text-[10px] text-gray-400">Distance & Road Safety</div>
                    <div className="text-sm font-bold text-white font-mono">
                      {episode.total_distance_m}m • {episode.avg_road_safety}/100
                    </div>
                  </div>
                  <div className="bg-[#0b0f19] border border-gray-800 rounded-lg p-2.5">
                    <div className="text-[10px] text-gray-400">Execution Time / Rollouts</div>
                    <div className="text-sm font-bold text-cyan-300 font-mono">
                      {episode.total_runtime_ms} ms • R={episode.total_rollouts}
                    </div>
                  </div>
                </div>

                {episode.alternative_routes.length > 0 && (
                  <div className="bg-[#0b0f19] border border-gray-800 rounded-lg p-2.5 space-y-1">
                    <div className="text-[10px] font-bold text-sky-400 uppercase">Alternative Routes Available</div>
                    {episode.alternative_routes.map((a, i) => (
                      <div key={i} className="flex justify-between text-[11px] text-gray-300">
                        <span>{a.label} ({a.path.length} nodes)</span>
                        <span className="font-mono">{a.distance_m} m</span>
                      </div>
                    ))}
                  </div>
                )}
              </>
            ) : (
              <div className="bg-[#0b0f19] border border-gray-800 rounded-lg p-3 text-gray-400">
                Configure source, hospital, disruption scenario, and algorithm, then click{' '}
                <strong className="text-cyan-300">Run Adversarial Simulation</strong>.
              </div>
            )}

            {/* Selected Road / Node Attribute Inspector */}
            {(selectedRoad || selectedNodeInfo) && (
              <div className="bg-[#0b0f19] border border-cyan-800/60 rounded-lg p-2.5 space-y-1">
                <div className="text-[10px] font-bold text-cyan-300 uppercase">Clicked Map Element Inspector</div>
                {selectedRoad && (
                  <div className="text-[11px] text-gray-200 space-y-0.5">
                    <div className="font-semibold">{selectedRoad.name} ({selectedRoad.u} → {selectedRoad.v})</div>
                    <div>Length: {selectedRoad.length_m}m • Safety: {selectedRoad.safety}/100</div>
                    <div>Congestion: {selectedRoad.congestion}% • Waterlog: {selectedRoad.waterlogging}% • Damage: {selectedRoad.damage}%</div>
                  </div>
                )}
                {selectedNodeInfo && (
                  <div className="text-[11px] text-gray-300 pt-1 border-t border-gray-800">
                    Node #{selectedNodeInfo.node_id} ({selectedNodeInfo.lat.toFixed(5)}, {selectedNodeInfo.lng.toFixed(5)})
                  </div>
                )}
              </div>
            )}

            {/* Turn-by-turn Adversarial Event Log */}
            <div>
              <div className="flex justify-between items-center mb-1.5">
                <span className="text-[11px] font-bold uppercase text-rose-400">Adversarial Turn Trace</span>
                <span className="text-[10px] text-gray-400">{episode?.events.length || 0} events</span>
              </div>
              <div className="space-y-1.5 max-h-80 overflow-y-auto pr-1">
                {(episode?.events || []).map((ev, idx) => (
                  <div key={idx} className="bg-[#0b0f19] border border-gray-800 rounded p-2 text-[11px]">
                    <div className="flex justify-between items-center mb-0.5">
                      <span
                        className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${
                          ev.player === 'MAX' ? 'bg-cyan-950 text-cyan-300' : 'bg-rose-950 text-rose-300'
                        }`}
                      >
                        #{ev.step} {ev.player} • {ev.action_label}
                      </span>
                      <span className="font-mono text-[10px] text-gray-400">U={ev.true_utility.toFixed(0)}</span>
                    </div>
                    <div className="text-gray-300">{ev.details}</div>
                    {ev.spoof_info && (
                      <div className="text-[10px] text-fuchsia-300 mt-0.5">
                        Spoofed: Reported Cong={ev.spoof_info.reported_congestion}% vs Actual={ev.spoof_info.actual_congestion}%
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          </aside>
        </div>
      )}

      {/* SUB-TAB 2: ALGORITHM COMPARISON & ROOT INSPECTOR */}
      {subTab === 'comparison' && (
        <div className="flex-1 overflow-y-auto p-5 max-w-7xl mx-auto w-full space-y-5">
          <div className="bg-[#111827] border border-gray-800 rounded-xl p-4 flex flex-wrap items-center justify-between gap-4">
            <div>
              <h3 className="text-sm font-bold text-white">Fair Side-by-Side Comparison (Minimax vs. Alpha-Beta vs. MCTS)</h3>
              <p className="text-xs text-gray-400">
                Evaluates all three algorithms on the exact same {networkSize}-node network, source #{startNode}, destination #{targetNode}, and {disruptionMode} disruption settings.
              </p>
            </div>
            <div className="flex gap-2">
              <button
                onClick={() => runSimulation('compare')}
                disabled={isRunning}
                className="px-3.5 py-2 bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-semibold rounded-lg"
              >
                {isRunning ? 'Running Full Comparison...' : 'Compare Full Episodes (All 3)'}
              </button>
              <button
                onClick={runTreeInspector}
                disabled={isInspecting}
                className="px-3.5 py-2 bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold rounded-lg"
              >
                {isInspecting ? 'Inspecting Root...' : 'Verify Minimax = Alpha-Beta (Root)'}
              </button>
            </div>
          </div>

          {comparisons && (
            <>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <SimpleBarChart
                  title="Execution Time vs. Algorithm"
                  subtitle="Lower is faster (full dispatch mission)"
                  unit=" ms"
                  data={comparisons.map((c) => ({
                    label: c.algorithm.toUpperCase(),
                    value: c.total_runtime_ms,
                    color: c.algorithm === 'alphabeta' ? '#34d399' : c.algorithm === 'minimax' ? '#f87171' : '#38bdf8',
                  }))}
                />
                <SimpleBarChart
                  title="Expanded Nodes vs. Algorithm"
                  subtitle="Internal game-tree nodes expanded"
                  data={comparisons.map((c) => ({
                    label: c.algorithm.toUpperCase(),
                    value: c.total_nodes_expanded,
                    color: c.algorithm === 'alphabeta' ? '#34d399' : c.algorithm === 'minimax' ? '#f87171' : '#38bdf8',
                  }))}
                />
                <SimpleBarChart
                  title="Minimax vs. Alpha-Beta Visited & Pruned"
                  subtitle="Visited nodes compared to Minimax"
                  legend1="Visited Nodes"
                  legend2="Exact Nodes Avoided"
                  data={[
                    { label: 'Minimax', value: comparisons[0]?.total_nodes_visited || 0, color: '#f87171' },
                    {
                      label: 'Alpha-Beta',
                      value: comparisons[1]?.total_nodes_visited || 0,
                      value2: comparisons[1]?.exact_nodes_avoided || 0,
                      color: '#38bdf8',
                      color2: '#34d399',
                    },
                  ]}
                />
              </div>

              <div className="bg-[#111827] border border-gray-800 rounded-xl p-4 overflow-x-auto">
                <table className="w-full text-xs text-left">
                  <thead className="text-gray-400 border-b border-gray-800">
                    <tr>
                      <th className="py-2 pr-4">Algorithm</th>
                      <th className="py-2 pr-4">Goal</th>
                      <th className="py-2 pr-4">Distance (m)</th>
                      <th className="py-2 pr-4">Actual Cost</th>
                      <th className="py-2 pr-4">Final Utility</th>
                      <th className="py-2 pr-4">Visited Nodes</th>
                      <th className="py-2 pr-4">Expanded Nodes</th>
                      <th className="py-2 pr-4">Pruned / Avoided</th>
                      <th className="py-2 pr-4">Depth / Layers</th>
                      <th className="py-2">Time (ms)</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-800">
                    {comparisons.map((c) => (
                      <tr key={c.algorithm}>
                        <td className="py-2 pr-4 font-bold text-white uppercase">{c.algorithm}</td>
                        <td className="py-2 pr-4">{c.reached_goal ? 'YES' : 'NO'}</td>
                        <td className="py-2 pr-4 font-mono">{c.total_distance_m}</td>
                        <td className="py-2 pr-4 font-mono">{c.true_cost}</td>
                        <td className="py-2 pr-4 font-mono text-emerald-400">{c.final_utility}</td>
                        <td className="py-2 pr-4 font-mono">{c.total_nodes_visited.toLocaleString()}</td>
                        <td className="py-2 pr-4 font-mono">{c.total_nodes_expanded.toLocaleString()}</td>
                        <td className="py-2 pr-4 font-mono text-cyan-300">
                          {c.algorithm === 'alphabeta' ? `${c.exact_nodes_avoided} (${c.pruning_pct}%)` : c.total_nodes_pruned}
                        </td>
                        <td className="py-2 pr-4 font-mono">{c.algorithm === 'mcts' ? c.avg_layers_expanded : c.max_depth_reached}</td>
                        <td className="py-2 font-mono">{c.total_runtime_ms}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}

          {inspectData && (
            <div className="space-y-4">
              <div
                className={`rounded-xl border p-3 text-xs font-semibold ${
                  inspectData.values_match_ordered && inspectData.values_match_unordered
                    ? 'bg-emerald-950/40 border-emerald-700 text-emerald-300'
                    : 'bg-rose-950/40 border-rose-700 text-rose-300'
                }`}
              >
                {inspectData.values_match_ordered
                  ? `EQUIVALENCE VERIFIED: Alpha-Beta Pruning produced the exact same optimal value as Minimax on Node #${inspectData.start_node} → #${inspectData.target_node} (depth=${inspectData.depth}).`
                  : 'Value mismatch detected.'}
              </div>

              <div className="bg-[#111827] border border-gray-800 rounded-xl p-4 overflow-x-auto">
                <h4 className="text-xs font-bold text-cyan-400 uppercase mb-2">Single-State Root Decision Table</h4>
                <table className="w-full text-xs text-left">
                  <thead className="text-gray-400 border-b border-gray-800">
                    <tr>
                      <th className="py-1.5 pr-3">Algorithm</th>
                      <th className="py-1.5 pr-3">Best Move</th>
                      <th className="py-1.5 pr-3">Value / Reward</th>
                      <th className="py-1.5 pr-3">Visited</th>
                      <th className="py-1.5 pr-3">Expanded</th>
                      <th className="py-1.5 pr-3">Pruned (Avoided)</th>
                      <th className="py-1.5 pr-3">Depth / Layers</th>
                      <th className="py-1.5">Time (ms)</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-800">
                    {inspectData.rows.map((r: any) => (
                      <tr key={r.algorithm}>
                        <td className="py-1.5 pr-3 font-semibold text-white">{r.algorithm}</td>
                        <td className="py-1.5 pr-3 text-cyan-300 font-mono">{r.best_action}</td>
                        <td className="py-1.5 pr-3 font-mono">{r.value}</td>
                        <td className="py-1.5 pr-3 font-mono">{r.nodes_visited}</td>
                        <td className="py-1.5 pr-3 font-mono">{r.nodes_expanded}</td>
                        <td className="py-1.5 pr-3 font-mono text-emerald-400">
                          {r.exact_nodes_avoided} ({r.pruning_pct}%)
                        </td>
                        <td className="py-1.5 pr-3 font-mono">{r.depth_or_layers}</td>
                        <td className="py-1.5 font-mono">{r.runtime_ms}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="bg-[#111827] border border-gray-800 rounded-xl p-4 overflow-x-auto">
                <h4 className="text-xs font-bold text-amber-400 uppercase mb-2">MCTS Root Child Statistics (UCB1 & Rollout Selection)</h4>
                <table className="w-full text-xs text-left">
                  <thead className="text-gray-400 border-b border-gray-800">
                    <tr>
                      <th className="py-1.5 pr-3">Action</th>
                      <th className="py-1.5 pr-3">Visits (N)</th>
                      <th className="py-1.5 pr-3">Total Reward (U)</th>
                      <th className="py-1.5 pr-3">Avg Reward</th>
                      <th className="py-1.5 pr-3">UCB1</th>
                      <th className="py-1.5">Selected</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-800">
                    {(inspectData.mcts_root_children || []).map((c: any, i: number) => (
                      <tr key={i} className={c.selected ? 'bg-cyan-950/30' : ''}>
                        <td className="py-1.5 pr-3 font-mono text-white">{c.action}</td>
                        <td className="py-1.5 pr-3 font-mono">{c.visits}</td>
                        <td className="py-1.5 pr-3 font-mono">{c.total_reward}</td>
                        <td className="py-1.5 pr-3 font-mono">{c.avg_reward}</td>
                        <td className="py-1.5 pr-3 font-mono">{c.ucb1}</td>
                        <td className="py-1.5 text-emerald-400 font-bold">{c.selected ? 'SELECTED' : ''}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {/* SUB-TAB 3: PRECOMPUTED EXPERIMENTAL BENCHMARKS (200-3000 NODES) */}
      {subTab === 'benchmarks' && (
        <div className="flex-1 overflow-y-auto p-5 max-w-7xl mx-auto w-full space-y-5">
          <div className="bg-amber-950/30 border border-amber-700/60 rounded-xl p-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-sm font-bold text-amber-200">
                Precomputed Offline Experimental Benchmarks (Actual Execution • 200, 500, 1000, 3000 Nodes)
              </h3>
              <p className="text-xs text-amber-200/80">
                Loaded from <code>outputs/benchmarks/benchmark_summary.json</code> — dynamically renders real benchmark data separately from live simulations.
              </p>
            </div>
            <button
              onClick={loadBenchmarks}
              className="px-3 py-1.5 bg-gray-800 hover:bg-gray-700 border border-gray-700 rounded-lg text-xs font-semibold"
            >
              Reload Benchmark Data
            </button>
          </div>

          {/* 7 Required Dynamic Charts */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <SimpleLineChart
              title="1 & 5. Network Size vs. Execution Time (ms)"
              subtitle="Minimax vs. Alpha-Beta vs. MCTS across 200–3000 Dhaka nodes"
              xLabel="Network Size (Nodes)"
              yLabel="Runtime (ms)"
              series={['minimax', 'alphabeta', 'mcts'].map((alg) => ({
                name: alg.toUpperCase(),
                color: alg === 'minimax' ? '#f87171' : alg === 'alphabeta' ? '#34d399' : '#38bdf8',
                points: benchScalability
                  .filter((r) => r.algorithm === alg)
                  .map((r) => ({ x: r.network_size, y: r.runtime_ms })),
              }))}
            />

            <SimpleLineChart
              title="2 & 6. Network Size vs. Node Expansion"
              subtitle="Expanded nodes across 200–3000 Dhaka nodes"
              xLabel="Network Size (Nodes)"
              yLabel="Expanded Nodes"
              series={['minimax', 'alphabeta', 'mcts'].map((alg) => ({
                name: alg.toUpperCase(),
                color: alg === 'minimax' ? '#f87171' : alg === 'alphabeta' ? '#34d399' : '#38bdf8',
                points: benchScalability
                  .filter((r) => r.algorithm === alg)
                  .map((r) => ({ x: r.network_size, y: r.nodes_expanded })),
              }))}
            />

            <SimpleBarChart
              title="3. Minimax vs. Alpha-Beta Visited & Pruned Nodes (Depth 4)"
              subtitle="Exact nodes avoided across 200–3000 nodes"
              legend1="Minimax Visited"
              legend2="Alpha-Beta Ordered Visited"
              data={benchPruningD4.map((p) => ({
                label: `${p.network_size} nodes (${p.pruning_pct_ordered}% pruned)`,
                value: p.minimax_nodes,
                value2: p.ab_ordered_nodes,
                color: '#f87171',
                color2: '#34d399',
              }))}
            />

            <SimpleLineChart
              title="4. MCTS Iterations (50, 100, 200, 500) vs. Average Reward"
              subtitle="Average backpropagated reward across network sizes"
              xLabel="Network Size (Nodes)"
              yLabel="Avg Reward"
              series={[50, 100, 200, 500].map((it, idx) => ({
                name: `${it} Iter`,
                color: ['#fbbf24', '#38bdf8', '#a78bfa', '#34d399'][idx],
                points: benchMcts
                  .filter((r) => r.depth_or_rollouts === it)
                  .map((r) => ({ x: r.network_size, y: r.avg_mcts_reward })),
              }))}
            />

            <SimpleLineChart
              title="7. MCTS Search Depth & Expansion Layers (50–500 Iter)"
              subtitle="Average maximum tree depth expanded per decision"
              xLabel="Network Size (Nodes)"
              yLabel="Tree Depth"
              series={[50, 100, 200, 500].map((it, idx) => ({
                name: `${it} Iter`,
                color: ['#fbbf24', '#38bdf8', '#a78bfa', '#34d399'][idx],
                points: benchMcts
                  .filter((r) => r.depth_or_rollouts === it)
                  .map((r) => ({ x: r.network_size, y: r.layers_expanded })),
              }))}
            />

            <SimpleBarChart
              title="MCTS Total Rollout Statistics (500-Node & 3000-Node)"
              subtitle="Total rollouts executed across 50, 100, 200, 500 budgets"
              data={benchMcts
                .filter((r) => r.network_size === 500 || r.network_size === 3000)
                .map((r) => ({
                  label: `N=${r.network_size} • ${r.depth_or_rollouts} iter`,
                  value: r.total_rollouts,
                  color: r.network_size === 500 ? '#38bdf8' : '#a78bfa',
                }))}
            />
          </div>

          {/* Pre-rendered High-Resolution Publication Charts */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {(benchmarkData?.charts || []).map((c) => (
              <div key={c.id} className="bg-[#111827] border border-gray-800 rounded-xl p-3">
                <div className="text-xs font-bold text-gray-200 mb-2">{c.title}</div>
                <img src={c.url} alt={c.title} className="w-full rounded-lg border border-gray-800" />
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
