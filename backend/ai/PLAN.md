# AI and Agents Plan (Owner: Lidiya, @alwaysalearner1234)

## Scope
Contracts, deterministic match gate, PII redaction, LangGraph swarm, tiered routing, fallback engine, initial Docker/CI and Infriqa deploy.

## Design
- Provider-agnostic LLM interface, with a fake deterministic LLM for tests.
- Pipeline: redact PII, then deterministic match gate. Clean matches stop there (zero LLM calls). Exceptions go to the swarm.
- Swarm nodes: Root-Cause Investigator (line diffs and evidence), Ownership and SLA Router (Procurement, Warehouse & Logistics, Finance), Resolution Drafter (vendor dispute or approval brief).
- Output must validate against `ExceptionTicket`. Output without evidence is rejected.
- Tiered routing: Tier 0 Python rules, Tier 1 lightweight model, Tier 2 reasoning model for exceptions only.

## Tasks
| # | Task | Due |
|---|---|---|
| 1 | Contracts (JSON schema and Pydantic) | Dec 1 |
| 3 | Deterministic match gate | Dec 3 |
| 6 | PII and bank redaction | Dec 4 |
| 7 | LangGraph swarm | Dec 4 |
| 10 | Tiered routing, Docker, CI/CD | Dec 5 |
| 11 | Integration support (with Prateek) | Dec 6 |
| 13 | Staging deploy, Unstop registration (Dec 5) | Dec 6 |
| 16 | Fallback and retry engine | Dec 9 |
| 17 | /benchmark support (with Prateek) | Dec 9 |
| 20 | Benchmarks support (with Anshuman) | Dec 12 |
| 23 | M2 freeze | Dec 13 |
| 24 | Stretch support (with Prateek) | Dec 15 |
| 26 | Main README | Dec 18 |
| 29 | Unstop submission | Dec 19 |

## Evals
Table-driven tests for every scenario, schema validation tests, and failure-injection tests for the fallback engine.
