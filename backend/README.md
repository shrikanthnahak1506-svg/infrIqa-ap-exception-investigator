# InfrIQa Backend

The backend validates and redacts invoice/PO/GRN triplets, applies the deterministic
three-way match gate, investigates only exceptions with the fake or provider-backed
agent swarm, and persists results in an auditable ledger.

## Run

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

The default database is `sqlite:///./infriqa.db`. Set `DATABASE_URL` to a PostgreSQL
URL for a production-style ledger. Alembic migrations run when the API starts.

```powershell
$env:DATABASE_URL = "postgresql+psycopg://USER:PASSWORD@localhost:5432/infriqa"
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## Data and tests

```powershell
python -m app.data.generator --out data/synthetic_triplets.json --count 100 --seed 2026
pytest -q
ruff check .
```

The generator produces a fixed-seed corpus with clean matches, partial-delivery
overbills, price variances, missing GRNs and duplicate invoices. API tests use a
SQLite test database and the deterministic fake LLM. The migration also supports
PostgreSQL and makes audit records insert-only at the database layer.

Detailed route documentation and request examples are in [docs/API.md](../docs/API.md).
