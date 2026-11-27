"""Import real human labels; never auto-fill them with a model or synthetic gold."""

import argparse
import csv
import json
import math
from sklearn.metrics import cohen_kappa_score
from evals.runners.common import save


def run(path, judge_json=None):
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    if judge_json:
        judged = json.load(open(judge_json, encoding="utf-8"))
        labels = {r["item_id"]: r["label"] for r in judged["rows"] if "label" in r}
        rows = [dict(r, judge_label=labels.get(r.get("item_id"), "")) for r in rows]
    labelled = [r for r in rows if r.get("human_label") and r.get("judge_label")]
    if len(labelled) < 30:
        raise ValueError("Need at least 30 independently human-labelled items with judge labels")
    if len({r.get("item_id") for r in labelled}) != len(labelled):
        raise ValueError("Each calibration item must have a unique item_id")
    allowed = {"supported", "partly_supported", "unsupported"}
    for row in labelled:
        if row["human_label"] not in allowed or row["judge_label"] not in allowed:
            raise ValueError("Labels must be supported, partly_supported or unsupported")
    kappa = cohen_kappa_score([r["human_label"] for r in labelled], [r["judge_label"] for r in labelled])
    return save(
        "judge_calibration",
        {
            "n": len(labelled),
            "cohen_kappa": float(kappa) if math.isfinite(kappa) else None,
            "note": "Kappa is undefined if the labels have no variation"
            if not math.isfinite(kappa)
            else "Independent human labels compared with automated judge labels",
            "rows": labelled,
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("csv")
    p.add_argument("--judge-json")
    args = p.parse_args()
    run(args.csv, args.judge_json)
