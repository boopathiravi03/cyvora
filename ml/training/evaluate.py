"""Evaluation script for the saved CYVORA Sprint 2 ML model.

Evaluates the saved model artifact strictly against:
1. The held-out synthetic test split (unseen template groups).
2. Separately, the 10 curated Sprintathon sample messages (5 genuine, 5 fraudulent).

Usage:
    python -m ml.training.evaluate
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any

import joblib
import numpy as np

from ml.training.preprocessing import clean_text
from ml.training.train import (
    EVAL_REPORT_PATH,
    LABEL_TO_INT,
    MODEL_PATH,
    SPLITS_DIR,
    compute_metrics,
)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def evaluate_saved_model() -> dict[str, Any]:
    if not MODEL_PATH.exists():
        raise FileNotFoundError(f"Model artifact not found at {MODEL_PATH}. Run `python -m ml.training.train` first.")

    test_csv = SPLITS_DIR / "test.csv"
    if not test_csv.exists():
        raise FileNotFoundError(f"Held-out test split not found at {test_csv}.")

    bundle = joblib.load(MODEL_PATH)
    pipeline = bundle["pipeline"]

    rows: list[dict[str, str]] = []
    with test_csv.open("r", encoding="utf-8") as f:
        rows.extend(csv.DictReader(f))

    x_test = [clean_text(r["message"]) for r in rows]
    y_test = np.array([LABEL_TO_INT[r["label"]] for r in rows])
    probs = pipeline.predict_proba(x_test)[:, 1]
    test_metrics = compute_metrics(y_test, probs, threshold=0.5)

    # Also evaluate separately by category
    by_category: dict[str, dict[str, Any]] = {}
    categories = sorted({r["category"] for r in rows})
    for cat in categories:
        idxs = [i for i, r in enumerate(rows) if r["category"] == cat]
        y_c = y_test[idxs]
        p_c = probs[idxs]
        preds = (p_c >= 0.5).astype(int)
        by_category[cat] = {
            "count": len(idxs),
            "true_label": rows[idxs[0]]["label"],
            "correct": int((preds == y_c).sum()),
            "accuracy": round(float((preds == y_c).mean()), 4),
            "avg_fraud_probability": round(float(p_c.mean()), 4),
        }

    # Separately check the 10 unseen Sprintathon sample messages
    sample_eval: list[dict[str, Any]] = []
    backend_dir = str(REPO_ROOT / "backend")
    if backend_dir not in sys.path:
        sys.path.insert(0, backend_dir)
    try:
        from app.core.sample_data import SAMPLE_MESSAGES

        for s in SAMPLE_MESSAGES:
            p = float(pipeline.predict_proba([clean_text(s["content"])])[0, 1])
            pred_label = "fraudulent" if p >= 0.5 else "genuine"
            sample_eval.append({
                "id": s["id"],
                "title": s["title"],
                "expected": s["expected_label"],
                "predicted": pred_label,
                "fraud_probability": round(p, 4),
                "correct": pred_label == s["expected_label"],
            })
    except Exception as exc:
        sample_eval = [{"error": str(exc)}]

    report = {
        "model_version": bundle["model_version"],
        "is_calibrated": bundle.get("is_calibrated", False),
        "held_out_test_size": len(rows),
        "held_out_test_metrics": test_metrics,
        "per_category_test_results": by_category,
        "sprintathon_10_samples_check": sample_eval,
        "disclaimer": "Synthetic benchmark metrics do not represent real-world phishing detection accuracy.",
    }
    EVAL_REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    out = evaluate_saved_model()
    print("=== HELD-OUT SYNTHETIC TEST SET ===")
    print(json.dumps(out["held_out_test_metrics"], indent=2))
    print("\n=== PER-CATEGORY BREAKDOWN ===")
    for cat, stats in out["per_category_test_results"].items():
        print(
            f"  {cat:22s} ({stats['true_label']:10s}): "
            f"{stats['correct']}/{stats['count']} correct "
            f"(avg p_fraud={stats['avg_fraud_probability']:.3f})"
        )
    print("\n=== 10 UNSEEN SPRINTATHON SAMPLES (SEPARATE CHECK) ===")
    for row in out["sprintathon_10_samples_check"]:
        if "error" in row:
            print(f"  Error: {row['error']}")
            break
        status = "PASS" if row["correct"] else "FAIL"
        print(
            f"  [{status}] {row['id']:7s} expected={row['expected']:10s} "
            f"pred={row['predicted']:10s} p_fraud={row['fraud_probability']:.4f} | {row['title']}"
        )
