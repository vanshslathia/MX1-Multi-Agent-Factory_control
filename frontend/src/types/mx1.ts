export interface User {
  id: number;
  email: string;
  full_name: string;
  role: string;
}

export interface CostBreakdown {
  maintenance_cost: number;
  breakdown_downtime_cost: number;
  quality_inspection_cost: number;
  scrap_and_rework_cost: number;
  inventory_holding_cost: number;
  material_procurement_cost: number;
  late_delivery_penalty: number;
}

export interface KPIs {
  otif_pct: number;
  total_operational_cost: number;
  cost_breakdown: CostBreakdown;
  total_production_units: number;
  completed_orders: number;
  on_time_in_full_orders: number;
  delayed_orders: number;
  total_orders: number;
  machine_utilisation_pct: number;
  total_downtime_hr: number;
  breakdown_count: number;
  defect_rate_pct: number;
  material_shortage_events: number;
  avg_order_completion_time_hr: number;
  hard_constraint_violations: number;
}

export interface ClaudeStatus {
  claude_available: boolean;
  model: string;
  blocker: string | null;
}

export interface SimulationStatus {
  preview?: boolean;
  run_id: string;
  seed: number;
  mode: 'ai_multi_agent' | 'ollama_local' | 'claude_live' | 'rule_based';
  provider_error?: string | null;
  model_calls?: Record<string, number>;
  reasoning_source: string;
  claude_status: ClaudeStatus;
  sim_time_hr: number;
  horizon_hours: number;
  active_breakdowns: string[];
  held_lots: string[];
  m2_job: string | null;
  open_pos: { po_id: string; material_id: string; eta: number }[];
  disruptions: { kind: string; time: number; message: string }[];
  progress_pct: number;
  paused: boolean;
  completed: boolean;
  kpis: KPIs;
}

export type Ai4iSensors = {
  air_temp_k: number;
  process_temp_k: number;
  rotational_speed_rpm: number;
  torque_nm: number;
  tool_wear_min: number;
};
export type SensorValue = keyof Ai4iSensors | 'temp_delta_k' | 'power_watts' | 'wear_torque';
export type Ai4iCheck = {
  status: 'review' | 'no_flag' | 'outside';
  samples: number;
  failures: number;
  features: Record<SensorValue, number>;
  outside: SensorValue[];
  path: {feature: SensorValue; value: number; operator: '>' | '<='; threshold: number}[];
};
export type Ai4iEvidence = {
  report: {
    rows: number; train: number; test: number; failures: number; test_failures: number;
    split: string; outside: number; outside_failures: number;
    screen: {precision: number; recall: number; tp: number; fp: number; fn: number; tn: number};
  };
  ranges: Record<SensorValue, [number, number]>;
  examples: Record<string, {udi: number; reading: Ai4iSensors; failure: boolean; modes: string[]}>;
};

export interface Machine {
  ai4i?: Ai4iCheck;
  machine_id: string;
  name: string;
  production_line: string;
  stage: string;
  status: 'Running' | 'Idle' | 'Degraded' | 'Under Maintenance' | 'Breakdown' | 'Safety Lockout';
  health_score: number;
  degradation_level: number;
  failure_probability: number;
  production_capacity_units_per_hr: number;
  base_processing_time_min_per_unit: number;
  operating_condition: {
    air_temp_k: number;
    process_temp_k: number;
    temp_delta_k: number;
    rotational_speed_rpm: number;
    torque_nm: number;
    tool_wear_min: number;
    power_watts: number;
  };
  current_job: string | null;
  current_job_progress_pct: number;
  safety_lockout: boolean;
  safety_lockout_reason: string | null;
  scheduled_pm_requested: boolean;
  total_runtime_hr: number;
  total_downtime_hr: number;
  breakdown_count: number;
  units_processed: number;
  maintenance_history: any[];
  downtime_history: any[];
  active_alerts: string[];
}

export interface Order {
  order_id: string;
  product_id: string;
  product_name: string;
  quality_tier: string;
  quantity: number;
  completed_qty: number;
  good_qty: number;
  defective_qty: number;
  priority: string;
  assigned_line: string;
  alternate_line: string | null;
  arrival_time_hr: number;
  due_time_hr: number;
  customer: string;
  status: string;
  lot_status: string;
  materials_reserved: boolean;
  current_machine_id: string | null;
  started_at_hr: number | null;
  completed_at_hr: number | null;
  dispatched_at_hr: number | null;
  reschedule_count: number;
}

export interface MaterialItem {
  material_id: string;
  name: string;
  unit: string;
  on_hand: number;
  reserved: number;
  available: number;
  reorder_level: number;
  reorder_quantity: number;
  unit_cost: number;
  consumed_total: number;
  shortage_events: number;
  below_reorder: boolean;
  open_pos: {
    po_id: string;
    quantity: number;
    ordered_at_hr: number;
    expected_arrival_hr: number;
    expedited: boolean;
    delivered: boolean;
  }[];
}

export interface SimEvent {
  timestamp_hr: number;
  event_type: string;
  message: string;
  severity: string;
  machine_id?: string;
  order_id?: string;
  material_id?: string;
}

export interface AgentSummary {
  agent_name: string;
  responsibility: string;
  status: string;
  reasoning_source: string;
  latest_observation: string;
  latest_proposal: string;
  reasoning_summary?: string;
  proposal_count: number;
  last_updated_hr: number;
}

export interface DecisionRecord {
  id?: number;
  run_id?: string;
  mode?: string;
  timestamp_hr: number;
  agent_name: string;
  proposed_action: string;
  action_params: Record<string, any>;
  decision_status: 'accepted' | 'rejected';
  coordinator_reason: string;
  validation_passed: boolean;
  validation_message: string;
  actual_outcome: string;
  tradeoff?: { a: CostOption; b: CostOption; winner: 'a' | 'b' };
  conflict_group?: string | null;
  reasoning_source: string;
  observation?: string;
  expected_impact?: string;
}

export interface CostOption {
  label: string;
  costs: Record<string, number>;
  total: number;
}

export interface TimelineBlock {
  machine_id: string;
  kind: 'production' | 'pm' | 'breakdown';
  order_id: string | null;
  failure_mode: string | null;
  start: number;
  end: number | null;
}
