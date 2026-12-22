"""Dedicated risk scoring service for CYVORA Sprint 2.

Separates probabilistic risk thresholding and uncertainty handling from ML model
inference. Never equates high model confidence with absolute safety.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Verdict = Literal["genuine", "suspicious", "high_risk"]
Classification = Literal["genuine", "fraudulent", "inconclusive"]

# Transparent probability -> risk score thresholds
LOW_RISK_MAX_SCORE = 34       # p < 0.35
UNCERTAIN_MIN_PROB = 0.35     # 0.35 <= p <= 0.65 triggers review-needed / uncertainty flag
UNCERTAIN_MAX_PROB = 0.65
INCONCLUSIVE_MIN_PROB = 0.38  # 0.38 <= p <= 0.62 yields explicit inconclusive classification
INCONCLUSIVE_MAX_PROB = 0.62
HIGH_RISK_MIN_SCORE = 70      # p >= 0.70


@dataclass(frozen=True)
class RiskAssessment:
    risk_score: int
    verdict: Verdict
    classification: Classification
    verdict_label: str
    is_uncertain: bool
    confidence_band: str


def score_from_probability(fraud_probability: float) -> RiskAssessment:
    """Convert fraudulent-class probability [0.0, 1.0] into a 0-100 risk score
    and transparent classification verdict.
    """
    prob = max(0.0, min(1.0, float(fraud_probability)))
    risk_score = int(round(prob * 100))

    if risk_score >= HIGH_RISK_MIN_SCORE:
        return RiskAssessment(
            risk_score=risk_score,
            verdict="high_risk",
            classification="fraudulent",
            verdict_label="High Risk — Fraudulent",
            is_uncertain=False,
            confidence_band="high_fraud_signal",
        )

    if INCONCLUSIVE_MIN_PROB <= prob <= INCONCLUSIVE_MAX_PROB:
        return RiskAssessment(
            risk_score=risk_score,
            verdict="suspicious",
            classification="inconclusive",
            verdict_label="Inconclusive — Review Needed",
            is_uncertain=True,
            confidence_band="uncertain_borderline",
        )

    if risk_score > LOW_RISK_MAX_SCORE:
        return RiskAssessment(
            risk_score=risk_score,
            verdict="suspicious",
            classification="fraudulent" if prob >= 0.5 else "inconclusive",
            verdict_label="Suspicious — Verify Carefully",
            is_uncertain=UNCERTAIN_MIN_PROB <= prob <= UNCERTAIN_MAX_PROB,
            confidence_band="moderate_risk_signal",
        )

    return RiskAssessment(
        risk_score=risk_score,
        verdict="genuine",
        classification="genuine",
        verdict_label="Low Risk — Likely Genuine",
        is_uncertain=False,
        confidence_band="low_fraud_signal",
    )
