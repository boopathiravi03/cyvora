"""Inference and TF-IDF + Logistic Regression explainability helper for CYVORA.

Usage:
    python -m ml.training.predict "CONGRATULATIONS! You won a cash prize!"
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.pipeline import FeatureUnion

from ml.training.preprocessing import SYNTHETIC_TOKENS, clean_text

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"
DEFAULT_MODEL_PATH = MODELS_DIR / "cyvora_logreg_v1.joblib"
DEFAULT_METADATA_PATH = MODELS_DIR / "model_metadata.json"


def _extract_word_contributions(explain_pipeline: Any, cleaned: str, top_k: int = 10) -> list[dict[str, Any]]:
    """Compute exact Logistic Regression feature contributions (tfidf_value * coef_)
    for word n-grams actually present in the cleaned message.
    """
    vectorizer = explain_pipeline.named_steps["vectorizer"]
    classifier = explain_pipeline.named_steps["classifier"]
    coefs = classifier.coef_[0]

    if isinstance(vectorizer, FeatureUnion):
        word_vec = None
        offset = 0
        for name, trans in vectorizer.transformer_list:
            if name == "word_tfidf":
                word_vec = trans
                break
            offset += len(trans.get_feature_names_out())
        if word_vec is None:
            return []
        feature_names = word_vec.get_feature_names_out()
        row = word_vec.transform([cleaned])
        word_coefs = coefs[offset : offset + len(feature_names)]
    else:
        feature_names = vectorizer.get_feature_names_out()
        row = vectorizer.transform([cleaned])
        word_coefs = coefs

    indices = row.indices
    values = row.data
    contributions: list[dict[str, Any]] = []

    for idx, val in zip(indices, values):
        term = str(feature_names[idx])
        weight = float(word_coefs[idx])
        contrib = float(val * weight)
        contributions.append({
            "term": term,
            "tfidf": round(float(val), 4),
            "weight": round(weight, 4),
            "contribution": round(contrib, 4),
            "direction": "fraudulent" if contrib >= 0 else "genuine",
        })

    # Prioritize strongest absolute evidence toward fraudulent class (and top genuine context)
    contributions.sort(key=lambda item: abs(item["contribution"]), reverse=True)
    return contributions[:top_k]


def map_term_to_message_span(raw_message: str, term: str) -> tuple[int, int, str] | None:
    """Strictly verify that an explanatory term maps to a real span in raw_message.

    Never invents phrases not present in the original message.
    """
    # Map synthetic preprocessing tokens back to concrete matches inside raw_message
    if term in SYNTHETIC_TOKENS:
        token_regex_map = {
            "urlhttp": r"http://[^\s<>\"{}|\\^`\[\]]+[^\s<>\"{}|\\^`\[\].,;:!?)]",
            "urlriskytld": r"https?://[^\s<>\"{}|\\^`\[\]]+\.(?:xyz|top|click|vip|info|buzz|gq|tk|ml|cf|loan|shop)[^\s<>\"{}|\\^`\[\].,;:!?)]*",
            "urlshortener": r"https?://(?:bit\.ly|tinyurl\.com|t\.co|rb\.gy|is\.gd|cutt\.ly|shorturl\.at)[^\s<>\"{}|\\^`\[\].,;:!?)]*",
            "urliphost": r"https?://\d{1,3}(?:\.\d{1,3}){3}[^\s<>\"{}|\\^`\[\].,;:!?)]*",
            "moneyamt": r"(?:rs\.?|inr|usd|gbp|eur|\$|₹|£|€)\s*[\d,]+(?:\.\d{1,2})?",
            "phonenum": r"(?:\+\d{1,3}[\s-]?)?\d[\d\s-]{6,13}\d",
            "emailaddr": r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b",
            "allcapsword": r"\b[A-Z]{4,}\b",
            "exclaimburst": r"!{2,}",
        }
        rx = token_regex_map.get(term)
        if not rx:
            return None
        match = re.search(rx, raw_message, flags=re.IGNORECASE if term != "allcapsword" else 0)
        if match:
            return match.start(), match.end(), match.group(0)
        return None

    # Ignore internal placeholder tokens that don't carry clear human phrasing
    if term in {"urlhttps", "refcode"}:
        return None

    # Exact word/phrase match (allows flexible punctuation/whitespace between bigram tokens)
    parts = [re.escape(p) for p in term.split()]
    if not parts:
        return None
    pattern = r"(?<!\w)" + r"[\s\W]+".join(parts) + r"(?!\w)"
    match = re.search(pattern, raw_message, flags=re.IGNORECASE)
    if match:
        return match.start(), match.end(), match.group(0)
    return None


class CyvoraPredictor:
    """Reusable inference wrapper around a saved CYVORA scikit-learn bundle."""

    def __init__(self, model_path: Path = DEFAULT_MODEL_PATH, metadata_path: Path = DEFAULT_METADATA_PATH):
        self.model_path = model_path.resolve()
        self.metadata_path = metadata_path.resolve()
        self._bundle: dict[str, Any] = joblib.load(self.model_path)
        self.pipeline = self._bundle["pipeline"]
        self.explain_pipeline = self._bundle["explain_pipeline"]
        self.model_version: str = self._bundle.get("model_version", "unknown")
        self.model_name: str = self._bundle.get("model_name", "unknown")
        self.is_calibrated: bool = bool(self._bundle.get("is_calibrated", False))
        self.metadata: dict[str, Any] = {}
        if self.metadata_path.exists():
            self.metadata = json.loads(self.metadata_path.read_text(encoding="utf-8"))

    def predict(self, message: str, top_k_evidence: int = 8) -> dict[str, Any]:
        cleaned = clean_text(message)
        if not cleaned:
            raise ValueError("Message contains no analyzable text after cleaning.")

        probs = self.pipeline.predict_proba([cleaned])[0]
        fraud_prob = float(np.clip(probs[1], 0.0, 1.0))

        raw_contribs = _extract_word_contributions(self.explain_pipeline, cleaned, top_k=top_k_evidence * 2)
        grounded_evidence: list[dict[str, Any]] = []
        seen_phrases: set[str] = set()

        for item in raw_contribs:
            span = map_term_to_message_span(message, item["term"])
            if not span:
                continue
            start, end, matched_phrase = span
            key = f"{start}:{end}"
            if key in seen_phrases:
                continue
            seen_phrases.add(key)
            grounded_evidence.append({
                "term": item["term"],
                "matched_phrase": matched_phrase,
                "start": start,
                "end": end,
                "tfidf": item["tfidf"],
                "weight": item["weight"],
                "contribution": item["contribution"],
                "direction": item["direction"],
            })
            if len(grounded_evidence) >= top_k_evidence:
                break

        return {
            "fraud_probability": round(fraud_prob, 4),
            "genuine_probability": round(1.0 - fraud_prob, 4),
            "predicted_label": "fraudulent" if fraud_prob >= 0.5 else "genuine",
            "model_version": self.model_version,
            "model_name": self.model_name,
            "is_calibrated": self.is_calibrated,
            "evidence": grounded_evidence,
        }


if __name__ == "__main__":
    sample = " ".join(sys.argv[1:]) or (
        "CONGRATULATIONS! You won Rs. 5,00,000 in the lucky draw. "
        "Pay Rs. 999 processing fee now at http://claim-bonus-now.xyz/start and share your OTP."
    )
    predictor = CyvoraPredictor()
    print(json.dumps(predictor.predict(sample), indent=2))
