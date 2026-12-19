import React, { useState } from 'react';
import { Play, Plus, Trash2, Upload } from 'lucide-react';
import type {
  IngestResponse,
  ScenarioPreset,
  SplitShipmentResponse,
} from '../types/contracts';
import { formatDuration, formatUsd, formatUsdPrecise } from '../utils/format';

interface IngestViewProps {
  presets: ScenarioPreset[];
  onIngested: (res: IngestResponse) => void;
  onInspectTicket: (ticketId: string) => void;
}

const DEFAULT_CUSTOM_JSON = JSON.stringify(
  {
    triplet_id: 'TRP-CUSTOM-001',
    scenario: 'PARTIAL_DELIVERY_OVERBILL',
    invoice: {
      invoice_id: 'INV-CUSTOM-001',
      vendor_name: 'Apex Industrial Supplies',
      lines: [
        {
          item_code: 'MTR-X2',
          description: 'Industrial Servo Motor X2',
          qty: 80,
          unit_price: 50.0,
        },
      ],
      vendor_bank_iban: 'DE89370400440532013000',
      contact_phone: '+49 30 1234 5678',
    },
    po: {
      po_id: 'PO-CUSTOM-001',
      lines: [{ item_code: 'MTR-X2', qty: 80, unit_price: 50.0 }],
    },
    grn: {
      grn_id: 'GRN-CUSTOM-001',
      lines: [{ item_code: 'MTR-X2', qty: 60 }],
    },
  },
  null,
  2
);

export const IngestView: React.FC<IngestViewProps> = ({
  presets,
  onIngested,
  onInspectTicket,
}) => {
  const [simulateFallback, setSimulateFallback] = useState(false);
  const [runningId, setRunningId] = useState<string | null>(null);
  const [customJson, setCustomJson] = useState(DEFAULT_CUSTOM_JSON);
  const [lastResult, setLastResult] = useState<IngestResponse | null>(null);
  const [ingestError, setIngestError] = useState<string | null>(null);

  // Split shipment state
  const [splitPoQty, setSplitPoQty] = useState(100);
  const [splitInvQty, setSplitInvQty] = useState(100);
  const [receipts, setReceipts] = useState<Array<{ grn_id: string; qty: number }>>([
    { grn_id: 'GRN-SPL-101', qty: 60 },
    { grn_id: 'GRN-SPL-102', qty: 40 },
  ]);
  const [splitResult, setSplitResult] = useState<SplitShipmentResponse | null>(null);
  const [splitError, setSplitError] = useState<string | null>(null);
  const [splitLoading, setSplitLoading] = useState(false);

  const runPreset = async (presetId: string) => {
    setRunningId(presetId);
    setIngestError(null);
    try {
      const res = await fetch(`/api/presets/${encodeURIComponent(presetId)}/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ simulate_fallback: simulateFallback }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Preset execution failed');
      setLastResult(data);
      onIngested(data);
    } catch (err) {
      setIngestError(err instanceof Error ? err.message : 'Unable to run preset');
    } finally {
      setRunningId(null);
    }
  };

  const runCustomIngest = async () => {
    setRunningId('custom');
    setIngestError(null);
    try {
      const parsed = JSON.parse(customJson);
      const url = simulateFallback ? '/ingest?simulate_fallback=true' : '/ingest';
      const res = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(parsed),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Custom ingest failed');
      setLastResult(data);
      onIngested(data);
    } catch (err) {
      setIngestError(err instanceof Error ? err.message : 'Invalid JSON payload');
    } finally {
      setRunningId(null);
    }
  };

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === 'string') {
        setCustomJson(reader.result);
      }
    };
    reader.readAsText(file);
  };

  const runSplitReconcile = async () => {
    setSplitLoading(true);
    setSplitError(null);
    try {
      const res = await fetch('/reconcile-split-shipment', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          triplet_id: 'TRP-SPLIT-DEMO',
          invoice: {
            invoice_id: 'INV-SPLIT-701',
            vendor_name: 'Cobalt Logistics Systems',
            lines: [
              {
                item_code: 'MTR-X2',
                description: 'Industrial Servo Motor X2',
                qty: Number(splitInvQty),
                unit_price: 50.0,
              },
            ],
          },
          po: {
            po_id: 'PO-SPLIT-701',
            lines: [{ item_code: 'MTR-X2', qty: Number(splitPoQty), unit_price: 50.0 }],
          },
          receipts: receipts.map((r) => ({
            grn_id: r.grn_id.trim(),
            lines: [{ item_code: 'MTR-X2', qty: Number(r.qty) }],
          })),
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Split reconciliation failed');
      setSplitResult(data);
    } catch (err) {
      setSplitError(err instanceof Error ? err.message : 'Split reconciliation failed');
    } finally {
      setSplitLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Scenario Presets Grid */}
      <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              One-click scenario presets
            </h2>
            <p className="text-xs text-slate-500">
              Submit canonical DocumentTriplets through redaction, Tier 0 match gate, and multi-agent routing.
            </p>
          </div>
          <label className="inline-flex items-center gap-2 text-xs text-slate-700 cursor-pointer select-none whitespace-nowrap">
            <input
              type="checkbox"
              checked={simulateFallback}
              onChange={(e) => setSimulateFallback(e.target.checked)}
              className="rounded border-slate-300 text-blue-700 focus:ring-blue-600"
            />
            Simulate LLM outage (fallback test)
          </label>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 divide-y md:divide-y-0 md:gap-px bg-slate-100">
          {presets.map((preset) => (
            <div key={preset.id} className="bg-white p-5 flex flex-col justify-between gap-4">
              <div>
                <h3 className="text-sm font-semibold text-slate-900">{preset.label}</h3>
                <p className="mt-1.5 text-xs text-slate-600 leading-relaxed">
                  {preset.description}
                </p>
                <div className="mt-3 text-[11px] text-slate-500 space-y-0.5">
                  <div>Expected: {preset.expected_outcome}</div>
                  <div>Queue: {preset.expected_department}</div>
                </div>
              </div>
              <button
                type="button"
                disabled={runningId !== null}
                onClick={() => runPreset(preset.id)}
                className="inline-flex items-center justify-center gap-1.5 px-3 py-2 text-xs font-medium text-slate-900 bg-slate-50 hover:bg-slate-100 border border-slate-200 rounded-md transition-colors disabled:opacity-50"
              >
                <Play className="w-3 h-3" />
                {runningId === preset.id ? 'Ingesting...' : 'Run scenario'}
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Live Result Banner */}
      {(lastResult || ingestError) && (
        <div
          className={`rounded-lg border p-5 ${
            ingestError
              ? 'bg-red-50 border-red-200 text-red-900'
              : lastResult?.outcome === 'AUTO_APPROVED'
                ? 'bg-emerald-50 border-emerald-200 text-emerald-950'
                : lastResult?.outcome === 'NEEDS_REVIEW'
                  ? 'bg-amber-50 border-amber-200 text-amber-950'
                  : 'bg-white border-slate-200 text-slate-900'
          }`}
        >
          {ingestError ? (
            <div className="text-xs font-medium">Ingest rejected: {ingestError}</div>
          ) : lastResult ? (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="text-xs font-semibold">
                    Result: {lastResult.outcome}
                    {lastResult.triplet_id && ` · ${lastResult.triplet_id}`}
                  </div>
                  <div className="text-[11px] text-slate-600 tabular-nums mt-0.5">
                    {lastResult.telemetry.length} telemetry stages ·{' '}
                    {formatDuration(
                      lastResult.telemetry.reduce((s, l) => s + l.latency_ms, 0)
                    )}{' '}
                    total ·{' '}
                    {formatUsdPrecise(
                      lastResult.telemetry.reduce((s, l) => s + l.estimated_cost_usd, 0)
                    )}
                  </div>
                </div>
                {lastResult.ticket && (
                  <button
                    type="button"
                    onClick={() => onInspectTicket(lastResult.ticket!.ticket_id)}
                    className="px-3.5 py-1.5 text-xs font-medium text-white bg-slate-900 hover:bg-slate-800 rounded-md whitespace-nowrap"
                  >
                    Open ticket {lastResult.ticket.ticket_id}
                  </button>
                )}
              </div>
              {lastResult.diagnostics.length > 0 && (
                <ul className="text-xs space-y-1 list-disc pl-5 text-slate-700">
                  {lastResult.diagnostics.map((d, idx) => (
                    <li key={idx}>{d}</li>
                  ))}
                </ul>
              )}
            </div>
          ) : null}
        </div>
      )}

      {/* Bottom 2-column: Custom JSON Ingest + Split-Shipment GRN Reconciler */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6 items-start">
        <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-4">
          <div className="flex items-start justify-between gap-3">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">
                Custom JSON ingest
              </h3>
              <p className="text-xs text-slate-500">
                Calls <span className="font-mono">POST /ingest</span> with one DocumentTriplet.
              </p>
            </div>
            <label className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 bg-slate-50 hover:bg-slate-100 border border-slate-200 rounded-md cursor-pointer shrink-0 whitespace-nowrap">
              <Upload className="w-3.5 h-3.5" />
              Load .json
              <input type="file" accept=".json,application/json" onChange={handleFileUpload} className="sr-only" />
            </label>
          </div>
          <textarea
            value={customJson}
            onChange={(e) => setCustomJson(e.target.value)}
            rows={12}
            className="w-full p-3 font-mono text-[11px] leading-relaxed bg-slate-50 border border-slate-200 rounded-md text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-600/20 focus:border-blue-600"
          />
          <button
            type="button"
            disabled={runningId !== null}
            onClick={runCustomIngest}
            className="w-full px-4 py-2 text-xs font-medium text-white bg-slate-900 hover:bg-slate-800 rounded-md disabled:opacity-50"
          >
            {runningId === 'custom' ? 'Submitting...' : 'Submit triplet to /ingest'}
          </button>
        </div>

        {/* Split-Shipment Reconciler */}
        <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-4">
          <div>
            <h3 className="text-sm font-semibold text-slate-900">
              Split-shipment GRN reconciler
            </h3>
            <p className="text-xs text-slate-500">
              Calls <span className="font-mono">POST /reconcile-split-shipment</span> to aggregate multiple deliveries against one PO.
            </p>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                PO ordered qty (MTR-X2)
              </label>
              <input
                type="number"
                min={1}
                value={splitPoQty}
                onChange={(e) => setSplitPoQty(Number(e.target.value))}
                className="w-full px-3 py-1.5 text-xs font-mono tabular-nums bg-slate-50 border border-slate-200 rounded-md"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">
                Invoice billed qty (MTR-X2)
              </label>
              <input
                type="number"
                min={1}
                value={splitInvQty}
                onChange={(e) => setSplitInvQty(Number(e.target.value))}
                className="w-full px-3 py-1.5 text-xs font-mono tabular-nums bg-slate-50 border border-slate-200 rounded-md"
              />
            </div>
          </div>

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-700">Goods receipt notes</span>
              <button
                type="button"
                onClick={() =>
                  setReceipts((prev) => [
                    ...prev,
                    { grn_id: `GRN-SPL-${101 + prev.length}`, qty: 0 },
                  ])
                }
                className="inline-flex items-center gap-1 text-xs font-medium text-blue-700 hover:text-blue-900"
              >
                <Plus className="w-3.5 h-3.5" />
                Add GRN
              </button>
            </div>

            {receipts.map((r, idx) => (
              <div key={idx} className="flex items-center gap-2">
                <input
                  type="text"
                  value={r.grn_id}
                  onChange={(e) =>
                    setReceipts((prev) =>
                      prev.map((item, i) => (i === idx ? { ...item, grn_id: e.target.value } : item))
                    )
                  }
                  className="flex-1 px-3 py-1.5 text-xs font-mono bg-slate-50 border border-slate-200 rounded-md"
                />
                <input
                  type="number"
                  min={0}
                  value={r.qty}
                  onChange={(e) =>
                    setReceipts((prev) =>
                      prev.map((item, i) => (i === idx ? { ...item, qty: Number(e.target.value) } : item))
                    )
                  }
                  className="w-24 px-3 py-1.5 text-xs font-mono tabular-nums bg-slate-50 border border-slate-200 rounded-md"
                />
                {receipts.length > 1 && (
                  <button
                    type="button"
                    aria-label="Remove GRN"
                    onClick={() => setReceipts((prev) => prev.filter((_, i) => i !== idx))}
                    className="p-1.5 text-slate-400 hover:text-red-700"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
            ))}
          </div>

          <button
            type="button"
            disabled={splitLoading}
            onClick={runSplitReconcile}
            className="w-full px-4 py-2 text-xs font-medium text-white bg-slate-900 hover:bg-slate-800 rounded-md disabled:opacity-50"
          >
            {splitLoading ? 'Reconciling...' : 'Reconcile split receipts'}
          </button>

          {splitError && (
            <div className="p-3 text-xs text-red-800 bg-red-50 border border-red-200 rounded-md">
              {splitError}
            </div>
          )}

          {splitResult && (
            <div
              className={`p-4 rounded-md border text-xs space-y-1.5 ${
                splitResult.match.is_clean
                  ? 'bg-emerald-50 border-emerald-200 text-emerald-950'
                  : 'bg-amber-50 border-amber-200 text-amber-950'
              }`}
            >
              <div className="font-semibold">
                {splitResult.match.is_clean
                  ? 'Clean match after aggregating GRNs'
                  : `Exception: ${splitResult.match.exception_type} (${formatUsd(splitResult.match.total_variance)})`}
              </div>
              <div className="font-mono text-[11px]">
                Aggregate GRN: {splitResult.triplet.grn?.grn_id} · Qty:{' '}
                {splitResult.triplet.grn?.lines.reduce((s, l) => s + l.qty, 0)}
              </div>
              {splitResult.match.evidence.map((ev, i) => (
                <div key={i} className="text-[11px]">
                  {ev}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
