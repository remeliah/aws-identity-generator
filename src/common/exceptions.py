"""Custom exception classes for AWS Identity Generator."""


class AWSIdentityError(Exception):
    """Base exception for AWS Identity Generator errors."""

    pass


class ProxyError(AWSIdentityError):
    """Proxy-related errors (validation, connection, authentication)."""

    pass


class GmailError(AWSIdentityError):
    """Gmail API errors (authentication, verification code retrieval)."""

    pass


class SignupError(AWSIdentityError):
    """AWS signup flow errors (navigation, element not found, timeout)."""

    pass


class RepositoryError(AWSIdentityError):
    """Data persistence errors (file I/O, JSON parsing)."""

    pass
