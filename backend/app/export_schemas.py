"""Write JSON Schema files for the shared contracts into docs/schemas/."""

from __future__ import annotations

import json
from pathlib import Path

from app.contracts import DocumentTriplet, ExceptionTicket, TelemetryLog

OUT_DIR = Path(__file__).resolve().parents[2] / "docs" / "schemas"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for model in (DocumentTriplet, ExceptionTicket, TelemetryLog):
        path = OUT_DIR / f"{model.__name__}.schema.json"
        path.write_text(json.dumps(model.model_json_schema(), indent=2) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
