import React, { useState, useEffect, useRef } from 'react';
import {
  Activity,
  ListFilter,
  CheckCircle,
  AlertOctagon,
  Scissors,
  Layers,
  Maximize2,
  Minimize2,
  Zap,
  Repeat,
  ShieldAlert,
  TrendingDown,
  TableProperties,
  Play,
  BarChart3,
  Clock,
  Shuffle,
  ShieldCheck,
} from 'lucide-react';
import {
  CSPTraceEvent,
  CSPSolution,
  EmergencyIncident,
  BenchmarkResponse,
  BenchmarkMetric,
} from '../types';

interface CSPInspectorProps {
  events: CSPTraceEvent[];
  currentStep: number;
  solution: CSPSolution | null;
  incidents: EmergencyIncident[];
  scale: string;
  onRunBenchmark: (scale: string) => void;
  benchmarkData: BenchmarkResponse | null;
  isBenchmarkLoading: boolean;
}

export const CSPInspector: React.FC<CSPInspectorProps> = ({
  events,
  currentStep,
  solution,
  incidents,
  scale,
  onRunBenchmark,
  benchmarkData,
  isBenchmarkLoading,
}) => {
  const [activeTab, setActiveTab] = useState<'log' | 'benchmark'>('log');
  const [isExpanded, setIsExpanded] = useState<boolean>(true);
  const [filterType, setFilterType] = useState<string>('ALL');
  const [benchmarkScale, setBenchmarkScale] = useState<string>(scale || 'Small');
  const [chartMetric, setChartMetric] = useState<'time' | 'states'>('time');
  const logEndRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to bottom of log as steps advance
  useEffect(() => {
    if (activeTab === 'log' && logEndRef.current) {
      logEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [currentStep, activeTab]);

  const visibleEvents = events.slice(0, currentStep);

  const filteredEvents = visibleEvents.filter((e) => {
    if (filterType === 'ALL') return true;
    if (filterType === 'ASSIGN') return e.event_type === 'ASSIGN_SUCCESS';
    if (filterType === 'PRUNE')
      return (
        e.event_type === 'NODE_PRUNE' ||
        e.event_type === 'AC3_PRUNE' ||
        e.event_type === 'PC_PRUNE' ||
        e.event_type === 'FC_PRUNE'
      );
    if (filterType === 'CONFLICT')
      return (
        e.event_type === 'CONFLICT' ||
        e.event_type === 'BACKTRACK' ||
        e.event_type === 'CBJ_BACKJUMP' ||
        e.event_type === 'FC_WIPEOUT'
      );
    if (filterType === 'LOCAL')
      return (
        e.event_type === 'LOCAL_INIT_COMPLETE' ||
        e.event_type === 'LOCAL_PICK_CONFLICTED' ||
        e.event_type === 'LOCAL_REPAIR' ||
        e.event_type === 'LOCAL_OPTIMUM'
      );
    return true;
  });

  const getBadgeStyle = (eventType: string) => {
    switch (eventType) {
      case 'ASSIGN_SUCCESS':
        return 'bg-emerald-950 text-emerald-300 border-emerald-800';
      case 'CONFLICT':
      case 'FC_WIPEOUT':
        return 'bg-amber-950 text-amber-300 border-amber-800';
      case 'BACKTRACK':
        return 'bg-orange-950 text-orange-300 border-orange-800';
      case 'CBJ_BACKJUMP':
        return 'bg-rose-950 text-rose-300 border-rose-800 font-bold animate-pulse';
      case 'NODE_PRUNE':
      case 'AC3_PRUNE':
      case 'PC_PRUNE':
      case 'FC_PRUNE':
        return 'bg-purple-950 text-purple-300 border-purple-800';
      case 'HEURISTIC_MRV':
      case 'HEURISTIC_DEGREE':
      case 'HEURISTIC_LCV':
        return 'bg-indigo-950 text-indigo-300 border-indigo-800';
      case 'LOCAL_REPAIR':
        return 'bg-emerald-900 text-emerald-200 border-emerald-700 font-bold';
      case 'LOCAL_PICK_CONFLICTED':
        return 'bg-rose-900 text-rose-200 border-rose-700';
      default:
        return 'bg-blue-950 text-blue-300 border-blue-800';
    }
  };

  const benchmarkResults = benchmarkData?.results || [];
  const maxTime = Math.max(...benchmarkResults.map((r) => r.execution_time_ms), 1);
  const maxStates = Math.max(...benchmarkResults.map((r) => r.states_or_repairs), 1);

  return (
    <aside
      className={`bg-[#111827] border-l border-[#1f2937] flex flex-col transition-all duration-300 z-10 shadow-2xl ${
        isExpanded ? 'w-[420px]' : 'w-12'
      }`}
    >
      {/* Drawer Header */}
      <div className="p-3 border-b border-gray-800 flex items-center justify-between bg-[#0d131f]">
        {isExpanded ? (
          <>
            <div className="flex items-center gap-2">
              <Activity className="w-4 h-4 text-cyan-400" />
              <span className="font-bold text-xs uppercase tracking-wider text-gray-200">
                Control Center Telemetry
              </span>
            </div>
            <button
              onClick={() => setIsExpanded(false)}
              className="p-1 rounded hover:bg-gray-800 text-gray-400 hover:text-white"
              title="Collapse Panel"
            >
              <Minimize2 className="w-3.5 h-3.5" />
            </button>
          </>
        ) : (
          <button
            onClick={() => setIsExpanded(true)}
            className="w-full flex justify-center py-2 text-cyan-400 hover:text-cyan-300"
            title="Expand Telemetry Drawer"
          >
            <Maximize2 className="w-4 h-4" />
          </button>
        )}
      </div>

      {isExpanded && (
        <>
          {/* Simple 2-Tab Navigation */}
          <div className="flex border-b border-gray-800 bg-[#0b0f19] text-xs">
            <button
              onClick={() => setActiveTab('log')}
              className={`flex-1 py-2.5 px-2 text-center font-semibold transition border-b-2 flex items-center justify-center gap-1.5 ${
                activeTab === 'log'
                  ? 'border-cyan-500 text-cyan-300 bg-gray-800/50'
                  : 'border-transparent text-gray-400 hover:text-gray-200'
              }`}
            >
              <Activity className="w-3.5 h-3.5 text-cyan-400" />
              <span>Live CSP Log ({visibleEvents.length})</span>
            </button>
            <button
              onClick={() => {
                setActiveTab('benchmark');
                if (!benchmarkData) {
                  onRunBenchmark(benchmarkScale);
                }
              }}
              className={`flex-1 py-2.5 px-2 text-center font-semibold transition border-b-2 flex items-center justify-center gap-1.5 ${
                activeTab === 'benchmark'
                  ? 'border-indigo-500 text-indigo-300 bg-gray-800/50'
                  : 'border-transparent text-gray-400 hover:text-gray-200'
              }`}
            >
              <TableProperties className="w-3.5 h-3.5 text-indigo-400" />
              <span>Benchmark Table</span>
            </button>
          </div>

          {/* TAB 1: Live Step-by-Step CSP Log */}
          {activeTab === 'log' && (
            <div className="flex-1 flex flex-col min-h-0">
              {/* Filter bar */}
              <div className="p-2 border-b border-gray-800 bg-[#0e1626] flex items-center justify-between text-[11px]">
                <span className="text-gray-400 flex items-center gap-1">
                  <ListFilter className="w-3 h-3 text-cyan-400" /> Filter:
                </span>
                <div className="flex gap-1">
                  {(['ALL', 'ASSIGN', 'PRUNE', 'CONFLICT', 'LOCAL'] as const).map((t) => (
                    <button
                      key={t}
                      onClick={() => setFilterType(t)}
                      className={`px-2 py-0.5 rounded text-[10px] font-medium transition ${
                        filterType === t
                          ? 'bg-cyan-900/60 text-cyan-300 border border-cyan-700/60 font-bold'
                          : 'text-gray-400 hover:bg-gray-800'
                      }`}
                    >
                      {t}
                    </button>
                  ))}
                </div>
              </div>

              {/* Event Stream */}
              <div className="flex-1 overflow-y-auto p-2.5 space-y-2 font-mono text-xs">
                {filteredEvents.length === 0 ? (
                  <div className="text-center py-12 text-gray-500 text-xs space-y-1">
                    <p>No trace events recorded yet.</p>
                    <p className="text-[11px] text-gray-600">
                      Click "Solve CSP & Dispatch" to execute the solver.
                    </p>
                  </div>
                ) : (
                  filteredEvents.map((e, idx) => (
                    <div
                      key={`evt-${idx}`}
                      className="p-2 bg-[#0b0f19] border border-gray-800 rounded-lg space-y-1 hover:border-gray-700 transition"
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-[10px] text-gray-500 font-mono">#{e.step}</span>
                        <span
                          className={`text-[9px] px-1.5 py-0.5 rounded border uppercase tracking-wider font-semibold ${getBadgeStyle(
                            e.event_type
                          )}`}
                        >
                          {e.event_type}
                        </span>
                      </div>

                      <div className="text-gray-200 text-xs leading-snug font-sans">
                        {e.details}
                      </div>

                      {/* Pill Row */}
                      <div className="flex flex-wrap gap-1.5 pt-0.5 text-[10px] text-gray-400 font-mono">
                        {e.var_id && (
                          <span className="bg-gray-800/80 px-1 rounded text-cyan-300">
                            Var: {e.var_id.split('_').slice(1).join('_')}
                          </span>
                        )}
                        {e.domain_size !== undefined && (
                          <span className="bg-gray-800/80 px-1 rounded text-purple-300">
                            |D|: {e.domain_size}
                          </span>
                        )}
                        {e.total_conflicts !== undefined && (
                          <span className="bg-rose-950/80 px-1 rounded text-rose-300 font-bold">
                            Conflicts: {e.total_conflicts}
                          </span>
                        )}
                        {e.skipped_vars && e.skipped_vars.length > 0 && (
                          <span className="bg-orange-950/80 px-1 rounded text-orange-300">
                            Skipped: {e.skipped_vars.length} vars
                          </span>
                        )}
                      </div>
                    </div>
                  ))
                )}
                <div ref={logEndRef} />
              </div>
            </div>
          )}

          {/* TAB 2: Benchmark & Comparison Table */}
          {activeTab === 'benchmark' && (
            <div className="flex-1 overflow-y-auto p-3 space-y-3">
              {/* Controls */}
              <div className="p-3 bg-[#0b0f19] rounded-xl border border-gray-800 space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-gray-300">Preset Scale:</span>
                  <div className="flex gap-1 bg-[#111827] p-1 rounded-lg border border-gray-800">
                    {(['Small', 'Medium', 'Large'] as const).map((s) => (
                      <button
                        key={s}
                        onClick={() => {
                          setBenchmarkScale(s);
                          onRunBenchmark(s);
                        }}
                        className={`px-2.5 py-0.5 rounded text-[11px] font-medium transition ${
                          benchmarkScale === s
                            ? 'bg-cyan-600 text-white shadow'
                            : 'text-gray-400 hover:text-gray-200'
                        }`}
                      >
                        {s}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="flex items-center justify-between pt-1">
                  <div className="flex items-center gap-1 text-[11px]">
                    <button
                      onClick={() => setChartMetric('time')}
                      className={`px-2 py-0.5 rounded ${
                        chartMetric === 'time'
                          ? 'bg-indigo-600 text-white font-bold'
                          : 'text-gray-400 hover:text-gray-200'
                      }`}
                    >
                      Time (ms)
                    </button>
                    <button
                      onClick={() => setChartMetric('states')}
                      className={`px-2 py-0.5 rounded ${
                        chartMetric === 'states'
                          ? 'bg-indigo-600 text-white font-bold'
                          : 'text-gray-400 hover:text-gray-200'
                      }`}
                    >
                      States / Repairs
                    </button>
                  </div>

                  <button
                    onClick={() => onRunBenchmark(benchmarkScale)}
                    disabled={isBenchmarkLoading}
                    className="px-3 py-1 bg-gradient-to-r from-cyan-600 to-indigo-600 hover:from-cyan-500 hover:to-indigo-500 text-white text-[11px] font-bold rounded-lg flex items-center gap-1.5 shadow transition disabled:opacity-50"
                  >
                    {isBenchmarkLoading ? (
                      <>
                        <div className="w-3 h-3 border-2 border-white border-t-transparent rounded-full animate-spin" />
                        <span>Running...</span>
                      </>
                    ) : (
                      <>
                        <Play className="w-3 h-3 fill-white" />
                        <span>Run Benchmark</span>
                      </>
                    )}
                  </button>
                </div>
              </div>

              {/* Chart */}
              {benchmarkResults.length > 0 && (
                <div className="p-3 bg-[#0b0f19] rounded-xl border border-gray-800 space-y-2">
                  <span className="text-[11px] font-bold text-indigo-400 flex items-center gap-1.5">
                    <BarChart3 className="w-3.5 h-3.5" />
                    Comparative Visual Chart ({chartMetric === 'time' ? 'Time in ms' : 'States / Repairs'})
                  </span>

                  <div className="space-y-1.5 pt-1">
                    {benchmarkResults.map((r, i) => {
                      const val = chartMetric === 'time' ? r.execution_time_ms : r.states_or_repairs;
                      const maxVal = chartMetric === 'time' ? maxTime : maxStates;
                      const pct = Math.max(3, Math.min(100, Math.round((val / maxVal) * 100)));
                      const barColor =
                        r.algorithm_family === 'CBJ'
                          ? 'from-amber-600 to-amber-500'
                          : r.algorithm_family === 'Local Search'
                          ? 'from-emerald-600 to-emerald-500'
                          : 'from-indigo-600 to-blue-500';

                      return (
                        <div key={i} className="space-y-0.5 text-xs">
                          <div className="flex justify-between text-[11px]">
                            <span className="text-gray-300 truncate max-w-[240px]">
                              {r.algorithm}
                            </span>
                            <span className="font-mono font-bold text-white">
                              {chartMetric === 'time' ? `${val.toFixed(1)} ms` : `${val} steps`}
                            </span>
                          </div>
                          <div className="w-full bg-gray-800/80 h-1.5 rounded-full overflow-hidden">
                            <div
                              className={`bg-gradient-to-r ${barColor} h-full rounded-full transition-all duration-300`}
                              style={{ width: `${pct}%` }}
                            />
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* Table */}
              {benchmarkResults.length > 0 ? (
                <div className="overflow-x-auto rounded-lg border border-gray-800">
                  <table className="w-full text-left text-[11px] font-mono">
                    <thead className="bg-[#0b0f19] text-gray-400 uppercase text-[9px] tracking-wider border-b border-gray-800">
                      <tr>
                        <th className="py-2 px-2.5">Algorithm</th>
                        <th className="py-2 px-1 text-right">Alloc</th>
                        <th className="py-2 px-1 text-right">Steps</th>
                        <th className="py-2 px-1 text-right">Backjumps</th>
                        <th className="py-2 px-1.5 text-right">Time</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-800/80 bg-[#111827]">
                      {benchmarkResults.map((r, i) => (
                        <tr key={i} className="hover:bg-gray-800/40">
                          <td className="py-2 px-2.5 text-gray-200 font-sans truncate max-w-[150px]">
                            {r.algorithm}
                          </td>
                          <td className="py-2 px-1 text-right text-emerald-400 font-bold">
                            {r.allocated_count}
                          </td>
                          <td className="py-2 px-1 text-right text-gray-300">
                            {r.states_or_repairs}
                          </td>
                          <td className="py-2 px-1 text-right text-rose-400 font-bold">
                            {r.backjumps}
                          </td>
                          <td className="py-2 px-1.5 text-right text-white font-bold">
                            {r.execution_time_ms.toFixed(1)}ms
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="text-center py-10 text-gray-500 text-xs">
                  Click "Run Benchmark" to evaluate all 6 solver configurations.
                </div>
              )}
            </div>
          )}
        </>
      )}
    </aside>
  );
};
