"""Poll InfrIQa /ops-metrics and emit structured JSON health lines.

Task #19 (Anshuman). Requires the real endpoint (Prateek #15). If the URL is
not reachable, this script exits non-zero and logs the failure — it does not
invent a healthy signal.
"""
from __future__ import annotations
import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

THRESHOLDS = {
    "fallback_rate": 0.05,          # 5%
    "p95_latency_ms": 5000.0,       # 5 s
    "error_rate": 0.02,             # 2%
    "cost_per_hour_usd": 5.0,       # demo budget
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _log(level: str, **fields) -> None:
    print(json.dumps({"ts": _now(), "level": level, "service": "infriqa-monitor", **fields}))


def _get_json(url: str, timeout: float) -> dict:
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _check(metrics: dict) -> list[dict]:
    breaches: list[dict] = []
    for k, limit in THRESHOLDS.items():
        if k not in metrics:
            breaches.append({"metric": k, "reason": "missing", "limit": limit})
            continue
        v = float(metrics[k])
        if v > limit:
            breaches.append({"metric": k, "value": v, "limit": limit})
    return breaches


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--url", required=True,
                    help="Full URL to /ops-metrics, e.g. https://infriqa.ai/ops-metrics")
    ap.add_argument("--interval", type=float, default=30.0)
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--timeout", type=float, default=5.0)
    args = ap.parse_args()

    rc = 0
    while True:
        try:
            metrics = _get_json(args.url, args.timeout)
            breaches = _check(metrics)
            if breaches:
                _log("warn", url=args.url, breaches=breaches, metrics=metrics)
                rc = 2
            else:
                _log("info", url=args.url, metrics=metrics)
        except urllib.error.HTTPError as e:
            _log("error", url=args.url, status=e.code)
            rc = 1
        except Exception as e:  # noqa: BLE001
            _log("error", url=args.url, error=type(e).__name__, msg=str(e))
            rc = 1
        if args.once:
            return rc
        time.sleep(args.interval)


if __name__ == "__main__":
    sys.exit(main())