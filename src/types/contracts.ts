/**
 * Shared TypeScript contracts mirroring docs/contracts.md and backend/app/contracts.py.
 */

export type Scenario =
  | 'CLEAN'
  | 'PARTIAL_DELIVERY_OVERBILL'
  | 'PRICE_VARIANCE'
  | 'MISSING_GRN'
  | 'DUPLICATE_INVOICE'
  | 'UNORDERED_ITEM';

export type ExceptionType =
  | 'PARTIAL_DELIVERY_OVERBILL'
  | 'PRICE_VARIANCE'
  | 'MISSING_GRN'
  | 'DUPLICATE_INVOICE'
  | 'UNORDERED_ITEM';

export type TicketStatus =
  | 'OPEN'
  | 'ON_HOLD'
  | 'ESCALATED'
  | 'RESOLVED'
  | 'AUTO_APPROVED';

export type RoutingPath = 'TIER_0_DETERMINISTIC' | 'TIER_2_MULTI_AGENT';

export type Department =
  | 'Procurement'
  | 'Warehouse & Logistics'
  | 'Finance';

export type PipelineStage =
  | 'match_gate'
  | 'redaction'
  | 'investigator'
  | 'router'
  | 'drafter'
  | 'fallback';

export type Outcome = 'AUTO_APPROVED' | 'EXCEPTION' | 'NEEDS_REVIEW';

export type ResolutionAction =
  | 'APPROVE'
  | 'HOLD'
  | 'ESCALATE'
  | 'SEND_DISPUTE'
  | 'RESOLVE';

export interface InvoiceLine {
  item_code: string;
  description: string;
  qty: number;
  unit_price: number;
}

export interface POLine {
  item_code: string;
  qty: number;
  unit_price: number;
}

export interface GRNLine {
  item_code: string;
  qty: number;
}

export interface Invoice {
  invoice_id: string;
  vendor_name: string;
  lines: InvoiceLine[];
  vendor_bank_iban?: string | null;
  contact_phone?: string | null;
  tax_id?: string | null;
}

export interface PurchaseOrder {
  po_id: string;
  lines: POLine[];
}

export interface GoodsReceiptNote {
  grn_id: string;
  lines: GRNLine[];
}

export interface DocumentTriplet {
  triplet_id: string;
  scenario?: Scenario | null;
  invoice: Invoice;
  po: PurchaseOrder;
  grn?: GoodsReceiptNote | null;
}

export interface LineItemDiff {
  item_code: string;
  description: string;
  po_qty?: number | null;
  grn_qty?: number | null;
  invoice_qty: number;
  po_unit_price?: number | null;
  unit_price: number;
  variance_amount: number;
}

export interface Telemetry {
  latency_ms: number;
  tokens_used: number;
  estimated_cost_usd: number;
  naive_all_llm_cost_usd: number;
  model_used: string;
}

export interface ExceptionTicket {
  ticket_id: string;
  invoice_id: string;
  po_id: string;
  grn_id: string | null;
  vendor_name: string;
  status: TicketStatus;
  routing_path: RoutingPath;
  exception_type: ExceptionType;
  assigned_department: Department;
  sla_hours_remaining: number;
  confidence_score: number;
  pii_redacted_fields: string[];
  root_cause_summary: string;
  line_item_diffs: LineItemDiff[];
  recommended_action: string;
  drafted_communication: string;
  telemetry: Telemetry;
}

export interface TelemetryLog {
  log_id: string;
  ticket_id: string | null;
  stage: PipelineStage;
  latency_ms: number;
  tokens_used: number;
  estimated_cost_usd: number;
  naive_all_llm_cost_usd: number;
  model_used: string;
  pii_redaction_events: number;
  fallback_triggered: boolean;
  created_at: string;
}

export interface AuditEntry {
  audit_id: string;
  ticket_id: string | null;
  triplet_id: string | null;
  action: string;
  actor: string;
  note: string | null;
  previous_status: string | null;
  new_status: string | null;
  created_at: string;
}

export interface IngestResponse {
  outcome: Outcome;
  triplet_id: string | null;
  ticket: ExceptionTicket | null;
  telemetry: TelemetryLog[];
  diagnostics: string[];
}

export interface StageMetric {
  count: number;
  average_latency_ms: number;
  p95_latency_ms: number;
}

export interface OpsMetrics {
  total_telemetry_events: number;
  total_tickets: number;
  total_ingests: number;
  failed_ingests: number;
  auto_approved_count: number;
  error_rate: number;
  latency_by_stage: Record<string, StageMetric>;
  p95_latency_ms: number;
  tokens_used: number;
  estimated_cost_usd: number;
  naive_all_llm_cost_usd: number;
  cost_saved_usd: number;
  cost_per_hour_usd: number;
  pii_redaction_events: number;
  fallback_count: number;
  fallback_rate: number;
  routing_distribution: Record<string, number>;
}

export interface BenchmarkModeMetrics {
  requests: number;
  auto_approved: number;
  exceptions: number;
  needs_review: number;
  latency_ms: number;
  average_latency_ms: number;
  tokens_used: number;
  estimated_cost_usd: number;
  fallback_count: number;
}

export interface BenchmarkResponse {
  dataset_size: number;
  triplet_ids: string[];
  same_dataset: boolean;
  naive_is_estimate: boolean;
  naive_all_llm: BenchmarkModeMetrics;
  tiered_routing: BenchmarkModeMetrics;
  cost_saved_usd: number;
  cost_reduction_pct: number;
}

export interface VendorPattern {
  vendor_name: string;
  exception_count: number;
  total_variance_amount: number;
  average_confidence_score: number;
  exception_types: Record<string, number>;
}

export interface SplitShipmentResponse {
  triplet: DocumentTriplet;
  match: {
    is_clean: boolean;
    exception_type: ExceptionType | null;
    line_item_diffs: LineItemDiff[];
    evidence: string[];
    total_variance: number;
  };
}

export interface AuditPacket {
  packet_version: string;
  exported_at: string;
  ticket: ExceptionTicket;
  triplet: DocumentTriplet | null;
  telemetry: TelemetryLog[];
  audit_log: AuditEntry[];
  integrity_sha256: string;
}

export interface ScenarioPreset {
  id: string;
  label: string;
  description: string;
  expected_outcome: string;
  expected_department: string;
  triplet: DocumentTriplet | Record<string, unknown>;
}

export interface QAScenarioResult {
  id: number;
  title: string;
  passed: boolean;
  detail: string;
  evidence: string;
}
