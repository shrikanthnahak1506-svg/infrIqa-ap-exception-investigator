import React, { useState } from 'react';
import { Check, CheckCircle2, Copy, Play, ShieldCheck, XCircle } from 'lucide-react';
import type { QAScenarioResult } from '../types/contracts';

const SAMPLE_PII_TEXT =
  'Please remit $4,250.00 to IBAN DE89370400440532013000 (account 123456789012). Vendor tax IDs: GSTIN 27ABCDE1234F1Z5, PAN ABCDE1234F, EIN 12-3456789. Contact billing@vendor.example or +49 30 1234 5678.';

const MERMAID_WORKFLOW = `flowchart LR
  A[Invoice + PO + GRN] --> B[Validate schema]
  B -->|invalid| R[NEEDS_REVIEW]
  B -->|valid| C[PII Redaction Guard]
  C --> D[Tier 0 Match Gate]
  D -->|clean| E[AUTO_APPROVED — $0 LLM]
  D -->|exception| F[Investigator Agent]
  F --> G[Ownership Router]
  G --> H[Drafter Agent]
  H --> I[Immutable Audit Ledger]
  I -->|confidence < 0.6| J[ESCALATED to Human]`;

export const SecurityQAView: React.FC = () => {
  const [sampleText, setSampleText] = useState(SAMPLE_PII_TEXT);
  const [redactedOutput, setRedactedOutput] = useState<{
    redacted_text: string;
    counts: Record<string, number>;
  } | null>(null);
  const [redactLoading, setRedactLoading] = useState(false);

  const [qaResults, setQaResults] = useState<QAScenarioResult[] | null>(null);
  const [qaRanAt, setQaRanAt] = useState<string | null>(null);
  const [qaLoading, setQaLoading] = useState(false);
  const [copiedMermaid, setCopiedMermaid] = useState(false);

  const runRedactionTest = async () => {
    setRedactLoading(true);
    try {
      const res = await fetch('/api/redact-preview', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: sampleText }),
      });
      if (res.ok) setRedactedOutput(await res.json());
    } finally {
      setRedactLoading(false);
    }
  };

  const runQA = async () => {
    setQaLoading(true);
    try {
      const res = await fetch('/api/qa-run', { method: 'POST' });
      if (res.ok) {
        const data = await res.json();
        setQaResults(data.scenarios);
        setQaRanAt(data.ran_at);
      }
    } finally {
      setQaLoading(false);
    }
  };

  const copyMermaid = async () => {
    try {
      await navigator.clipboard.writeText(MERMAID_WORKFLOW);
      setCopiedMermaid(true);
      setTimeout(() => setCopiedMermaid(false), 1800);
    } catch {
      // ignore
    }
  };

  const passedCount = qaResults?.filter((r) => r.passed).length ?? 0;

  return (
    <div className="space-y-6">
      {/* Live PII Redaction Tester */}
      <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              PII &amp; bank-detail redaction verifier
            </h2>
            <p className="text-xs text-slate-500">
              Masks IBAN, GSTIN, PAN, US EIN, email, phone, and account numbers before any model prompt or audit packet export.
            </p>
          </div>
          <button
            type="button"
            disabled={redactLoading}
            onClick={runRedactionTest}
            className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium text-white bg-slate-900 hover:bg-slate-800 rounded-md whitespace-nowrap shrink-0 disabled:opacity-50"
          >
            <ShieldCheck className="w-3.5 h-3.5" />
            {redactLoading ? 'Scanning...' : 'Run redaction scan'}
          </button>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1.5">
              Input text
            </label>
            <textarea
              value={sampleText}
              onChange={(e) => setSampleText(e.target.value)}
              rows={5}
              className="w-full p-3 font-mono text-xs bg-slate-50 border border-slate-200 rounded-md text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-600/20 focus:border-blue-600"
            />
          </div>

          <div>
            <div className="text-xs font-medium text-slate-700 mb-1.5">
              Masked output
            </div>
            <div className="min-h-[116px] p-3 font-mono text-xs bg-slate-50 border border-slate-200 rounded-md text-slate-800 whitespace-pre-wrap">
              {redactedOutput
                ? redactedOutput.redacted_text
                : 'Click "Run redaction scan" to verify masking rules.'}
            </div>
            {redactedOutput && (
              <div className="mt-2 text-[11px] text-emerald-700 font-medium">
                Masked categories:{' '}
                {Object.keys(redactedOutput.counts).length === 0
                  ? 'none detected'
                  : Object.entries(redactedOutput.counts)
                      .map(([k, n]) => `${k} (${n})`)
                      .join(' · ')}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* QA Acceptance Plan Suite */}
      <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              Acceptance QA suite (docs/QA-PLAN.md)
            </h2>
            <p className="text-xs text-slate-500">
              Executes all 7 required acceptance assertions against 50 deterministic triplets (seed 2026).
            </p>
          </div>
          <div className="flex items-center gap-3">
            {qaResults && (
              <span className="text-xs font-medium text-emerald-700 tabular-nums whitespace-nowrap">
                {passedCount}/{qaResults.length} passed
              </span>
            )}
            <button
              type="button"
              disabled={qaLoading}
              onClick={runQA}
              className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium text-white bg-slate-900 hover:bg-slate-800 rounded-md whitespace-nowrap shrink-0 disabled:opacity-50"
            >
              <Play className="w-3 h-3" />
              {qaLoading ? 'Running suite...' : 'Run 7 QA scenarios'}
            </button>
          </div>
        </div>

        <div className="divide-y divide-slate-100">
          {!qaResults ? (
            <div className="p-8 text-center text-xs text-slate-500">
              Run the QA suite to generate live pass/fail evidence for Task #28 sign-off.
            </div>
          ) : (
            qaResults.map((item) => (
              <div key={item.id} className="px-5 py-3.5 flex items-start justify-between gap-4">
                <div className="flex items-start gap-3">
                  {item.passed ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
                  ) : (
                    <XCircle className="w-4 h-4 text-red-600 shrink-0 mt-0.5" />
                  )}
                  <div>
                    <div className="text-xs font-medium text-slate-900">
                      {item.id}. {item.title}
                    </div>
                    <div className="mt-0.5 text-[11px] text-slate-600">{item.detail}</div>
                  </div>
                </div>
                <div className="text-[11px] font-mono text-slate-500 text-right hidden md:block whitespace-nowrap">
                  {item.evidence}
                </div>
              </div>
            ))
          )}
        </div>
        {qaRanAt && (
          <div className="px-5 py-2.5 bg-slate-50/50 border-t border-slate-100 text-[11px] text-slate-500 font-mono">
            Last verified at {qaRanAt}
          </div>
        )}
      </div>

      {/* Multi-Agent Workflow Architecture Diagram (Task #25) */}
      <div className="bg-white border border-slate-200 rounded-lg overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 flex items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              Multi-agent workflow architecture
            </h2>
            <p className="text-xs text-slate-500">
              Tiered processing topology minimizing LLM invocation to exception paths only.
            </p>
          </div>
          <button
            type="button"
            onClick={copyMermaid}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 bg-slate-50 hover:bg-slate-100 border border-slate-200 rounded-md whitespace-nowrap shrink-0"
          >
            {copiedMermaid ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
            {copiedMermaid ? 'Copied Mermaid' : 'Copy Mermaid'}
          </button>
        </div>

        <div className="p-6 overflow-x-auto">
          <svg
            viewBox="0 0 920 220"
            className="w-full min-w-[720px] h-auto"
            role="img"
            aria-label="InfrIQa tiered multi-agent workflow diagram"
          >
            <defs>
              <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                <path d="M 0 1 L 10 5 L 0 9 z" fill="#64748b" />
              </marker>
            </defs>

            {/* Connecting arrows */}
            <line x1="140" y1="70" x2="176" y2="70" stroke="#64748b" strokeWidth="1.5" markerEnd="url(#arrow)" />
            <line x1="304" y1="70" x2="340" y2="70" stroke="#64748b" strokeWidth="1.5" markerEnd="url(#arrow)" />
            <line x1="468" y1="70" x2="504" y2="70" stroke="#64748b" strokeWidth="1.5" markerEnd="url(#arrow)" />
            <line x1="632" y1="70" x2="668" y2="70" stroke="#64748b" strokeWidth="1.5" markerEnd="url(#arrow)" />
            <line x1="796" y1="70" x2="832" y2="70" stroke="#64748b" strokeWidth="1.5" />

            {/* Auto approve branch */}
            <path d="M 404 100 L 404 150" stroke="#16a34a" strokeWidth="1.5" markerEnd="url(#arrow)" />
            {/* Invalid branch */}
            <path d="M 240 100 L 240 150" stroke="#d97706" strokeWidth="1.5" markerEnd="url(#arrow)" />
            {/* Escalation branch */}
            <path d="M 732 100 L 732 150" stroke="#dc2626" strokeWidth="1.5" markerEnd="url(#arrow)" />

            {/* Nodes */}
            <rect x="12" y="40" width="128" height="60" rx="6" fill="#f8fafc" stroke="#cbd5e1" />
            <text x="76" y="66" textAnchor="middle" fontSize="11" fontWeight="600" fill="#0f172a">Ingest Triplet</text>
            <text x="76" y="83" textAnchor="middle" fontSize="10" fill="#64748b">Invoice · PO · GRN</text>

            <rect x="176" y="40" width="128" height="60" rx="6" fill="#f8fafc" stroke="#cbd5e1" />
            <text x="240" y="66" textAnchor="middle" fontSize="11" fontWeight="600" fill="#0f172a">Tier 0 Redaction</text>
            <text x="240" y="83" textAnchor="middle" fontSize="10" fill="#64748b">IBAN · Phone · Tax ID</text>

            <rect x="340" y="40" width="128" height="60" rx="6" fill="#eff6ff" stroke="#93c5fd" />
            <text x="404" y="66" textAnchor="middle" fontSize="11" fontWeight="600" fill="#1e3a8a">Tier 0 Match Gate</text>
            <text x="404" y="83" textAnchor="middle" fontSize="10" fill="#1d4ed8">Deterministic · $0</text>

            <rect x="504" y="40" width="128" height="60" rx="6" fill="#f8fafc" stroke="#cbd5e1" />
            <text x="568" y="66" textAnchor="middle" fontSize="11" fontWeight="600" fill="#0f172a">Investigator + Router</text>
            <text x="568" y="83" textAnchor="middle" fontSize="10" fill="#64748b">Tier 2 / Tier 1 Swarm</text>

            <rect x="668" y="40" width="128" height="60" rx="6" fill="#f8fafc" stroke="#cbd5e1" />
            <text x="732" y="66" textAnchor="middle" fontSize="11" fontWeight="600" fill="#0f172a">Drafter + Ledger</text>
            <text x="732" y="83" textAnchor="middle" fontSize="10" fill="#64748b">SHA-256 Audit Packet</text>

            <rect x="832" y="40" width="76" height="60" rx="6" fill="#0f172a" />
            <text x="870" y="66" textAnchor="middle" fontSize="11" fontWeight="600" fill="#ffffff">Review</text>
            <text x="870" y="83" textAnchor="middle" fontSize="10" fill="#cbd5e1">Queue</text>

            {/* Bottom terminal outcomes */}
            <rect x="176" y="150" width="128" height="48" rx="6" fill="#fffbeb" stroke="#fcd34d" />
            <text x="240" y="172" textAnchor="middle" fontSize="11" fontWeight="600" fill="#92400e">NEEDS_REVIEW</text>
            <text x="240" y="187" textAnchor="middle" fontSize="10" fill="#b45309">Malformed doc</text>

            <rect x="340" y="150" width="128" height="48" rx="6" fill="#f0fdf4" stroke="#86efac" />
            <text x="404" y="172" textAnchor="middle" fontSize="11" fontWeight="600" fill="#166534">AUTO_APPROVED</text>
            <text x="404" y="187" textAnchor="middle" fontSize="10" fill="#15803d">Zero LLM calls</text>

            <rect x="668" y="150" width="128" height="48" rx="6" fill="#fef2f2" stroke="#fca5a5" />
            <text x="732" y="172" textAnchor="middle" fontSize="11" fontWeight="600" fill="#991b1b">ESCALATED</text>
            <text x="732" y="187" textAnchor="middle" fontSize="10" fill="#b91c1c">Confidence &lt; 0.60</text>
          </svg>
        </div>
      </div>
    </div>
  );
};
