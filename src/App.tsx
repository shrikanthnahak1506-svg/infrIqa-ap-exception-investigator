import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  FileDiff,
  Inbox,
  Menu,
  RotateCcw,
  ShieldCheck,
  Upload,
  X,
} from 'lucide-react';
import type {
  AuditEntry,
  ExceptionTicket,
  IngestResponse,
  OpsMetrics,
  ScenarioPreset,
  VendorPattern,
} from './types/contracts';
import { QueueView } from './components/QueueView';
import { InvestigateView } from './components/InvestigateView';
import { IngestView } from './components/IngestView';
import { OpsView } from './components/OpsView';
import { SecurityQAView } from './components/SecurityQAView';

type ViewId = 'queue' | 'investigate' | 'ingest' | 'ops' | 'security';

const NAV_ITEMS: Array<{ id: ViewId; label: string; icon: typeof Inbox }> = [
  { id: 'queue', label: 'Queue', icon: Inbox },
  { id: 'investigate', label: 'Investigate', icon: FileDiff },
  { id: 'ingest', label: 'Ingest & Split', icon: Upload },
  { id: 'ops', label: 'Ops & Benchmarks', icon: Activity },
  { id: 'security', label: 'Security & QA', icon: ShieldCheck },
];

const VIEW_TITLES: Record<ViewId, string> = {
  queue: 'Exception Queue',
  investigate: '3-Way Investigation',
  ingest: 'Ingest & Split Shipments',
  ops: 'Ops & Cost Diagnostics',
  security: 'Security, QA & Diagrams',
};

export default function App() {
  const [view, setView] = useState<ViewId>('queue');
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const [tickets, setTickets] = useState<ExceptionTicket[]>([]);
  const [metrics, setMetrics] = useState<OpsMetrics | null>(null);
  const [presets, setPresets] = useState<ScenarioPreset[]>([]);
  const [vendors, setVendors] = useState<VendorPattern[]>([]);
  const [auditLog, setAuditLog] = useState<AuditEntry[]>([]);

  const [selectedTicketId, setSelectedTicketId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [runningPresetId, setRunningPresetId] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 3200);
  };

  const fetchAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [excRes, opsRes, preRes, venRes, audRes] = await Promise.all([
        fetch('/exceptions'),
        fetch('/ops-metrics'),
        fetch('/api/presets'),
        fetch('/vendor-patterns'),
        fetch('/api/audit-log?limit=150'),
      ]);
      if (!excRes.ok || !opsRes.ok) {
        throw new Error('Backend API returned an error');
      }
      const [excData, opsData, preData, venData, audData] = await Promise.all([
        excRes.json(),
        opsRes.json(),
        preRes.json(),
        venRes.json(),
        audRes.json(),
      ]);
      setTickets(excData);
      setMetrics(opsData);
      setPresets(preData);
      setVendors(venData);
      setAuditLog(audData);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to reach API');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void fetchAll();
  }, [fetchAll]);

  const handleSelectTicket = (ticketId: string) => {
    setSelectedTicketId(ticketId);
    setView('investigate');
    setSidebarOpen(false);
  };

  const handleRunPreset = async (presetId: string) => {
    setRunningPresetId(presetId);
    try {
      const res = await fetch(`/api/presets/${encodeURIComponent(presetId)}/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({}),
      });
      const data: IngestResponse = await res.json();
      if (!res.ok) throw new Error('Preset failed');
      await fetchAll();
      if (data.ticket) {
        setSelectedTicketId(data.ticket.ticket_id);
        showToast(`Created ${data.ticket.ticket_id} (${data.ticket.assigned_department})`);
      } else {
        showToast(`Outcome: ${data.outcome}`);
      }
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Unable to run preset');
    } finally {
      setRunningPresetId(null);
    }
  };

  const handleTicketUpdated = (updated: ExceptionTicket) => {
    setTickets((prev) => prev.map((t) => (t.ticket_id === updated.ticket_id ? updated : t)));
    void fetchAll();
  };

  const handleResetSeed = async () => {
    try {
      await fetch('/api/reset-ledger', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ count: 50, seed: 2026 }),
      });
      setSelectedTicketId(null);
      await fetchAll();
      setView('queue');
      showToast('Reset ledger to 50 deterministic triplets (seed 2026)');
    } catch {
      showToast('Failed to reset ledger');
    }
  };

  const selectedTicket =
    tickets.find((t) => t.ticket_id === selectedTicketId) ?? tickets[0] ?? null;

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex">
      {/* Mobile Sidebar Backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-slate-900/40 z-30 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar Navigation */}
      <aside
        className={`fixed lg:sticky top-0 left-0 z-40 h-screen w-60 bg-white border-r border-slate-200 flex flex-col transition-transform duration-150 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        <div className="h-14 px-5 flex items-center justify-between border-b border-slate-200">
          <span className="font-display font-bold text-base tracking-tight text-slate-900 whitespace-nowrap">
            InfrIQa
          </span>
          <button
            type="button"
            aria-label="Close navigation"
            onClick={() => setSidebarOpen(false)}
            className="lg:hidden p-1 text-slate-500 hover:text-slate-900"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <nav className="flex-1 p-3 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = view === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  setView(item.id);
                  setSidebarOpen(false);
                }}
                className={`w-full flex items-center gap-2.5 px-3 py-2 text-xs font-medium rounded-md transition-colors whitespace-nowrap ${
                  active
                    ? 'bg-slate-900 text-white'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
                {item.id === 'queue' && tickets.length > 0 && (
                  <span
                    className={`ml-auto font-mono text-[11px] tabular-nums ${
                      active ? 'text-slate-300' : 'text-slate-400'
                    }`}
                  >
                    {tickets.filter((t) => t.status === 'OPEN' || t.status === 'ESCALATED').length}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-200 space-y-2 text-[11px] text-slate-500">
          <div className="font-medium text-slate-700">AP Exception Investigator</div>
          <div>Deterministic 3-way match · Tier 0–2</div>
          <button
            type="button"
            onClick={handleResetSeed}
            className="mt-1 inline-flex items-center gap-1.5 text-slate-600 hover:text-slate-900 font-medium"
          >
            <RotateCcw className="w-3 h-3" />
            Reset seed corpus
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 min-w-0 flex flex-col">
        {/* Top Bar Contract */}
        <header className="sticky top-0 z-20 h-14 bg-white border-b border-slate-200 px-5 lg:px-8 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              aria-label="Open navigation"
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden p-1.5 text-slate-600 hover:text-slate-900 rounded-md hover:bg-slate-100"
            >
              <Menu className="w-4 h-4" />
            </button>
            <div className="text-sm font-semibold text-slate-900 truncate whitespace-nowrap">
              {VIEW_TITLES[view]}
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => setView('ingest')}
              className="px-3.5 py-1.5 text-xs font-medium text-white bg-slate-900 hover:bg-slate-800 rounded-md whitespace-nowrap shrink-0"
            >
              New ingest
            </button>
          </div>
        </header>

        {/* Viewport Body */}
        <main className="flex-1 p-5 lg:p-8 max-w-[1440px] w-full mx-auto">
          {view === 'queue' && (
            <QueueView
              tickets={tickets}
              metrics={metrics}
              presets={presets}
              loading={loading}
              error={error}
              runningPresetId={runningPresetId}
              onSelectTicket={handleSelectTicket}
              onRunPreset={handleRunPreset}
              onRefresh={() => void fetchAll()}
            />
          )}

          {view === 'investigate' && (
            <InvestigateView
              ticket={selectedTicket}
              onBack={() => setView('queue')}
              onTicketUpdated={handleTicketUpdated}
            />
          )}

          {view === 'ingest' && (
            <IngestView
              presets={presets}
              onIngested={(res) => {
                void fetchAll();
                if (res.ticket) {
                  setSelectedTicketId(res.ticket.ticket_id);
                  showToast(`Ingested ${res.ticket.ticket_id}`);
                } else {
                  showToast(`Ingested: ${res.outcome}`);
                }
              }}
              onInspectTicket={handleSelectTicket}
            />
          )}

          {view === 'ops' && (
            <OpsView metrics={metrics} vendors={vendors} auditLog={auditLog} />
          )}

          {view === 'security' && <SecurityQAView />}
        </main>
      </div>

      {/* Subtle Toast Notification */}
      {toast && (
        <div className="fixed bottom-5 right-5 z-50 bg-slate-900 text-white text-xs font-medium px-4 py-2.5 rounded-md shadow-lg">
          {toast}
        </div>
      )}
    </div>
  );
}
