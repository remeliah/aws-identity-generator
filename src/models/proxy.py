"""Proxy data models."""

from typing import TypedDict, Optional
from enum import Enum


class ProxyFormat(Enum):
    """Supported proxy format types."""

    USER_PASS_AT_HOST_PORT = "username:password@host:port"
    HOST_PORT_USER_PASS = "host:port:username:password"


class ProxyDict(TypedDict, total=False):
    """Proxy configuration for Playwright."""

    server: str  # "http://host:port"
    username: Optional[str]
    password: Optional[str]


class ProxyStatus(Enum):
    """Proxy validation status."""

    OK = "ok"
    AUTH_FAILED = "auth-failed"
    UNREACHABLE = "unreachable"
    UNKNOWN = "unknown"
