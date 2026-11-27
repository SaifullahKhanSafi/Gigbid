"""Aggregate actual independent panel CSVs; no automatic rater preferences."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from core.settings import RUNTIME
from evals.runners.common import save


def run(paths, key_path):
    keys = {r["pair_id"]: r for r in json.loads(Path(key_path).read_text())}
    rows, seen = [], set()
    for path in paths:
        for row in csv.DictReader(open(path, encoding="utf-8-sig")):
            if not row.get("preferred_A_B_tie"):
                continue
            pair, rater, preference = row["pair_id"], row.get("rater_id", "").strip(), row["preferred_A_B_tie"]
            if (
                not rater
                or pair not in keys
                or preference not in ("A", "B", "tie")
                or not row.get("reason", "").strip()
            ):
                raise ValueError("Every rating needs known pair_id, rater alias, A/B/tie and a reason")
            if (pair, rater) in seen:
                raise ValueError("Duplicate rating by the same rater for the same pair")
            seen.add((pair, rater))
            rows.append(dict(row, preferred_variant=keys[pair].get(preference, "tie")))
    if not rows:
        raise ValueError("No actual human panel ratings were supplied")
    return save(
        "blind_panel",
        {
            "n": len(rows),
            "raters": len({r["rater_id"] for r in rows}),
            "preferences": dict(Counter(r["preferred_variant"] for r in rows)),
            "rows": rows,
            "limitations": [
                "Descriptive preferences; no population-level causal claim",
                "Multiple ratings of one proposal are not independent samples",
            ],
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("csv", nargs="+")
    parser.add_argument("--key", default=str(RUNTIME / "full_panel_key.json"))
    args = parser.parse_args()
    run(args.csv, args.key)
