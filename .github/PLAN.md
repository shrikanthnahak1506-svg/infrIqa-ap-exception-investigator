# DevOps and Diagnostics Plan (Owner: Anshuman, @anshumanhq; initial setup by Lidiya)

## Scope
Initial Docker, GitHub Actions CI/CD and infriqa.ai staging deploy are done by Lidiya (Tasks 10, 13). Anshuman joins in Week 2 and owns monitoring, benchmarks, security checks, diagrams and the video.

## Tasks
| # | Task | Owner | Due |
|---|---|---|---|
| 10 | Docker and GitHub Actions CI/CD | Lidiya | Dec 5 |
| 13 | Staging deploy on infriqa.ai | Lidiya | Dec 6 |
| 14 | Onboarding: access, contracts, deploy config | Anshuman | Dec 6 |
| 19 | Infriqa monitoring: health checks, alerts, runtime diagnostics | Anshuman | Dec 9 |
| 20 | Benchmarks: 100+ invoices, naive all-LLM vs tiered, cost and p95 charts | Anshuman (+Lidiya) | Dec 12 |
| 21 | Security and resilience checks: PII/bank redaction logs, fallback tests | Anshuman | Dec 12 |
| 22 | Evidence and screenshots (with Shrikant) | Anshuman | Dec 13 |
| 25 | Architecture diagrams | Anshuman | Dec 16 |
| 27 | Walkthrough video (3 to 5 minutes, Design, Build, Operate) | Anshuman (+Shrikant) | Dec 18 |

## CI/CD
Workflow `ci.yml`: lint and tests on every push and PR. Deploy job on `main` to infriqa.ai. Secrets in GitHub Actions secrets, never in the repo.

## Monitoring
Health endpoint check, failure alerts, per-stage latency, token and cost metrics, fallback and rate-limit diagnostics. Verify alerts by stopping a service.
