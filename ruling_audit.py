"""Long-document ruling audit using synthetic, de-identified examples.

The audit keeps superseded conclusions for traceability, excludes pending
items from the active answer set, and reports same-topic conflicts instead
of silently choosing an unsupported conclusion.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import date
from pathlib import Path

VALID_STATUSES = {"approved", "pending", "superseded"}
REQUIRED_FIELDS = {"topic", "statement", "source", "date", "status"}


def validate_rulings(rulings: list[dict]) -> list[str]:
    errors: list[str] = []
    for index, ruling in enumerate(rulings):
        missing = REQUIRED_FIELDS - ruling.keys()
        if missing:
            errors.append(f"row {index}: missing {sorted(missing)}")
            continue
        if ruling["status"] not in VALID_STATUSES:
            errors.append(f"row {index}: invalid status {ruling['status']!r}")
        try:
            date.fromisoformat(ruling["date"])
        except (TypeError, ValueError):
            errors.append(f"row {index}: invalid ISO date {ruling['date']!r}")
        for field in ("topic", "statement", "source"):
            if not str(ruling[field]).strip():
                errors.append(f"row {index}: empty {field}")
    return errors


def audit_rulings(rulings: list[dict]) -> dict:
    errors = validate_rulings(rulings)
    if errors:
        return {"ok": False, "errors": errors, "active": {}, "pending": [], "history": []}

    approved_by_topic: dict[str, list[dict]] = defaultdict(list)
    pending: list[dict] = []
    history: list[dict] = []

    for ruling in rulings:
        if ruling["status"] == "approved":
            approved_by_topic[ruling["topic"]].append(ruling)
        elif ruling["status"] == "pending":
            pending.append(ruling)
        else:
            history.append(ruling)

    active: dict[str, dict] = {}
    conflicts: list[dict] = []
    for topic, items in approved_by_topic.items():
        newest_date = max(item["date"] for item in items)
        newest = [item for item in items if item["date"] == newest_date]
        statements = {item["statement"] for item in newest}
        if len(statements) > 1:
            conflicts.append({"topic": topic, "date": newest_date, "items": newest})
            continue
        active[topic] = newest[0]
        history.extend(item for item in items if item is not newest[0])

    return {
        "ok": not conflicts,
        "errors": [],
        "active": active,
        "pending": pending,
        "history": sorted(history, key=lambda item: (item["topic"], item["date"])),
        "conflicts": conflicts,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit a synthetic ruling table")
    parser.add_argument("path", nargs="?", default="sample_rulings.json")
    args = parser.parse_args()

    rulings = json.loads(Path(args.path).read_text(encoding="utf-8"))
    result = audit_rulings(rulings)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
