# InfrIQa Plan Index (to 20 Dec 2026)

Final submission: **Unstop, 20 Dec 2026, 11:59 PM IST** (internal target: 19 Dec, code freeze 18 Dec).
Unstop team registration must be confirmed by **5 Dec 2026, 11:59 PM IST**.

## Ownership

| Person | GitHub | Role | Plan file |
|---|---|---|---|
| Lidiya | @alwaysalearner1234 | Lead architect, multi-agent AI, initial Docker/CI/Infriqa deploy | [backend/ai/PLAN.md](../backend/ai/PLAN.md) |
| Prateek | not on GitHub (unassigned) | Backend, PostgreSQL, synthetic data | [backend/PLAN.md](../backend/PLAN.md), [backend/db/PLAN.md](../backend/db/PLAN.md) |
| Shrikant | @shrikanthnahak1506-svg | Frontend, diff viewer, ops UI | [frontend/PLAN.md](../frontend/PLAN.md) |
| Anshuman | @anshumanhq | DevOps, Infriqa diagnostics, benchmarking (joins Week 2) | [.github/PLAN.md](../.github/PLAN.md) |

QA across all roles: [QA-PLAN.md](QA-PLAN.md). Data contracts: [contracts.md](contracts.md).

## Milestones

| Milestone | Due | Goal |
|---|---|---|
| M1 Working deployment | 2026-12-06 | End-to-end pipeline live on infriqa.ai |
| M2 Operate and benchmarks | 2026-12-13 | Telemetry, fallback, benchmarks, diagnostics UI |
| Final Submission | 2026-12-20 | README, diagrams, video, Unstop submission |

## Task-to-owner map

| # | Task | Owner | Due | Milestone |
|---|---|---|---|---|
| [#1](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/1) | Contracts | Lidiya | Dec 1 | M1 |
| [#2](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/2) | Synthetic data generator | Prateek | Dec 2 | M1 |
| [#3](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/3) | Deterministic 3-way match gate | Lidiya | Dec 3 | M1 |
| [#4](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/4) | PostgreSQL schema and audit log | Prateek | Dec 3 | M1 |
| [#5](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/5) | Dashboard shell with mock data | Shrikant | Dec 3 | M1 |
| [#6](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/6) | PII and bank redaction | Lidiya | Dec 4 | M1 |
| [#7](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/7) | LangGraph swarm | Lidiya | Dec 4 | M1 |
| [#8](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/8) | FastAPI endpoints and parser | Prateek | Dec 4 | M1 |
| [#9](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/9) | Diff viewer, evidence cards, action console | Shrikant | Dec 5 | M1 |
| [#10](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/10) | Tiered routing, Docker, CI/CD | Lidiya | Dec 5 | M1 |
| [#11](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/11) | Integration into /ingest | Prateek (+Lidiya) | Dec 6 | M1 |
| [#12](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/12) | Live wiring and presets | Shrikant | Dec 6 | M1 |
| [#13](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/13) | Staging deploy and Unstop registration | Lidiya | Dec 6 | M1 |
| [#14](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/14) | Onboarding | Anshuman | Dec 6 | M1 |
| [#15](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/15) | Telemetry and /ops-metrics | Prateek | Dec 8 | M2 |
| [#16](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/16) | Fallback and retry engine | Lidiya | Dec 9 | M2 |
| [#17](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/17) | /benchmark mode | Prateek (+Lidiya) | Dec 9 | M2 |
| [#18](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/18) | Ops and Cost Diagnostics tab | Shrikant | Dec 9 | M2 |
| [#19](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/19) | Infriqa monitoring | Anshuman | Dec 9 | M2 |
| [#20](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/20) | Benchmarks (100+ invoices) | Anshuman (+Lidiya) | Dec 12 | M2 |
| [#21](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/21) | Security and resilience checks | Anshuman | Dec 12 | M2 |
| [#22](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/22) | Polish and evidence | Shrikant (+Anshuman) | Dec 13 | M2 |
| [#23](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/23) | M2 freeze and bug-fix | All (Lidiya) | Dec 13 | M2 |
| [#24](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/24) | Stretch goals (only if stable) | Prateek (+Lidiya) | Dec 15 | Final |
| [#25](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/25) | Architecture diagrams | Anshuman | Dec 16 | Final |
| [#26](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/26) | Main README | Lidiya (+Prateek) | Dec 18 | Final |
| [#27](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/27) | Walkthrough video | Anshuman (+Shrikant) | Dec 18 | Final |
| [#28](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/28) | Final QA on live URL | Shrikant | Dec 19 | Final |
| [#29](https://github.com/shrikanthnahak1506-svg/infrIqa-ap-exception-investigator/issues/29) | Unstop submission | Lidiya | Dec 19 | Final |

## Scope notes

- Non-goals: ERP, GST/KYB and email connectors. Use the PostgreSQL ledger and in-app drafted message previews.
- Tests use a fake deterministic LLM. No API key or network is needed in CI.
- Every task is a demoable increment.
