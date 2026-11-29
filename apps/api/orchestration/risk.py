"""Risk classification for task routing."""

from enum import Enum


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


# Keywords that indicate higher risk levels
HIGH_RISK_KEYWORDS = [
    "auth", "authentication", "authorization", "login", "password",
    "payment", "pay", "billing", "invoice", "checkout",
    "secret", "api_key", "apikey", "private_key", "credential",
    "token", "jwt", "oauth", "sso",
    "migration", "drop table", "delete", "truncate",
    "deploy", "production", "prod",
    "security", "encrypt", "decrypt", "hash",
]

MEDIUM_RISK_KEYWORDS = [
    "api", "endpoint", "route", "controller",
    "database", "db", "sql", "query", "schema",
    "business logic", "feature", "module", "service",
    "middleware", "webhook", "integration",
]


def classify_risk(description: str, title: str = "") -> RiskLevel:
    """Classify a task's risk level based on its description and title.

    Args:
        description: Task description.
        title: Task title (optional).

    Returns:
        RiskLevel: LOW, MEDIUM, or HIGH.
    """
    text = f"{title} {description}".lower()

    # Check for high-risk keywords first
    for keyword in HIGH_RISK_KEYWORDS:
        if keyword in text:
            return RiskLevel.HIGH

    # Check for medium-risk keywords
    for keyword in MEDIUM_RISK_KEYWORDS:
        if keyword in text:
            return RiskLevel.MEDIUM

    return RiskLevel.LOW


def requires_muse_review(risk_level: RiskLevel, verification_passed: bool) -> bool:
    """Determine if Muse review is required based on risk and verification.

    Args:
        risk_level: The task's risk level.
        verification_passed: Whether automated verification passed.

    Returns:
        True if Muse review is required.
    """
    if risk_level == RiskLevel.HIGH:
        return True
    if risk_level == RiskLevel.MEDIUM and not verification_passed:
        return True
    return False
