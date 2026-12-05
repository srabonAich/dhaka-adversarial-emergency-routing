import React, { useState, useEffect, useRef, useCallback } from 'react';
import { Header } from './components/Header';
import { ControlPanel } from './components/ControlPanel';
import { MapViewer } from './components/MapViewer';
import { CSPInspector } from './components/CSPInspector';
import { CSPFormulationModal } from './components/CSPFormulationModal';
import { SearchTreeModal } from './components/SearchTreeModal';
import { Lab3Workspace } from './components/Lab3Workspace';
import {
  EmergencyIncident,
  ResourceCenter,
  CSPSolution,
  CSPTraceEvent,
  RouteInfo,
  ClickMode,
  EmergencyCategory,
  BenchmarkResponse,
  RoadBlockConstraint,
  CSPSolveRequest,
  FormulationSnapshot,
} from './types';

export const App: React.FC = () => {
  // Top-level Lab 2 vs Lab 3 Switcher (sharing the exact same Dhaka road network)
  const [activeLab, setActiveLab] = useState<'lab2' | 'lab3'>('lab3');

  // Scenario State (Fixed 30 Real Centers across all scales)
  const [scale, setScale] = useState<string>('Small');
  const [incidents, setIncidents] = useState<EmergencyIncident[]>([]);
  const [centers, setCenters] = useState<ResourceCenter[]>([]);
  const [roadblocks, setRoadblocks] = useState<RoadBlockConstraint[]>([]);

  // Interaction Mode State
  const [clickMode, setClickMode] = useState<ClickMode>('inspect');
  const [newIncidentCategory, setNewIncidentCategory] = useState<EmergencyCategory>('Fire');
  const [newIncidentPriority, setNewIncidentPriority] = useState<number>(4);

  // Formal CSP Formulation Modal State
  const [formulation, setFormulation] = useState<FormulationSnapshot | null>(null);
  const [isFormulationModalOpen, setIsFormulationModalOpen] = useState<boolean>(false);
  const [isTreeSimulatorOpen, setIsTreeSimulatorOpen] = useState<boolean>(false);

  // CSP Solver Configuration (3 Main Algorithms + Consistency + Heuristics)
  const [solveRequest, setSolveRequest] = useState<CSPSolveRequest>({
    algorithm: 'backjumping',
    use_node_consistency: true,
    use_ac3: true,
    use_path_consistency: false,
    inference: 'forward_checking',
    var_heuristic: 'mrv_degree',
    val_heuristic: 'lcv',
    max_steps: 300,
    initial_strategy: 'nearest',
    random_walk_prob: 0.05,
    allow_random_restart: true,
    time_limit_sec: 15.0,
  });
  const [isSolving, setIsSolving] = useState<boolean>(false);

  // Solution & Step-by-Step Animation State
  const [solution, setSolution] = useState<CSPSolution | null>(null);
  const [currentStep, setCurrentStep] = useState<number>(0);
  const [isPlaying, setIsPlaying] = useState<boolean>(false);
  const [speed, setSpeed] = useState<number>(10);
  const [animationCompleted, setAnimationCompleted] = useState<boolean>(false);

  // Benchmark State (inside CSPInspector Drawer)
  const [benchmarkData, setBenchmarkData] = useState<BenchmarkResponse | null>(null);
  const [isBenchmarkLoading, setIsBenchmarkLoading] = useState<boolean>(false);

  // Animation Timer Reference
  const timerRef = useRef<any>(null);

  // Fetch Formulation Snapshot from Backend
  const fetchFormulation = useCallback(async () => {
    try {
      const res = await fetch('/api/csp/formulation');
      if (res.ok) {
        const data: FormulationSnapshot = await res.json();
        setFormulation(data);
      }
    } catch (err) {
      console.error('Failed to load CSP formulation snapshot:', err);
    }
  }, []);

  // Load Initial State from Backend
  const fetchInitData = useCallback(async () => {
    try {
      const res = await fetch('/api/init');
      const data = await res.json();
      setScale(data.scale || 'Small');
      setIncidents(data.incidents || []);
      setCenters(data.centers || []);
      setRoadblocks(data.roadblocks || []);
      await fetchFormulation();
    } catch (err) {
      console.error('Failed to load initial data from backend:', err);
    }
  }, [fetchFormulation]);

  useEffect(() => {
    fetchInitData();
  }, [fetchInitData]);

  // Handle Scenario Scale Change (Preserves same 30 Centers, scales capacity)
  const handleScaleChange = async (newScale: string) => {
    setIsPlaying(false);
    if (newScale !== 'Small') {
      setIsTreeSimulatorOpen(false);
    }
    if (timerRef.current) clearTimeout(timerRef.current);
    setSolution(null);
    setCurrentStep(0);
    setAnimationCompleted(false);

    try {
      const res = await fetch('/api/generate-scale', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scale: newScale }),
      });
      const data = await res.json();
      setScale(data.scale);
      setIncidents(data.incidents);
      setCenters(data.centers);
      setRoadblocks([]);
      await fetchFormulation();
    } catch (err) {
      console.error('Error switching scale:', err);
    }
  };

  // Update Solver Request Parameters
  const handleUpdateSolveRequest = (updates: Partial<CSPSolveRequest>) => {
    setSolveRequest((prev) => ({ ...prev, ...updates }));
  };

  // Execute CSP Solve
  const handleSolveCSP = async () => {
    setIsSolving(true);
    setIsPlaying(false);
    if (timerRef.current) clearTimeout(timerRef.current);
    setCurrentStep(0);
    setAnimationCompleted(false);

    try {
      const res = await fetch('/api/solve-csp', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(solveRequest),
      });

      if (!res.ok) {
        throw new Error(`HTTP error ${res.status}`);
      }

      const sol: CSPSolution = await res.json();
      setSolution(sol);
      setCurrentStep(1);
      setIsPlaying(true);
      await fetchFormulation();
    } catch (err) {
      console.error('Error running CSP solver:', err);
      alert('Failed to solve CSP. Check backend server logs.');
    } finally {
      setIsSolving(false);
    }
  };

  // Step-by-Step Animation Loop
  useEffect(() => {
    if (!isPlaying || !solution || !solution.trace_events) return;

    const total = solution.trace_events.length;
    if (currentStep >= total) {
      setIsPlaying(false);
      setAnimationCompleted(true);
      return;
    }

    const delay = Math.max(6, Math.round(500 / speed));

    timerRef.current = setTimeout(() => {
      setCurrentStep((prev) => {
        const next = prev + 1;
        if (next >= total) {
          setIsPlaying(false);
          setAnimationCompleted(true);
        }
        return next;
      });
    }, delay);

    return () => {
      if (timerRef.current) clearTimeout(timerRef.current);
    };
  }, [isPlaying, currentStep, speed, solution]);

  // Animation Controls
  const handleTogglePlay = () => {
    if (currentStep >= (solution?.trace_events.length || 0)) {
      setCurrentStep(0);
      setAnimationCompleted(false);
    }
    setIsPlaying((prev) => !prev);
  };

  const handleStepForward = () => {
    if (!solution || !solution.trace_events) return;
    setIsPlaying(false);
    if (timerRef.current) clearTimeout(timerRef.current);
    setCurrentStep((prev) => {
      const next = Math.min(solution.trace_events.length, prev + 1);
      if (next >= solution.trace_events.length) {
        setAnimationCompleted(true);
      }
      return next;
    });
  };

  const handleStepBackward = () => {
    if (!solution || !solution.trace_events) return;
    setIsPlaying(false);
    if (timerRef.current) clearTimeout(timerRef.current);
    setCurrentStep((prev) => Math.max(0, prev - 1));
    setAnimationCompleted(false);
  };

  const handleSkipToEnd = () => {
    if (!solution || !solution.trace_events) return;
    setIsPlaying(false);
    if (timerRef.current) clearTimeout(timerRef.current);
    setCurrentStep(solution.trace_events.length);
    setAnimationCompleted(true);
  };

  const handleResetAnimation = () => {
    setIsPlaying(false);
    if (timerRef.current) clearTimeout(timerRef.current);
    setCurrentStep(0);
    setAnimationCompleted(false);
  };

  // Reset Entire Scenario
  const handleResetScenario = async () => {
    setIsPlaying(false);
    if (timerRef.current) clearTimeout(timerRef.current);
    setSolution(null);
    setCurrentStep(0);
    setAnimationCompleted(false);
    setRoadblocks([]);

    try {
      const res = await fetch('/api/reset', { method: 'POST' });
      if (res.ok) {
        await fetchInitData();
      }
    } catch (err) {
      console.error('Error resetting scenario:', err);
    }
  };

  // Road Constraint Application (Block, Heavy Traffic 4x, Congestion 2.5x, Hazard, Clear)
  const handleApplyRoadConstraint = async (params: {
    u?: number;
    v?: number;
    lat?: number;
    lng?: number;
    action: string;
  }) => {
    try {
      const res = await fetch('/api/constraints/road', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          u: params.u,
          v: params.v,
          lat: params.lat,
          lng: params.lng,
          action: params.action,
          corridor_radius_meters: 180.0,
        }),
      });
      const data = await res.json();
      if (data.success) {
        setRoadblocks(data.active_roadblocks || []);
        // Invalidate current routes to encourage re-solving with visible detours
        setSolution(null);
        setCurrentStep(0);
        setAnimationCompleted(false);
        setClickMode('inspect');
        await fetchFormulation();
      }
    } catch (err) {
      console.error('Error applying road constraint:', err);
    }
  };

  // Clear All Road Closures
  const handleClearAllRoadblocks = async () => {
    try {
      const res = await fetch('/api/constraints/road/clear-all', { method: 'POST' });
      const data = await res.json();
      if (data.success) {
        setRoadblocks([]);
        setSolution(null);
        setCurrentStep(0);
        setAnimationCompleted(false);
        await fetchFormulation();
      }
    } catch (err) {
      console.error('Error clearing road closures:', err);
    }
  };

  // Incident Escalation Handler ("Worsening Situation")
  const handleIncidentClick = async (incident: EmergencyIncident) => {
    if (
      clickMode === 'escalate' ||
      window.confirm(`Escalate ${incident.title} (Request Urgent Backup Units)?`)
    ) {
      try {
        const res = await fetch('/api/escalate-incident', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            incident_id: incident.id,
            repair_method: 'min_conflicts',
          }),
        });
        const data = await res.json();
        if (data.success) {
          setIncidents(data.incidents);
          const repSol = data.solution || data.repaired_solution;
          if (repSol) {
            setSolution(repSol);
            setCurrentStep(repSol.trace_events.length);
            setAnimationCompleted(true);
          } else {
            setSolution(null);
            setCurrentStep(0);
            setAnimationCompleted(false);
          }
          await fetchFormulation();
        }
      } catch (err) {
        console.error('Error escalating incident:', err);
      }
    }
  };

  // Resource Center Click Handler (Toggle Operational C7)
  const handleCenterClick = async (center: ResourceCenter) => {
    if (clickMode === 'toggle_center') {
      try {
        const res = await fetch('/api/constraints/center', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ center_id: center.id }),
        });
        const data = await res.json();
        if (data.success) {
          setCenters(data.centers);
          setSolution(null);
          setCurrentStep(0);
          setAnimationCompleted(false);
          await fetchFormulation();
        }
      } catch (err) {
        console.error('Error toggling center operational state:', err);
      }
    }
  };

  // Map Click Handler
  const handleMapClick = async (lat: number, lng: number) => {
    if (clickMode === 'constrain_road') {
      await handleApplyRoadConstraint({ lat, lng, action: 'block' });
    } else if (clickMode === 'add_incident') {
      try {
        const res = await fetch('/api/add-incident', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            category: newIncidentCategory,
            priority: newIncidentPriority,
            lat,
            lng,
          }),
        });
        const data = await res.json();
        if (data.success) {
          setIncidents(data.incidents);
          setSolution(null);
          setCurrentStep(0);
          setAnimationCompleted(false);
          setClickMode('inspect');
          await fetchFormulation();
        }
      } catch (err) {
        console.error('Error adding incident:', err);
      }
    }
  };

  // Run Benchmark across all 6 configurations
  const handleRunBenchmark = async (targetScale: string) => {
    setIsBenchmarkLoading(true);
    try {
      const res = await fetch('/api/benchmark', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scale: targetScale }),
      });
      const data: BenchmarkResponse = await res.json();
      setBenchmarkData(data);
    } catch (err) {
      console.error('Error running benchmark:', err);
    } finally {
      setIsBenchmarkLoading(false);
    }
  };

  // Active Routes (Street-following coordinates)
  const activeRoutesToRender: RouteInfo[] = React.useMemo(() => {
    if (!solution || !solution.routes) return [];
    if (animationCompleted || currentStep >= (solution.trace_events.length || 0)) {
      return solution.routes;
    }
    const assignedVarIds = new Set<string>();
    const traceSlice = solution.trace_events.slice(0, currentStep);
    traceSlice.forEach((evt) => {
      if (
        (evt.event_type === 'ASSIGN_SUCCESS' || evt.event_type === 'LOCAL_REPAIR') &&
        evt.var_id
      ) {
        assignedVarIds.add(evt.var_id);
      } else if (
        (evt.event_type === 'BACKTRACK' || evt.event_type === 'CBJ_BACKJUMP') &&
        evt.var_id
      ) {
        assignedVarIds.delete(evt.var_id);
        if (evt.skipped_vars) {
          evt.skipped_vars.forEach((sv) => assignedVarIds.delete(sv));
        }
      }
    });

    return solution.routes.filter((r) => assignedVarIds.has(r.var_id));
  }, [solution, currentStep, animationCompleted]);

  // Current Trace Event
  const currentTraceEvent = React.useMemo(() => {
    if (!solution || !solution.trace_events || currentStep === 0) return null;
    return solution.trace_events[currentStep - 1] || null;
  }, [solution, currentStep]);

  return (
    <div className="flex flex-col w-screen h-screen bg-[#0b0f19] text-gray-100 overflow-hidden">
      {/* Unified Lab 2 + Lab 3 Switcher Bar */}
      <div className="h-9 bg-[#070b14] border-b border-gray-800 px-4 flex items-center justify-between text-xs shrink-0">
        <div className="flex items-center gap-2">
          <span className="text-[10px] font-bold uppercase tracking-wider text-cyan-400">
            Dhaka Emergency AI Platform
          </span>
          <span className="text-gray-600">|</span>
          <span className="text-[11px] text-gray-400">
            Shared Dhaka OSMnx Road Network (24,314 Nodes • 60,251 Edges • 30 Real Centers)
          </span>
        </div>
        <div className="flex items-center gap-1.5">
          <button
            onClick={() => setActiveLab('lab2')}
            className={`px-3 py-1 rounded text-[11px] font-semibold transition ${
              activeLab === 'lab2'
                ? 'bg-indigo-600 text-white shadow'
                : 'bg-gray-800/80 text-gray-300 hover:bg-gray-700'
            }`}
          >
            Lab 2: CSP Resource Allocation
          </button>
          <button
            onClick={() => setActiveLab('lab3')}
            className={`px-3 py-1 rounded text-[11px] font-semibold transition ${
              activeLab === 'lab3'
                ? 'bg-cyan-600 text-white shadow'
                : 'bg-gray-800/80 text-gray-300 hover:bg-gray-700'
            }`}
          >
            Lab 3: Adversarial Emergency Routing
          </button>
        </div>
      </div>

      {activeLab === 'lab3' ? (
        <div className="flex-1 flex flex-col h-[calc(100vh-36px)] overflow-hidden">
          <Lab3Workspace />
        </div>
      ) : (
        <>
          {/* Top Header */}
          <Header
            scale={scale}
            incidents={incidents}
            centers={centers}
            solution={solution}
            isSolving={isSolving}
            isPlaying={isPlaying}
            animationCompleted={animationCompleted}
            onOpenFormulation={() => setIsFormulationModalOpen(true)}
            onOpenTreeSimulator={() => {
              if (scale === 'Small') setIsTreeSimulatorOpen(true);
            }}
            activeRoadblocksCount={roadblocks.length}
          />

          {/* Main Full-Screen GIS Map Layout with Left Sidebar and Right Telemetry Drawer */}
          <div className="flex flex-1 w-full h-[calc(100vh-100px)] relative overflow-hidden">
        {/* Left Sidebar Control Panel */}
        <ControlPanel
          scale={scale}
          onScaleChange={handleScaleChange}
          clickMode={clickMode}
          onClickModeChange={setClickMode}
          solveRequest={solveRequest}
          onUpdateSolveRequest={handleUpdateSolveRequest}
          onSolve={handleSolveCSP}
          onReset={handleResetScenario}
          onOpenFormulation={() => setIsFormulationModalOpen(true)}
          onOpenTreeSimulator={() => {
            if (scale === 'Small') setIsTreeSimulatorOpen(true);
          }}
          onClearAllRoadblocks={handleClearAllRoadblocks}
          activeRoadblocksCount={roadblocks.length}
          isSolving={isSolving}
          solution={solution}
          currentStep={currentStep}
          totalSteps={solution?.trace_events.length || 0}
          isPlaying={isPlaying}
          speed={speed}
          onTogglePlay={handleTogglePlay}
          onStepForward={handleStepForward}
          onStepBackward={handleStepBackward}
          onSkipToEnd={handleSkipToEnd}
          onResetAnimation={handleResetAnimation}
          onSpeedChange={setSpeed}
          newIncidentCategory={newIncidentCategory}
          onNewIncidentCategoryChange={setNewIncidentCategory}
          newIncidentPriority={newIncidentPriority}
          onNewIncidentPriorityChange={setNewIncidentPriority}
        />

        {/* Central Full-Screen Dhaka GIS Map */}
        <div className="flex-1 h-full relative overflow-hidden bg-[#0d131f] z-0">
          <MapViewer
            incidents={incidents}
            centers={centers}
            activeRoutes={activeRoutesToRender}
            currentTraceEvent={currentTraceEvent}
            animationCompleted={animationCompleted}
            clickMode={clickMode}
            onMapClick={handleMapClick}
            onIncidentClick={handleIncidentClick}
            onCenterClick={handleCenterClick}
            roadblocks={roadblocks}
            onApplyRoadConstraint={handleApplyRoadConstraint}
          />

          {/* Click Mode Prompt Banner */}
          {clickMode !== 'inspect' && (
            <div className="absolute top-4 left-1/2 -translate-x-1/2 z-[1000] bg-amber-500/95 text-black px-4 py-1.5 rounded-full font-bold text-xs shadow-2xl animate-bounce flex items-center gap-2">
              <span>Tool Active:</span>
              <span className="uppercase">{clickMode.replace('_', ' ')}</span>
              <span>— Click map/marker to execute</span>
              <button
                onClick={() => setClickMode('inspect')}
                className="ml-2 bg-black/80 text-white rounded-full px-2 py-0.5 text-[10px] hover:bg-black"
              >
                Cancel
              </button>
            </div>
          )}
        </div>

        {/* Right Telemetry Drawer: 2 Tabs (Live CSP Log & Benchmark Table) */}
        <CSPInspector
          events={solution?.trace_events || []}
          currentStep={currentStep}
          solution={solution}
          incidents={incidents}
          scale={scale}
          onRunBenchmark={handleRunBenchmark}
          benchmarkData={benchmarkData}
          isBenchmarkLoading={isBenchmarkLoading}
        />
      </div>

      {/* Formal CSP Formulation Modal */}
      <CSPFormulationModal
        isOpen={isFormulationModalOpen}
        onClose={() => setIsFormulationModalOpen(false)}
        formulation={formulation}
      />

      {/* BT vs. CBJ Search Tree Simulator Modal (Small Scale Only) */}
      <SearchTreeModal
        isOpen={isTreeSimulatorOpen}
        onClose={() => setIsTreeSimulatorOpen(false)}
        incidents={incidents}
        scale={scale}
      />
        </>
      )}
    </div>
  );
};
