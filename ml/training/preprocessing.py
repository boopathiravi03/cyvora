"""Text preprocessing utilities for CYVORA Sprint 2 ML pipeline.

Cleans messages while preserving fraud-relevant signals (URL schemes, risky TLDs,
shorteners, raw IP hosts, currency mentions, phone numbers, exclamation/urgency
emphasis, and Unicode/Tamil script characters).
"""

from __future__ import annotations

import ipaddress
import re
from urllib.parse import urlparse

RISKY_TLDS = {
    ".xyz", ".top", ".click", ".vip", ".info", ".buzz",
    ".gq", ".tk", ".ml", ".cf", ".loan", ".shop",
}
URL_SHORTENERS = {"bit.ly", "tinyurl.com", "t.co", "rb.gy", "is.gd", "cutt.ly", "shorturl.at"}

URL_RE = re.compile(r"https?://[^\s<>\"{}|\\^`\[\]]+[^\s<>\"{}|\\^`\[\].,;:!?)]", re.IGNORECASE)
MONEY_RE = re.compile(
    r"(?:rs\.?|inr|usd|gbp|eur|\$|₹|£|€)\s*[\d,]+(?:\.\d{1,2})?",
    re.IGNORECASE,
)
PHONE_RE = re.compile(r"(?:\+\d{1,3}[\s-]?)?\d[\d\s-]{6,13}\d")
EMAIL_RE = re.compile(r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b")
CODE_RE = re.compile(r"\b[A-Z]{2,4}-\d{3,6}\b")
MULTI_EXCL_RE = re.compile(r"!{2,}")
WHITESPACE_RE = re.compile(r"\s+")

# Words that represent semantic tokens emitted by clean_text (never shown verbatim as phrases)
SYNTHETIC_TOKENS = {
    "urlhttp": "URL",
    "urlhttps": "URL",
    "urlriskytld": "URL",
    "urlshortener": "URL",
    "urliphost": "URL",
    "moneyamt": "Money amount",
    "phonenum": "Phone number",
    "emailaddr": "Email address",
    "exclaimburst": "!",
    "allcapsword": "ALL CAPS",
}


def _describe_url(url: str) -> str:
    tokens: list[str] = []
    lower = url.lower()
    if lower.startswith("http://"):
        tokens.append("urlhttp")
    else:
        tokens.append("urlhttps")

    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if host in URL_SHORTENERS:
        tokens.append("urlshortener")

    if host:
        try:
            ipaddress.ip_address(host)
            tokens.append("urliphost")
        except ValueError:
            pass
        if "." in host:
            tld = f".{host.rsplit('.', 1)[-1]}"
            if tld in RISKY_TLDS:
                tokens.append("urlriskytld")

    # Keep readable words from host & path so TF-IDF learns deceptive terms like claim/verify/pay
    cleaned_parts = re.sub(r"[^a-zA-Z0-9\u0B80-\u0BFF]+", " ", f"{host} {parsed.path}")
    return f" {' '.join(tokens)} {cleaned_parts} "


def clean_text(text: str) -> str:
    """Clean a raw message for TF-IDF vectorization while preserving scam cues.

    Safely supports empty strings, very long strings, emojis, and Unicode/Tamil text.
    """
    if not text or not text.strip():
        return ""

    working = text.strip()

    # Preserve uppercase emphasis before lowercasing (e.g., URGENT, CONGRATULATIONS, WIN)
    caps_words = re.findall(r"\b[A-Z]{4,}\b", working)
    caps_hint = " allcapsword" if len(caps_words) >= 1 else ""
    excl_hint = " exclaimburst" if MULTI_EXCL_RE.search(working) else ""

    # Replace URLs with semantic indicator tokens + readable path/host words
    working = URL_RE.sub(lambda m: _describe_url(m.group(0)), working)
    # Keep original text around money/phone/code signals while adding normalized indicators
    working = MONEY_RE.sub(lambda m: f" {m.group(0)} moneyamt ", working)
    working = EMAIL_RE.sub(" emailaddr ", working)
    working = PHONE_RE.sub(" phonenum ", working)
    working = CODE_RE.sub(" refcode ", working)

    # Lowercase and normalize punctuation while keeping ASCII letters, digits, and Unicode scripts (incl. Tamil)
    working = working.lower()
    working = re.sub(r"[^\w\s\u0B80-\u0BFF]", " ", working)
    working = WHITESPACE_RE.sub(" ", f"{working}{caps_hint}{excl_hint}").strip()
    return working
