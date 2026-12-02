# Frontend Plan (Owner: Shrikant, @shrikanthnahak1506-svg)

## Scope
Next.js, React, TypeScript, Tailwind dashboard against the shared contracts in [docs/contracts.md](../docs/contracts.md).

## Screens
- Dashboard: KPI cards (auto-approved, open exceptions, cost saved) and Finance / Procurement / Warehouse queue tabs.
- Exception detail: side-by-side Invoice vs PO vs GRN diff with mismatches highlighted, root-cause evidence card, drafted message preview.
- Action console: Approve, Hold, Escalate, Send dispute, each writing an audit entry.
- Scenario presets: one-click demo of each exception type.
- Ops and Cost Diagnostics: cost saved by deterministic routing, p95 latency per stage, routing distribution, audit log.

## Tasks
| # | Task | Due |
|---|---|---|
| 5 | Dashboard shell with mock data | Dec 3 |
| 9 | Diff viewer, evidence cards, action console | Dec 5 |
| 12 | Live API wiring and presets, Ops tab scaffold | Dec 6 |
| 18 | Ops and Cost Diagnostics tab | Dec 9 |
| 22 | Polish and evidence (with Anshuman) | Dec 13 |
| 27 | Walkthrough video support | Dec 18 |
| 28 | Final QA on the live URL | Dec 19 |

## Tests
Component tests, API client contract test against the schemas, Playwright smoke test (preset click, view exception, resolve).
