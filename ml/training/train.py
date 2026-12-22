"""Reproducible training pipeline for CYVORA Sprint 2.

Trains a Scikit-learn TF-IDF + Logistic Regression pipeline on the synthetic
dataset using strict template-group stratified splitting (zero template leakage
across train, validation, and test splits).

Usage:
    python -m ml.training.train
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.frozen import FrozenEstimator
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import FeatureUnion, Pipeline

from ml.datasets.generate_dataset import DATASETS_DIR, generate_dataset
from ml.training.preprocessing import clean_text

RANDOM_SEED = 42
MODEL_VERSION = "cyvora-logreg-v1.0.0"
MODELS_DIR = Path(__file__).resolve().parent.parent / "models"
SPLITS_DIR = DATASETS_DIR / "splits"
MODEL_PATH = MODELS_DIR / "cyvora_logreg_v1.joblib"
METADATA_PATH = MODELS_DIR / "model_metadata.json"
EVAL_REPORT_PATH = MODELS_DIR / "evaluation_report.json"

VALID_LABELS = {"genuine", "fraudulent"}
LABEL_TO_INT = {"genuine": 0, "fraudulent": 1}


def load_and_validate_dataset() -> tuple[list[dict[str, str]], dict[str, int]]:
    csv_path = DATASETS_DIR / "synthetic_messages.csv"
    groups_path = DATASETS_DIR / "synthetic_messages_groups.csv"

    if not csv_path.exists() or not groups_path.exists():
        print("Synthetic dataset not found — generating now...")
        generate_dataset(seed=RANDOM_SEED)

    group_map: dict[str, str] = {}
    with groups_path.open("r", encoding="utf-8") as gf:
        for row in csv.DictReader(gf):
            group_map[row["message_id"]] = row["template_group"]

    rows: list[dict[str, str]] = []
    skipped = {"missing": 0, "invalid_label": 0, "duplicate": 0}
    seen_norm: set[str] = set()

    with csv_path.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            msg = (row.get("message") or "").strip()
            label = (row.get("label") or "").strip().lower()
            mid = (row.get("message_id") or "").strip()
            if not mid or not msg:
                skipped["missing"] += 1
                continue
            if label not in VALID_LABELS:
                skipped["invalid_label"] += 1
                continue
            norm = " ".join(msg.lower().split())
            if norm in seen_norm:
                skipped["duplicate"] += 1
                continue
            seen_norm.add(norm)
            rows.append({
                "message_id": mid,
                "message": msg,
                "label": label,
                "category": (row.get("category") or "unknown").strip(),
                "channel": (row.get("channel") or "SMS").strip(),
                "template_group": group_map.get(mid, mid),
            })

    return rows, skipped


def split_by_template_group(
    rows: list[dict[str, str]],
    seed: int = RANDOM_SEED,
) -> tuple[list[dict[str, str]], list[dict[str, str]], list[dict[str, str]]]:
    """Stratified group split (~70% train / ~15% val / ~15% test).

    Guarantees ZERO template_group overlap across splits while preserving balanced
    label & category proportions.
    """
    rng = random.Random(seed)
    by_cat: dict[str, dict[str, list[dict[str, str]]]] = defaultdict(lambda: defaultdict(list))
    for row in rows:
        key = f"{row['label']}:{row['category']}"
        by_cat[key][row["template_group"]].append(row)

    train: list[dict[str, str]] = []
    val: list[dict[str, str]] = []
    test: list[dict[str, str]] = []

    for cat_idx, key in enumerate(sorted(by_cat.keys())):
        groups = sorted(by_cat[key].keys())
        rng.shuffle(groups)
        n = len(groups)
        # Alternate 1 vs 2 groups for val/test across categories to hit ~70/15/15 cleanly
        if n >= 10:
            n_val = 2 if (cat_idx % 2 == 0) else 1
            n_test = 1 if (cat_idx % 2 == 0) else 2
        else:
            n_val = max(1, round(n * 0.15))
            n_test = max(1, round(n * 0.15))

        val_groups = set(groups[:n_val])
        test_groups = set(groups[n_val : n_val + n_test])
        train_groups = set(groups[n_val + n_test :])

        for g in train_groups:
            train.extend(by_cat[key][g])
        for g in val_groups:
            val.extend(by_cat[key][g])
        for g in test_groups:
            test.extend(by_cat[key][g])

    rng.shuffle(train)
    rng.shuffle(val)
    rng.shuffle(test)
    return train, val, test


def save_splits(
    train: list[dict[str, str]],
    val: list[dict[str, str]],
    test: list[dict[str, str]],
) -> None:
    SPLITS_DIR.mkdir(parents=True, exist_ok=True)
    fieldnames = ["message_id", "message", "label", "category", "channel", "template_group"]
    for name, subset in (("train", train), ("val", val), ("test", test)):
        with (SPLITS_DIR / f"{name}.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(subset)


def audit_leakage(
    train: list[dict[str, str]],
    val: list[dict[str, str]],
    test: list[dict[str, str]],
) -> dict[str, Any]:
    train_groups = {r["template_group"] for r in train}
    val_groups = {r["template_group"] for r in val}
    test_groups = {r["template_group"] for r in test}

    train_norm = {" ".join(r["message"].lower().split()) for r in train}
    val_norm = {" ".join(r["message"].lower().split()) for r in val}
    test_norm = {" ".join(r["message"].lower().split()) for r in test}

    # Check high token-Jaccard (>= 0.85) near-duplicates between train and test
    train_token_sets = [set(clean_text(r["message"]).split()) for r in train]
    near_dups_train_test = 0
    max_jaccard = 0.0
    for r in test:
        tset = set(clean_text(r["message"]).split())
        if not tset:
            continue
        best = 0.0
        for tr_set in train_token_sets:
            if not tr_set:
                continue
            union = len(tset | tr_set)
            if union == 0:
                continue
            score = len(tset & tr_set) / union
            if score > best:
                best = score
        if best > max_jaccard:
            max_jaccard = best
        if best >= 0.85:
            near_dups_train_test += 1

    return {
        "group_overlap_train_val": len(train_groups & val_groups),
        "group_overlap_train_test": len(train_groups & test_groups),
        "group_overlap_val_test": len(val_groups & test_groups),
        "exact_overlap_train_val": len(train_norm & val_norm),
        "exact_overlap_train_test": len(train_norm & test_norm),
        "exact_overlap_val_test": len(val_norm & test_norm),
        "near_duplicate_train_test_jaccard_085": near_dups_train_test,
        "max_train_test_token_jaccard": round(max_jaccard, 4),
    }


def compute_metrics(y_true: np.ndarray, probs: np.ndarray, threshold: float = 0.5) -> dict[str, Any]:
    y_pred = (probs >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    fpr = float(fp / (fp + tn)) if (fp + tn) > 0 else 0.0
    return {
        "threshold": threshold,
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision_fraud": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall_fraud": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_fraud": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "genuine_false_positive_rate": round(fpr, 4),
        "roc_auc": round(float(roc_auc_score(y_true, probs)), 4),
        "brier_score": round(float(brier_score_loss(y_true, probs)), 4),
        "log_loss": round(float(log_loss(y_true, np.clip(probs, 1e-6, 1 - 1e-6))), 4),
        "confusion_matrix": {
            "true_negative_genuine": int(tn),
            "false_positive_genuine_flagged": int(fp),
            "false_negative_fraud_missed": int(fn),
            "true_positive_fraud_caught": int(tp),
        },
    }


def _build_word_only_pipeline() -> Pipeline:
    return Pipeline([
        (
            "vectorizer",
            TfidfVectorizer(
                ngram_range=(1, 2),
                min_df=2,
                max_features=8000,
                sublinear_tf=True,
                strip_accents=None,
            ),
        ),
        (
            "classifier",
            LogisticRegression(
                C=2.0,
                max_iter=1000,
                class_weight="balanced",
                random_state=RANDOM_SEED,
            ),
        ),
    ])


def _build_word_char_pipeline() -> Pipeline:
    features = FeatureUnion([
        (
            "word_tfidf",
            TfidfVectorizer(
                ngram_range=(1, 2),
                min_df=2,
                max_features=8000,
                sublinear_tf=True,
                strip_accents=None,
            ),
        ),
        (
            "char_tfidf",
            TfidfVectorizer(
                analyzer="char_wb",
                ngram_range=(3, 5),
                min_df=3,
                max_features=12000,
                sublinear_tf=True,
                strip_accents=None,
            ),
        ),
    ])
    return Pipeline([
        ("vectorizer", features),
        (
            "classifier",
            LogisticRegression(
                C=2.0,
                max_iter=1000,
                class_weight="balanced",
                random_state=RANDOM_SEED,
            ),
        ),
    ])


def train_and_save() -> dict[str, Any]:
    rows, skipped = load_and_validate_dataset()
    train_rows, val_rows, test_rows = split_by_template_group(rows, seed=RANDOM_SEED)
    save_splits(train_rows, val_rows, test_rows)
    leakage = audit_leakage(train_rows, val_rows, test_rows)

    x_train = [clean_text(r["message"]) for r in train_rows]
    y_train = np.array([LABEL_TO_INT[r["label"]] for r in train_rows])
    x_val = [clean_text(r["message"]) for r in val_rows]
    y_val = np.array([LABEL_TO_INT[r["label"]] for r in val_rows])
    x_test = [clean_text(r["message"]) for r in test_rows]
    y_test = np.array([LABEL_TO_INT[r["label"]] for r in test_rows])

    # Experiment 1: Word (1-2 gram) TF-IDF + Logistic Regression
    word_pipe = _build_word_only_pipeline()
    word_pipe.fit(x_train, y_train)
    word_val_probs = word_pipe.predict_proba(x_val)[:, 1]
    word_val_metrics = compute_metrics(y_val, word_val_probs)

    # Experiment 2: Word (1-2 gram) + Char_wb (3-5 gram) FeatureUnion + Logistic Regression
    hybrid_pipe = _build_word_char_pipeline()
    hybrid_pipe.fit(x_train, y_train)
    hybrid_val_probs = hybrid_pipe.predict_proba(x_val)[:, 1]
    hybrid_val_metrics = compute_metrics(y_val, hybrid_val_probs)

    # Select best base feature pipeline using validation F1, breaking ties by log_loss
    word_key = (word_val_metrics["f1_fraud"], word_val_metrics["recall_fraud"], -word_val_metrics["log_loss"])
    hybrid_key = (hybrid_val_metrics["f1_fraud"], hybrid_val_metrics["recall_fraud"], -hybrid_val_metrics["log_loss"])

    if hybrid_key >= word_key:
        selected_name = "word_and_char_tfidf_logreg"
        selected_pipe = hybrid_pipe
        base_val_metrics = hybrid_val_metrics
        base_val_probs = hybrid_val_probs
        feature_config = {
            "word_ngram_range": [1, 2],
            "word_max_features": 8000,
            "char_analyzer": "char_wb",
            "char_ngram_range": [3, 5],
            "char_max_features": 12000,
            "sublinear_tf": True,
        }
    else:
        selected_name = "word_tfidf_logreg"
        selected_pipe = word_pipe
        base_val_metrics = word_val_metrics
        base_val_probs = word_val_probs
        feature_config = {
            "word_ngram_range": [1, 2],
            "word_max_features": 8000,
            "sublinear_tf": True,
        }

    # Check if sigmoid probability calibration improves validation Brier score & log loss
    calibrated = CalibratedClassifierCV(FrozenEstimator(selected_pipe), method="sigmoid")
    calibrated.fit(x_val, y_val)
    cal_val_probs = calibrated.predict_proba(x_val)[:, 1]
    cal_val_metrics = compute_metrics(y_val, cal_val_probs)

    # Only adopt calibration if Brier score improves meaningfully on validation
    use_calibration = (
        cal_val_metrics["brier_score"] < base_val_metrics["brier_score"] - 0.002
        and cal_val_metrics["log_loss"] < base_val_metrics["log_loss"]
    )
    final_model = calibrated if use_calibration else selected_pipe

    # Final honest evaluation on held-out test set (never used in fitting or model selection)
    test_probs = final_model.predict_proba(x_test)[:, 1]
    test_metrics = compute_metrics(y_test, test_probs, threshold=0.5)
    test_metrics_raw_base = compute_metrics(y_test, selected_pipe.predict_proba(x_test)[:, 1], threshold=0.5)

    # Load dataset manifest if present
    manifest_path = DATASETS_DIR / "dataset_manifest.json"
    dataset_version = "synthetic-v1.0"
    if manifest_path.exists():
        dataset_version = json.loads(manifest_path.read_text(encoding="utf-8")).get(
            "dataset_version", dataset_version
        )

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    bundle = {
        "pipeline": final_model,
        "explain_pipeline": selected_pipe,  # always retains LogisticRegression coef_ & TF-IDF vocab
        "is_calibrated": use_calibration,
        "model_version": MODEL_VERSION,
        "model_name": selected_name,
    }
    joblib.dump(bundle, MODEL_PATH)
    artifact_sha256 = hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest()

    trained_at = datetime.now(timezone.utc).isoformat()
    metadata: dict[str, Any] = {
        "model_version": MODEL_VERSION,
        "model_type": "LogisticRegression + TF-IDF Pipeline (scikit-learn)",
        "model_label": "AI MODEL – SYNTHETIC DATA TRAINED",
        "selected_architecture": selected_name,
        "is_calibrated": use_calibration,
        "calibration_method": "sigmoid (FrozenEstimator on validation split)" if use_calibration else "none",
        "class_weight": "balanced",
        "random_seed": RANDOM_SEED,
        "trained_at": trained_at,
        "dataset_type": "synthetic",
        "dataset_version": dataset_version,
        "dataset_size": len(rows),
        "validation_skipped_records": skipped,
        "split_sizes": {
            "train": len(train_rows),
            "validation": len(val_rows),
            "test": len(test_rows),
        },
        "leakage_audit": leakage,
        "feature_config": feature_config,
        "validation_experiments": {
            "word_only_logreg": word_val_metrics,
            "word_and_char_logreg": hybrid_val_metrics,
            "selected_base_calibrated_check": cal_val_metrics,
        },
        "test_metrics": test_metrics,
        "test_metrics_uncalibrated_base": test_metrics_raw_base,
        "artifact_file": MODEL_PATH.name,
        "artifact_sha256": artifact_sha256,
        "artifact_size_bytes": MODEL_PATH.stat().st_size,
        "limitations": [
            "Trained strictly on synthetic English messages created for Sprintathon C-I development.",
            "Held-out synthetic benchmark metrics do NOT represent real-world production phishing accuracy.",
            "Non-English scripts (e.g., Tamil) were not represented in the synthetic training corpus; predictions rely primarily on shared URL/currency/rule cues and should be treated as inconclusive.",
            "Novel scam wording outside synthetic template families may be missed or misclassified.",
        ],
    }
    METADATA_PATH.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    EVAL_REPORT_PATH.write_text(
        json.dumps(
            {
                "model_version": MODEL_VERSION,
                "evaluated_at": trained_at,
                "dataset_type": "synthetic",
                "split": "held-out test set (unseen template groups)",
                "test_size": len(test_rows),
                "metrics": test_metrics,
                "leakage_audit": leakage,
                "note": "Synthetic benchmark results do not represent real-world accuracy.",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return metadata


if __name__ == "__main__":
    result = train_and_save()
    print(f"Saved model to: {MODEL_PATH}")
    print(f"Selected architecture: {result['selected_architecture']} (calibrated={result['is_calibrated']})")
    print(f"Leakage audit: {json.dumps(result['leakage_audit'])}")
    print(f"Validation (word only): F1={result['validation_experiments']['word_only_logreg']['f1_fraud']} Recall={result['validation_experiments']['word_only_logreg']['recall_fraud']} FPR={result['validation_experiments']['word_only_logreg']['genuine_false_positive_rate']}")
    print(f"Validation (word+char): F1={result['validation_experiments']['word_and_char_logreg']['f1_fraud']} Recall={result['validation_experiments']['word_and_char_logreg']['recall_fraud']} FPR={result['validation_experiments']['word_and_char_logreg']['genuine_false_positive_rate']}")
    print(f"Held-out Test Metrics: {json.dumps(result['test_metrics'], indent=2)}")