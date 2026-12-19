import React, { useMemo, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Play } from 'lucide-react';
import type {
  AuditEntry,
  BenchmarkResponse,
  OpsMetrics,
  VendorPattern,
} from '../types/contracts';
import {
  formatDuration,
  formatTimestamp,
  formatUsd,
  formatUsdPrecise,
} from '../utils/format';

interface OpsViewProps {
  metrics: OpsMetrics | null;
  vendors: VendorPattern[];
  auditLog: AuditEntry[];
}

const DEPT_COLORS: Record<string, string> = {
  'Warehouse & Logistics': '#1d4ed8',
  Procurement: '#0f172a',
  Finance: '#d97706',
};

export const OpsView: React.FC<OpsViewProps> = ({ metrics, vendors, auditLog }) => {
  const [corpusSize, setCorpusSize] = useState(120);
  const [seed, setSeed] = useState(2026);
  const [benchmark, setBenchmark] = useState<BenchmarkResponse | null>(null);
  const [benchLoading, setBenchLoading] = useState(false);
  const [benchError, setBenchError] = useState<string | null>(null);
  const [auditFilter, setAuditFilter] = useState('');

  const runBench = async () => {
    setBenchLoading(true);
    setBenchError(null);
    try {
      const res = await fetch('/benchmark', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ corpus_size: corpusSize, seed }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Benchmark failed');
      setBenchmark(data);
    } catch (err) {
      setBenchError(err instanceof Error ? err.message : 'Unable to run benchmark');
    } finally {
      setBenchLoading(false);
    }
  };

  const stageLatencyData = useMemo(() => {
    if (!metrics) return [];
    return Object.entries(metrics.latency_by_stage).map(([stage, val]) => ({
      stage,
      avg: val.average_latency_ms,
      p95: val.p95_latency_ms,
      count: val.count,
    }));
  }, [metrics]);

  const routingData = useMemo(() => {
    if (!metrics) return [];
    return Object.entries(metrics.routing_distribution).map(([dept, count]) => ({
      department: dept,
      tickets: count,
    }));
  }, [metrics]);

  const costComparisonData = useMemo(() => {
    if (benchmark) {
      return [
        {
          mode: 'Naive all-LLM (est)',
          cost: benchmark.naive_all_llm.estimated_cost_usd,
          tokens: benchmark.naive_all_llm.tokens_used,
        },
        {
          mode: 'Tiered routing',
          cost: benchmark.tiered_routing.estimated_cost_usd,
          tokens: benchmark.tiered_routing.tokens_used,
        },
      ];
    }
    if (!metrics) return [];
    return [
      {
        mode: 'Naive all-LLM (est)',
        cost: metrics.naive_all_llm_cost_usd,
        tokens: 0,
      },
      {
        mode: 'Tiered routing',
        cost: metrics.estimated_cost_usd,
        tokens: metrics.tokens_used,
      },
    ];
  }, [benchmark, metrics]);

  const filteredAudit = useMemo(() => {
    const q = auditFilter.trim().toLowerCase();
    if (!q) return auditLog;
    return auditLog.filter(
      (a) =>
        a.action.toLowerCase().includes(q) ||
        (a.ticket_id ?? '').toLowerCase().includes(q) ||
        a.actor.toLowerCase().includes(q) ||
        (a.note ?? '').toLowerCase().includes(q)
    );
  }, [auditLog, auditFilter]);

  return (
    <div className="space-y-6">
      {/* Live Ops KPI Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 border border-slate-200 bg-white divide-y sm:divide-y-0 sm:divide-x divide-slate-200 rounded-lg">
        <div className="p-5">
          <div className="text-xs font-medium text-slate-500">Overall p95 latency</div>
          <div className="mt-2 text-2xl font-semibold font-mono tabular-nums text-slate-900">
            {metrics ? formatDuration(metrics.p95_latency_ms) : '—'}
          </div>
          <div className="mt-1 text-xs text-slate-500 tabular-nums">
            {metrics ? `${metrics.total_telemetry_events} stage events` : ''}
          </div>
        </div>

        <div className="p-5">
          <div className="text-xs font-medium text-slate-500">Estimated cost / hour</div>
          <div className="mt-2 text-2xl font-semibold font-mono tabular-nums text-slate-900">
            {metrics ? formatUsdPrecise(metrics.cost_per_hour_usd) : '—'}
          </div>
          <div className="mt-1 text-xs text-slate-500 tabular-nums">
            {metrics ? `${metrics.tokens_used.toLocaleString()} total tokens` : ''}
          </div>
        </div>

        <div className="p-5">
          <div className="text-xs font-medium text-slate-500">Fallback rate</div>
          <div className="mt-2 text-2xl font-semibold font-mono tabular-nums text-slate-900">
            {metrics ? `${(metrics.fallback_rate * 100).toFixed(1)}%` : '—'}
          </div>
          <div className="mt-1 text-xs text-slate-500 tabular-nums">
            {metrics ? `${metrics.fallback_count} fallback activations` : ''}
          </div>
        </div>

        <div className="p-5">
          <div className="text-xs font-medium text-slate-500">Validation error rate</div>
          <div className="mt-2 text-2xl font-semibold font-mono tabular-nums text-slate-900">
            {metrics ? `${(metrics.error_rate * 100).toFixed(1)}%` : '—'}
          </div>
          <div className="mt-1 text-xs text-slate-500 tabular-nums">
            {metrics ? `${metrics.failed_ingests} malformed blocked` : ''}
          </div>
        </div>
      </div>

      {/* Benchmark Controls */}
      <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-4">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              Naive all-LLM vs tiered routing benchmark
            </h2>
            <p className="text-xs text-slate-500">
              Runs deterministic corpora through <span className="font-mono">POST /benchmark</span>. Naive baseline is marked <span className="font-mono">naive_is_estimate: true</span>.
            </p>
          </div>
          <div className="flex flex-wrap items-end gap-3">
            <div>
              <label className="block text-[11px] font-medium text-slate-600 mb-1">
                Corpus size
              </label>
              <input
                type="number"
                min={10}
                max={1000}
                value={corpusSize}
                onChange={(e) => setCorpusSize(Number(e.target.value))}
                className="w-24 px-2.5 py-1.5 text-xs font-mono tabular-nums bg-slate-50 border border-slate-200 rounded-md"
              />
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-600 mb-1">
                Seed
              </label>
              <input
                type="number"
                value={seed}
                onChange={(e) => setSeed(Number(e.target.value))}
                className="w-24 px-2.5 py-1.5 text-xs font-mono tabular-nums bg-slate-50 border border-slate-200 rounded-md"
              />
            </div>
            <button
              type="button"
              disabled={benchLoading}
              onClick={runBench}
              className="inline-flex items-center gap-1.5 px-4 py-1.5 text-xs font-medium text-white bg-slate-900 hover:bg-slate-800 rounded-md disabled:opacity-50 whitespace-nowrap"
            >
              <Play className="w-3 h-3" />
              {benchLoading ? 'Running...' : 'Run benchmark'}
            </button>
          </div>
        </div>

        {benchError && (
          <div className="p-3 text-xs text-red-800 bg-red-50 border border-red-200 rounded-md">
            {benchError}
          </div>
        )}

        {benchmark && (
          <div className="grid grid-cols-2 lg:grid-cols-4 border border-slate-200 rounded-md divide-y lg:divide-y-0 lg:divide-x divide-slate-200 bg-slate-50/50 text-xs">
            <div className="p-3.5">
              <div className="text-slate-500">Dataset</div>
              <div className="mt-1 font-mono font-semibold text-slate-900 tabular-nums">
                {benchmark.dataset_size} triplets · seed {seed}
              </div>
            </div>
            <div className="p-3.5">
              <div className="text-slate-500">Naive all-LLM (est)</div>
              <div className="mt-1 font-mono font-semibold text-slate-900 tabular-nums">
                {formatUsdPrecise(benchmark.naive_all_llm.estimated_cost_usd)} ·{' '}
                {formatDuration(benchmark.naive_all_llm.average_latency_ms)} avg
              </div>
            </div>
            <div className="p-3.5">
              <div className="text-slate-500">Tiered routing</div>
              <div className="mt-1 font-mono font-semibold text-emerald-700 tabular-nums">
                {formatUsdPrecise(benchmark.tiered_routing.estimated_cost_usd)} ·{' '}
                {formatDuration(benchmark.tiered_routing.average_latency_ms)} avg
              </div>
            </div>
            <div className="p-3.5">
              <div className="text-slate-500">Cost reduction</div>
              <div className="mt-1 font-mono font-semibold text-emerald-700 tabular-nums">
                {benchmark.cost_reduction_pct}% ({formatUsdPrecise(benchmark.cost_saved_usd)} saved)
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white border border-slate-200 rounded-lg p-5">
          <div className="mb-4">
            <h3 className="text-sm font-semibold text-slate-900">
              Cost comparison (USD)
            </h3>
            <p className="text-xs text-slate-500">
              {benchmark
                ? `Showing ${benchmark.dataset_size}-invoice benchmark run`
                : 'Showing cumulative live ledger spend vs naive estimate'}
            </p>
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={costComparisonData} margin={{ top: 8, right: 16, left: 0, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="mode" tick={{ fontSize: 12, fill: '#475569' }} />
                <YAxis
                  tick={{ fontSize: 11, fill: '#64748b' }}
                  tickFormatter={(v) => `$${Number(v).toFixed(3)}`}
                />
                <Tooltip
                  formatter={(value) => [formatUsdPrecise(Number(value ?? 0)), 'Cost']}
                  contentStyle={{
                    borderRadius: '6px',
                    border: '1px solid #e2e8f0',
                    fontSize: '12px',
                  }}
                />
                <Bar dataKey="cost" radius={[4, 4, 0, 0]} maxBarSize={72}>
                  {costComparisonData.map((entry, idx) => (
                    <Cell key={entry.mode} fill={idx === 0 ? '#94a3b8' : '#1d4ed8'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-lg p-5">
          <div className="mb-4">
            <h3 className="text-sm font-semibold text-slate-900">
              Latency per pipeline stage (ms)
            </h3>
            <p className="text-xs text-slate-500">
              Average vs p95 duration from live <span className="font-mono">/ops-metrics</span>
            </p>
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={stageLatencyData} margin={{ top: 8, right: 16, left: 0, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="stage" tick={{ fontSize: 11, fill: '#475569' }} />
                <YAxis tick={{ fontSize: 11, fill: '#64748b' }} />
                <Tooltip
                  formatter={(val) => [`${val} ms`, '']}
                  contentStyle={{
                    borderRadius: '6px',
                    border: '1px solid #e2e8f0',
                    fontSize: '12px',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                <Bar dataKey="avg" name="Average" fill="#0f172a" radius={[4, 4, 0, 0]} />
                <Bar dataKey="p95" name="p95" fill="#1d4ed8" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Routing Distribution + Vendor Patterns */}
      <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
        <div className="lg:col-span-2 bg-white border border-slate-200 rounded-lg p-5">
          <div className="mb-4">
            <h3 className="text-sm font-semibold text-slate-900">Routing distribution</h3>
            <p className="text-xs text-slate-500">Exceptions assigned per owning team</p>
          </div>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={routingData}
                layout="vertical"
                margin={{ top: 4, right: 20, left: 8, bottom: 4 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
                <XAxis type="number" tick={{ fontSize: 11, fill: '#64748b' }} allowDecimals={false} />
                <YAxis
                  type="category"
                  dataKey="department"
                  width={130}
                  tick={{ fontSize: 11, fill: '#334155' }}
                />
                <Tooltip
                  contentStyle={{
                    borderRadius: '6px',
                    border: '1px solid #e2e8f0',
                    fontSize: '12px',
                  }}
                />
                <Bar dataKey="tickets" radius={[0, 4, 4, 0]} maxBarSize={28}>
                  {routingData.map((entry) => (
                    <Cell
                      key={entry.department}
                      fill={DEPT_COLORS[entry.department] ?? '#475569'}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="lg:col-span-3 bg-white border border-slate-200 rounded-lg overflow-hidden">
          <div className="px-5 py-3.5 border-b border-slate-200">
            <h3 className="text-sm font-semibold text-slate-900">Vendor exception patterns</h3>
            <p className="text-xs text-slate-500">
              Aggregated from <span className="font-mono">GET /vendor-patterns</span>
            </p>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50/70 text-slate-500 font-medium">
                  <th className="py-2.5 pl-5 pr-3">Vendor</th>
                  <th className="py-2.5 px-3 text-right">Exceptions</th>
                  <th className="py-2.5 px-3 text-right">Total variance</th>
                  <th className="py-2.5 pl-3 pr-5 text-right">Avg confidence</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {vendors.map((v) => (
                  <tr key={v.vendor_name} className="hover:bg-slate-50">
                    <td className="py-2.5 pl-5 pr-3">
                      <div className="font-medium text-slate-900">{v.vendor_name}</div>
                      <div className="text-[11px] text-slate-500">
                        {Object.entries(v.exception_types)
                          .map(([k, n]) => `${k.toLowerCase().replaceAll('_', ' ')} (${n})`)
                          .join(' · ')}
                      </div>
                    </td>
                    <td className="py-2.5 px-3 text-right font-mono tabular-nums text-slate-900">
                      {v.exception_count}
                    </td>
                    <td className="py-2.5 px-3 text-right font-mono tabular-nums text-slate-900">
                      {formatUsd(v.total_variance_amount)}
                    </td>
                    <td className="py-2.5 pl-3 pr-5 text-right font-mono tabular-nums text-slate-700">
                      {(v.average_confidence_score * 100).toFixed(1)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Immutable Audit Log */}
      <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div>
            <h3 className="text-sm font-semibold text-slate-900">Immutable audit log</h3>
            <p className="text-xs text-slate-500">
              Append-only ledger events ({auditLog.length} latest entries)
            </p>
          </div>
          <input
            type="text"
            value={auditFilter}
            onChange={(e) => setAuditFilter(e.target.value)}
            placeholder="Filter by action, ticket, actor..."
            className="w-full sm:w-64 px-3 py-1.5 text-xs bg-slate-50 border border-slate-200 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-600/20 focus:border-blue-600"
          />
        </div>
        <div className="overflow-x-auto max-h-96 overflow-y-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead className="sticky top-0 bg-slate-50 border-b border-slate-200 text-slate-500 font-medium">
              <tr>
                <th className="py-2.5 pl-5 pr-3 whitespace-nowrap">Timestamp</th>
                <th className="py-2.5 px-3 whitespace-nowrap">Action</th>
                <th className="py-2.5 px-3 whitespace-nowrap">Ticket</th>
                <th className="py-2.5 px-3 whitespace-nowrap">Actor</th>
                <th className="py-2.5 pl-3 pr-5">Note</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filteredAudit.slice(0, 60).map((entry) => (
                <tr key={entry.audit_id} className="hover:bg-slate-50">
                  <td className="py-2 pl-5 pr-3 font-mono text-[11px] text-slate-500 whitespace-nowrap tabular-nums">
                    {formatTimestamp(entry.created_at)}
                  </td>
                  <td className="py-2 px-3 font-mono text-[11px] font-medium text-slate-900 whitespace-nowrap">
                    {entry.action}
                  </td>
                  <td className="py-2 px-3 font-mono text-[11px] text-slate-700 whitespace-nowrap">
                    {entry.ticket_id ?? entry.triplet_id ?? '—'}
                  </td>
                  <td className="py-2 px-3 text-slate-600 whitespace-nowrap">
                    {entry.actor}
                  </td>
                  <td className="py-2 pl-3 pr-5 text-slate-600 truncate max-w-md">
                    {entry.note ?? '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
