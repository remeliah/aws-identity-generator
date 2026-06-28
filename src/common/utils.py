"""Shared utility functions."""


def mask_email(email: str) -> str:
    """Mask email for display: test****@gmail.com style.

    Args:
        email: Email address to mask

    Returns:
        Masked email string
    """
    if "@" not in email:
        return email
    local, domain = email.split("@", 1)
    if len(local) <= 4:
        return local + "****@" + domain
    return local[:4] + "****@" + domain


def mask_password(pwd: str) -> str:
    """Mask password for display: show first 3 and last 2 chars.

    Args:
        pwd: Password to mask

    Returns:
        Masked password string
    """
    if len(pwd) > 8:
        return pwd[:3] + "***" + pwd[-2:]
    return "***"
