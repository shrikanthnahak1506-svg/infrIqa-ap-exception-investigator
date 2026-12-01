# InfrIQa — Autonomous AP Exception Investigator

## Project Overview
InfrIQa is an AI-powered Accounts Payable exception investigation platform that helps finance teams investigate mismatches between invoices, purchase orders, and goods receipt notes.

## Problem
Manual invoice verification is time-consuming. Differences in quantities, prices, missing goods, and document inconsistencies create exceptions that require investigation.

## Our Solution
InfrIQa uses deterministic 3-way matching to compare:
- Invoice
- Purchase Order (PO)
- Goods Receipt Note (GRN)

Clean matches are automatically approved, while mismatches are routed through AI agents for investigation, evidence-based reasoning, and recommendations.

## Core Features
- Deterministic 3-way matching
- AI-based exception investigation
- Department routing
- Root-cause analysis
- Evidence-backed recommendations
- Human approval workflow
- Cost and performance monitoring
- Invoice/PO/GRN comparison dashboard

## Technology Stack
- Frontend: Next.js, React, TypeScript, Tailwind CSS
- Backend: Python, FastAPI
- Database: PostgreSQL
- AI Orchestration: LangGraph
- Document Processing: PyMuPDF, Tesseract
- Monitoring: OpenTelemetry
- Deployment: Docker and cloud infrastructure

## Goal
Build a transparent, explainable, and efficient AI system for investigating Accounts Payable exceptions.
