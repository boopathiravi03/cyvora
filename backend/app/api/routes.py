from __future__ import annotations

import math
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.auth_routes import serialize_user
from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.limiter import get_rate_limit_backend
from app.core.sample_data import SAMPLE_MESSAGES
from app.db.models import ScanHistory, User, UserPreferences
from app.db.session import check_database_health, get_db
from app.schemas.models import (
    AnalyticsResponse,
    Channel,
    DashboardResponse,
    DashboardSummary,
    HealthResponse,
    MessageScanRequest,
    MessageScanResponse,
    ModelInfo,
    SampleMessage,
    ScanDetailResponse,
    ScanHistoryItem,
    ScanHistoryResponse,
    TrendItem,
    UpdateSettingsRequest,
    UrlScanRequest,
    UrlScanResponse,
    UserPreferencesSchema,
    UserSettingsResponse,
    Verdict,
)
from app.services.ml_service import ModelUnavailableError, ml_service
from app.services.scanner import analyze_url

router = APIRouter(prefix="/api")

LIVE_DATA_NOTICE = (
    "Persisted PostgreSQL data for your account. Message classifications are produced by "
    "the synthetic-trained ML model — verify suspicious messages via official channels."
)


def _to_history_item(row: ScanHistory) -> ScanHistoryItem:
    snippet = row.original_message[:82] + ("..." if len(row.original_message) > 82 else "")
    return ScanHistoryItem(
        id=str(row.id),
        timestamp=row.created_at.isoformat(),
        channel=row.channel,  # type: ignore[arg-type]
        snippet=snippet,
        message=row.original_message,
        risk_score=row.risk_score,
        verdict=row.verdict,  # type: ignore[arg-type]
        classification=row.classification,  # type: ignore[arg-type]
        fraud_probability=row.fraud_probability,
        model_version=row.model_version,
        category=row.category,
        is_demo=False,
    )


def _compute_summary(db: Session, user_id: uuid.UUID) -> DashboardSummary:
    counts = db.execute(
        select(ScanHistory.verdict, func.count(ScanHistory.id))
        .where(ScanHistory.user_id == user_id)
        .group_by(ScanHistory.verdict)
    ).all()
    by_verdict = {str(v): int(c) for v, c in counts}
    genuine = by_verdict.get("genuine", 0)
    suspicious = by_verdict.get("suspicious", 0)
    high_risk = by_verdict.get("high_risk", 0)
    total = genuine + suspicious + high_risk
    flagged_pct = round(((suspicious + high_risk) / total) * 100.0, 1) if total > 0 else 0.0
    return DashboardSummary(
        total_scanned=total,
        genuine_count=genuine,
        suspicious_count=suspicious,
        high_risk_count=high_risk,
        detection_rate_percent=flagged_pct,
    )


@router.get("/health", response_model=HealthResponse, tags=["System"])
def health_check() -> HealthResponse:
    settings = get_settings()
    loaded = ml_service.is_loaded
    db_ok, db_err = check_database_health()
    if loaded and db_ok:
        mode = "sprint3-production-ready"
    elif loaded and not db_ok:
        mode = "sprint3-db-unavailable"
    else:
        mode = "sprint3-degraded"
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        mode=mode,
        ai_model_connected=loaded,
        model_loaded=loaded,
        model_version=ml_service.model_version,
        model_name=ml_service.model_name,
        model_error=ml_service.load_error,
        dataset_type=ml_service.dataset_type,
        database_connected=db_ok,
        database_error=db_err,
        rate_limit_backend=get_rate_limit_backend(),
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/model/info", response_model=ModelInfo, tags=["Model"])
def get_model_info() -> ModelInfo:
    try:
        return ml_service.get_info()
    except ModelUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/samples", response_model=list[SampleMessage], tags=["Samples"])
def list_sample_messages() -> list[SampleMessage]:
    return [SampleMessage(**item) for item in SAMPLE_MESSAGES]


@router.post("/scan/url", response_model=UrlScanResponse, tags=["Scanner"])
def scan_url(payload: UrlScanRequest) -> UrlScanResponse:
    if not payload.url.strip():
        raise HTTPException(status_code=400, detail="URL cannot be empty.")
    return analyze_url(payload.url)


@router.post("/scan/message", response_model=MessageScanResponse, tags=["Scanner"])
def scan_message(
    payload: MessageScanRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageScanResponse:
    if not payload.message.strip():
        raise HTTPException(status_code=400, detail="Message content cannot be empty.")

    try:
        result = ml_service.scan_message(payload.message, channel=payload.channel)
    except ModelUnavailableError as exc:
        # Never fall back silently to the Sprint 1 demo classifier
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    record = ScanHistory(
        user_id=current_user.id,
        original_message=result.message,
        channel=result.channel,
        category=result.category,
        risk_score=result.risk_score,
        verdict=result.verdict,
        classification=result.classification,
        fraud_probability=result.model_probability,
        model_version=result.model_info.version if result.model_info else "unknown",
        explanation=result.explanation,
        highlights=[hp.model_dump() for hp in result.highlighted_phrases],
        rule_indicators=[ri.model_dump() for ri in result.rule_indicators],
        model_evidence=[me.model_dump() for me in result.model_evidence],
    )
    db.add(record)
    try:
        db.commit()
        db.refresh(record)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database error while saving scan record.",
        ) from exc

    return result.model_copy(
        update={
            "id": str(record.id),
            "scanned_at": record.created_at.isoformat(),
        }
    )


@router.get("/dashboard", response_model=DashboardResponse, tags=["Dashboard"])
def get_dashboard(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DashboardResponse:
    summary = _compute_summary(db, current_user.id)

    cat_rows = db.execute(
        select(ScanHistory.category, func.count(ScanHistory.id))
        .where(ScanHistory.user_id == current_user.id)
        .group_by(ScanHistory.category)
        .order_by(desc(func.count(ScanHistory.id)))
        .limit(6)
    ).all()

    recent_rows = db.scalars(
        select(ScanHistory)
        .where(ScanHistory.user_id == current_user.id)
        .order_by(desc(ScanHistory.created_at))
        .limit(6)
    ).all()

    return DashboardResponse(
        summary=summary,
        risk_distribution=[
            {"label": "Genuine", "count": summary.genuine_count, "color": "#10B981"},
            {"label": "Suspicious", "count": summary.suspicious_count, "color": "#F59E0B"},
            {"label": "High-Risk", "count": summary.high_risk_count, "color": "#EF4444"},
        ],
        scam_categories=[{"category": str(cat), "count": int(cnt)} for cat, cnt in cat_rows],
        recent_activity=[_to_history_item(r) for r in recent_rows],
        is_demo=False,
        demo_notice=LIVE_DATA_NOTICE,
    )


@router.get("/scan/history", response_model=ScanHistoryResponse, tags=["History"])
def get_scan_history(
    search: str | None = Query(default=None, max_length=120),
    verdict: Verdict | None = Query(default=None),
    channel: Channel | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ScanHistoryResponse:
    conditions = [ScanHistory.user_id == current_user.id]
    if verdict:
        conditions.append(ScanHistory.verdict == verdict)
    if channel:
        conditions.append(ScanHistory.channel == channel)
    if search and search.strip():
        escaped = (
            search.strip()
            .replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )
        pattern = f"%{escaped}%"
        conditions.append(
            or_(
                ScanHistory.original_message.ilike(pattern, escape="\\"),
                ScanHistory.category.ilike(pattern, escape="\\"),
                ScanHistory.channel.ilike(pattern, escape="\\"),
            )
        )

    total = int(
        db.scalar(select(func.count(ScanHistory.id)).where(*conditions)) or 0
    )
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    offset = (page - 1) * page_size

    rows = db.scalars(
        select(ScanHistory)
        .where(*conditions)
        .order_by(desc(ScanHistory.created_at))
        .offset(offset)
        .limit(page_size)
    ).all()

    return ScanHistoryResponse(
        items=[_to_history_item(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        is_demo=False,
        demo_notice=LIVE_DATA_NOTICE,
    )


@router.get("/scan/history/{scan_id}", response_model=ScanDetailResponse, tags=["History"])
def get_scan_detail(
    scan_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ScanDetailResponse:
    try:
        scan_uuid = uuid.UUID(scan_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scan record not found.") from exc

    # Strictly enforce user ownership so users cannot access other users' records
    row = db.scalar(
        select(ScanHistory).where(
            ScanHistory.id == scan_uuid,
            ScanHistory.user_id == current_user.id,
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scan record not found.")

    return ScanDetailResponse(
        id=str(row.id),
        timestamp=row.created_at.isoformat(),
        channel=row.channel,  # type: ignore[arg-type]
        message=row.original_message,
        category=row.category,
        risk_score=row.risk_score,
        verdict=row.verdict,  # type: ignore[arg-type]
        classification=row.classification,  # type: ignore[arg-type]
        fraud_probability=row.fraud_probability,
        model_version=row.model_version,
        explanation=row.explanation,
        highlights=row.highlights or [],  # type: ignore[arg-type]
        rule_indicators=row.rule_indicators or [],  # type: ignore[arg-type]
        model_evidence=row.model_evidence or [],  # type: ignore[arg-type]
        is_demo=False,
    )


@router.get("/analytics", response_model=AnalyticsResponse, tags=["Analytics"])
def get_analytics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalyticsResponse:
    summary = _compute_summary(db, current_user.id)

    rows = db.scalars(
        select(ScanHistory)
        .where(ScanHistory.user_id == current_user.id)
        .order_by(desc(ScanHistory.created_at))
    ).all()

    cat_counter: Counter[str] = Counter()
    channel_counter: Counter[str] = Counter()
    today = datetime.now(timezone.utc).date()
    day_keys = [today - timedelta(days=i) for i in range(6, -1, -1)]
    trend_buckets: dict[str, dict[str, int]] = defaultdict(
        lambda: {"genuine": 0, "suspicious": 0, "high_risk": 0}
    )

    for r in rows:
        cat_counter[r.category] += 1
        channel_counter[r.channel] += 1
        r_date = r.created_at.astimezone(timezone.utc).date() if r.created_at.tzinfo else r.created_at.date()
        key = r_date.isoformat()
        if r.verdict in ("genuine", "suspicious", "high_risk"):
            trend_buckets[key][r.verdict] += 1

    trends = [
        TrendItem(
            period=d.strftime("%b %d"),
            genuine=trend_buckets[d.isoformat()]["genuine"],
            suspicious=trend_buckets[d.isoformat()]["suspicious"],
            high_risk=trend_buckets[d.isoformat()]["high_risk"],
        )
        for d in day_keys
    ]

    channel_order = ["SMS", "WhatsApp", "Email", "Other"]
    channel_breakdown = [
        {"channel": ch, "count": channel_counter[ch]}
        for ch in channel_order
        if channel_counter[ch] > 0
    ]

    return AnalyticsResponse(
        overview=summary,
        risk_distribution=[
            {"label": "Genuine", "count": summary.genuine_count, "color": "#10B981"},
            {"label": "Suspicious", "count": summary.suspicious_count, "color": "#F59E0B"},
            {"label": "High-Risk", "count": summary.high_risk_count, "color": "#EF4444"},
        ],
        scam_categories=[
            {"category": cat, "count": cnt}
            for cat, cnt in cat_counter.most_common(6)
        ],
        scanning_trends=trends,
        channel_breakdown=channel_breakdown,
        is_demo=False,
        demo_notice=LIVE_DATA_NOTICE,
    )


def _get_or_create_preferences(db: Session, user: User) -> UserPreferences:
    prefs = db.scalar(select(UserPreferences).where(UserPreferences.user_id == user.id))
    if prefs is None:
        prefs = UserPreferences(
            user_id=user.id,
            theme="obsidian",
            highlight_enabled=True,
            show_explanations=True,
        )
        db.add(prefs)
        db.commit()
        db.refresh(prefs)
    return prefs


@router.get("/settings", response_model=UserSettingsResponse, tags=["Settings"])
def get_settings_endpoint(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserSettingsResponse:
    prefs = _get_or_create_preferences(db, current_user)
    return UserSettingsResponse(
        user=serialize_user(current_user),
        preferences=UserPreferencesSchema(
            theme=prefs.theme,
            highlight_enabled=prefs.highlight_enabled,
            show_explanations=prefs.show_explanations,
        ),
    )


ALLOWED_THEMES = {"obsidian"}


@router.put("/settings", response_model=UserSettingsResponse, tags=["Settings"])
def update_settings_endpoint(
    payload: UpdateSettingsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserSettingsResponse:
    prefs = _get_or_create_preferences(db, current_user)

    if payload.full_name is not None:
        cleaned_name = payload.full_name.strip()
        if len(cleaned_name) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Full name must be at least 2 characters.",
            )
        current_user.full_name = cleaned_name
    if payload.theme is not None:
        theme = payload.theme.strip().lower()
        if theme not in ALLOWED_THEMES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported theme. Allowed themes: {', '.join(sorted(ALLOWED_THEMES))}.",
            )
        prefs.theme = theme
    if payload.highlight_enabled is not None:
        prefs.highlight_enabled = payload.highlight_enabled
    if payload.show_explanations is not None:
        prefs.show_explanations = payload.show_explanations

    try:
        db.commit()
        db.refresh(current_user)
        db.refresh(prefs)
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database error while saving preferences.",
        ) from exc

    return UserSettingsResponse(
        user=serialize_user(current_user),
        preferences=UserPreferencesSchema(
            theme=prefs.theme,
            highlight_enabled=prefs.highlight_enabled,
            show_explanations=prefs.show_explanations,
        ),
    )
