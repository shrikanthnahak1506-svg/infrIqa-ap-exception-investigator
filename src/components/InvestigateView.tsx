import React, { useEffect, useState } from 'react';
import {
  ArrowLeft,
  Check,
  Copy,
  Download,
  ShieldCheck,
} from 'lucide-react';
import type {
  AuditEntry,
  AuditPacket,
  DocumentTriplet,
  ExceptionTicket,
  ResolutionAction,
} from '../types/contracts';
import {
  formatDuration,
  formatExceptionType,
  formatStatusText,
  formatTimestamp,
  formatUsd,
  formatUsdPrecise,
  statusTextColor,
} from '../utils/format';

interface InvestigateViewProps {
  ticket: ExceptionTicket | null;
  onBack: () => void;
  onTicketUpdated: (updated: ExceptionTicket) => void;
}

const ACTION_BUTTONS: Array<{
  action: ResolutionAction;
  label: string;
  style: string;
}> = [
  {
    action: 'APPROVE',
    label: 'Approve',
    style: 'bg-slate-900 text-white hover:bg-slate-800 border-slate-900',
  },
  {
    action: 'HOLD',
    label: 'Hold payment',
    style: 'bg-white text-slate-800 hover:bg-slate-50 border-slate-300',
  },
  {
    action: 'SEND_DISPUTE',
    label: 'Send dispute',
    style: 'bg-white text-blue-700 hover:bg-blue-50 border-blue-200',
  },
  {
    action: 'ESCALATE',
    label: 'Escalate',
    style: 'bg-white text-red-700 hover:bg-red-50 border-red-200',
  },
  {
    action: 'RESOLVE',
    label: 'Mark resolved',
    style: 'bg-white text-emerald-700 hover:bg-emerald-50 border-emerald-200',
  },
];

export const InvestigateView: React.FC<InvestigateViewProps> = ({
  ticket,
  onBack,
  onTicketUpdated,
}) => {
  const [triplet, setTriplet] = useState<DocumentTriplet | null>(null);
  const [auditEntries, setAuditEntries] = useState<AuditEntry[]>([]);
  const [actor, setActor] = useState('ap-analyst@infriqa.ai');
  const [note, setNote] = useState('');
  const [submitting, setSubmitting] = useState<ResolutionAction | null>(null);
  const [feedback, setFeedback] = useState<{ kind: 'ok' | 'error'; text: string } | null>(null);
  const [copied, setCopied] = useState(false);
  const [packetPreview, setPacketPreview] = useState<AuditPacket | null>(null);
  const [exporting, setExporting] = useState(false);

  const loadDetails = async (ticketId: string) => {
    try {
      const [tripletRes, auditRes] = await Promise.all([
        fetch(`/exceptions/${encodeURIComponent(ticketId)}/triplet`),
        fetch(`/api/audit-log?ticket_id=${encodeURIComponent(ticketId)}`),
      ]);
      if (tripletRes.ok) {
        setTriplet(await tripletRes.json());
      } else {
        setTriplet(null);
      }
      if (auditRes.ok) {
        setAuditEntries(await auditRes.json());
      }
    } catch {
      // Non-fatal fallback to ticket diffs
    }
  };

  useEffect(() => {
    if (!ticket) return;
    setFeedback(null);
    setPacketPreview(null);
    setNote('');
    void loadDetails(ticket.ticket_id);
  }, [ticket?.ticket_id]);

  if (!ticket) {
    return (
      <div className="bg-white border border-slate-200 rounded-lg p-12 text-center">
        <p className="text-sm font-medium text-slate-900">Select a ticket to investigate</p>
        <p className="mt-1 text-xs text-slate-500">
          Choose an exception from the queue to inspect the 3-way Invoice / PO / GRN diff and resolve it.
        </p>
        <button
          type="button"
          onClick={onBack}
          className="mt-4 px-4 py-2 text-xs font-medium text-white bg-slate-900 rounded-md hover:bg-slate-800"
        >
          Back to queue
        </button>
      </div>
    );
  }

  const handleAction = async (action: ResolutionAction) => {
    setSubmitting(action);
    setFeedback(null);
    try {
      const res = await fetch(`/exceptions/${encodeURIComponent(ticket.ticket_id)}/resolve`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          action,
          actor: actor.trim() || 'ap-analyst@infriqa.ai',
          note: note.trim() || undefined,
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Resolution failed' }));
        throw new Error(err.detail || 'Resolution failed');
      }
      const updated: ExceptionTicket = await res.json();
      onTicketUpdated(updated);
      setNote('');
      setFeedback({
        kind: 'ok',
        text: `Applied ${action} — status updated to ${formatStatusText(updated.status)} and appended to immutable audit log.`,
      });
      await loadDetails(ticket.ticket_id);
    } catch (err) {
      setFeedback({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Unable to apply action',
      });
    } finally {
      setSubmitting(null);
    }
  };

  const handleCopyDraft = async () => {
    try {
      await navigator.clipboard.writeText(ticket.drafted_communication);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Clipboard fallback ignored
    }
  };

  const handleExportPacket = async () => {
    setExporting(true);
    try {
      const res = await fetch(`/exceptions/${encodeURIComponent(ticket.ticket_id)}/audit-packet`);
      if (!res.ok) throw new Error('Could not export audit packet');
      const packet: AuditPacket = await res.json();
      setPacketPreview(packet);
      const blob = new Blob([JSON.stringify(packet, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `${ticket.ticket_id}-audit-packet.json`;
      link.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setFeedback({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Failed to export packet',
      });
    } finally {
      setExporting(false);
    }
  };

  // Build combined 3-way rows showing both matched and mismatched lines when triplet is loaded
  const diffByCode = new Map(ticket.line_item_diffs.map((d) => [d.item_code, d]));
  const combinedRows = triplet
    ? triplet.invoice.lines.map((invLine) => {
        const poLine = triplet.po.lines.find((p) => p.item_code === invLine.item_code) ?? null;
        const grnQty = triplet.grn
          ? triplet.grn.lines
              .filter((g) => g.item_code === invLine.item_code)
              .reduce((s, g) => s + g.qty, 0)
          : null;
        const diff = diffByCode.get(invLine.item_code) ?? null;
        return {
          item_code: invLine.item_code,
          description: invLine.description,
          po_qty: poLine?.qty ?? null,
          grn_qty: grnQty,
          invoice_qty: invLine.qty,
          po_unit_price: poLine?.unit_price ?? null,
          unit_price: invLine.unit_price,
          variance_amount: diff?.variance_amount ?? 0,
          hasMismatch: diff !== null,
        };
      })
    : ticket.line_item_diffs.map((d) => ({ ...d, hasMismatch: true }));

  const totalVariance = ticket.line_item_diffs.reduce((s, d) => s + d.variance_amount, 0);

  return (
    <div className="space-y-6">
      {/* Header Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="space-y-1">
          <button
            type="button"
            onClick={onBack}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-slate-900"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            Back to queue
          </button>
          <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <h2 className="text-xl font-semibold tracking-tight text-slate-900">
              {ticket.invoice_id} · {ticket.vendor_name}
            </h2>
            <span className={`text-xs ${statusTextColor(ticket.status)}`}>
              {formatStatusText(ticket.status)}
            </span>
          </div>
          <div className="text-xs text-slate-500 flex flex-wrap items-center gap-x-2 gap-y-0.5 tabular-nums">
            <span className="font-mono">{ticket.ticket_id}</span>
            <span aria-hidden="true">·</span>
            <span>{formatExceptionType(ticket.exception_type)}</span>
            <span aria-hidden="true">·</span>
            <span>{ticket.assigned_department}</span>
            <span aria-hidden="true">·</span>
            <span>SLA {ticket.sla_hours_remaining}h</span>
            <span aria-hidden="true">·</span>
            <span>Confidence {Math.round(ticket.confidence_score * 100)}%</span>
          </div>
        </div>

        <button
          type="button"
          onClick={handleExportPacket}
          disabled={exporting}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium text-slate-700 bg-white border border-slate-300 rounded-md hover:bg-slate-50 whitespace-nowrap shrink-0 self-start sm:self-center disabled:opacity-50"
        >
          <Download className="w-3.5 h-3.5" />
          {exporting ? 'Exporting...' : 'Export audit packet'}
        </button>
      </div>

      {/* Main 2-column Investigation Workspace */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6 items-start">
        <div className="xl:col-span-2 space-y-6">
          {/* 3-Way Match Diff Table */}
          <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
            <div className="px-5 py-3.5 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-sm font-semibold text-slate-900">
                  3-way document comparison
                </h3>
                <p className="text-xs text-slate-500 font-mono tabular-nums">
                  {ticket.invoice_id} vs {ticket.po_id} vs {ticket.grn_id ?? 'No GRN'}
                </p>
              </div>
              <div className="text-right">
                <div className="text-[11px] text-slate-500">Total variance</div>
                <div className="text-sm font-semibold font-mono tabular-nums text-slate-900">
                  {ticket.exception_type === 'DUPLICATE_INVOICE' ? 'Duplicate charge' : formatUsd(totalVariance)}
                </div>
              </div>
            </div>

            {ticket.exception_type === 'DUPLICATE_INVOICE' && combinedRows.length === 0 ? (
              <div className="p-5 text-xs text-slate-700 bg-amber-50/50">
                Invoice <span className="font-mono font-medium">{ticket.invoice_id}</span> matches a previously processed invoice ID. Payment is blocked before release.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 bg-slate-50/70 text-slate-500 font-medium">
                      <th className="py-2.5 pl-5 pr-3">Item</th>
                      <th className="py-2.5 px-3 text-right whitespace-nowrap">PO qty</th>
                      <th className="py-2.5 px-3 text-right whitespace-nowrap">GRN qty</th>
                      <th className="py-2.5 px-3 text-right whitespace-nowrap">Invoice qty</th>
                      <th className="py-2.5 px-3 text-right whitespace-nowrap">PO price</th>
                      <th className="py-2.5 px-3 text-right whitespace-nowrap">Invoice price</th>
                      <th className="py-2.5 pl-3 pr-5 text-right whitespace-nowrap">Variance</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {combinedRows.map((row) => {
                      const qtyMismatch =
                        row.po_qty == null ||
                        row.grn_qty == null ||
                        row.invoice_qty > Math.min(row.po_qty, row.grn_qty);
                      const priceMismatch =
                        row.po_unit_price != null &&
                        Math.abs(row.unit_price - row.po_unit_price) > row.po_unit_price * 0.02 + 1e-9;

                      return (
                        <tr
                          key={row.item_code}
                          className={row.hasMismatch ? 'bg-red-50/40' : 'bg-white'}
                        >
                          <td className="py-3 pl-5 pr-3">
                            <div className="font-mono font-medium text-slate-900">
                              {row.item_code}
                            </div>
                            <div className="text-[11px] text-slate-500">{row.description}</div>
                          </td>
                          <td className="py-3 px-3 text-right font-mono tabular-nums text-slate-700">
                            {row.po_qty == null ? (
                              <span className="text-red-700 font-medium">Not on PO</span>
                            ) : (
                              row.po_qty
                            )}
                          </td>
                          <td className="py-3 px-3 text-right font-mono tabular-nums text-slate-700">
                            {row.grn_qty == null ? (
                              <span className="text-red-700 font-medium">Missing</span>
                            ) : (
                              row.grn_qty
                            )}
                          </td>
                          <td
                            className={`py-3 px-3 text-right font-mono tabular-nums ${
                              qtyMismatch ? 'text-red-700 font-semibold' : 'text-slate-900'
                            }`}
                          >
                            {row.invoice_qty}
                          </td>
                          <td className="py-3 px-3 text-right font-mono tabular-nums text-slate-700">
                            {row.po_unit_price == null ? '—' : formatUsd(row.po_unit_price)}
                          </td>
                          <td
                            className={`py-3 px-3 text-right font-mono tabular-nums ${
                              priceMismatch ? 'text-red-700 font-semibold' : 'text-slate-900'
                            }`}
                          >
                            {formatUsd(row.unit_price)}
                          </td>
                          <td
                            className={`py-3 pl-3 pr-5 text-right font-mono tabular-nums font-medium ${
                              row.variance_amount > 0 ? 'text-red-700' : 'text-slate-500'
                            }`}
                          >
                            {row.variance_amount > 0 ? formatUsd(row.variance_amount) : 'Matched'}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}

            {/* Telemetry & PII summary footer */}
            <div className="px-5 py-3 border-t border-slate-100 bg-slate-50/50 flex flex-wrap items-center justify-between gap-3 text-[11px] text-slate-600 tabular-nums">
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                <span>Model: {ticket.telemetry.model_used}</span>
                <span aria-hidden="true">·</span>
                <span>Latency: {formatDuration(ticket.telemetry.latency_ms)}</span>
                <span aria-hidden="true">·</span>
                <span>Tokens: {ticket.telemetry.tokens_used}</span>
                <span aria-hidden="true">·</span>
                <span>Cost: {formatUsdPrecise(ticket.telemetry.estimated_cost_usd)}</span>
                <span aria-hidden="true">·</span>
                <span>All-LLM est: {formatUsdPrecise(ticket.telemetry.naive_all_llm_cost_usd)}</span>
              </div>
              {ticket.pii_redacted_fields.length > 0 && (
                <div className="inline-flex items-center gap-1 text-emerald-700 font-medium">
                  <ShieldCheck className="w-3.5 h-3.5" />
                  Redacted: {ticket.pii_redacted_fields.join(', ')}
                </div>
              )}
            </div>
          </div>

          {/* Root Cause Evidence & Recommended Action */}
          <div className="bg-white border border-slate-200 rounded-lg divide-y divide-slate-100">
            <div className="p-5">
              <h3 className="text-sm font-semibold text-slate-900">Root-cause evidence</h3>
              <p className="mt-2 text-sm text-slate-700 leading-relaxed">
                {ticket.root_cause_summary}
              </p>
            </div>
            <div className="p-5 bg-slate-50/40">
              <div className="text-xs font-medium text-slate-500">Recommended action</div>
              <p className="mt-1 text-sm font-medium text-slate-900">
                {ticket.recommended_action}
              </p>
            </div>
          </div>

          {/* Drafted Communication Preview */}
          <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
            <div className="px-5 py-3 border-b border-slate-200 flex items-center justify-between gap-2">
              <div>
                <h3 className="text-sm font-semibold text-slate-900">
                  Drafted communication
                </h3>
                <p className="text-xs text-slate-500">
                  Post-redaction message ready for vendor or internal review
                </p>
              </div>
              <button
                type="button"
                onClick={handleCopyDraft}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 bg-slate-50 hover:bg-slate-100 border border-slate-200 rounded-md whitespace-nowrap shrink-0"
              >
                {copied ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
                {copied ? 'Copied' : 'Copy text'}
              </button>
            </div>
            <pre className="p-5 text-xs text-slate-800 whitespace-pre-wrap font-sans leading-relaxed bg-slate-50/30">
              {ticket.drafted_communication}
            </pre>
          </div>
        </div>

        {/* Right Column: Action Console + Immutable Audit Trail */}
        <div className="space-y-6">
          <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-4">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">Action console</h3>
              <p className="mt-0.5 text-xs text-slate-500">
                Every action appends an immutable record to the audit log.
              </p>
            </div>

            <div className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Reviewer email
                </label>
                <input
                  type="text"
                  value={actor}
                  onChange={(e) => setActor(e.target.value)}
                  className="w-full px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-600/20 focus:border-blue-600 text-slate-900"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Resolution note (optional)
                </label>
                <textarea
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  rows={3}
                  placeholder="Reference credit memo, warehouse confirmation, or buyer approval..."
                  className="w-full px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-600/20 focus:border-blue-600 text-slate-900 placeholder:text-slate-400 resize-none"
                />
              </div>
            </div>

            {feedback && (
              <div
                className={`p-3 rounded-md text-xs border ${
                  feedback.kind === 'ok'
                    ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                    : 'bg-red-50 border-red-200 text-red-800'
                }`}
              >
                {feedback.text}
              </div>
            )}

            <div className="grid grid-cols-1 gap-2">
              {ACTION_BUTTONS.map((btn) => (
                <button
                  key={btn.action}
                  type="button"
                  disabled={submitting !== null}
                  onClick={() => handleAction(btn.action)}
                  className={`w-full px-4 py-2 text-xs font-medium border rounded-md transition-colors disabled:opacity-50 ${btn.style}`}
                >
                  {submitting === btn.action ? 'Recording...' : btn.label}
                </button>
              ))}
            </div>
          </div>

          {packetPreview && (
            <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-2">
              <div className="text-xs font-semibold text-slate-900">
                Audit packet exported
              </div>
              <div className="text-[11px] text-slate-500">SHA-256 integrity digest</div>
              <div className="font-mono text-[11px] text-slate-800 bg-slate-50 border border-slate-200 rounded p-2 break-all">
                {packetPreview.integrity_sha256}
              </div>
            </div>
          )}

          {/* Ticket Audit Trail */}
          <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
            <div className="px-5 py-3 border-b border-slate-200">
              <h3 className="text-sm font-semibold text-slate-900">Immutable audit trail</h3>
            </div>
            <div className="divide-y divide-slate-100 max-h-80 overflow-y-auto">
              {auditEntries.length === 0 ? (
                <div className="p-5 text-xs text-slate-500">No audit entries recorded yet.</div>
              ) : (
                auditEntries.map((entry) => (
                  <div key={entry.audit_id} className="p-4 space-y-1 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium text-slate-900">{entry.action}</span>
                      <span className="text-[11px] text-slate-400 font-mono tabular-nums">
                        {formatTimestamp(entry.created_at)}
                      </span>
                    </div>
                    <div className="text-[11px] text-slate-600">
                      {entry.actor}
                      {entry.previous_status && entry.new_status && (
                        <span>
                          {' '}
                          · {entry.previous_status} → {entry.new_status}
                        </span>
                      )}
                    </div>
                    {entry.note && (
                      <div className="text-[11px] text-slate-500">{entry.note}</div>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
