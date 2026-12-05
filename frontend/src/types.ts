export type ResourceType =
  | 'Ambulance'
  | 'Fire Brigade'
  | 'Rescue Team'
  | 'Police Personnel'
  | 'Relief Team';

export type EmergencyCategory =
  | 'Medical Emergency'
  | 'Fire'
  | 'Accident'
  | 'Flood'
  | 'Earthquake'
  | 'Crime'
  | 'Other';

export interface ResourceInventory {
  total_capacity: number;
  available_units: number;
  unit_cost: number;
  capability_tags: string[];
}

export interface ResourceCenter {
  id: string;
  name: string;
  area: string;
  lat: number;
  lng: number;
  node_id: number;
  operational: boolean;
  category_type?: 'Hospital' | 'Fire' | 'Police' | 'Relief' | string;
  inventory: Record<string, ResourceInventory>;
}

export interface EmergencyIncident {
  id: string;
  title: string;
  category: EmergencyCategory;
  priority: number; // 1 to 5 (5 = Critical, 1 = Low)
  lat: number;
  lng: number;
  node_id: number;
  required_resources: Record<string, number>;
  escalated: boolean;
  escalation_count: number;
  budget_max: number;
  time_max_minutes: number;
  status: 'PENDING' | 'ASSIGNED' | 'PARTIAL' | 'ESCALATED' | 'UNASSIGNED';
}

export interface RoadBlockConstraint {
  u: number;
  v: number;
  blocked: boolean;
  traffic_factor: number;
  hazard_zone: boolean;
  name?: string;
  lat?: number;
  lng?: number;
  geometry_coords?: [number, number][];
}

export type RoadConstraintAction =
  | 'block'
  | 'heavy_traffic'
  | 'severe_congestion'
  | 'hazard'
  | 'clear';

export type CSPAlgorithm = 'backtracking' | 'backjumping' | 'min_conflicts';
export type CSPInference = 'none' | 'forward_checking' | 'mac';
export type VarHeuristic = 'priority' | 'mrv' | 'mrv_degree';
export type ValHeuristic = 'nearest' | 'lcv';

export interface CSPSolveRequest {
  algorithm: CSPAlgorithm;
  use_node_consistency: boolean;
  use_ac3: boolean;
  use_path_consistency: boolean;
  inference: CSPInference;
  var_heuristic: VarHeuristic;
  val_heuristic: ValHeuristic;
  max_steps: number;
  initial_strategy: 'nearest' | 'random';
  random_walk_prob: number;
  allow_random_restart: boolean;
  time_limit_sec: number;
}

export type CSPEventType =
  | 'INIT'
  | 'NODE_PRUNE'
  | 'AC3_CHECK_ARC'
  | 'AC3_PRUNE'
  | 'AC3_REQUEUE'
  | 'PC_TRIPLE_CHECK'
  | 'PC_CONFLICT'
  | 'PC_PRUNE'
  | 'HEURISTIC_MRV'
  | 'HEURISTIC_DEGREE'
  | 'HEURISTIC_LCV'
  | 'FC_PRUNE'
  | 'FC_WIPEOUT'
  | 'MAC_PROPAGATE'
  | 'SELECT_VAR'
  | 'TRY_VALUE'
  | 'ASSIGN_SUCCESS'
  | 'CONFLICT'
  | 'BACKTRACK'
  | 'CBJ_CONFLICT_SET'
  | 'CBJ_BACKJUMP'
  | 'LOCAL_INIT_COMPLETE'
  | 'LOCAL_PICK_CONFLICTED'
  | 'LOCAL_EVALUATE_VALUES'
  | 'LOCAL_REPAIR'
  | 'LOCAL_OPTIMUM'
  | 'EXHAUSTED'
  | 'COMPLETE';

export interface CSPTraceEvent {
  step: number;
  event_type: CSPEventType;
  var_id?: string;
  incident_id?: string;
  center_id?: string;
  unit_id?: string;
  resource_type?: string;
  details: string;
  domain_size?: number;
  conflict_set?: string[];
  skipped_vars?: string[];
  from_var?: string;
  to_var?: string;
  triple_vars?: string[];
  pruned_unit_id?: string;
  prune_reason?: string;
  total_conflicts?: number;
  conflict_scores?: Record<string, number>;
  mrv_candidate_sizes?: Record<string, number>;
  degree_count?: number;
  lcv_ruled_out_counts?: Record<string, number>;
  current_assignments_count?: number;
}

export interface RouteInfo {
  var_id: string;
  incident_id: string;
  center_id: string;
  center_name: string;
  unit_id: string;
  resource_type: string;
  distance_km: number;
  travel_time_min: number;
  cost: number;
  path_nodes: number[];
  path_coords: [number, number][]; // [lat, lng]
}

export interface CSPSolution {
  success: boolean;
  status: 'SOLVED' | 'UNSOLVABLE' | 'LOCAL_OPTIMUM' | 'PARTIAL';
  algorithm: string;
  scale: string;
  allocated_count: number;
  total_variables: number;
  unassigned_count: number;
  total_travel_time_min: number;
  total_cost: number;
  states_explored: number;
  backtracks: number;
  backjumps: number;
  domain_values_pruned: number;
  final_conflicts: number;
  conflicts_history: number[];
  repairs_count: number;
  execution_time_ms: number;
  subproblems_count: number;
  assignments: Record<string, string | null>;
  routes: RouteInfo[];
  trace_events: CSPTraceEvent[];
}

export interface BenchmarkMetric {
  algorithm: string;
  algorithm_family: string;
  scale: string;
  status: string;
  allocated_count: number;
  total_variables: number;
  allocation_rate_pct: number;
  total_travel_time_min: number;
  total_cost: number;
  states_or_repairs: number;
  backtracks: number;
  backjumps: number;
  skipped_levels: number;
  domains_pruned: number;
  final_conflicts: number;
  memory_profile_kb: number;
  execution_time_ms: number;
}

export interface BenchmarkResponse {
  scale: string;
  total_incidents: number;
  total_variables: number;
  results: BenchmarkMetric[];
}

export interface ConstraintGraphNode {
  id: string;
  incident_id: string;
  resource_type: string;
  priority: number;
  category: string;
  domain_size: number;
  subproblem_id: number;
  lat: number;
  lng: number;
}

export interface ConstraintGraphEdge {
  source: string;
  target: string;
  type: string;
}

export interface SubproblemCluster {
  subproblem_id: number;
  variables_count: number;
  variables: string[];
  resource_types: string[];
  categories: string[];
  is_independent: boolean;
}

export interface ConstraintCategorySummary {
  type: string;
  description: string;
}

export interface ConstraintsSummary {
  unary_count: number;
  binary_count: number;
  global_count: number;
  higher_order_count: number;
  soft_count: number;
  total_constraints: number;
  categories: ConstraintCategorySummary[];
}

export interface FormalTupleSnapshot {
  variables_count: number;
  total_physical_units: number;
  subproblems_count: number;
  variables: any[];
  initial_domains: Record<string, string[]>;
}

export interface FormulationSnapshot {
  formal_tuple: FormalTupleSnapshot;
  constraint_graph: {
    nodes: ConstraintGraphNode[];
    edges: ConstraintGraphEdge[];
    subproblems: SubproblemCluster[];
  };
  constraints_summary: ConstraintsSummary;
}

export type ClickMode =
  | 'inspect'
  | 'add_incident'
  | 'escalate'
  | 'constrain_road'
  | 'toggle_center';

// =============================================================================
// Search Tree Simulator (BT vs. CBJ Visual Comparison) Types
// =============================================================================

export type TreeNodeStatus =
  | 'root'
  | 'exploring'
  | 'assigned'
  | 'dead_end'
  | 'solution'
  | 'backtracked';

export interface TreeNodeInfo {
  node_id: string;
  parent_id: string | null;
  depth: number;
  var_id: string;
  var_label: string;
  resource_type: string;
  assigned_value: string;
  status: TreeNodeStatus;
  conflict_set: string[];
  created_at_step: number;
}

export type TreeTraceEventType =
  | 'EXPLORE_NODE'
  | 'DEAD_END'
  | 'CHRONOLOGICAL_BACKTRACK'
  | 'CONFLICT_BACKJUMP'
  | 'SOLVED'
  | 'UNSOLVABLE';

export interface TreeTraceStep {
  step: number;
  event_type: TreeTraceEventType;
  node_id?: string | null;
  from_node_id?: string | null;
  to_node_id?: string | null;
  var_id?: string | null;
  assigned_value?: string | null;
  conflict_with_var?: string | null;
  conflict_set: string[];
  skipped_vars: string[];
  is_wasted: boolean;
  solution_path_node_ids: string[];
  message: string;
}

export interface TreeLevelMeta {
  depth: number;
  var_id: string;
  var_label: string;
  short_label: string;
  resource_type: string;
  area: string;
}

export interface TreeRunResult {
  algorithm: 'BT' | 'CBJ';
  solved: boolean;
  capped: boolean;
  nodes_explored: number;
  dead_ends: number;
  backtracks: number;
  backjumps: number;
  levels_skipped: number;
  time_ms: number;
  tree_nodes: TreeNodeInfo[];
  trace_steps: TreeTraceStep[];
  solution_path_node_ids: string[];
}

export interface TreeCompareResponse {
  mode: string;
  scenario_title: string;
  scenario_subtitle: string;
  levels: TreeLevelMeta[];
  bt_result: TreeRunResult;
  cbj_result: TreeRunResult;
}
