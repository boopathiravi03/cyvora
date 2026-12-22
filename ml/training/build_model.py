"""Reproducible ML artifact build & verification entrypoint for deployments.

Generates the synthetic dataset (if missing or --force), trains and saves the
exact fitted pipeline expected by the FastAPI backend (`ml/models/cyvora_logreg_v1.joblib`),
records SHA-256 integrity metadata, and verifies loading + sanity predictions.

Usage (from repository root):
    python -m ml.training.build_model            # build if missing/invalid, then verify
    python -m ml.training.build_model --force    # always regenerate dataset & retrain
    python -m ml.training.build_model --verify-only
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from ml.datasets.generate_dataset import DATASETS_DIR, generate_dataset
from ml.training.predict import CyvoraPredictor
from ml.training.train import (
    METADATA_PATH,
    MODEL_PATH,
    MODEL_VERSION,
    RANDOM_SEED,
    train_and_save,
)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_artifact(expected_version: str = MODEL_VERSION) -> dict:
    if not MODEL_PATH.exists():
        raise FileNotFoundError(f"Model artifact missing at {MODEL_PATH}")
    if not METADATA_PATH.exists():
        raise FileNotFoundError(f"Model metadata missing at {METADATA_PATH}")

    meta = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
    meta_version = meta.get("model_version")
    if meta_version != expected_version:
        raise ValueError(
            f"Metadata model_version mismatch: got {meta_version!r}, expected {expected_version!r}"
        )

    expected_sha = meta.get("artifact_sha256")
    actual_sha = _sha256_file(MODEL_PATH)
    if not expected_sha or actual_sha != expected_sha:
        raise ValueError(
            f"Artifact SHA-256 mismatch: expected {expected_sha!r}, got {actual_sha!r}"
        )

    predictor = CyvoraPredictor(model_path=MODEL_PATH, metadata_path=METADATA_PATH)
    if predictor.model_version != expected_version:
        raise ValueError(
            f"Artifact bundle version mismatch: got {predictor.model_version!r}, expected {expected_version!r}"
        )

    # Sanity-check predictions on two canonical unseen phrases
    scam_check = predictor.predict(
        "CONGRATULATIONS! You won Rs. 5,00,000! Pay Rs. 999 processing fee at "
        "http://claim-prize-reward.xyz/win and share your OTP."
    )
    safe_check = predictor.predict(
        "Hi team, quick reminder that our Sprintathon review meeting is at 4:00 PM today in Lab 204."
    )
    if scam_check["predicted_label"] != "fraudulent" or scam_check["fraud_probability"] < 0.7:
        raise RuntimeError(f"Sanity check failed on fraudulent sample: {scam_check}")
    if safe_check["predicted_label"] != "genuine" or safe_check["fraud_probability"] > 0.35:
        raise RuntimeError(f"Sanity check failed on genuine sample: {safe_check}")

    return {
        "model_path": str(MODEL_PATH),
        "model_version": predictor.model_version,
        "artifact_sha256": actual_sha,
        "artifact_size_bytes": MODEL_PATH.stat().st_size,
        "scam_sanity_prob": scam_check["fraud_probability"],
        "safe_sanity_prob": safe_check["fraud_probability"],
        "test_metrics": meta.get("test_metrics"),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build and verify CYVORA ML artifact.")
    parser.add_argument("--force", action="store_true", help="Regenerate dataset and retrain model.")
    parser.add_argument("--verify-only", action="store_true", help="Only verify existing artifact.")
    args = parser.parse_args(argv)

    dataset_csv = DATASETS_DIR / "synthetic_messages.csv"
    groups_csv = DATASETS_DIR / "synthetic_messages_groups.csv"

    if args.verify_only:
        summary = verify_artifact()
        print(json.dumps({"status": "verified", **summary}, indent=2))
        return 0

    needs_build = args.force
    if not needs_build:
        try:
            summary = verify_artifact()
            print(json.dumps({"status": "already_valid", **summary}, indent=2))
            return 0
        except Exception as exc:
            print(f"Existing artifact missing or invalid ({exc}); rebuilding...")
            needs_build = True

    if needs_build:
        if args.force or not dataset_csv.exists() or not groups_csv.exists():
            print("Generating deterministic synthetic dataset...")
            generate_dataset(seed=RANDOM_SEED)
        print("Training and saving TF-IDF + Logistic Regression pipeline...")
        train_and_save()
        summary = verify_artifact()
        print(json.dumps({"status": "built_and_verified", **summary}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
