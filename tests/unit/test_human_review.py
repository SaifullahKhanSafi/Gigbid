import csv
import json
import pytest
from core.settings import ROOT
from scripts import prepare_full_review
from evals.runners.judge_calibration import run


def test_full_review_stimuli_are_safe_and_never_overwritten(tmp_path, monkeypatch):
    folder = tmp_path / "evals/results"
    folder.mkdir(parents=True)
    (tmp_path / "evals/datasets").mkdir()
    (tmp_path / "runtime").mkdir()
    (tmp_path / "evals/review_template.html").write_text(
        (ROOT / "evals/review_template.html").read_text(encoding="utf-8"), encoding="utf-8"
    )
    rows = [
        {
            "job_id": f"job-{i}",
            "variant": variant,
            "job": {"title": "</script><img src=x>"},
            "proposal": "I would test it.",
            "raw_plan": "I have invented experience.",
            "evidence": [],
        }
        for i in range(15)
        for variant in ("V0", "V1")
    ]
    (folder / "proposal_variants.json").write_text(json.dumps({"status": "complete", "rows": rows}))
    monkeypatch.setattr(prepare_full_review, "ROOT", tmp_path)
    monkeypatch.setattr(prepare_full_review, "RUNTIME", tmp_path / "runtime")
    prepare_full_review.main()
    html = (tmp_path / "evals/datasets/full_review/review.html").read_text(encoding="utf-8")
    assert "</script><img" not in html
    assert len(json.loads((tmp_path / "evals/datasets/full_review/calibration_items.json").read_text())) == 30
    with pytest.raises(ValueError, match="already exist"):
        prepare_full_review.main()


def test_duplicate_human_labels_cannot_satisfy_calibration(tmp_path):
    path = tmp_path / "ratings.csv"
    with path.open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=["item_id", "human_label", "judge_label"])
        writer.writeheader()
        writer.writerows([{"item_id": "same-item", "human_label": "supported", "judge_label": "supported"}] * 30)
    with pytest.raises(ValueError, match="unique"):
        run(path)
