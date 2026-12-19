import React, { useMemo, useState } from 'react';
import { ArrowRight, RefreshCw, Search } from 'lucide-react';
import type {
  Department,
  ExceptionTicket,
  OpsMetrics,
  ScenarioPreset,
  TicketStatus,
} from '../types/contracts';
import {
  formatExceptionType,
  formatStatusText,
  formatUsd,
  formatUsdPrecise,
  statusTextColor,
} from '../utils/format';

interface QueueViewProps {
  tickets: ExceptionTicket[];
  metrics: OpsMetrics | null;
  presets: ScenarioPreset[];
  loading: boolean;
  error: string | null;
  runningPresetId: string | null;
  onSelectTicket: (ticketId: string) => void;
  onRunPreset: (presetId: string) => void;
  onRefresh: () => void;
}

const DEPARTMENT_TABS: Array<{ label: string; value: Department | 'ALL' }> = [
  { label: 'All queues', value: 'ALL' },
  { label: 'Finance', value: 'Finance' },
  { label: 'Procurement', value: 'Procurement' },
  { label: 'Warehouse & Logistics', value: 'Warehouse & Logistics' },
];

const STATUS_OPTIONS: Array<{ label: string; value: TicketStatus | 'ALL' }> = [
  { label: 'All statuses', value: 'ALL' },
  { label: 'Open', value: 'OPEN' },
  { label: 'Escalated', value: 'ESCALATED' },
  { label: 'On hold', value: 'ON_HOLD' },
  { label: 'Resolved', value: 'RESOLVED' },
];

export const QueueView: React.FC<QueueViewProps> = ({
  tickets,
  metrics,
  presets,
  loading,
  error,
  runningPresetId,
  onSelectTicket,
  onRunPreset,
  onRefresh,
}) => {
  const [department, setDepartment] = useState<Department | 'ALL'>('ALL');
  const [statusFilter, setStatusFilter] = useState<TicketStatus | 'ALL'>('ALL');
  const [query, setQuery] = useState('');

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return tickets.filter((t) => {
      if (department !== 'ALL' && t.assigned_department !== department) return false;
      if (statusFilter !== 'ALL' && t.status !== statusFilter) return false;
      if (!q) return true;
      return (
        t.ticket_id.toLowerCase().includes(q) ||
        t.invoice_id.toLowerCase().includes(q) ||
        t.po_id.toLowerCase().includes(q) ||
        t.vendor_name.toLowerCase().includes(q) ||
        t.exception_type.toLowerCase().includes(q)
      );
    });
  }, [tickets, department, statusFilter, query]);

  const countsByDept = useMemo(() => {
    const map: Record<string, number> = { ALL: tickets.length };
    for (const t of tickets) {
      map[t.assigned_department] = (map[t.assigned_department] ?? 0) + 1;
    }
    return map;
  }, [tickets]);

  const openCount = useMemo(
    () => tickets.filter((t) => t.status === 'OPEN' || t.status === 'ESCALATED').length,
    [tickets]
  );
  const escalatedCount = useMemo(
    () => tickets.filter((t) => t.status === 'ESCALATED').length,
    [tickets]
  );
  const savingsPct =
    metrics && metrics.naive_all_llm_cost_usd > 0
      ? Math.round((metrics.cost_saved_usd / metrics.naive_all_llm_cost_usd) * 100)
      : 0;

  return (
    <div className="space-y-6">
      {/* KPI Summary Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 border border-slate-200 bg-white divide-y sm:divide-y-0 sm:divide-x divide-slate-200 rounded-lg">
        <div className="p-5">
          <div className="text-xs font-medium text-slate-500">Auto-approved (Tier 0)</div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-semibold tracking-tight text-slate-900 font-mono tabular-nums">
              {metrics ? metrics.auto_approved_count : '—'}
            </span>
            <span className="text-xs text-emerald-700 font-medium">
              $0.00 LLM cost
            </span>
          </div>
          <div className="mt-1 text-xs text-slate-500 tabular-nums">
            {metrics ? `${metrics.total_ingests} total ingests processed` : 'Loading ledger'}
          </div>
        </div>

        <div className="p-5">
          <div className="text-xs font-medium text-slate-500">Active exceptions</div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-semibold tracking-tight text-slate-900 font-mono tabular-nums">
              {openCount}
            </span>
            {escalatedCount > 0 && (
              <span className="text-xs text-red-700 font-medium tabular-nums">
                {escalatedCount} escalated
              </span>
            )}
          </div>
          <div className="mt-1 text-xs text-slate-500 tabular-nums">
            {tickets.length} tickets across 3 queues
          </div>
        </div>

        <div className="p-5">
          <div className="text-xs font-medium text-slate-500">Cost saved vs all-LLM</div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-semibold tracking-tight text-slate-900 font-mono tabular-nums">
              {metrics ? formatUsdPrecise(metrics.cost_saved_usd) : '—'}
            </span>
            <span className="text-xs text-emerald-700 font-medium tabular-nums">
              {savingsPct}% lower
            </span>
          </div>
          <div className="mt-1 text-xs text-slate-500 tabular-nums">
            {metrics ? `Actual ${formatUsdPrecise(metrics.estimated_cost_usd)}` : 'Tiered routing'}
          </div>
        </div>

        <div className="p-5">
          <div className="text-xs font-medium text-slate-500">PII fields redacted</div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-semibold tracking-tight text-slate-900 font-mono tabular-nums">
              {metrics ? metrics.pii_redaction_events : '—'}
            </span>
            <span className="text-xs text-slate-500">pre-inference</span>
          </div>
          <div className="mt-1 text-xs text-slate-500 tabular-nums">
            IBAN, phone & tax IDs masked
          </div>
        </div>
      </div>

      {/* One-Click Scenario Preset Strip */}
      <div className="bg-white border border-slate-200 rounded-lg px-5 py-3.5 flex flex-wrap items-center gap-3 justify-between">
        <div className="text-xs font-medium text-slate-600 whitespace-nowrap">
          Quick ingest preset
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          {presets.slice(0, 6).map((preset) => (
            <button
              key={preset.id}
              type="button"
              disabled={runningPresetId !== null}
              onClick={() => onRunPreset(preset.id)}
              className="px-3 py-1.5 text-xs font-medium text-slate-700 bg-slate-50 hover:bg-slate-100 hover:text-slate-900 border border-slate-200 rounded-md transition-colors whitespace-nowrap shrink-0 disabled:opacity-50"
            >
              {runningPresetId === preset.id ? 'Running...' : preset.label}
            </button>
          ))}
        </div>
      </div>

      {/* Queue Controls & Department Tabs */}
      <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
        <div className="px-5 pt-4 pb-3 border-b border-slate-200 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div className="flex items-center gap-1 p-1 bg-slate-100 rounded-lg overflow-x-auto">
            {DEPARTMENT_TABS.map((tab) => {
              const active = department === tab.value;
              return (
                <button
                  key={tab.value}
                  type="button"
                  onClick={() => setDepartment(tab.value)}
                  className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap shrink-0 ${
                    active
                      ? 'bg-white text-slate-900 shadow-xs'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  {tab.label}
                  <span className="ml-1.5 text-slate-400 font-mono tabular-nums">
                    {countsByDept[tab.value] ?? 0}
                  </span>
                </button>
              );
            })}
          </div>

          <div className="flex items-center gap-2">
            <div className="relative flex-1 sm:w-64">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search invoice, PO, vendor..."
                className="w-full pl-8 pr-3 py-1.5 text-xs bg-slate-50 border border-slate-200 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-600/20 focus:border-blue-600 text-slate-900 placeholder:text-slate-400"
              />
            </div>

            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value as TicketStatus | 'ALL')}
              aria-label="Filter by status"
              className="px-2.5 py-1.5 text-xs bg-slate-50 border border-slate-200 rounded-md text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-600/20 focus:border-blue-600"
            >
              {STATUS_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>

            <button
              type="button"
              onClick={onRefresh}
              aria-label="Refresh exception queue"
              className="p-1.5 text-slate-600 hover:text-slate-900 hover:bg-slate-100 border border-slate-200 rounded-md transition-colors shrink-0"
            >
              <RefreshCw className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        {error && (
          <div className="px-5 py-3 bg-red-50 border-b border-red-200 text-xs text-red-800 flex items-center justify-between gap-4">
            <span>Unable to load queue: {error}</span>
            <button
              type="button"
              onClick={onRefresh}
              className="font-medium underline underline-offset-2 whitespace-nowrap shrink-0"
            >
              Retry
            </button>
          </div>
        )}

        {/* Table */}
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50/70 text-xs font-medium text-slate-500">
                <th className="py-2.5 pl-5 pr-3 whitespace-nowrap">Ticket</th>
                <th className="py-2.5 px-3 whitespace-nowrap">Vendor &amp; exception</th>
                <th className="py-2.5 px-3 whitespace-nowrap">Department</th>
                <th className="py-2.5 px-3 whitespace-nowrap">Status</th>
                <th className="py-2.5 px-3 text-right whitespace-nowrap">Variance</th>
                <th className="py-2.5 px-3 text-right whitespace-nowrap">SLA</th>
                <th className="py-2.5 px-3 text-right whitespace-nowrap">Confidence</th>
                <th className="py-2.5 pl-3 pr-5 text-right whitespace-nowrap">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-xs">
              {loading && tickets.length === 0 ? (
                Array.from({ length: 6 }).map((_, idx) => (
                  <tr key={idx} className="animate-pulse">
                    <td className="py-3 pl-5 pr-3">
                      <div className="h-3.5 w-24 bg-slate-200 rounded" />
                    </td>
                    <td className="py-3 px-3">
                      <div className="h-3.5 w-48 bg-slate-200 rounded" />
                    </td>
                    <td className="py-3 px-3">
                      <div className="h-3.5 w-28 bg-slate-200 rounded" />
                    </td>
                    <td className="py-3 px-3">
                      <div className="h-3.5 w-16 bg-slate-200 rounded" />
                    </td>
                    <td className="py-3 px-3">
                      <div className="h-3.5 w-16 bg-slate-200 rounded ml-auto" />
                    </td>
                    <td className="py-3 px-3">
                      <div className="h-3.5 w-10 bg-slate-200 rounded ml-auto" />
                    </td>
                    <td className="py-3 px-3">
                      <div className="h-3.5 w-12 bg-slate-200 rounded ml-auto" />
                    </td>
                    <td className="py-3 pl-3 pr-5">
                      <div className="h-3.5 w-12 bg-slate-200 rounded ml-auto" />
                    </td>
                  </tr>
                ))
              ) : filtered.length === 0 ? (
                <tr>
                  <td colSpan={8} className="py-14 px-6 text-center">
                    <p className="text-sm font-medium text-slate-900">
                      No matching exception tickets
                    </p>
                    <p className="mt-1 text-xs text-slate-500">
                      Adjust the department tab, status filter, or run a scenario preset to ingest a new triplet.
                    </p>
                    <div className="mt-4 flex items-center justify-center gap-2">
                      <button
                        type="button"
                        onClick={() => {
                          setDepartment('ALL');
                          setStatusFilter('ALL');
                          setQuery('');
                        }}
                        className="px-3.5 py-2 text-xs font-medium text-slate-700 bg-white border border-slate-300 rounded-md hover:bg-slate-50"
                      >
                        Clear filters
                      </button>
                      <button
                        type="button"
                        onClick={() => onRunPreset('partial_delivery')}
                        className="px-3.5 py-2 text-xs font-medium text-white bg-slate-900 rounded-md hover:bg-slate-800"
                      >
                        Ingest sample exception
                      </button>
                    </div>
                  </td>
                </tr>
              ) : (
                filtered.map((ticket) => {
                  const totalVariance = ticket.line_item_diffs.reduce(
                    (sum, d) => sum + d.variance_amount,
                    0
                  );
                  return (
                    <tr
                      key={ticket.ticket_id}
                      onClick={() => onSelectTicket(ticket.ticket_id)}
                      className="hover:bg-slate-50 cursor-pointer transition-colors"
                    >
                      <td className="py-2.5 pl-5 pr-3 whitespace-nowrap">
                        <div className="font-mono font-medium text-slate-900 tabular-nums">
                          {ticket.invoice_id}
                        </div>
                        <div className="text-[11px] text-slate-500 font-mono tabular-nums">
                          {ticket.po_id}
                          {ticket.grn_id ? ` · ${ticket.grn_id}` : ' · no GRN'}
                        </div>
                      </td>
                      <td className="py-2.5 px-3">
                        <div className="font-medium text-slate-900">
                          {ticket.vendor_name}
                        </div>
                        <div className="text-[11px] text-slate-500">
                          {formatExceptionType(ticket.exception_type)}
                          {ticket.pii_redacted_fields.length > 0 && (
                            <span>
                              {' '}
                              · {ticket.pii_redacted_fields.length} PII masked
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="py-2.5 px-3 text-slate-700 whitespace-nowrap">
                        {ticket.assigned_department}
                      </td>
                      <td className={`py-2.5 px-3 whitespace-nowrap ${statusTextColor(ticket.status)}`}>
                        {formatStatusText(ticket.status)}
                      </td>
                      <td className="py-2.5 px-3 text-right font-mono tabular-nums text-slate-900 whitespace-nowrap">
                        {ticket.exception_type === 'DUPLICATE_INVOICE'
                          ? 'Duplicate'
                          : formatUsd(totalVariance)}
                      </td>
                      <td className="py-2.5 px-3 text-right font-mono tabular-nums text-slate-600 whitespace-nowrap">
                        {ticket.sla_hours_remaining}h
                      </td>
                      <td className="py-2.5 px-3 text-right font-mono tabular-nums text-slate-700 whitespace-nowrap">
                        {Math.round(ticket.confidence_score * 100)}%
                      </td>
                      <td className="py-2.5 pl-3 pr-5 text-right whitespace-nowrap">
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            onSelectTicket(ticket.ticket_id);
                          }}
                          className="inline-flex items-center gap-1 text-xs font-medium text-blue-700 hover:text-blue-900"
                        >
                          Review
                          <ArrowRight className="w-3 h-3" />
                        </button>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        <div className="px-5 py-2.5 border-t border-slate-100 bg-slate-50/40 flex items-center justify-between text-[11px] text-slate-500">
          <span className="tabular-nums">
            Showing {filtered.length} of {tickets.length} exception tickets
          </span>
          <span>Click any row to open the 3-way diff viewer &amp; action console</span>
        </div>
      </div>
    </div>
  );
};
