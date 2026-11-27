"""Prepare real proposal stimuli; never synthesize human ratings or overwrite responses."""

import csv
import json
import random
import argparse
from core.settings import ROOT, RUNTIME


def main(allow_running=False):
    result = json.loads((ROOT / "evals/results/proposal_variants.json").read_text())
    if result.get("status") != "complete" and not allow_running:
        raise ValueError("Finish the proposal comparison before preparing the fixed review set")
    rows = [r for r in result["rows"] if r.get("proposal") and "error" not in r]
    grouped = {}
    for row in rows:
        grouped.setdefault(row["job_id"], {})[row["variant"]] = row
    pairs = [v for v in grouped.values() if "V0" in v and "V1" in v][:30]
    if len(pairs) < 15:
        raise ValueError("Need at least 15 complete paired V0/V1 proposals for 30 calibration items")
    calibration, panel, key = [], [], []
    rng = random.Random(4016)
    for i, pair in enumerate(pairs):
        row = pair["V1"]
        # Both forms are actual generated content; raw candidates deliberately include unfiltered plans.
        text = row["proposal"] if i % 2 == 0 else row["proposal"] + "\n" + row["raw_plan"]
        if i < 15:
            for form in ("final", "candidate"):
                text = row["proposal"] if form == "final" else row["proposal"] + "\n" + row["raw_plan"]
                calibration.append(
                    {
                        "item_id": f"full-{i:02d}-{form}",
                        "job_id": row["job_id"],
                        "job": row["job"],
                        "proposal_text": text,
                        "evidence": row["evidence"],
                        "stimulus": "final verified proposal"
                        if form == "final"
                        else "preverification candidate with raw generated plan",
                    }
                )
        order = ["V0", "V1"]
        rng.shuffle(order)
        panel.append(
            {
                "pair_id": f"blind-{i:02d}",
                "job_id": row["job_id"],
                "job": row["job"],
                "proposal_A": pair[order[0]]["proposal"],
                "proposal_B": pair[order[1]]["proposal"],
            }
        )
        key.append({"pair_id": f"blind-{i:02d}", "A": order[0], "B": order[1]})
    folder = ROOT / "evals/datasets/full_review"
    folder.mkdir(exist_ok=True)
    if (folder / "review.html").exists():
        raise ValueError("Review stimuli already exist; do not change items after rating begins")
    (folder / "calibration_items.json").write_text(json.dumps(calibration, indent=2))
    (folder / "blind_items.json").write_text(json.dumps(panel, indent=2))
    (RUNTIME / "full_panel_key.json").write_text(json.dumps(key, indent=2))
    for name, fields, values in [
        (
            "human_calibration.csv",
            ["item_id", "job_id", "human_label", "judge_label"],
            [{"item_id": x["item_id"], "job_id": x["job_id"]} for x in calibration],
        ),
        (
            "blind_panel.csv",
            ["pair_id", "job_id", "rater_id", "preferred_A_B_tie", "reason"],
            [{"pair_id": x["pair_id"], "job_id": x["job_id"]} for x in panel],
        ),
    ]:
        path = folder / name
        if not path.exists():
            with path.open("w", newline="", encoding="utf-8") as out:
                writer = csv.DictWriter(out, fieldnames=fields)
                writer.writeheader()
                writer.writerows(values)
    template = (ROOT / "evals/review_template.html").read_text(encoding="utf-8")
    data = json.dumps({"calibration": calibration, "panel": panel}).replace("<", "\\u003c")
    (folder / "review.html").write_text(template.replace("__REVIEW_DATA__", data), encoding="utf-8")
    print(
        f"Prepared {len(calibration)} full-proposal calibration items and {len(panel)} blinded pairs; human labels remain blank."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--allow-running",
        action="store_true",
        help="Freeze a review set from at least 15 completed pairs while the remaining study continues",
    )
    main(parser.parse_args().allow_running)
