import React from 'react';
import {
  Play,
  Pause,
  SkipForward,
  SkipBack,
  FastForward,
  RotateCcw,
  Gauge,
  PlusCircle,
  AlertTriangle,
  ShieldAlert,
  Sliders,
  Flame,
  CheckCircle2,
  Sigma,
  Zap,
  Repeat,
  Trash2,
  GitBranch,
} from 'lucide-react';
import {
  ClickMode,
  EmergencyCategory,
  CSPInference,
  VarHeuristic,
  ValHeuristic,
  CSPSolveRequest,
  CSPSolution,
} from '../types';

interface ControlPanelProps {
  scale: string;
  onScaleChange: (scale: string) => void;
  clickMode: ClickMode;
  onClickModeChange: (mode: ClickMode) => void;

  solveRequest: CSPSolveRequest;
  onUpdateSolveRequest: (updates: Partial<CSPSolveRequest>) => void;

  onSolve: () => void;
  onReset: () => void;
  onOpenFormulation: () => void;
  onOpenTreeSimulator: () => void;
  onClearAllRoadblocks: () => void;
  activeRoadblocksCount: number;
  isSolving: boolean;

  // Animation Controls
  solution: CSPSolution | null;
  currentStep: number;
  totalSteps: number;
  isPlaying: boolean;
  speed: number;
  onTogglePlay: () => void;
  onStepForward: () => void;
  onStepBackward: () => void;
  onSkipToEnd: () => void;
  onResetAnimation: () => void;
  onSpeedChange: (speed: number) => void;

  // Add Incident Options
  newIncidentCategory: EmergencyCategory;
  onNewIncidentCategoryChange: (cat: EmergencyCategory) => void;
  newIncidentPriority: number;
  onNewIncidentPriorityChange: (prio: number) => void;
}

export const ControlPanel: React.FC<ControlPanelProps> = ({
  scale,
  onScaleChange,
  clickMode,
  onClickModeChange,
  solveRequest,
  onUpdateSolveRequest,
  onSolve,
  onReset,
  onOpenFormulation,
  onOpenTreeSimulator,
  onClearAllRoadblocks,
  activeRoadblocksCount,
  isSolving,
  solution,
  currentStep,
  totalSteps,
  isPlaying,
  speed,
  onTogglePlay,
  onStepForward,
  onStepBackward,
  onSkipToEnd,
  onResetAnimation,
  onSpeedChange,
  newIncidentCategory,
  onNewIncidentCategoryChange,
  newIncidentPriority,
  onNewIncidentPriorityChange,
}) => {
  const categories: EmergencyCategory[] = [
    'Medical Emergency',
    'Fire',
    'Accident',
    'Flood',
    'Earthquake',
    'Crime',
    'Other',
  ];

  const progressPct =
    totalSteps > 0 ? Math.min(100, Math.round((currentStep / totalSteps) * 100)) : 0;

  return (
    <aside className="w-80 h-full bg-[#111827] border-r border-[#1f2937] flex flex-col justify-between overflow-y-auto text-sm z-10 shadow-2xl">
      <div className="p-4 space-y-4">
        {/* 1. Scale Presets (30 Fixed Real Centers) */}
        <div>
          <div className="flex items-center justify-between mb-1.5">
            <label className="text-[11px] font-bold uppercase tracking-wider text-gray-400">
              1. Problem Scale
            </label>
            <span className="text-[10px] text-cyan-400 font-mono">
              30 Real Centers
            </span>
          </div>
          <div className="grid grid-cols-3 gap-1.5 bg-[#0b0f19] p-1 rounded-lg border border-gray-800">
            {(['Small', 'Medium', 'Large'] as const).map((s) => (
              <button
                key={s}
                onClick={() => onScaleChange(s)}
                className={`py-1.5 px-1 text-xs font-semibold rounded-md transition text-center ${
                  scale === s
                    ? 'bg-cyan-600 text-white shadow'
                    : 'text-gray-400 hover:text-gray-200 hover:bg-gray-800'
                }`}
              >
                <div>{s}</div>
                <div className="text-[9px] font-normal opacity-80">
                  {s === 'Small' ? '25 Inc.' : s === 'Medium' ? '120 Inc.' : '220 Inc.'}
                </div>
              </button>
            ))}
          </div>
        </div>

        {/* 2. Interactive Map Tool & Road Constraint */}
        <div>
          <div className="flex items-center justify-between mb-1.5">
            <label className="text-[11px] font-bold uppercase tracking-wider text-gray-400">
              2. Map Interaction Tool
            </label>
            {activeRoadblocksCount > 0 && (
              <button
                onClick={onClearAllRoadblocks}
                className="text-[10px] text-red-400 hover:text-red-300 flex items-center gap-1 font-semibold"
                title="Clear all road blocks and traffic delays"
              >
                <Trash2 className="w-3 h-3" />
                Clear Closures ({activeRoadblocksCount})
              </button>
            )}
          </div>

          <div className="space-y-1 bg-[#0b0f19] p-1.5 rounded-lg border border-gray-800">
            <button
              onClick={() => onClickModeChange('inspect')}
              className={`w-full text-left px-2 py-1.5 rounded text-xs flex items-center justify-between transition ${
                clickMode === 'inspect'
                  ? 'bg-gray-700/80 text-cyan-300 font-semibold'
                  : 'text-gray-400 hover:bg-gray-800'
              }`}
            >
              <span>Normal / Inspect</span>
              <CheckCircle2 className="w-3.5 h-3.5 opacity-60" />
            </button>

            <button
              onClick={() => onClickModeChange('constrain_road')}
              className={`w-full text-left px-2 py-1.5 rounded text-xs flex items-center justify-between transition ${
                clickMode === 'constrain_road'
                  ? 'bg-red-950/80 text-red-300 font-semibold border border-red-600/50'
                  : 'text-gray-400 hover:bg-gray-800'
              }`}
            >
              <span className="flex items-center gap-1.5">
                <AlertTriangle className="w-3.5 h-3.5 text-red-400" />
                Constrain Road (Click Map)
              </span>
              <span className="text-[9px] bg-red-950 px-1.5 py-0.5 rounded text-red-300 font-mono">
                C4/Delay
              </span>
            </button>

            <button
              onClick={() => onClickModeChange('escalate')}
              className={`w-full text-left px-2 py-1.5 rounded text-xs flex items-center justify-between transition ${
                clickMode === 'escalate'
                  ? 'bg-orange-950/80 text-orange-300 font-semibold border border-orange-600/50'
                  : 'text-gray-400 hover:bg-gray-800'
              }`}
            >
              <span className="flex items-center gap-1.5">
                <Flame className="w-3.5 h-3.5 text-orange-400" />
                Escalate Incident
              </span>
              <span className="text-[9px] bg-orange-950 px-1.5 py-0.5 rounded text-orange-300 font-mono">
                Click Inc
              </span>
            </button>

            <button
              onClick={() => onClickModeChange('add_incident')}
              className={`w-full text-left px-2 py-1.5 rounded text-xs flex items-center justify-between transition ${
                clickMode === 'add_incident'
                  ? 'bg-amber-950/80 text-amber-300 font-semibold border border-amber-600/50'
                  : 'text-gray-400 hover:bg-gray-800'
              }`}
            >
              <span className="flex items-center gap-1.5">
                <PlusCircle className="w-3.5 h-3.5 text-amber-400" />
                Add Incident (Snap to Road)
              </span>
              <span className="text-[9px] bg-amber-950 px-1.5 py-0.5 rounded text-amber-300 font-mono">
                Click Map
              </span>
            </button>

            <button
              onClick={() => onClickModeChange('toggle_center')}
              className={`w-full text-left px-2 py-1.5 rounded text-xs flex items-center justify-between transition ${
                clickMode === 'toggle_center'
                  ? 'bg-purple-950/80 text-purple-300 font-semibold border border-purple-600/50'
                  : 'text-gray-400 hover:bg-gray-800'
              }`}
            >
              <span className="flex items-center gap-1.5">
                <ShieldAlert className="w-3.5 h-3.5 text-purple-400" />
                Toggle Center Offline
              </span>
              <span className="text-[9px] bg-purple-950 px-1.5 py-0.5 rounded text-purple-300 font-mono">
                C7 Test
              </span>
            </button>
          </div>
        </div>

        {/* Add Incident Form (if active) */}
        {clickMode === 'add_incident' && (
          <div className="bg-amber-950/20 border border-amber-600/30 p-2.5 rounded-lg space-y-2">
            <span className="text-[10px] font-bold text-amber-300 uppercase tracking-wide block">
              New Incident Configuration:
            </span>
            <div>
              <label className="text-[10px] text-gray-400 block mb-0.5">Category</label>
              <select
                value={newIncidentCategory}
                onChange={(e) =>
                  onNewIncidentCategoryChange(e.target.value as EmergencyCategory)
                }
                className="w-full bg-[#0b0f19] border border-gray-700 rounded px-2 py-1 text-xs text-gray-200"
              >
                {categories.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <div className="flex justify-between text-[10px] text-gray-400 mb-0.5">
                <span>Priority:</span>
                <span className="font-bold text-amber-300">
                  {newIncidentPriority} ({newIncidentPriority === 5 ? 'Critical' : newIncidentPriority >= 3 ? 'High' : 'Low'})
                </span>
              </div>
              <input
                type="range"
                min={1}
                max={5}
                value={newIncidentPriority}
                onChange={(e) => onNewIncidentPriorityChange(Number(e.target.value))}
                className="w-full accent-amber-500 cursor-pointer"
              />
            </div>
            <p className="text-[10px] text-gray-400 italic">
              Click anywhere on the map to snap an emergency directly onto the road!
            </p>
          </div>
        )}

        {/* 3. CSP Solver Algorithm Selection */}
        <div>
          <label className="text-[11px] font-bold uppercase tracking-wider text-gray-400 block mb-1.5">
            3. CSP Solver Algorithm
          </label>

          {/* 3 Main Algorithm Tabs */}
          <div className="grid grid-cols-3 gap-1 bg-[#0b0f19] p-1 rounded-lg border border-gray-800 mb-2">
            <button
              onClick={() => onUpdateSolveRequest({ algorithm: 'backtracking' })}
              className={`py-1.5 px-1 text-[11px] font-semibold rounded transition text-center ${
                solveRequest.algorithm === 'backtracking'
                  ? 'bg-indigo-600 text-white shadow'
                  : 'text-gray-400 hover:text-gray-200'
              }`}
            >
              Backtracking
            </button>
            <button
              onClick={() => onUpdateSolveRequest({ algorithm: 'backjumping' })}
              className={`py-1.5 px-1 text-[11px] font-semibold rounded transition text-center ${
                solveRequest.algorithm === 'backjumping'
                  ? 'bg-amber-600 text-white shadow'
                  : 'text-gray-400 hover:text-gray-200'
              }`}
            >
              Backjumping
            </button>
            <button
              onClick={() => onUpdateSolveRequest({ algorithm: 'min_conflicts' })}
              className={`py-1.5 px-1 text-[11px] font-semibold rounded transition text-center ${
                solveRequest.algorithm === 'min_conflicts'
                  ? 'bg-emerald-600 text-white shadow'
                  : 'text-gray-400 hover:text-gray-200'
              }`}
            >
              Min-Conflicts
            </button>
          </div>

          {/* Pre-Search Consistency Checkboxes */}
          <div className="bg-[#0b0f19] p-2.5 rounded-lg border border-gray-800 space-y-1.5 mb-2">
            <span className="text-[10px] font-bold text-gray-400 uppercase tracking-wide flex items-center gap-1">
              <Zap className="w-3 h-3 text-yellow-400" />
              Pre-Search Consistency:
            </span>
            <label className="flex items-center justify-between text-xs text-gray-300 cursor-pointer">
              <span>Node Consistency (Unary C1-C7)</span>
              <input
                type="checkbox"
                checked={solveRequest.use_node_consistency}
                onChange={(e) =>
                  onUpdateSolveRequest({ use_node_consistency: e.target.checked })
                }
                className="accent-yellow-500 rounded"
              />
            </label>
            <label className="flex items-center justify-between text-xs text-gray-300 cursor-pointer">
              <span>Arc Consistency (AC-3)</span>
              <input
                type="checkbox"
                checked={solveRequest.use_ac3}
                onChange={(e) => onUpdateSolveRequest({ use_ac3: e.target.checked })}
                className="accent-indigo-500 rounded"
              />
            </label>
            <label className="flex items-center justify-between text-xs text-gray-300 cursor-pointer">
              <span>Path Consistency (3-Consistency)</span>
              <input
                type="checkbox"
                checked={solveRequest.use_path_consistency}
                onChange={(e) =>
                  onUpdateSolveRequest({ use_path_consistency: e.target.checked })
                }
                className="accent-purple-500 rounded"
              />
            </label>
          </div>

          {/* Search Heuristics */}
          {solveRequest.algorithm === 'min_conflicts' ? (
            <div className="bg-emerald-950/20 border border-emerald-600/30 p-2.5 rounded-lg space-y-2">
              <span className="text-[10px] font-bold text-emerald-400 uppercase tracking-wide flex items-center gap-1">
                <Repeat className="w-3 h-3 text-emerald-400" />
                Min-Conflicts Parameters:
              </span>
              <div>
                <div className="flex justify-between text-[10px] text-gray-400 mb-0.5">
                  <span>Max Steps:</span>
                  <span className="font-bold text-emerald-300">{solveRequest.max_steps}</span>
                </div>
                <input
                  type="range"
                  min={50}
                  max={800}
                  step={50}
                  value={solveRequest.max_steps}
                  onChange={(e) => onUpdateSolveRequest({ max_steps: Number(e.target.value) })}
                  className="w-full accent-emerald-500 cursor-pointer"
                />
              </div>
              <label className="flex items-center justify-between text-xs text-gray-300 cursor-pointer">
                <span>Plateau Random Restart</span>
                <input
                  type="checkbox"
                  checked={solveRequest.allow_random_restart}
                  onChange={(e) =>
                    onUpdateSolveRequest({ allow_random_restart: e.target.checked })
                  }
                  className="accent-emerald-500 rounded"
                />
              </label>
            </div>
          ) : (
            <div className="bg-[#0b0f19] p-2.5 rounded-lg border border-gray-800 space-y-2">
              <span className="text-[10px] font-bold text-gray-400 uppercase tracking-wide flex items-center gap-1">
                <Sliders className="w-3 h-3 text-cyan-400" />
                Search Look-Ahead & Heuristics:
              </span>
              <div>
                <label className="text-[10px] text-gray-400 block mb-0.5">Inference</label>
                <select
                  value={solveRequest.inference}
                  onChange={(e) =>
                    onUpdateSolveRequest({ inference: e.target.value as CSPInference })
                  }
                  className="w-full bg-[#111827] border border-gray-700 rounded px-2 py-1 text-xs text-gray-200"
                >
                  <option value="forward_checking">Forward Checking (FC)</option>
                  <option value="mac">Maintaining Arc Consistency (MAC)</option>
                  <option value="none">None (Standard Backtrack)</option>
                </select>
              </div>
              <div>
                <label className="text-[10px] text-gray-400 block mb-0.5">Variable Selection</label>
                <select
                  value={solveRequest.var_heuristic}
                  onChange={(e) =>
                    onUpdateSolveRequest({ var_heuristic: e.target.value as VarHeuristic })
                  }
                  className="w-full bg-[#111827] border border-gray-700 rounded px-2 py-1 text-xs text-gray-200"
                >
                  <option value="mrv_degree">MRV + Degree Heuristic (Fail-First)</option>
                  <option value="mrv">Minimum Remaining Values (MRV)</option>
                  <option value="priority">Priority Ordering (Static)</option>
                </select>
              </div>
              <div>
                <label className="text-[10px] text-gray-400 block mb-0.5">Value Selection</label>
                <select
                  value={solveRequest.val_heuristic}
                  onChange={(e) =>
                    onUpdateSolveRequest({ val_heuristic: e.target.value as ValHeuristic })
                  }
                  className="w-full bg-[#111827] border border-gray-700 rounded px-2 py-1 text-xs text-gray-200"
                >
                  <option value="lcv">Least Constraining Value (LCV)</option>
                  <option value="nearest">Nearest Center Cascade</option>
                </select>
              </div>
            </div>
          )}
        </div>

        {/* 4. Animation Controls in Sidebar */}
        <div className="bg-[#0b0f19] p-3 rounded-lg border border-gray-800 space-y-2.5">
          <div className="flex items-center justify-between text-xs text-gray-300">
            <span className="font-semibold text-cyan-400 flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-cyan-400 animate-ping"></span>
              CSP Execution Trace
            </span>
            <span className="font-mono text-[11px] text-gray-400">
              {currentStep} / {totalSteps} ({progressPct}%)
            </span>
          </div>

          {/* Progress bar */}
          <div className="w-full bg-gray-800 h-1.5 rounded-full overflow-hidden">
            <div
              className="bg-gradient-to-r from-cyan-500 to-indigo-500 h-full transition-all duration-75"
              style={{ width: `${progressPct}%` }}
            />
          </div>

          {/* Controls */}
          <div className="flex items-center justify-between pt-1">
            <div className="flex items-center gap-1">
              <button
                onClick={onResetAnimation}
                disabled={currentStep === 0 || totalSteps === 0}
                title="Rewind to Step 0"
                className="p-1.5 rounded bg-gray-800 hover:bg-gray-700 text-gray-300 disabled:opacity-30 transition"
              >
                <RotateCcw className="w-3.5 h-3.5" />
              </button>

              <button
                onClick={onStepBackward}
                disabled={isPlaying || currentStep <= 0}
                title="Step Backward"
                className="p-1.5 rounded bg-gray-800 hover:bg-gray-700 text-gray-300 disabled:opacity-30 transition"
              >
                <SkipBack className="w-3.5 h-3.5" />
              </button>

              <button
                onClick={onTogglePlay}
                disabled={totalSteps === 0 || (currentStep >= totalSteps && totalSteps > 0)}
                title={isPlaying ? 'Pause' : 'Play Trace'}
                className="p-1.5 px-2.5 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-bold disabled:opacity-30 shadow transition active:scale-95"
              >
                {isPlaying ? (
                  <Pause className="w-3.5 h-3.5 fill-white" />
                ) : (
                  <Play className="w-3.5 h-3.5 fill-white" />
                )}
              </button>

              <button
                onClick={onStepForward}
                disabled={isPlaying || currentStep >= totalSteps}
                title="Step Forward"
                className="p-1.5 rounded bg-gray-800 hover:bg-gray-700 text-gray-300 disabled:opacity-30 transition"
              >
                <SkipForward className="w-3.5 h-3.5" />
              </button>

              <button
                onClick={onSkipToEnd}
                disabled={currentStep >= totalSteps}
                title="Skip to Final Dispatch"
                className="p-1.5 rounded bg-gray-800 hover:bg-gray-700 text-amber-300 disabled:opacity-30 transition"
              >
                <FastForward className="w-3.5 h-3.5" />
              </button>
            </div>

            {/* Speed */}
            <div className="flex items-center gap-1.5 text-xs text-gray-400">
              <Gauge className="w-3 h-3 text-cyan-400" />
              <input
                type="range"
                min={1}
                max={100}
                value={speed}
                onChange={(e) => onSpeedChange(Number(e.target.value))}
                className="w-16 accent-cyan-500 cursor-pointer"
              />
              <span className="font-mono text-cyan-300 text-[10px] min-w-[24px]">
                {speed}x
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Action Buttons */}
      <div className="p-4 border-t border-gray-800 bg-[#0d131f] space-y-2">
        <button
          onClick={onSolve}
          disabled={isSolving}
          className="w-full bg-gradient-to-r from-cyan-600 to-indigo-600 hover:from-cyan-500 hover:to-indigo-500 text-white font-bold py-2.5 px-3 rounded-lg flex items-center justify-center gap-2 shadow-lg transition active:scale-[0.98] disabled:opacity-50 text-xs"
        >
          <Play className="w-3.5 h-3.5 fill-white" />
          <span>{isSolving ? 'Solving CSP...' : 'Solve CSP & Dispatch'}</span>
        </button>

        <button
          onClick={onOpenTreeSimulator}
          disabled={scale !== 'Small'}
          title={
            scale !== 'Small'
              ? 'Available in Small Scale only'
              : 'Launch animated side-by-side Search Tree Simulator (Small Scale)'
          }
          className={`w-full font-semibold py-1.5 px-3 rounded-lg flex items-center justify-center gap-2 border shadow transition text-xs ${
            scale === 'Small'
              ? 'bg-amber-950/60 hover:bg-amber-900/60 text-amber-200 border-amber-600/40'
              : 'bg-gray-900/60 text-gray-500 border-gray-800 cursor-not-allowed'
          }`}
        >
          <GitBranch className="w-3.5 h-3.5 text-amber-400" />
          <span>
            {scale === 'Small'
              ? 'BT vs. CBJ Tree Simulator (Small Scale)'
              : 'Tree Simulator (Small Scale Only)'}
          </span>
        </button>

        <button
          onClick={onOpenFormulation}
          className="w-full bg-indigo-950/60 hover:bg-indigo-900/60 text-indigo-300 font-semibold py-1.5 px-3 rounded-lg flex items-center justify-center gap-2 border border-indigo-700/40 shadow transition text-xs"
        >
          <Sigma className="w-3.5 h-3.5" />
          <span>View CSP Formulation</span>
        </button>

        <button
          onClick={onReset}
          className="w-full bg-transparent hover:bg-gray-800 text-gray-400 hover:text-gray-200 font-medium py-1 px-3 rounded flex items-center justify-center gap-1.5 transition text-[11px]"
        >
          <RotateCcw className="w-3 h-3" />
          <span>Reset Scenario</span>
        </button>
      </div>
    </aside>
  );
};
