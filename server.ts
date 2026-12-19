import express, { type Request, type Response } from 'express';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  buildScenarioPresets,
  bumpPresetCounter,
  DEFAULT_SEED,
  LedgerStore,
  reconcileSplitShipments,
  redactText,
  runBenchmark,
} from './server/engine.ts';
import type { ResolutionAction } from './src/types/contracts.ts';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const PORT = Number(process.env.PORT || 3000);
const isProduction = process.env.NODE_ENV === 'production';

const VALID_ACTIONS = new Set<ResolutionAction>([
  'APPROVE',
  'HOLD',
  'ESCALATE',
  'SEND_DISPUTE',
  'RESOLVE',
]);

async function startServer() {
  const app = express();
  app.use(express.json({ limit: '2mb' }));

  const ledger = new LedgerStore();

  // --- Canonical API Endpoints (matching docs/API.md) ---

  app.get('/health', (_req: Request, res: Response) => {
    const metrics = ledger.opsMetrics();
    res.json({
      status: 'ok',
      service: 'infriqa-ap-exception-investigator',
      mode: 'deterministic-fake-llm',
      database: 'in-memory-immutable-ledger',
      started_at: ledger.getStartedAt(),
      total_tickets: metrics.total_tickets,
      total_ingests: metrics.total_ingests,
    });
  });

  app.post('/ingest', (req: Request, res: Response) => {
    const simulateFallback = req.query.simulate_fallback === 'true';
    try {
      const result = ledger.ingest(req.body, {
        actor: typeof req.headers['x-actor'] === 'string' ? req.headers['x-actor'] : 'api-ingest',
        simulateFallback,
      });
      res.json(result);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Ingest failed';
      if (message.startsWith('DUPLICATE_TRIPLET:')) {
        res.status(409).json({ detail: `triplet_id ${message.split(':')[1]} already ingested` });
        return;
      }
      res.status(422).json({ detail: message });
    }
  });

  app.get('/exceptions', (req: Request, res: Response) => {
    const department = typeof req.query.department === 'string' && req.query.department ? req.query.department : undefined;
    const status = typeof req.query.status === 'string' && req.query.status ? req.query.status : undefined;
    res.json(ledger.listTickets(department, status));
  });

  app.get('/exceptions/:ticket_id', (req: Request, res: Response) => {
    const ticket = ledger.getTicket(String(req.params.ticket_id));
    if (!ticket) {
      res.status(404).json({ detail: 'ticket not found' });
      return;
    }
    res.json(ticket);
  });

  app.get('/exceptions/:ticket_id/triplet', (req: Request, res: Response) => {
    const triplet = ledger.getTripletForTicket(String(req.params.ticket_id));
    if (!triplet) {
      res.status(404).json({ detail: 'triplet not found' });
      return;
    }
    res.json(triplet);
  });

  app.post('/exceptions/:ticket_id/resolve', (req: Request, res: Response) => {
    const action = String(req.body?.action ?? '').toUpperCase() as ResolutionAction;
    if (!VALID_ACTIONS.has(action)) {
      res.status(422).json({ detail: 'invalid action' });
      return;
    }
    const actor = typeof req.body?.actor === 'string' && req.body.actor.trim() ? req.body.actor.trim() : 'ap-analyst@infriqa.ai';
    const note = typeof req.body?.note === 'string' ? req.body.note : null;

    const updated = ledger.resolveTicket(String(req.params.ticket_id), action, actor, note);
    if (!updated) {
      res.status(404).json({ detail: 'ticket not found' });
      return;
    }
    res.json(updated);
  });

  app.get('/exceptions/:ticket_id/audit-packet', (req: Request, res: Response) => {
    const packet = ledger.auditPacket(String(req.params.ticket_id));
    if (!packet) {
      res.status(404).json({ detail: 'ticket not found' });
      return;
    }
    res.setHeader('Content-Disposition', `attachment; filename="${packet.ticket.ticket_id}-audit-packet.json"`);
    res.json(packet);
  });

  app.get('/ops-metrics', (_req: Request, res: Response) => {
    res.json(ledger.opsMetrics());
  });

  app.post('/benchmark', (req: Request, res: Response) => {
    const corpusSize = Number(req.body?.corpus_size ?? 100);
    const seed = Number(req.body?.seed ?? DEFAULT_SEED);
    if (!Number.isFinite(corpusSize) || corpusSize < 1 || corpusSize > 1000) {
      res.status(422).json({ detail: 'corpus_size must be between 1 and 1000' });
      return;
    }
    if (!Number.isFinite(seed)) {
      res.status(422).json({ detail: 'seed must be a valid integer' });
      return;
    }
    res.json(runBenchmark(Math.floor(corpusSize), Math.floor(seed)));
  });

  app.post('/reconcile-split-shipment', (req: Request, res: Response) => {
    try {
      const { triplet_id, invoice, po, receipts } = req.body ?? {};
      if (!triplet_id || !invoice || !po || !Array.isArray(receipts)) {
        res.status(422).json({ detail: 'triplet_id, invoice, po, and receipts[] are required' });
        return;
      }
      const result = reconcileSplitShipments({ triplet_id, invoice, po, receipts });
      res.json(result);
    } catch (err) {
      res.status(422).json({ detail: err instanceof Error ? err.message : 'split reconciliation failed' });
    }
  });

  app.get('/vendor-patterns', (req: Request, res: Response) => {
    const vendorName = typeof req.query.vendor_name === 'string' && req.query.vendor_name ? req.query.vendor_name : undefined;
    res.json(ledger.vendorPatterns(vendorName));
  });

  // --- Supporting Workbench Routes ---

  app.get('/api/audit-log', (req: Request, res: Response) => {
    const ticketId = typeof req.query.ticket_id === 'string' && req.query.ticket_id ? req.query.ticket_id : undefined;
    const limit = Math.min(500, Math.max(1, Number(req.query.limit ?? 150)));
    res.json(ledger.listAuditEntries(ticketId, limit));
  });

  app.get('/api/presets', (_req: Request, res: Response) => {
    res.json(buildScenarioPresets());
  });

  app.post('/api/presets/:preset_id/run', (req: Request, res: Response) => {
    const presets = buildScenarioPresets();
    const preset = presets.find((p) => p.id === req.params.preset_id);
    if (!preset) {
      res.status(404).json({ detail: 'preset not found' });
      return;
    }
    const simulateFallback = req.body?.simulate_fallback === true;
    try {
      const result = ledger.ingest(preset.triplet, {
        actor: 'preset-runner',
        simulateFallback,
      });
      bumpPresetCounter();
      res.json(result);
    } catch (err) {
      res.status(409).json({ detail: err instanceof Error ? err.message : 'conflict' });
    }
  });

  app.post('/api/redact-preview', (req: Request, res: Response) => {
    const text = typeof req.body?.text === 'string' ? req.body.text : '';
    const redacted = redactText(text);
    res.json({ original_length: text.length, redacted_text: redacted.text, counts: redacted.counts });
  });

  app.post('/api/qa-run', (_req: Request, res: Response) => {
    res.json({
      ran_at: new Date().toISOString(),
      corpus_size: 50,
      seed: 2026,
      scenarios: ledger.runQAScenarios(),
    });
  });

  app.post('/api/reset-ledger', (req: Request, res: Response) => {
    const count = Math.min(200, Math.max(10, Number(req.body?.count ?? 50)));
    const seed = Number(req.body?.seed ?? DEFAULT_SEED);
    ledger.seed(count, seed);
    res.json({ ok: true, count, seed });
  });

  // --- Vite / Static Frontend Serving ---

  if (!isProduction) {
    const { createServer: createViteServer } = await import('vite');
    const vite = await createViteServer({
      server: { middlewareMode: true },
      appType: 'spa',
    });
    app.use(vite.middlewares);
  } else {
    const distDir = path.resolve(__dirname, 'dist');
    app.use(express.static(distDir));
    app.get('*', (_req: Request, res: Response) => {
      const indexHtml = path.join(distDir, 'index.html');
      if (fs.existsSync(indexHtml)) {
        res.sendFile(indexHtml);
      } else {
        res.status(404).send('Build output not found. Run npm run build.');
      }
    });
  }

  app.listen(PORT, '0.0.0.0', () => {
    console.log(`InfrIQa AP Exception Investigator listening on http://0.0.0.0:${PORT}`);
  });
}

startServer().catch((err) => {
  console.error('Failed to start server:', err);
  process.exit(1);
});
