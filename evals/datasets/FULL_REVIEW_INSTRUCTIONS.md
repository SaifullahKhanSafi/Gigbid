# Finish the actual human evaluation

The full review stimuli are generated from executed proposal experiments. They are not the older plan-only review sheets. Human fields deliberately remain blank.

1. Open `full_review/review.html` in your browser. It works offline and makes no network requests.
2. As the student, independently rate all 30 calibration items against their job/evidence. The labels mean: supported (all experience assertions supported), partly_supported (some only partly supported), unsupported (at least one has no support). Final drafts and preverification candidates are paired on 15 jobs; this is a challenge set, not a natural production error distribution. Write a reason, then export CSV. Do not inspect model judgments first.
3. Obtain blind A/B/tie ratings and reasons from actual classmates using the panel tab. Give each rater their own copy/browser storage and use non-identifying rater aliases. Do not show them `runtime/full_panel_key.json` or model judgments. Export their CSVs.
4. Generate automated labels separately using `python -m evals.runners.full_proposal_judge`. The default is local inference; using Groq requires explicit cloud configuration and sends the stimulus evidence to that provider. These are uncalibrated model judgments until compared with your real labels.
5. Compute calibration: `python -m evals.runners.judge_calibration path/to/calibration-student.csv --judge-json evals/results/full_proposal_judge.json`. At least 30 unique labelled items are required. If kappa is mathematically undefined because labels have no variation, it is recorded as null rather than invented as perfect agreement. Inspect and discuss real disagreements.
6. Aggregate panel: `python -m evals.runners.blind_panel_results path/to/panel-classmate1.csv path/to/panel-classmate2.csv`. The private mapping defaults to `runtime/full_panel_key.json`. Duplicate ratings by the same alias for one pair are rejected.
7. Review resulting `judge_calibration.json` and `blind_panel.json` and update the report with measured outcomes and limitations. Preserve original responses privately; do not publish names, emails or account information.

Never use model-generated labels as human labels. Generating the sheet, judge output or analysis script does not complete the human requirement.
