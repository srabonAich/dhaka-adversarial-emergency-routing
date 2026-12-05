import React from 'react';
import {
  ShieldAlert,
  Flame,
  Truck,
  Activity,
  Layers,
  CheckCircle,
  Clock,
  Sigma,
  AlertTriangle,
  GitBranch,
} from 'lucide-react';
import { CSPSolution, EmergencyIncident, ResourceCenter } from '../types';

interface HeaderProps {
  scale: string;
  incidents: EmergencyIncident[];
  centers: ResourceCenter[];
  solution: CSPSolution | null;
  isSolving: boolean;
  isPlaying: boolean;
  animationCompleted: boolean;
  onOpenFormulation: () => void;
  onOpenTreeSimulator: () => void;
  activeRoadblocksCount: number;
}

export const Header: React.FC<HeaderProps> = ({
  scale,
  incidents,
  centers,
  solution,
  isSolving,
  isPlaying,
  animationCompleted,
  onOpenFormulation,
  onOpenTreeSimulator,
  activeRoadblocksCount,
}) => {
  const totalUnitsRequired = incidents.reduce(
    (acc, inc) => acc + Object.values(inc.required_resources).reduce((a, b) => a + b, 0),
    0
  );

  const activeCentersCount = centers.filter((c) => c.operational).length;

  return (
    <header className="h-16 bg-[#0f172a] border-b border-[#1e293b] px-4 flex items-center justify-between shadow-md z-20">
      {/* Title & Branding */}
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-red-600 to-indigo-600 flex items-center justify-center shadow-lg shadow-indigo-950/50">
          <ShieldAlert className="w-6 h-6 text-white" />
        </div>
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-sm font-black tracking-wide text-gray-100 uppercase">
              Dhaka Emergency Response Control Center
            </h1>
            <span className="bg-red-950/80 text-red-400 border border-red-800 text-[10px] font-bold px-2 py-0.5 rounded-full flex items-center gap-1">
              <span className="w-1.5 h-1.5 rounded-full bg-red-400 animate-ping"></span>
              LIVE GIS MAP
            </span>
          </div>
          <p className="text-[11px] text-gray-400 flex items-center gap-2">
            <span>CSP Resource Allocation & Real Dhaka Road Network</span>
            <span>•</span>
            <span className="text-cyan-400 font-semibold">{scale} Scale Preset (30 Fixed Centers)</span>
          </p>
        </div>
      </div>

      {/* Operational KPI Badges & Formulation Link */}
      <div className="flex items-center gap-2.5">
        <button
          onClick={onOpenTreeSimulator}
          disabled={scale !== 'Small'}
          title={
            scale !== 'Small'
              ? 'Available in Small Scale only'
              : 'Compare Backtracking vs. Backjumping Search Trees Side-by-Side'
          }
          className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 shadow transition ${
            scale === 'Small'
              ? 'bg-amber-950/80 hover:bg-amber-900 border border-amber-600/60 text-amber-200 active:scale-95'
              : 'bg-slate-800/60 border border-slate-700/50 text-slate-500 cursor-not-allowed'
          }`}
        >
          <GitBranch className="w-4 h-4 text-amber-400" />
          <span>BT vs. CBJ Tree Simulator</span>
        </button>

        <button
          onClick={onOpenFormulation}
          className="px-3 py-1.5 bg-indigo-950/80 hover:bg-indigo-900 border border-indigo-700/60 rounded-lg text-xs font-semibold text-indigo-300 flex items-center gap-1.5 shadow transition active:scale-95"
          title="Open Mathematical CSP Tuple (X, D, C) & Academic Specification"
        >
          <Sigma className="w-4 h-4 text-indigo-400" />
          <span>View CSP Formulation</span>
        </button>

        <div className="bg-[#1e293b]/70 border border-gray-700 px-3 py-1 rounded-lg flex items-center gap-2">
          <Flame className="w-4 h-4 text-amber-400" />
          <div className="text-left">
            <div className="text-[9px] text-gray-400 font-medium uppercase leading-none">Incidents</div>
            <div className="text-xs font-mono font-bold text-gray-100">{incidents.length}</div>
          </div>
        </div>

        <div className="bg-[#1e293b]/70 border border-gray-700 px-3 py-1 rounded-lg flex items-center gap-2">
          <Layers className="w-4 h-4 text-cyan-400" />
          <div className="text-left">
            <div className="text-[9px] text-gray-400 font-medium uppercase leading-none">Variables (X)</div>
            <div className="text-xs font-mono font-bold text-cyan-300">{totalUnitsRequired}</div>
          </div>
        </div>

        <div className="bg-[#1e293b]/70 border border-gray-700 px-3 py-1 rounded-lg flex items-center gap-2">
          <Activity className="w-4 h-4 text-purple-400" />
          <div className="text-left">
            <div className="text-[9px] text-gray-400 font-medium uppercase leading-none">Resource Centers</div>
            <div className="text-xs font-mono font-bold text-gray-200">
              {activeCentersCount} / {centers.length}
            </div>
          </div>
        </div>

        <div className="bg-[#1e293b]/70 border border-gray-700 px-3 py-1 rounded-lg flex items-center gap-2">
          <Truck className="w-4 h-4 text-emerald-400" />
          <div className="text-left">
            <div className="text-[9px] text-gray-400 font-medium uppercase leading-none">Allocated</div>
            <div className="text-xs font-mono font-bold text-emerald-400">
              {solution ? `${solution.allocated_count} / ${solution.total_variables}` : '—'}
            </div>
          </div>
        </div>

        {activeRoadblocksCount > 0 && (
          <div className="bg-red-950/70 border border-red-700 px-3 py-1 rounded-lg flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-red-400 animate-pulse" />
            <div className="text-left">
              <div className="text-[9px] text-red-300 font-medium uppercase leading-none">Road Closures</div>
              <div className="text-xs font-mono font-bold text-red-200">{activeRoadblocksCount}</div>
            </div>
          </div>
        )}

        {/* Solver Execution State Badge */}
        <div className="pl-1 border-l border-gray-700">
          {isSolving ? (
            <span className="px-2.5 py-1 rounded-md text-xs font-bold bg-cyan-950 text-cyan-300 border border-cyan-800 flex items-center gap-1.5 animate-pulse">
              <span className="w-2 h-2 rounded-full bg-cyan-400 animate-spin" />
              Solving...
            </span>
          ) : isPlaying ? (
            <span className="px-2.5 py-1 rounded-md text-xs font-bold bg-amber-950 text-amber-300 border border-amber-800 flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-amber-400 animate-ping" />
              Trace Replay
            </span>
          ) : animationCompleted ? (
            <span className="px-2.5 py-1 rounded-md text-xs font-bold bg-emerald-950 text-emerald-300 border border-emerald-800 flex items-center gap-1.5">
              <CheckCircle className="w-3.5 h-3.5 text-emerald-400" />
              Dispatched
            </span>
          ) : (
            <span className="px-2.5 py-1 rounded-md text-xs font-bold bg-gray-800 text-gray-300 border border-gray-700 flex items-center gap-1.5">
              <Clock className="w-3.5 h-3.5 text-gray-400" />
              Ready
            </span>
          )}
        </div>
      </div>
    </header>
  );
};
