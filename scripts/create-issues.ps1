# Creates labels, milestones and the 29 task issues for InfrIQa.
# Idempotent: existing labels are updated, existing milestones and issues (matched by title) are skipped.
#
# Usage:
#   gh auth login
#   .\scripts\create-issues.ps1                 # Prateek is not on GitHub: his issues are unassigned and name him in the body
#   .\scripts\create-issues.ps1 -DryRun         # print what would be created

param(
    [string]$Repo = "shrikanthnahak1506-svg/infrIqa-ap-exception-investigator",
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

$people = @{
    Lidiya   = "alwaysalearner1234"
    Prateek  = $null
    Shrikant = "shrikanthnahak1506-svg"
    Anshuman = "anshumanhq"
}

if (-not $DryRun) {
    gh auth status | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Not logged in. Run: gh auth login" }
}

# ---------- Labels ----------
$labels = @{
    "ai-agents"       = "5319e7"
    "backend"         = "0e8a16"
    "database"        = "1d76db"
    "frontend"        = "fbca04"
    "devops"          = "d93f0b"
    "ops-diagnostics" = "006b75"
    "docs"            = "c5def5"
    "stretch"         = "bfd4f2"
    "blocker"         = "b60205"
    "prateek"         = "ededed"
}
foreach ($name in $labels.Keys) {
    Write-Host "Label: $name"
    if (-not $DryRun) { gh label create $name --color $labels[$name] --repo $Repo --force | Out-Null }
}

# ---------- Milestones (due 23:59 IST = 18:29:59 UTC) ----------
$milestones = @(
    @{ Title = "M1 Working deployment";            Due = "2026-12-06T18:29:59Z"; Desc = "End-to-end pipeline live on infriqa.ai" },
    @{ Title = "M2 Operate and benchmarks";        Due = "2026-12-13T18:29:59Z"; Desc = "Telemetry, fallback, benchmarks, diagnostics UI" },
    @{ Title = "Final Submission";                 Due = "2026-12-20T18:29:59Z"; Desc = "README, diagrams, video, Unstop submission" }
)
$existingMilestones = @()
if (-not $DryRun) { $existingMilestones = gh api "repos/$Repo/milestones?state=all&per_page=100" --jq ".[].title" }
foreach ($m in $milestones) {
    if ($existingMilestones -contains $m.Title) { Write-Host "Milestone exists: $($m.Title)"; continue }
    Write-Host "Milestone: $($m.Title)"
    if (-not $DryRun) {
        gh api "repos/$Repo/milestones" -f title="$($m.Title)" -f due_on="$($m.Due)" -f description="$($m.Desc)" | Out-Null
    }
}

# ---------- Tasks ----------
$M1 = "M1 Working deployment"; $M2 = "M2 Operate and benchmarks"; $MF = "Final Submission"

$tasks = @(
    @{ N=1;  Title="Contracts"; Owner="Lidiya"; Due="2026-12-01"; MS=$M1; Labels="ai-agents,blocker";
       Obj="Publish DocumentTriplet, ExceptionTicket and TelemetryLog as JSON schema and Pydantic models in docs/contracts.md and the backend.";
       Tests="Schema validation against the sample ExceptionTicket.";
       Demo="Prateek and Shrikant import the schemas and build against them." },
    @{ N=2;  Title="Synthetic data generator"; Owner="Prateek"; Due="2026-12-02"; MS=$M1; Labels="backend,database";
       Obj="Generate 50+ Invoice/PO/GRN triplets: about 60% clean, 15% partial overbill, 10% price variance, 10% missing GRN, 5% duplicate invoice. Fixed seed, one command.";
       Tests="Distribution and schema checks, deterministic output with the fixed seed.";
       Demo="One command writes the dataset." },
    @{ N=3;  Title="Deterministic 3-way match gate"; Owner="Lidiya"; Due="2026-12-03"; MS=$M1; Labels="ai-agents";
       Obj="Pure-Python gate. Clean matches are auto-approved with zero LLM calls. Exceptions return typed codes and line diffs.";
       Tests="Table-driven tests for every scenario.";
       Demo="A CLI run over the dataset classifies every triplet." },
    @{ N=4;  Title="PostgreSQL schema and immutable audit log"; Owner="Prateek"; Due="2026-12-03"; MS=$M1; Labels="database";
       Obj="Migrations for triplets, tickets, telemetry and audit log. Audit log is insert-only.";
       Tests="Migration up/down test. Audit log rejects UPDATE and DELETE.";
       Demo="Seeded data is queryable." },
    @{ N=5;  Title="Dashboard shell with mock data"; Owner="Shrikant"; Due="2026-12-03"; MS=$M1; Labels="frontend";
       Obj="Next.js layout, KPI cards and Finance/Procurement/Warehouse tabs using mock JSON that follows docs/contracts.md.";
       Tests="Component tests.";
       Demo="The queue UI runs on mock JSON." },
    @{ N=6;  Title="PII and bank redaction before LLM calls"; Owner="Lidiya"; Due="2026-12-04"; MS=$M1; Labels="ai-agents";
       Obj="Mask IBAN, account numbers, tax IDs and phone numbers before any LLM call. Record the redacted fields on the ticket.";
       Tests="Unit tests with seeded PII values.";
       Demo="A redacted prompt is shown next to the original." },
    @{ N=7;  Title="LangGraph swarm"; Owner="Lidiya"; Due="2026-12-04"; MS=$M1; Labels="ai-agents";
       Obj="Root-Cause Investigator, Ownership and SLA Router (Procurement, Warehouse & Logistics, Finance) and Resolution Drafter. Evidence-cited line diffs and confidence score. Reject output without evidence.";
       Tests="Graph tests with a fake deterministic LLM and ExceptionTicket schema tests.";
       Demo="An exception becomes a full ExceptionTicket." },
    @{ N=8;  Title="FastAPI endpoints and parser"; Owner="Prateek"; Due="2026-12-04"; MS=$M1; Labels="backend";
       Obj="POST /ingest, GET /exceptions, GET /exceptions/{id}, POST /exceptions/{id}/resolve and a PDF/JSON parser.";
       Tests="API tests against a test database.";
       Demo="Calls return and resolve tickets." },
    @{ N=9;  Title="Diff viewer, evidence cards and action console"; Owner="Shrikant"; Due="2026-12-05"; MS=$M1; Labels="frontend";
       Obj="Side-by-side Invoice/PO/GRN diff with mismatches highlighted, root-cause cards, drafted message preview, Approve/Hold/Escalate/Send actions.";
       Tests="Component tests.";
       Demo="A reviewer resolves a mock exception." },
    @{ N=10; Title="Tiered model routing, Docker and CI/CD"; Owner="Lidiya"; Due="2026-12-05"; MS=$M1; Labels="ai-agents,devops";
       Obj="Tier 0 Python rules, Tier 1 lightweight model, Tier 2 reasoning model for exceptions only. Dockerfiles and GitHub Actions lint/test/deploy. No secrets in the repo.";
       Tests="Routing unit tests. CI runs green.";
       Demo="A push triggers a build." },
    @{ N=11; Title="Integration: wire gate and swarm into /ingest"; Owner="Prateek"; Due="2026-12-06"; MS=$M1; Labels="backend,ai-agents"; Also="Lidiya";
       Obj="Connect the match gate and swarm to /ingest and persist tickets.";
       Tests="End-to-end test over all 50+ triplets.";
       Demo="Ingesting the dataset produces tickets in the database." },
    @{ N=12; Title="Live API wiring and scenario presets"; Owner="Shrikant"; Due="2026-12-06"; MS=$M1; Labels="frontend";
       Obj="Connect the UI to the live API, add one-click scenario presets, scaffold the Ops tab.";
       Tests="Playwright smoke test.";
       Demo="Clicking a preset shows a live exception." },
    @{ N=13; Title="Staging deploy to infriqa.ai and Unstop registration"; Owner="Lidiya"; Due="2026-12-06"; MS=$M1; Labels="devops,blocker";
       Obj="Deploy staging to infriqa.ai and verify the URL. Confirm Unstop team registration by 5 Dec 2026, 11:59 PM IST.";
       Tests="Post-deploy smoke test of /health and one ingest.";
       Demo="A live URL." },
    @{ N=14; Title="Onboarding"; Owner="Anshuman"; Due="2026-12-06"; MS=$M1; Labels="devops";
       Obj="Get repo and Infriqa access, read docs/contracts.md, review the deploy config.";
       Tests="Not applicable.";
       Demo="Ready to take over monitoring on 7 Dec." },
    @{ N=15; Title="Telemetry and GET /ops-metrics"; Owner="Prateek"; Due="2026-12-08"; MS=$M2; Labels="backend,ops-diagnostics";
       Obj="Record per-stage latency, tokens, cost, naive-all-LLM cost estimate and PII events. Expose GET /ops-metrics.";
       Tests="Metric assertions in API tests.";
       Demo="The endpoint returns live metrics." },
    @{ N=16; Title="Fallback and retry engine"; Owner="Lidiya"; Due="2026-12-09"; MS=$M2; Labels="ai-agents,ops-diagnostics";
       Obj="Handle malformed documents, low confidence and rate limits by switching models and retrying. Log each fallback.";
       Tests="Failure-injection tests.";
       Demo="A forced failure recovers and is logged." },
    @{ N=17; Title="/benchmark mode"; Owner="Prateek"; Due="2026-12-09"; MS=$M2; Labels="backend,ops-diagnostics"; Also="Lidiya";
       Obj="Run naive all-LLM and tiered routing over the same dataset and return a comparison.";
       Tests="Small-batch test of the comparison output.";
       Demo="A comparison JSON." },
    @{ N=18; Title="Ops and Cost Diagnostics tab"; Owner="Shrikant"; Due="2026-12-09"; MS=$M2; Labels="frontend,ops-diagnostics";
       Obj="Charts for cost saved, p95 latency per stage, routing distribution and the audit log.";
       Tests="Component tests.";
       Demo="Live charts from /ops-metrics." },
    @{ N=19; Title="Infriqa monitoring"; Owner="Anshuman"; Due="2026-12-09"; MS=$M2; Labels="devops,ops-diagnostics";
       Obj="Health checks, failure alerts and runtime diagnostics on infriqa.ai.";
       Tests="Stop a service and confirm the alert fires.";
       Demo="An alert fires." },
    @{ N=20; Title="Benchmarks: naive all-LLM vs tiered"; Owner="Anshuman"; Due="2026-12-12"; MS=$M2; Labels="devops,ops-diagnostics"; Also="Lidiya";
       Obj="Run 100+ invoices through both modes. Export cost and p95 latency charts.";
       Tests="Repeatable run with a fixed seed.";
       Demo="Before and after charts." },
    @{ N=21; Title="Security and resilience checks"; Owner="Anshuman"; Due="2026-12-12"; MS=$M2; Labels="devops";
       Obj="Verify PII and bank redaction logs and run the fallback tests.";
       Tests="A passing report.";
       Demo="Report with redaction log evidence." },
    @{ N=22; Title="Polish and evidence"; Owner="Shrikant"; Due="2026-12-13"; MS=$M2; Labels="frontend,ops-diagnostics"; Also="Anshuman";
       Obj="UI error states and transitions, plus Infriqa diagnostics screenshots.";
       Tests="Component tests for error states.";
       Demo="A clean walkthrough." },
    @{ N=23; Title="M2 freeze and bug-fix"; Owner="Lidiya"; Due="2026-12-13"; MS=$M2; Labels="blocker"; Also="All";
       Obj="Freeze M2 scope, triage and fix remaining bugs across the team.";
       Tests="Full test suite and E2E smoke green.";
       Demo="M2 demo on infriqa.ai." },
    @{ N=24; Title="Stretch goals (only if the MVP is stable)"; Owner="Prateek"; Due="2026-12-15"; MS=$MF; Labels="stretch"; Also="Lidiya";
       Obj="Split-shipment reconciliation, vendor pattern profiler, exportable audit packets.";
       Tests="Tests per feature.";
       Demo="Each feature demoed or dropped." },
    @{ N=25; Title="Architecture diagrams"; Owner="Anshuman"; Due="2026-12-16"; MS=$MF; Labels="docs,devops";
       Obj="Multi-agent workflow diagram and Infriqa cloud diagram in docs/.";
       Tests="Not applicable.";
       Demo="Diagrams rendered in the README." },
    @{ N=26; Title="Main README"; Owner="Lidiya"; Due="2026-12-18"; MS=$MF; Labels="docs"; Also="Prateek";
       Obj="Setup, architecture, API and benchmark tables.";
       Tests="A teammate follows the setup steps from scratch.";
       Demo="README renders on GitHub." },
    @{ N=27; Title="Walkthrough video"; Owner="Anshuman"; Due="2026-12-18"; MS=$MF; Labels="docs"; Also="Shrikant";
       Obj="A 3 to 5 minute Design, Build, Operate walkthrough recorded on infriqa.ai.";
       Tests="Not applicable.";
       Demo="Video link added to the README." },
    @{ N=28; Title="Final QA on the live URL"; Owner="Shrikant"; Due="2026-12-19"; MS=$MF; Labels="frontend";
       Obj="Run every scenario on the live URL. Code freeze is 18 Dec.";
       Tests="All acceptance scenarios in docs/QA-PLAN.md pass.";
       Demo="QA checklist signed off." },
    @{ N=29; Title="Unstop submission"; Owner="Lidiya"; Due="2026-12-19"; MS=$MF; Labels="docs,blocker";
       Obj="Submit problem statement, diagrams, live URL, benchmark and diagnostics evidence, public repo with CI/CD and the video. Deadline 20 Dec 2026, 11:59 PM IST, target 19 Dec.";
       Tests="Checklist complete, everyone confirms receipt.";
       Demo="Submission confirmation." }
)

$existingIssues = @{}
if (-not $DryRun) {
    $json = gh issue list --repo $Repo --state all --limit 500 --json "number,title"
    foreach ($i in ($json | ConvertFrom-Json)) { $existingIssues[$i.title] = $i.number }
}

foreach ($t in $tasks) {
    $title = "Task $($t.N): $($t.Title)"
    if ($existingIssues.ContainsKey($title)) {
        Write-Host "Skip (exists): $title"
        continue
    }

    $login = $people[$t.Owner]
    $ownerText = "@$login"
    if (-not $login) { $ownerText = "$($t.Owner) (not on GitHub, unassigned)" }
    $alsoLine = ""
    if ($t.Also) { $alsoLine = "`nWith: $($t.Also)" }
    $body = @"
**Owner:** $ownerText
**Due:** $($t.Due)$alsoLine

## Objective
$($t.Obj)

## Tests
$($t.Tests)

## Demo
$($t.Demo)

## Acceptance criteria
- [ ] Works as a demoable increment
- [ ] Tests pass (fake LLM, no API key needed)
- [ ] Docs and contracts in docs/ stay in sync

Plan: docs/PLAN-INDEX.md
"@

    $assignee = $login

    Write-Host "Issue: $title -> $($t.Owner) [$($t.MS)] ($($t.Labels))"
    if ($DryRun) { continue }

    $bodyFile = New-TemporaryFile
    Set-Content -Path $bodyFile -Value $body -Encoding utf8
    $issueLabels = $t.Labels
    if ($t.Owner -eq "Prateek") { $issueLabels = "$($t.Labels),prateek" }
    $ghArgs = @("issue","create","--repo",$Repo,"--title",$title,"--body-file",$bodyFile,"--milestone",$t.MS,"--label",$issueLabels)
    if ($assignee) { $ghArgs += @("--assignee",$assignee) }
    gh @ghArgs
    if ($LASTEXITCODE -ne 0) { Write-Warning "Failed: $title" }
    Remove-Item $bodyFile -Force
}

Write-Host "Done. Prateek's issues are unassigned (not on GitHub) and name him as owner in the body."
