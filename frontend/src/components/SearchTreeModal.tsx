import React, { useState, useEffect, useMemo, useRef, useCallback } from 'react';
import {
  X,
  Play,
  Pause,
  SkipForward,
  SkipBack,
  RotateCcw,
  FastForward,
  GitBranch,
  Zap,
  AlertOctagon,
  CheckCircle2,
  ZoomIn,
  ZoomOut,
  Maximize2,
  Sparkles,
  MapPin,
  Gauge,
} from 'lucide-react';
import {
  EmergencyIncident,
  TreeCompareResponse,
  TreeLevelMeta,
  TreeNodeInfo,
  TreeNodeStatus,
  TreeRunResult,
  TreeTraceStep,
} from '../types';

interface SearchTreeModalProps {
  isOpen: boolean;
  onClose: () => void;
  incidents: EmergencyIncident[];
  scale: string;
}

interface PositionedNode {
  node: TreeNodeInfo;
  x: number;
  y: number;
}

interface TreeVisualState {
  visibleIds: Set<string>;
  statuses: Record<string, TreeNodeStatus>;
  conflictBadges: Record<string, string[]>;
  nodesExplored: number;
  deadEnds: number;
  backtracks: number;
  backjumps: number;
  levelsSkipped: number;
  solved: boolean;
  unsolvable: boolean;
  currentEvent: TreeTraceStep | null;
  historicalBacktracks: TreeTraceStep[];
  historicalBackjumps: TreeTraceStep[];
  solutionSet: Set<string>;
}

const LEFT_MARGIN_WIDTH = 148;
const TOP_PADDING = 52;
const LEVEL_V_GAP = 86;
const LEAF_H_GAP = 108;

/**
 * Computes deterministic non-overlapping top-down coordinates for any tree.
 */
function computeTreeLayout(nodes: TreeNodeInfo[]): {
  positioned: Record<string, PositionedNode>;
  width: number;
  height: number;
  maxDepth: number;
} {
  if (!nodes || nodes.length === 0) {
    return { positioned: {}, width: 500, height: 400, maxDepth: 0 };
  }

  const nodeMap: Record<string, TreeNodeInfo> = {};
  const childrenMap: Record<string, string[]> = {};
  let maxDepth = 0;

  nodes.forEach((n) => {
    nodeMap[n.node_id] = n;
    childrenMap[n.node_id] = [];
    if (n.depth > maxDepth) maxDepth = n.depth;
  });

  nodes.forEach((n) => {
    if (n.parent_id && childrenMap[n.parent_id]) {
      childrenMap[n.parent_id].push(n.node_id);
    }
  });

  const subtreeWidth: Record<string, number> = {};
  const calcWidth = (nid: string): number => {
    const ch = childrenMap[nid] || [];
    if (ch.length === 0) {
      subtreeWidth[nid] = LEAF_H_GAP;
      return LEAF_H_GAP;
    }
    const w = ch.reduce((acc, cid) => acc + calcWidth(cid), 0);
    subtreeWidth[nid] = Math.max(LEAF_H_GAP, w);
    return subtreeWidth[nid];
  };

  const rootId = nodeMap['root'] ? 'root' : nodes[0].node_id;
  const totalTreeWidth = Math.max(320, calcWidth(rootId));

  const positioned: Record<string, PositionedNode> = {};
  const assignCoords = (nid: string, leftX: number) => {
    const n = nodeMap[nid];
    const ch = childrenMap[nid] || [];
    const w = subtreeWidth[nid] || LEAF_H_GAP;

    if (ch.length === 0) {
      positioned[nid] = {
        node: n,
        x: leftX + w / 2,
        y: TOP_PADDING + n.depth * LEVEL_V_GAP,
      };
      return;
    }

    let cursor = leftX;
    ch.forEach((cid) => {
      assignCoords(cid, cursor);
      cursor += subtreeWidth[cid] || LEAF_H_GAP;
    });

    const firstChildX = positioned[ch[0]].x;
    const lastChildX = positioned[ch[ch.length - 1]].x;
    positioned[nid] = {
      node: n,
      x: (firstChildX + lastChildX) / 2,
      y: TOP_PADDING + n.depth * LEVEL_V_GAP,
    };
  };

  assignCoords(rootId, LEFT_MARGIN_WIDTH + 32);

  return {
    positioned,
    width: LEFT_MARGIN_WIDTH + totalTreeWidth + 140,
    height: TOP_PADDING + (maxDepth + 1) * LEVEL_V_GAP + 30,
    maxDepth,
  };
}

/**
 * Replays trace_steps up to stepCount (0..trace_steps.length) to compute live node states.
 */
function computeTreeStateAtStep(result: TreeRunResult, stepCount: number): TreeVisualState {
  const visibleIds = new Set<string>(['root']);
  const statuses: Record<string, TreeNodeStatus> = { root: 'root' };
  const conflictBadges: Record<string, string[]> = {};
  const nodeParentMap: Record<string, string | null> = {};

  result.tree_nodes.forEach((n) => {
    nodeParentMap[n.node_id] = n.parent_id;
  });

  let nodesExplored = 0;
  let deadEnds = 0;
  let backtracks = 0;
  let backjumps = 0;
  let levelsSkipped = 0;
  let solved = false;
  let unsolvable = false;
  let currentEvent: TreeTraceStep | null = null;
  const historicalBacktracks: TreeTraceStep[] = [];
  const historicalBackjumps: TreeTraceStep[] = [];
  const solutionSet = new Set<string>();

  const clamped = Math.min(stepCount, result.trace_steps.length);

  for (let i = 0; i < clamped; i++) {
    const ev = result.trace_steps[i];
    currentEvent = ev;

    if (ev.event_type === 'EXPLORE_NODE' && ev.node_id) {
      // Transition any previously exploring node to assigned
      Object.keys(statuses).forEach((k) => {
        if (statuses[k] === 'exploring') {
          statuses[k] = 'assigned';
        }
      });
      visibleIds.add(ev.node_id);
      statuses[ev.node_id] = 'exploring';
      nodesExplored += 1;
    } else if (ev.event_type === 'DEAD_END' && ev.node_id) {
      statuses[ev.node_id] = 'dead_end';
      if (ev.conflict_set && ev.conflict_set.length > 0) {
        conflictBadges[ev.node_id] = ev.conflict_set;
      }
      deadEnds += 1;
    } else if (ev.event_type === 'CHRONOLOGICAL_BACKTRACK') {
      backtracks += 1;
      historicalBacktracks.push(ev);
      if (ev.from_node_id && statuses[ev.from_node_id] !== 'dead_end') {
        statuses[ev.from_node_id] = 'backtracked';
      }
      if (ev.to_node_id && statuses[ev.to_node_id] !== 'dead_end') {
        statuses[ev.to_node_id] = 'backtracked';
      }
    } else if (ev.event_type === 'CONFLICT_BACKJUMP') {
      backjumps += 1;
      levelsSkipped += ev.skipped_vars ? ev.skipped_vars.length : 0;
      historicalBackjumps.push(ev);
      // Walk up from from_node_id to to_node_id marking intermediate assigned nodes as backtracked
      let cur: string | null | undefined = ev.from_node_id;
      let guard = 0;
      while (cur && cur !== 'root' && guard < 30) {
        guard += 1;
        if (statuses[cur] !== 'dead_end') {
          statuses[cur] = 'backtracked';
        }
        if (cur === ev.to_node_id) break;
        cur = nodeParentMap[cur];
      }
    } else if (ev.event_type === 'SOLVED') {
      solved = true;
      Object.keys(statuses).forEach((k) => {
        if (statuses[k] === 'exploring' || statuses[k] === 'assigned') {
          statuses[k] = 'backtracked';
        }
      });
      (ev.solution_path_node_ids || []).forEach((nid) => {
        solutionSet.add(nid);
        if (nid !== 'root') {
          statuses[nid] = 'solution';
        }
      });
    } else if (ev.event_type === 'UNSOLVABLE') {
      unsolvable = true;
      Object.keys(statuses).forEach((k) => {
        if (statuses[k] === 'exploring') {
          statuses[k] = 'backtracked';
        }
      });
    }
  }

  return {
    visibleIds,
    statuses,
    conflictBadges,
    nodesExplored,
    deadEnds,
    backtracks,
    backjumps,
    levelsSkipped,
    solved,
    unsolvable,
    currentEvent,
    historicalBacktracks,
    historicalBackjumps,
    solutionSet,
  };
}

interface TreeCanvasProps {
  title: string;
  subtitle: string;
  variant: 'BT' | 'CBJ';
  result: TreeRunResult;
  levels: TreeLevelMeta[];
  stepCount: number;
}

const TreeCanvasPanel: React.FC<TreeCanvasProps> = ({
  title,
  subtitle,
  variant,
  result,
  levels,
  stepCount,
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const [zoom, setZoom] = useState<number>(1);
  const [pan, setPan] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [isDragging, setIsDragging] = useState<boolean>(false);
  const dragStartRef = useRef<{ x: number; y: number; panX: number; panY: number } | null>(null);

  const layout = useMemo(() => computeTreeLayout(result.tree_nodes), [result.tree_nodes]);
  const visualState = useMemo(
    () => computeTreeStateAtStep(result, stepCount),
    [result, stepCount]
  );

  // Auto-fit tree cleanly inside panel whenever data changes
  const handleFitView = useCallback(() => {
    const el = containerRef.current;
    if (!el) return;
    const cw = el.clientWidth || 560;
    const ch = el.clientHeight || 420;
    const scaleX = (cw - 24) / layout.width;
    const scaleY = (ch - 20) / layout.height;
    const targetZoom = Math.max(0.4, Math.min(1.05, Math.min(scaleX, scaleY)));
    const offsetX = Math.max(8, (cw - layout.width * targetZoom) / 2);
    const offsetY = Math.max(6, (ch - layout.height * targetZoom) / 2);
    setZoom(targetZoom);
    setPan({ x: offsetX, y: offsetY });
  }, [layout.width, layout.height]);

  useEffect(() => {
    handleFitView();
  }, [handleFitView]);

  const handleWheel = (e: React.WheelEvent) => {
    e.preventDefault();
    const delta = e.deltaY > 0 ? -0.08 : 0.08;
    setZoom((z) => Math.max(0.3, Math.min(2.2, Number((z + delta).toFixed(2)))));
  };

  const handleMouseDown = (e: React.MouseEvent) => {
    setIsDragging(true);
    dragStartRef.current = { x: e.clientX, y: e.clientY, panX: pan.x, panY: pan.y };
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!isDragging || !dragStartRef.current) return;
    const dx = e.clientX - dragStartRef.current.x;
    const dy = e.clientY - dragStartRef.current.y;
    setPan({ x: dragStartRef.current.panX + dx, y: dragStartRef.current.panY + dy });
  };

  const handleMouseUp = () => {
    setIsDragging(false);
    dragStartRef.current = null;
  };

  const isFinished = stepCount >= result.trace_steps.length && result.trace_steps.length > 0;
  const activeEv = visualState.currentEvent;

  // Format short value label inside SVG node pill
  const formatVal = (val: string) => {
    if (val.length <= 16) return val;
    return val.slice(0, 15) + '…';
  };

  return (
    <div className="flex flex-col h-full bg-[#090d16] border border-slate-800 rounded-xl overflow-hidden shadow-inner">
      {/* Panel Top Bar */}
      <div
        className={`px-4 py-2.5 border-b flex items-center justify-between ${
          variant === 'BT'
            ? 'bg-rose-950/20 border-rose-900/40'
            : 'bg-amber-950/20 border-amber-800/40'
        }`}
      >
        <div>
          <div className="flex items-center gap-2">
            <span
              className={`px-2 py-0.5 rounded text-[10px] font-black tracking-wider uppercase ${
                variant === 'BT'
                  ? 'bg-rose-500/20 text-rose-300 border border-rose-500/40'
                  : 'bg-amber-500/20 text-amber-300 border border-amber-500/40'
              }`}
            >
              {variant}
            </span>
            <h3 className="text-sm font-bold text-slate-100">{title}</h3>
          </div>
          <p className="text-[11px] text-slate-400 mt-0.5">{subtitle}</p>
        </div>

        {/* Status Pill & Mini Zoom Controls */}
        <div className="flex items-center gap-2">
          {visualState.solved ? (
            <span className="px-2.5 py-1 rounded-full bg-emerald-500/20 border border-emerald-500/50 text-emerald-300 text-[11px] font-bold flex items-center gap-1 shadow">
              <CheckCircle2 className="w-3.5 h-3.5" />
              SOLVED (Step {Math.min(stepCount, result.trace_steps.length)})
            </span>
          ) : visualState.unsolvable ? (
            <span className="px-2.5 py-1 rounded-full bg-rose-500/20 border border-rose-500/50 text-rose-300 text-[11px] font-bold flex items-center gap-1">
              <AlertOctagon className="w-3.5 h-3.5" />
              {result.capped ? 'Visualization Cap' : 'UNSOLVABLE'}
            </span>
          ) : stepCount > 0 ? (
            <span className="px-2.5 py-1 rounded-full bg-cyan-500/15 border border-cyan-500/40 text-cyan-300 text-[11px] font-semibold animate-pulse">
              Searching… ({stepCount}/{result.trace_steps.length})
            </span>
          ) : (
            <span className="px-2.5 py-1 rounded-full bg-slate-800 border border-slate-700 text-slate-400 text-[11px]">
              Ready
            </span>
          )}

          <div className="flex items-center bg-slate-900 border border-slate-700/80 rounded-lg p-0.5">
            <button
              onClick={() => setZoom((z) => Math.max(0.3, Number((z - 0.15).toFixed(2))))}
              className="p-1 text-slate-400 hover:text-white rounded"
              title="Zoom Out"
            >
              <ZoomOut className="w-3.5 h-3.5" />
            </button>
            <button
              onClick={handleFitView}
              className="p-1 text-slate-400 hover:text-cyan-300 rounded"
              title="Fit Tree to Panel"
            >
              <Maximize2 className="w-3.5 h-3.5" />
            </button>
            <button
              onClick={() => setZoom((z) => Math.min(2.2, Number((z + 0.15).toFixed(2))))}
              className="p-1 text-slate-400 hover:text-white rounded"
              title="Zoom In"
            >
              <ZoomIn className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </div>

      {/* Live Metrics Strip */}
      <div className="grid grid-cols-4 gap-2 px-3 py-2 bg-[#0d1321] border-b border-slate-800/80 text-center">
        <div className="bg-slate-900/90 rounded-lg py-1 px-2 border border-slate-800">
          <div className="text-[9px] uppercase text-slate-400 font-semibold">Nodes Explored</div>
          <div className="text-sm font-mono font-black text-cyan-300">
            {visualState.nodesExplored}
          </div>
        </div>
        <div className="bg-slate-900/90 rounded-lg py-1 px-2 border border-slate-800">
          <div className="text-[9px] uppercase text-slate-400 font-semibold">Dead-Ends</div>
          <div className="text-sm font-mono font-black text-rose-400">
            {visualState.deadEnds}
          </div>
        </div>
        {variant === 'BT' ? (
          <>
            <div className="bg-slate-900/90 rounded-lg py-1 px-2 border border-slate-800">
              <div className="text-[9px] uppercase text-slate-400 font-semibold">Backtracks</div>
              <div className="text-sm font-mono font-black text-red-400">
                {visualState.backtracks}
              </div>
            </div>
            <div className="bg-slate-900/90 rounded-lg py-1 px-2 border border-slate-800">
              <div className="text-[9px] uppercase text-slate-400 font-semibold">Levels Skipped</div>
              <div className="text-sm font-mono font-black text-slate-500">0</div>
            </div>
          </>
        ) : (
          <>
            <div className="bg-slate-900/90 rounded-lg py-1 px-2 border border-slate-800">
              <div className="text-[9px] uppercase text-slate-400 font-semibold">Backjumps</div>
              <div className="text-sm font-mono font-black text-amber-400">
                {visualState.backjumps}
              </div>
            </div>
            <div className="bg-slate-900/90 rounded-lg py-1 px-2 border border-slate-800">
              <div className="text-[9px] uppercase text-slate-400 font-semibold">Levels Skipped</div>
              <div className="text-sm font-mono font-black text-emerald-400">
                {visualState.levelsSkipped}
              </div>
            </div>
          </>
        )}
      </div>

      {/* Interactive Pan/Zoom SVG Canvas */}
      <div
        ref={containerRef}
        onWheel={handleWheel}
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        onMouseLeave={handleMouseUp}
        className={`flex-1 relative overflow-hidden select-none bg-[radial-gradient(#1e293b_1px,transparent_1px)] [background-size:20px_20px] ${
          isDragging ? 'cursor-grabbing' : 'cursor-grab'
        }`}
      >
        <svg className="w-full h-full">
          <defs>
            {/* Arrowheads */}
            <marker
              id={`arrow-bt-${variant}`}
              markerWidth="8"
              markerHeight="8"
              refX="6"
              refY="4"
              orient="auto"
            >
              <path d="M0,1 L7,4 L0,7 Z" fill="#ef4444" />
            </marker>
            <marker
              id={`arrow-cbj-${variant}`}
              markerWidth="10"
              markerHeight="10"
              refX="7"
              refY="5"
              orient="auto"
            >
              <path d="M0,1 L9,5 L0,9 Z" fill="#f59e0b" />
            </marker>
            <filter id={`glow-green-${variant}`} x="-30%" y="-30%" width="160%" height="160%">
              <feGaussianBlur stdDeviation="3.5" result="blur" />
              <feComposite in="SourceGraphic" in2="blur" operator="over" />
            </filter>
            <filter id={`glow-gold-${variant}`} x="-30%" y="-30%" width="160%" height="160%">
              <feGaussianBlur stdDeviation="3" result="blur" />
              <feComposite in="SourceGraphic" in2="blur" operator="over" />
            </filter>
          </defs>

          <g transform={`translate(${pan.x}, ${pan.y}) scale(${zoom})`}>
            {/* Level Margin Labels & Subtle Horizontal Guides */}
            <g>
              {/* Root level */}
              <line
                x1={10}
                y1={TOP_PADDING}
                x2={layout.width - 20}
                y2={TOP_PADDING}
                stroke="#1e293b"
                strokeDasharray="3,4"
                strokeWidth={1}
              />
              <rect
                x={8}
                y={TOP_PADDING - 12}
                width={LEFT_MARGIN_WIDTH - 16}
                height={24}
                rx={6}
                fill="#0f172a"
                stroke="#334155"
              />
              <text
                x={LEFT_MARGIN_WIDTH / 2}
                y={TOP_PADDING + 4}
                textAnchor="middle"
                fill="#94a3b8"
                fontSize={10}
                fontWeight="bold"
              >
                ROOT (Start)
              </text>

              {levels.map((lvl) => {
                const ly = TOP_PADDING + lvl.depth * LEVEL_V_GAP;
                const isSkippedNow =
                  variant === 'CBJ' &&
                  activeEv?.event_type === 'CONFLICT_BACKJUMP' &&
                  activeEv.skipped_vars.includes(lvl.var_id);

                const isAnySkipped =
                  variant === 'CBJ' &&
                  visualState.historicalBackjumps.some((bj) =>
                    bj.skipped_vars.includes(lvl.var_id)
                  );

                return (
                  <g key={`lvl-guide-${lvl.depth}`}>
                    <line
                      x1={10}
                      y1={ly}
                      x2={layout.width - 20}
                      y2={ly}
                      stroke={isSkippedNow ? '#f59e0b' : '#1e293b'}
                      strokeOpacity={isSkippedNow ? 0.55 : 0.7}
                      strokeDasharray="3,5"
                      strokeWidth={isSkippedNow ? 1.5 : 1}
                    />
                    <rect
                      x={8}
                      y={ly - 14}
                      width={LEFT_MARGIN_WIDTH - 16}
                      height={28}
                      rx={6}
                      fill={isSkippedNow ? '#451a03' : '#0f172a'}
                      stroke={isSkippedNow ? '#f59e0b' : '#1e293b'}
                      strokeWidth={isSkippedNow ? 1.5 : 1}
                    />
                    <text
                      x={16}
                      y={ly - 2}
                      fill={isSkippedNow ? '#fcd34d' : '#64748b'}
                      fontSize={9}
                      fontWeight="bold"
                    >
                      Level {lvl.depth}
                    </text>
                    <text
                      x={16}
                      y={ly + 10}
                      fill={isSkippedNow ? '#fef3c7' : '#cbd5e1'}
                      fontSize={10}
                      fontWeight="bold"
                    >
                      {lvl.short_label}
                    </text>

                    {/* SKIPPED badge over bypassed levels during CBJ jump */}
                    {(isSkippedNow || (isFinished && isAnySkipped)) && (
                      <g
                        transform={`translate(${LEFT_MARGIN_WIDTH - 4}, ${ly - 10})`}
                        opacity={isSkippedNow ? 1 : 0.65}
                      >
                        <rect
                          x={0}
                          y={0}
                          width={58}
                          height={18}
                          rx={9}
                          fill="#f59e0b"
                        />
                        <text
                          x={29}
                          y={12}
                          textAnchor="middle"
                          fill="#0f172a"
                          fontSize={9}
                          fontWeight="900"
                        >
                          SKIPPED
                        </text>
                      </g>
                    )}
                  </g>
                );
              })}
            </g>

            {/* Tree Edges */}
            <g>
              {result.tree_nodes.map((n) => {
                if (!n.parent_id) return null;
                if (!visualState.visibleIds.has(n.node_id)) return null;
                const pos = layout.positioned[n.node_id];
                const parentPos = layout.positioned[n.parent_id];
                if (!pos || !parentPos) return null;

                const status = visualState.statuses[n.node_id] || 'assigned';
                const isSol =
                  visualState.solved &&
                  visualState.solutionSet.has(n.node_id) &&
                  visualState.solutionSet.has(n.parent_id);

                const midY = (parentPos.y + pos.y) / 2;
                const pathD = `M ${parentPos.x} ${parentPos.y} C ${parentPos.x} ${midY}, ${pos.x} ${midY}, ${pos.x} ${pos.y}`;

                let stroke = '#38bdf8';
                let strokeWidth = 2;
                let opacity = 0.75;

                if (isSol) {
                  stroke = '#10b981';
                  strokeWidth = 4.5;
                  opacity = 1;
                } else if (status === 'dead_end') {
                  stroke = '#ef4444';
                  strokeWidth = 2;
                  opacity = 0.65;
                } else if (status === 'backtracked') {
                  stroke = '#475569';
                  strokeWidth = 1.5;
                  opacity = 0.35;
                } else if (status === 'assigned') {
                  stroke = '#10b981';
                  strokeWidth = 2.5;
                  opacity = 0.85;
                }

                return (
                  <path
                    key={`edge-${n.node_id}`}
                    d={pathD}
                    fill="none"
                    stroke={stroke}
                    strokeWidth={strokeWidth}
                    strokeOpacity={opacity}
                    filter={isSol ? `url(#glow-green-${variant})` : undefined}
                  />
                );
              })}
            </g>

            {/* BT Chronological Backtrack Arrows (Dashed Red 1-level step-backs) */}
            {variant === 'BT' &&
              visualState.historicalBacktracks.map((btEv, idx) => {
                const isCurrent =
                  activeEv?.step === btEv.step &&
                  activeEv?.event_type === 'CHRONOLOGICAL_BACKTRACK';
                if (!isCurrent && !isFinished) return null;

                const fromPos = btEv.from_node_id ? layout.positioned[btEv.from_node_id] : null;
                const toPos = btEv.to_node_id ? layout.positioned[btEv.to_node_id] : null;
                if (!fromPos || !toPos) return null;

                const ctrlX = Math.max(fromPos.x, toPos.x) + 46;
                const midY = (fromPos.y + toPos.y) / 2;
                const d = `M ${fromPos.x + 14} ${fromPos.y - 4} Q ${ctrlX} ${midY}, ${toPos.x + 16} ${toPos.y + 6}`;

                return (
                  <g key={`bt-arc-${btEv.step}-${idx}`} opacity={isCurrent ? 1 : 0.25}>
                    <path
                      d={d}
                      fill="none"
                      stroke="#ef4444"
                      strokeWidth={isCurrent ? 3 : 1.5}
                      strokeDasharray="6,4"
                      markerEnd={`url(#arrow-bt-${variant})`}
                    />
                    {isCurrent && (
                      <g transform={`translate(${ctrlX + 6}, ${midY - 11})`}>
                        <rect
                          x={0}
                          y={0}
                          width={btEv.is_wasted ? 96 : 86}
                          height={20}
                          rx={6}
                          fill="#7f1d1d"
                          stroke="#ef4444"
                        />
                        <text
                          x={btEv.is_wasted ? 48 : 43}
                          y={13}
                          textAnchor="middle"
                          fill="#fecaca"
                          fontSize={9}
                          fontWeight="bold"
                        >
                          {btEv.is_wasted ? '⚠ Wasted Check' : '← Step Back 1'}
                        </text>
                      </g>
                    )}
                  </g>
                );
              })}

            {/* CBJ Backjump Arcs (Bold Amber/Gold Sweeping Jump Curves) */}
            {variant === 'CBJ' &&
              visualState.historicalBackjumps.map((bjEv, idx) => {
                const isCurrent =
                  activeEv?.step === bjEv.step &&
                  activeEv?.event_type === 'CONFLICT_BACKJUMP';

                const fromPos = bjEv.from_node_id ? layout.positioned[bjEv.from_node_id] : null;
                const toPos = bjEv.to_node_id ? layout.positioned[bjEv.to_node_id] : null;
                if (!fromPos || !toPos) return null;

                const depthSpan = Math.max(1, (fromPos.y - toPos.y) / LEVEL_V_GAP);
                const sweepOffset = 58 + depthSpan * 24;
                const ctrlX = Math.max(fromPos.x, toPos.x) + sweepOffset;
                const midY = (fromPos.y + toPos.y) / 2;
                const d = `M ${fromPos.x + 16} ${fromPos.y - 4} C ${ctrlX} ${fromPos.y - 10}, ${ctrlX} ${toPos.y + 10}, ${toPos.x + 18} ${toPos.y + 4}`;

                return (
                  <g
                    key={`cbj-arc-${bjEv.step}-${idx}`}
                    opacity={isCurrent ? 1 : isFinished ? 0.85 : 0.4}
                  >
                    <path
                      d={d}
                      fill="none"
                      stroke="#f59e0b"
                      strokeWidth={isCurrent ? 4 : 2.8}
                      strokeLinecap="round"
                      markerEnd={`url(#arrow-cbj-${variant})`}
                      filter={`url(#glow-gold-${variant})`}
                    />
                    <g transform={`translate(${ctrlX - 38}, ${midY - 12})`}>
                      <rect
                        x={0}
                        y={0}
                        width={118}
                        height={24}
                        rx={8}
                        fill="#451a03"
                        stroke="#f59e0b"
                        strokeWidth={1.5}
                      />
                      <text
                        x={59}
                        y={15}
                        textAnchor="middle"
                        fill="#fde68a"
                        fontSize={10}
                        fontWeight="900"
                      >
                        ⚡ JUMP ({bjEv.skipped_vars.length} skipped)
                      </text>
                    </g>
                  </g>
                );
              })}

            {/* Tree Nodes */}
            <g>
              {result.tree_nodes.map((n) => {
                if (!visualState.visibleIds.has(n.node_id)) return null;
                const pos = layout.positioned[n.node_id];
                if (!pos) return null;

                const status = visualState.statuses[n.node_id] || 'assigned';
                const cset = visualState.conflictBadges[n.node_id] || [];
                const isRoot = n.node_id === 'root';

                let fill = '#0f172a';
                let stroke = '#38bdf8';
                let radius = isRoot ? 15 : 17;
                let opacity = 1;

                if (isRoot) {
                  fill = '#1e293b';
                  stroke = visualState.solved ? '#10b981' : '#64748b';
                } else if (status === 'exploring') {
                  fill = '#083344';
                  stroke = '#22d3ee';
                } else if (status === 'assigned') {
                  fill = '#064e3b';
                  stroke = '#10b981';
                } else if (status === 'solution') {
                  fill = '#059669';
                  stroke = '#6ee7b7';
                } else if (status === 'dead_end') {
                  fill = '#7f1d1d';
                  stroke = '#ef4444';
                  opacity = activeEv?.node_id === n.node_id ? 1 : 0.8;
                } else if (status === 'backtracked') {
                  fill = '#1e293b';
                  stroke = '#475569';
                  opacity = 0.42;
                }

                return (
                  <g
                    key={`node-${n.node_id}`}
                    transform={`translate(${pos.x}, ${pos.y})`}
                    opacity={opacity}
                  >
                    <title>{`${n.var_label} = ${n.assigned_value} (${status})`}</title>

                    {/* Pulse ring on actively exploring node */}
                    {status === 'exploring' && (
                      <circle
                        r={radius + 7}
                        fill="none"
                        stroke="#22d3ee"
                        strokeWidth={2}
                        strokeOpacity={0.65}
                        className="animate-ping"
                      />
                    )}

                    {/* Main Node Circle */}
                    <circle
                      r={radius}
                      fill={fill}
                      stroke={stroke}
                      strokeWidth={status === 'solution' || status === 'exploring' ? 3 : 2}
                      filter={status === 'solution' ? `url(#glow-green-${variant})` : undefined}
                    />

                    {/* Inner Icon / ID */}
                    {status === 'dead_end' ? (
                      <text
                        y={5}
                        textAnchor="middle"
                        fill="#fecaca"
                        fontSize={15}
                        fontWeight="900"
                      >
                        ✗
                      </text>
                    ) : status === 'solution' ? (
                      <text
                        y={4}
                        textAnchor="middle"
                        fill="#ffffff"
                        fontSize={10}
                        fontWeight="900"
                      >
                        ✓ {n.var_id}
                      </text>
                    ) : (
                      <text
                        y={4}
                        textAnchor="middle"
                        fill={isRoot ? '#cbd5e1' : '#f8fafc'}
                        fontSize={10}
                        fontWeight="bold"
                      >
                        {isRoot ? 'Start' : n.var_id}
                      </text>
                    )}

                    {/* Assigned Value Label under node */}
                    {!isRoot && (
                      <g transform={`translate(0, ${radius + 13})`}>
                        <rect
                          x={-48}
                          y={-9}
                          width={96}
                          height={15}
                          rx={4}
                          fill="#020617"
                          fillOpacity={0.85}
                          stroke={status === 'solution' ? '#10b981' : '#1e293b'}
                          strokeWidth={0.8}
                        />
                        <text
                          y={2}
                          textAnchor="middle"
                          fill={
                            status === 'dead_end'
                              ? '#fca5a5'
                              : status === 'solution'
                              ? '#a7f3d0'
                              : '#cbd5e1'
                          }
                          fontSize={8.5}
                          fontFamily="monospace"
                        >
                          {formatVal(n.assigned_value)}
                        </text>
                      </g>
                    )}

                    {/* Conflict Set Badge for Dead-Ends (e.g. Conf={X1}) */}
                    {status === 'dead_end' && cset.length > 0 && (
                      <g transform={`translate(18, -22)`}>
                        <rect
                          x={0}
                          y={0}
                          width={Math.max(58, 42 + cset.join(',').length * 6)}
                          height={16}
                          rx={5}
                          fill="#450a0a"
                          stroke="#ef4444"
                          strokeWidth={1}
                        />
                        <text
                          x={Math.max(29, (42 + cset.join(',').length * 6) / 2)}
                          y={11}
                          textAnchor="middle"
                          fill="#fecaca"
                          fontSize={8.5}
                          fontWeight="bold"
                          fontFamily="monospace"
                        >
                          Conf={`{${cset.join(',')}}`}
                        </text>
                      </g>
                    )}
                  </g>
                );
              })}
            </g>
          </g>
        </svg>

        {/* Legend overlay bottom-left */}
        <div className="absolute bottom-2 left-2 bg-slate-950/85 backdrop-blur-sm border border-slate-800 rounded-lg px-2.5 py-1.5 flex items-center gap-3 text-[10px] text-slate-300 pointer-events-none">
          <span className="flex items-center gap-1">
            <span className="w-2.5 h-2.5 rounded-full bg-cyan-400 inline-block" /> Exploring
          </span>
          <span className="flex items-center gap-1">
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 inline-block" /> Valid / Solution
          </span>
          <span className="flex items-center gap-1">
            <span className="w-2.5 h-2.5 rounded-full bg-red-500 inline-block" /> Dead-End
          </span>
          <span className="flex items-center gap-1">
            <span className="w-2.5 h-2.5 rounded-full bg-slate-600 inline-block" /> Backtracked
          </span>
        </div>
      </div>

      {/* Live Step Narration Box */}
      <div
        className={`px-3.5 py-2.5 border-t text-xs min-h-[54px] flex items-center gap-2.5 ${
          activeEv?.event_type === 'CONFLICT_BACKJUMP'
            ? 'bg-amber-950/50 border-amber-600/60 text-amber-200'
            : activeEv?.event_type === 'CHRONOLOGICAL_BACKTRACK'
            ? 'bg-rose-950/40 border-rose-700/50 text-rose-200'
            : activeEv?.event_type === 'DEAD_END'
            ? 'bg-red-950/50 border-red-700/60 text-red-200'
            : activeEv?.event_type === 'SOLVED'
            ? 'bg-emerald-950/50 border-emerald-600/60 text-emerald-200'
            : 'bg-[#0b101b] border-slate-800 text-slate-300'
        }`}
      >
        <span className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-black/40 border border-white/10 shrink-0">
          {activeEv ? `Step ${activeEv.step}` : 'Step 0'}
        </span>
        <span className="font-medium leading-snug">
          {activeEv
            ? activeEv.message
            : 'Press Play or Step Forward (+1) to watch the search tree grow node-by-node.'}
        </span>
      </div>
    </div>
  );
};

export const SearchTreeModal: React.FC<SearchTreeModalProps> = ({
  isOpen,
  onClose,
  incidents,
  scale,
}) => {
  const [mode, setMode] = useState<'demo' | 'current_small'>('demo');
  const [data, setData] = useState<TreeCompareResponse | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  // Synchronized Playback State
  const [globalStep, setGlobalStep] = useState<number>(0);
  const [isPlaying, setIsPlaying] = useState<boolean>(false);
  const [speedMultiplier, setSpeedMultiplier] = useState<number>(1.5); // 0.5x to 5x
  const timerRef = useRef<any>(null);

  const fetchComparison = useCallback(
    async (selectedMode: 'demo' | 'current_small') => {
      setIsLoading(true);
      setIsPlaying(false);
      setError(null);
      try {
        const res = await fetch('/api/solve-tree-compare', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            mode: selectedMode,
            incidents: selectedMode === 'current_small' ? incidents : undefined,
          }),
        });
        if (!res.ok) {
          const errBody = await res.json().catch(() => ({}));
          throw new Error(errBody.detail || `Server responded with ${res.status}`);
        }
        const json: TreeCompareResponse = await res.json();
        setData(json);
        setGlobalStep(0);
      } catch (e: any) {
        setError(e.message || 'Failed to compute search tree comparison.');
      } finally {
        setIsLoading(false);
      }
    },
    [incidents]
  );

  useEffect(() => {
    if (isOpen) {
      fetchComparison(mode);
    } else {
      setIsPlaying(false);
    }
  }, [isOpen, mode, fetchComparison]);

  const maxSteps = useMemo(() => {
    if (!data) return 0;
    return Math.max(data.bt_result.trace_steps.length, data.cbj_result.trace_steps.length);
  }, [data]);

  // Synchronized Animation Timer
  useEffect(() => {
    if (isPlaying && maxSteps > 0) {
      const intervalMs = Math.max(90, Math.round(650 / speedMultiplier));
      timerRef.current = setInterval(() => {
        setGlobalStep((prev) => {
          if (prev >= maxSteps) {
            setIsPlaying(false);
            return prev;
          }
          return prev + 1;
        });
      }, intervalMs);
    } else if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }

    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, [isPlaying, maxSteps, speedMultiplier]);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-[9999] bg-black/85 backdrop-blur-md flex items-center justify-center p-3"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="w-[97vw] h-[94vh] bg-[#0b0f19] border border-slate-700/80 rounded-2xl shadow-2xl flex flex-col overflow-hidden">
        {/* Top Modal Header + Scenario Mode Toggle */}
        <div className="px-5 py-3 border-b border-slate-800 bg-[#0d131f] flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-xl bg-amber-500/15 border border-amber-500/40 text-amber-400">
              <GitBranch className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-base font-black text-white tracking-wide">
                  Search Tree Simulator: Backtracking (BT) vs. Conflict-Directed Backjumping (CBJ)
                </h2>
                <span className="px-2 py-0.5 rounded-full bg-cyan-950 border border-cyan-700/60 text-cyan-300 text-[10px] font-bold">
                  Small Scale Visual Proof
                </span>
              </div>
              <p className="text-xs text-slate-400">
                {data?.scenario_subtitle ||
                  'Compare chronological backtracking thrashing against conflict-directed level skipping on identical static ordering.'}
              </p>
            </div>
          </div>

          {/* Scenario Switcher + Close */}
          <div className="flex items-center gap-2.5">
            <div className="flex items-center p-1 bg-slate-900 border border-slate-700/80 rounded-xl">
              <button
                onClick={() => setMode('demo')}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition ${
                  mode === 'demo'
                    ? 'bg-amber-600 text-white shadow'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                <Sparkles className="w-3.5 h-3.5" />
                Classic Demo Scenario (6 Incidents)
              </button>
              <button
                onClick={() => setMode('current_small')}
                disabled={scale !== 'Small'}
                title={scale !== 'Small' ? 'Available in Small Scale only' : undefined}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition disabled:opacity-40 ${
                  mode === 'current_small'
                    ? 'bg-cyan-600 text-white shadow'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                <MapPin className="w-3.5 h-3.5" />
                Current Small Scale Map Incidents
              </button>
            </div>

            <button
              onClick={onClose}
              className="p-2 text-slate-400 hover:text-white hover:bg-slate-800 rounded-xl transition"
              title="Close Search Tree Simulator"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Synchronized Playback & Live Comparison Toolbar */}
        <div className="px-5 py-2.5 bg-[#0f1624] border-b border-slate-800 flex flex-wrap items-center justify-between gap-3">
          {/* Unified Controls */}
          <div className="flex items-center gap-2">
            <button
              onClick={() => {
                setIsPlaying(false);
                setGlobalStep(0);
              }}
              disabled={!data || globalStep === 0}
              className="px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold flex items-center gap-1 disabled:opacity-35 transition"
              title="Reset to Step 0"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              Reset
            </button>

            <button
              onClick={() => {
                setIsPlaying(false);
                setGlobalStep((s) => Math.max(0, s - 1));
              }}
              disabled={isPlaying || globalStep <= 0}
              className="px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold flex items-center gap-1 disabled:opacity-35 transition"
              title="Step Back (-1)"
            >
              <SkipBack className="w-3.5 h-3.5" />
              -1
            </button>

            <button
              onClick={() => {
                if (globalStep >= maxSteps) {
                  setGlobalStep(0);
                }
                setIsPlaying((p) => !p);
              }}
              disabled={!data || maxSteps === 0}
              className="px-4 py-1.5 rounded-lg bg-gradient-to-r from-cyan-600 to-indigo-600 hover:from-cyan-500 hover:to-indigo-500 text-white text-xs font-bold flex items-center gap-1.5 shadow-lg disabled:opacity-40 transition active:scale-95"
            >
              {isPlaying ? (
                <>
                  <Pause className="w-3.5 h-3.5 fill-white" /> Pause
                </>
              ) : (
                <>
                  <Play className="w-3.5 h-3.5 fill-white" /> Play Both
                </>
              )}
            </button>

            <button
              onClick={() => {
                setIsPlaying(false);
                setGlobalStep((s) => Math.min(maxSteps, s + 1));
              }}
              disabled={isPlaying || globalStep >= maxSteps}
              className="px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold flex items-center gap-1 disabled:opacity-35 transition"
              title="Step Forward (+1)"
            >
              +1
              <SkipForward className="w-3.5 h-3.5" />
            </button>

            <button
              onClick={() => {
                setIsPlaying(false);
                setGlobalStep(maxSteps);
              }}
              disabled={!data || globalStep >= maxSteps}
              className="px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-amber-300 text-xs font-semibold flex items-center gap-1 disabled:opacity-35 transition"
              title="Skip to End"
            >
              <FastForward className="w-3.5 h-3.5" />
              Skip to End
            </button>

            {/* Speed Slider */}
            <div className="flex items-center gap-2 pl-3 ml-1 border-l border-slate-700 text-xs text-slate-300">
              <Gauge className="w-3.5 h-3.5 text-cyan-400" />
              <span className="text-[11px] text-slate-400">Speed:</span>
              <input
                type="range"
                min={0.5}
                max={5}
                step={0.5}
                value={speedMultiplier}
                onChange={(e) => setSpeedMultiplier(Number(e.target.value))}
                className="w-24 accent-amber-500 cursor-pointer"
              />
              <span className="font-mono text-amber-300 font-bold text-xs min-w-[34px]">
                {speedMultiplier}x
              </span>
            </div>
          </div>

          {/* Synchronized Step Progress + Headline Savings */}
          {data && (
            <div className="flex items-center gap-3 text-xs">
              <div className="px-3 py-1 rounded-lg bg-slate-900 border border-slate-800 font-mono text-slate-300">
                Timeline Step:{' '}
                <span className="text-cyan-300 font-bold">
                  {globalStep} / {maxSteps}
                </span>
              </div>
              {data.bt_result.nodes_explored > data.cbj_result.nodes_explored && (
                <div className="px-3 py-1 rounded-lg bg-emerald-950/60 border border-emerald-700/50 text-emerald-300 font-semibold flex items-center gap-1.5">
                  <Zap className="w-3.5 h-3.5 text-amber-400" />
                  CBJ explores{' '}
                  <span className="font-mono font-black text-white">
                    {Math.round(
                      ((data.bt_result.nodes_explored - data.cbj_result.nodes_explored) /
                        Math.max(1, data.bt_result.nodes_explored)) *
                        100
                    )}
                    % fewer nodes
                  </span>{' '}
                  ({data.cbj_result.nodes_explored} vs {data.bt_result.nodes_explored})
                </div>
              )}
            </div>
          )}
        </div>

        {/* Main Dual Side-by-Side Trees */}
        <div className="flex-1 p-3 overflow-hidden">
          {isLoading ? (
            <div className="w-full h-full flex flex-col items-center justify-center text-slate-400 gap-3">
              <div className="w-8 h-8 border-2 border-amber-500 border-t-transparent rounded-full animate-spin" />
              <span className="text-sm font-semibold">
                Building synchronized BT vs. CBJ search trees…
              </span>
            </div>
          ) : error ? (
            <div className="w-full h-full flex flex-col items-center justify-center text-rose-400 gap-2">
              <AlertOctagon className="w-8 h-8" />
              <p className="text-sm font-bold">{error}</p>
            </div>
          ) : data ? (
            <div className="grid grid-cols-2 gap-3 h-full">
              <TreeCanvasPanel
                title="Standard Backtracking (Chronological BT)"
                subtitle="Steps blindly back 1 level at a time (throttled by unrelated Relief/Fire/Police variables)"
                variant="BT"
                result={data.bt_result}
                levels={data.levels}
                stepCount={globalStep}
              />
              <TreeCanvasPanel
                title="Conflict-Directed Backjumping (CBJ)"
                subtitle="Tracks Conf(X) sets and jumps past intermediate unrelated levels straight to the culprit"
                variant="CBJ"
                result={data.cbj_result}
                levels={data.levels}
                stepCount={globalStep}
              />
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
};
