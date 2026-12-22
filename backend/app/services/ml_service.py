"""Trained ML inference & explainability service for CYVORA Sprint 2.

Loads the fitted Scikit-learn TF-IDF + Logistic Regression pipeline strictly from
`ml/models/` (no arbitrary file access), combines exact model feature contributions
with clearly separated supplementary rule-based indicators, and NEVER falls back
silently to the Sprint 1 demo classifier while claiming an AI result.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.schemas.models import (
    Channel,
    HighlightedPhrase,
    MessageScanResponse,
    ModelEvidenceItem,
    ModelInfo,
    RuleIndicator,
)
from app.services.risk_scoring import score_from_probability
from app.services.scanner import MESSAGE_RULES, SUSPICIOUS_URL_TLDS, URL_SHORTENERS

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[3]
MODELS_ROOT = (REPO_ROOT / "ml" / "models").resolve()

MODEL_LABEL = "AI MODEL – SYNTHETIC DATA TRAINED"
EXPERIMENTAL_DISCLAIMER = (
    "CYVORA is an experimental detection assistant. Its predictions may be incorrect. "
    "Verify suspicious messages through official channels."
)

# Ensure repo root is importable for `ml.training.*`
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


class ModelUnavailableError(RuntimeError):
    """Raised when the trained ML artifact cannot be loaded or is missing."""


def _validate_artifact_path(candidate: Path) -> Path:
    """Prevent arbitrary file access by restricting artifact paths to ml/models/."""
    resolved = candidate.resolve()
    try:
        resolved.relative_to(MODELS_ROOT)
    except ValueError as exc:
        raise ModelUnavailableError("Configured model path is outside ml/models/.") from exc
    return resolved


def _extract_rule_indicators(text: str) -> list[tuple[RuleIndicator, int, int, str]]:
    """Run Sprint 1 rule patterns strictly as supplementary evidence (never model weights)."""
    results: list[tuple[RuleIndicator, int, int, str]] = []
    for pattern, _weight, severity, category, reason in MESSAGE_RULES:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if not match:
            continue
        matched = match.group(0)
        sev = "danger" if severity == "danger" else "warning"
        if category == "Embedded Link":
            url_lower = matched.lower()
            if url_lower.startswith("http://"):
                sev = "danger"
                reason = "Uses an unencrypted http:// link inside the message."
            elif any(tld in url_lower for tld in SUSPICIOUS_URL_TLDS):
                sev = "danger"
                reason = "Links to a high-abuse domain extension frequently seen in scams."
            elif any(short in url_lower for short in URL_SHORTENERS):
                sev = "danger"
                reason = "Uses a shortened link that masks the final destination website."
        results.append((
            RuleIndicator(
                phrase=matched,
                category=category,
                severity=sev,
                reason=reason,
            ),
            match.start(),
            match.end(),
            category,
        ))
    return results


def _merge_highlights(candidates: list[HighlightedPhrase]) -> list[HighlightedPhrase]:
    """Merge overlapping spans cleanly, prioritizing higher severity and combined evidence."""
    priority = {"model+rule": 3, "danger": 2, "warning": 1}
    sorted_items = sorted(
        candidates,
        key=lambda h: (
            h.start,
            -(h.end - h.start),
            -priority.get(h.source, 0),
            -priority.get(h.severity, 0),
        ),
    )
    merged: list[HighlightedPhrase] = []
    for item in sorted_items:
        if merged and item.start < merged[-1].end:
            prev = merged[-1]
            # Upgrade source badge if both model and rule flagged overlapping text
            if prev.source != item.source and prev.source != "model+rule":
                merged[-1] = prev.model_copy(
                    update={
                        "source": "model+rule",
                        "severity": "danger" if "danger" in (prev.severity, item.severity) else prev.severity,
                    }
                )
            continue
        merged.append(item)
    return merged


def _build_explanation(
    channel: str,
    classification: str,
    risk_score: int,
    fraud_prob: float,
    model_ev: list[ModelEvidenceItem],
    rule_ind: list[RuleIndicator],
    contains_non_ascii_script: bool,
) -> str:
    pct = f"{fraud_prob * 100:.1f}%"
    reasons: list[str] = []

    categories = {r.category for r in rule_ind}
    if any(c in categories for c in ("Urgency Pressure",)):
        reasons.append("the message creates urgency")
    if any(c in categories for c in ("Prize & Lottery",)):
        reasons.append("the message promises an unexpected reward or prize")
    if any(c in categories for c in ("OTP / Credential Theft",)):
        reasons.append("the message requests sensitive information")
    if any(c in categories for c in ("Advance Fee Scam",)):
        reasons.append("the message asks for an upfront fee or payment")
    if any(c in categories for c in ("Bank / KYC Phishing",)):
        reasons.append("the message warns of account suspension or KYC expiry")
    if any(c in categories for c in ("Embedded Link",)):
        reasons.append("the message contains a direct or suspicious link")
    if any(c in categories for c in ("Secrecy Manipulation",)):
        reasons.append("the message pressures you to keep things confidential")

    fraud_terms = [e.matched_phrase for e in model_ev if e.direction == "fraudulent"][:4]
    if classification == "fraudulent":
        summary = (
            f"Our synthetic-trained ML model estimated a {pct} fraudulent probability "
            f"(risk score {risk_score}/100) for this {channel} message."
        )
        if reasons:
            summary += f" Supplementary indicators show: {', '.join(reasons[:3])}."
        if fraud_terms:
            quoted = ", ".join(f'"{t}"' for t in fraud_terms)
            summary += f" Model features linked to risk in your text include: {quoted}."
    elif classification == "inconclusive":
        summary = (
            f"The model is uncertain about this {channel} message ({pct} fraudulent probability, "
            f"risk score {risk_score}/100), so it is marked for manual review rather than assumed safe."
        )
        if reasons:
            summary += f" Noticeable cues include: {', '.join(reasons[:2])}."
        if contains_non_ascii_script:
            summary += (
                " Note: This message contains non-English script characters outside the English "
                "synthetic training set, which reduces model reliability."
            )
    else:
        summary = (
            f"Our synthetic-trained ML model estimated a low fraudulent probability ({pct}, "
            f"risk score {risk_score}/100) for this {channel} message. "
            "No strong fraud phrasing dominated the prediction — though a low score does not guarantee safety."
        )
        if contains_non_ascii_script:
            summary += (
                " Because this message includes non-English script characters outside the training set, "
                "double-check it independently."
            )
    return summary


def _build_recommendations(classification: str) -> list[str]:
    if classification == "fraudulent":
        return [
            "Do not click links, download files, or call numbers included in this message.",
            "Never share an OTP, PIN, CVV, password, or bank details over SMS, WhatsApp, or email.",
            "Verify independently by opening the official app or typing the organization's known domain.",
            "Block the sender and report the message via your messaging app or local cybercrime portal.",
        ]
    if classification == "inconclusive":
        return [
            "Treat this message as unverified until you confirm who sent it.",
            "Do not send money, personal documents, or verification codes through the message.",
            "Contact the organization using an official phone number or website you look up yourself.",
        ]
    return [
        "Stay cautious even with low-risk scores — automated predictions can be wrong.",
        "Never share OTPs or passwords if the sender follows up with an urgent request.",
        "For account or delivery updates, verify inside the official app rather than replying.",
    ]


class MLDetectionService:
    """Thread-safe holder for the loaded CYVORA Sprint 2 ML model."""

    def __init__(
        self,
        artifact_filename: str = "cyvora_logreg_v1.joblib",
        expected_version: str | None = None,
    ) -> None:
        self._artifact_filename = artifact_filename
        self._expected_version = expected_version
        self._predictor: Any = None
        self._load_error: str | None = None

    def load(self) -> None:
        try:
            from app.core.config import get_settings
            from ml.training.predict import CyvoraPredictor

            expected_ver = self._expected_version or get_settings().expected_model_version
            model_path = _validate_artifact_path(MODELS_ROOT / self._artifact_filename)
            metadata_path = _validate_artifact_path(MODELS_ROOT / "model_metadata.json")
            if not model_path.exists():
                self._predictor = None
                self._load_error = (
                    f"Trained model artifact not found ({model_path.name}). "
                    "Run `python -m ml.training.build_model` to generate it."
                )
                return

            if metadata_path.exists():
                meta = json.loads(metadata_path.read_text(encoding="utf-8"))
                meta_version = meta.get("model_version")
                if expected_ver and meta_version and meta_version != expected_ver:
                    self._predictor = None
                    self._load_error = (
                        f"Model metadata version mismatch (expected {expected_ver})."
                    )
                    logger.error(
                        "Model metadata version mismatch: got %s, expected %s",
                        meta_version,
                        expected_ver,
                    )
                    return

                expected_sha = meta.get("artifact_sha256")
                if expected_sha:
                    actual_sha = hashlib.sha256(model_path.read_bytes()).hexdigest()
                    if actual_sha != expected_sha:
                        self._predictor = None
                        self._load_error = "Model artifact integrity check failed (SHA-256 mismatch)."
                        logger.error(
                            "Model artifact SHA-256 mismatch: expected %s, got %s",
                            expected_sha,
                            actual_sha,
                        )
                        return

            predictor = CyvoraPredictor(model_path=model_path, metadata_path=metadata_path)
            if expected_ver and predictor.model_version != expected_ver:
                self._predictor = None
                self._load_error = (
                    f"Model artifact version mismatch (expected {expected_ver})."
                )
                logger.error(
                    "Model bundle version mismatch: got %s, expected %s",
                    predictor.model_version,
                    expected_ver,
                )
                return

            self._predictor = predictor
            self._load_error = None
            logger.info("Loaded CYVORA ML model: %s (%s)", self._predictor.model_name, self._predictor.model_version)
        except Exception:
            self._predictor = None
            self._load_error = "Failed to load ML model artifact. Check backend logs."
            logger.exception("CYVORA ML model load failed")

    @property
    def is_loaded(self) -> bool:
        return self._predictor is not None

    @property
    def load_error(self) -> str | None:
        return self._load_error

    @property
    def model_version(self) -> str | None:
        return self._predictor.model_version if self._predictor else None

    @property
    def model_name(self) -> str | None:
        return self._predictor.model_name if self._predictor else None

    @property
    def dataset_type(self) -> str:
        if self._predictor and self._predictor.metadata:
            return str(self._predictor.metadata.get("dataset_type", "synthetic"))
        return "synthetic"

    def get_info(self) -> ModelInfo:
        if not self._predictor:
            raise ModelUnavailableError(self._load_error or "ML model is not loaded.")
        meta = self._predictor.metadata or {}
        return ModelInfo(
            name=self._predictor.model_name,
            version=self._predictor.model_version,
            model_type=str(meta.get("model_type", "LogisticRegression + TF-IDF Pipeline")),
            dataset_type=str(meta.get("dataset_type", "synthetic")),
            dataset_version=str(meta.get("dataset_version", "synthetic-v1.0")),
            trained_at=str(meta.get("trained_at", "")),
            is_calibrated=bool(self._predictor.is_calibrated),
            label=MODEL_LABEL,
        )

    def scan_message(self, message: str, channel: Channel = "SMS") -> MessageScanResponse:
        if not self._predictor:
            raise ModelUnavailableError(self._load_error or "ML model is not loaded.")

        text = message.strip()
        if not text:
            raise ValueError("Message content cannot be empty.")
        if not re.search(r"[A-Za-z0-9\u0B80-\u0BFF\u0900-\u097F\u0600-\u06FF\u4E00-\u9FFF]", text):
            raise ValueError("Message must contain readable text characters to analyze.")

        try:
            pred = self._predictor.predict(text, top_k_evidence=8)
        except ValueError as exc:
            raise ValueError(str(exc)) from exc

        fraud_prob = float(pred["fraud_probability"])
        assessment = score_from_probability(fraud_prob)

        # Detect non-English script (e.g., Tamil \u0B80-\u0BFF) so we communicate training limitation honestly
        has_non_ascii_script = bool(re.search(r"[\u0B80-\u0BFF\u0900-\u097F\u0600-\u06FF\u4E00-\u9FFF]", text))

        # 1. Exact ML model evidence (TF-IDF * LogisticRegression coef_)
        model_evidence: list[ModelEvidenceItem] = []
        highlight_candidates: list[HighlightedPhrase] = []

        for ev in pred["evidence"]:
            model_evidence.append(
                ModelEvidenceItem(
                    term=ev["term"],
                    matched_phrase=ev["matched_phrase"],
                    tfidf=ev["tfidf"],
                    weight=ev["weight"],
                    contribution=ev["contribution"],
                    direction=ev["direction"],
                )
            )
            if ev["direction"] == "fraudulent" and ev["contribution"] > 0.05:
                highlight_candidates.append(
                    HighlightedPhrase(
                        phrase=ev["matched_phrase"],
                        start=ev["start"],
                        end=ev["end"],
                        severity="danger" if ev["contribution"] >= 0.35 else "warning",
                        category="Model Evidence",
                        reason=(
                            f'TF-IDF + Logistic Regression feature "{ev["term"]}" pushed '
                            f'the fraud score up (contribution +{ev["contribution"]:.3f}).'
                        ),
                        source="model",
                    )
                )

        # 2. Supplementary rule-based indicators (separate from model weights)
        rule_pairs = _extract_rule_indicators(text)
        rule_indicators = [pair[0] for pair in rule_pairs]
        for rule_item, start, end, cat in rule_pairs:
            highlight_candidates.append(
                HighlightedPhrase(
                    phrase=rule_item.phrase,
                    start=start,
                    end=end,
                    severity=rule_item.severity,
                    category=cat,
                    reason=f"Rule indicator: {rule_item.reason}",
                    source="rule",
                )
            )

        merged_highlights = _merge_highlights(highlight_candidates)

        # Apply non-English uncertainty override BEFORE building explanation so
        # explanation, classification, verdict, and is_uncertain always match.
        final_classification = assessment.classification
        final_verdict = assessment.verdict
        final_label = assessment.verdict_label
        is_uncertain = assessment.is_uncertain
        if has_non_ascii_script and assessment.classification == "genuine" and not rule_indicators:
            final_classification = "inconclusive"
            final_verdict = "suspicious"
            final_label = "Inconclusive — Non-English Text"
            is_uncertain = True

        if rule_indicators:
            top_category = rule_indicators[0].category
        elif final_classification == "fraudulent":
            top_category = "ML Flagged Fraud Pattern"
        elif final_classification == "inconclusive":
            top_category = "Manual Review Needed"
        else:
            top_category = "Normal Conversation"

        explanation = _build_explanation(
            channel=channel,
            classification=final_classification,
            risk_score=assessment.risk_score,
            fraud_prob=fraud_prob,
            model_ev=model_evidence,
            rule_ind=rule_indicators,
            contains_non_ascii_script=has_non_ascii_script,
        )

        return MessageScanResponse(
            id=f"scan-{uuid4().hex[:8]}",
            channel=channel,
            message=text,
            risk_score=assessment.risk_score,
            verdict=final_verdict,
            verdict_label=final_label,
            classification=final_classification,
            model_probability=round(fraud_prob, 4),
            is_uncertain=is_uncertain,
            category=top_category,
            explanation=explanation,
            highlighted_phrases=merged_highlights,
            model_evidence=model_evidence,
            rule_indicators=rule_indicators,
            recommendations=_build_recommendations(final_classification),
            is_demo=False,
            demo_notice=MODEL_LABEL,
            disclaimer=EXPERIMENTAL_DISCLAIMER,
            model_info=self.get_info(),
            scanned_at=datetime.now(timezone.utc).isoformat(),
        )


ml_service = MLDetectionService()
