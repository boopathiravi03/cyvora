from typing import Literal

from pydantic import BaseModel, EmailStr, Field

Verdict = Literal["genuine", "suspicious", "high_risk"]
Classification = Literal["genuine", "fraudulent", "inconclusive"]
Channel = Literal["SMS", "WhatsApp", "Email", "Other"]


# --- System & Health ---

class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str
    mode: str
    ai_model_connected: bool
    model_loaded: bool
    model_version: str | None = None
    model_name: str | None = None
    model_error: str | None = None
    dataset_type: str
    database_connected: bool
    database_error: str | None = None
    rate_limit_backend: str = "memory"
    timestamp: str


class SampleMessage(BaseModel):
    id: str
    title: str
    channel: Channel
    expected_label: Literal["genuine", "fraudulent"]
    sender: str
    content: str


# --- Auth & User Profile ---

class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=72)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=72)


class UserProfile(BaseModel):
    id: str
    full_name: str
    email: str
    role: str
    is_active: bool
    created_at: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserProfile


class LogoutResponse(BaseModel):
    message: str


class UserPreferencesSchema(BaseModel):
    theme: str = Field(default="obsidian", max_length=32)
    highlight_enabled: bool = True
    show_explanations: bool = True


class UserSettingsResponse(BaseModel):
    user: UserProfile
    preferences: UserPreferencesSchema


class UpdateSettingsRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    theme: str | None = Field(default=None, max_length=32)
    highlight_enabled: bool | None = None
    show_explanations: bool | None = None


# --- Scanner & ML ---

class HighlightedPhrase(BaseModel):
    phrase: str
    start: int
    end: int
    severity: Literal["warning", "danger"]
    category: str
    reason: str
    source: Literal["model", "rule", "model+rule"] = "rule"


class ModelEvidenceItem(BaseModel):
    term: str
    matched_phrase: str
    tfidf: float
    weight: float
    contribution: float
    direction: Literal["fraudulent", "genuine"]


class RuleIndicator(BaseModel):
    phrase: str
    category: str
    severity: Literal["warning", "danger"]
    reason: str


class ModelInfo(BaseModel):
    name: str
    version: str
    model_type: str
    dataset_type: str
    dataset_version: str
    trained_at: str
    is_calibrated: bool
    label: str


class MessageScanRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=5000, description="Pasted SMS, WhatsApp, or email text")
    channel: Channel = "SMS"
    sender: str | None = Field(default=None, max_length=160)


class MessageScanResponse(BaseModel):
    id: str
    channel: Channel
    message: str
    risk_score: int = Field(..., ge=0, le=100)
    verdict: Verdict
    verdict_label: str
    classification: Classification = "genuine"
    model_probability: float | None = Field(default=None, ge=0.0, le=1.0)
    is_uncertain: bool = False
    category: str
    explanation: str
    highlighted_phrases: list[HighlightedPhrase]
    model_evidence: list[ModelEvidenceItem] = Field(default_factory=list)
    rule_indicators: list[RuleIndicator] = Field(default_factory=list)
    recommendations: list[str]
    is_demo: bool = False
    demo_notice: str
    disclaimer: str = (
        "CYVORA is an experimental detection assistant. Its predictions may be incorrect. "
        "Verify suspicious messages through official channels."
    )
    model_info: ModelInfo | None = None
    scanned_at: str


class UrlScanRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=2048, description="Suspicious URL to inspect")


class UrlRiskIndicator(BaseModel):
    name: str
    status: Literal["safe", "warning", "danger"]
    detail: str


class UrlScanResponse(BaseModel):
    normalized_url: str
    is_valid_format: bool
    scheme: str
    hostname: str
    tld: str
    path_summary: str
    risk_score: int = Field(..., ge=0, le=100)
    verdict: Verdict
    verdict_label: str
    indicators: list[UrlRiskIndicator]
    explanation: str
    recommendations: list[str]
    is_demo: bool = True
    demo_notice: str
    analyzed_at: str


# --- Dashboard, History & Analytics ---

class RiskDistributionItem(BaseModel):
    label: str
    count: int
    color: str


class ScamCategoryItem(BaseModel):
    category: str
    count: int


class TrendItem(BaseModel):
    period: str
    genuine: int
    suspicious: int
    high_risk: int


class ScanHistoryItem(BaseModel):
    id: str
    timestamp: str
    channel: Channel
    snippet: str
    message: str
    risk_score: int = Field(..., ge=0, le=100)
    verdict: Verdict
    classification: Classification = "genuine"
    fraud_probability: float | None = None
    model_version: str = ""
    category: str
    is_demo: bool = False


class ScanDetailResponse(BaseModel):
    id: str
    timestamp: str
    channel: Channel
    message: str
    category: str
    risk_score: int
    verdict: Verdict
    classification: Classification
    fraud_probability: float | None = None
    model_version: str
    explanation: str
    highlights: list[HighlightedPhrase]
    rule_indicators: list[RuleIndicator]
    model_evidence: list[ModelEvidenceItem]
    is_demo: bool = False


class DashboardSummary(BaseModel):
    total_scanned: int
    genuine_count: int
    suspicious_count: int
    high_risk_count: int
    detection_rate_percent: float


class DashboardResponse(BaseModel):
    summary: DashboardSummary
    risk_distribution: list[RiskDistributionItem]
    scam_categories: list[ScamCategoryItem]
    recent_activity: list[ScanHistoryItem]
    is_demo: bool = False
    demo_notice: str


class AnalyticsResponse(BaseModel):
    overview: DashboardSummary
    risk_distribution: list[RiskDistributionItem]
    scam_categories: list[ScamCategoryItem]
    scanning_trends: list[TrendItem]
    channel_breakdown: list[dict[str, str | int]]
    is_demo: bool = False
    demo_notice: str


class ScanHistoryResponse(BaseModel):
    items: list[ScanHistoryItem]
    total: int
    page: int
    page_size: int
    total_pages: int
    is_demo: bool = False
    demo_notice: str
