"""Account data models."""

from typing import TypedDict, Optional


class AccountDict(TypedDict, total=False):
    """Account information stored in accounts.json."""

    email: str
    status: str  # "success", "failed", "locked", "rate-limited", etc.
    password: Optional[str]
    name: Optional[str]
    error: Optional[str]
    timestamp: Optional[int]
    updated_at: str  # ISO 8601 format


class SignupResult(TypedDict, total=False):
    """Result returned from AWS signup automation."""

    status: str  # "success" or "failed"
    email: str
    password: Optional[str]
    name: Optional[str]
    error: Optional[str]
    timestamp: Optional[int]
