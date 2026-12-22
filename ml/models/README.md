# ML Models Directory

Trained model artifacts (`*.pkl`, `*.joblib`, `*.pt`, `*.bin`) are excluded from Git.

To reproducibly generate and verify the Sprint 2/4 baseline artifact (`cyvora_logreg_v1.joblib`) and SHA-256 metadata in a clean deployment environment, run from the repository root:

```powershell
python -m pip install -r backend/requirements.txt
python -m ml.training.build_model
```

Use `--force` to regenerate the synthetic dataset and retrain from scratch, or `--verify-only` to validate checksum and version integrity without rebuilding.
