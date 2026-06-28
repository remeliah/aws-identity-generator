"""File path configuration."""

from pathlib import Path

# Project root (parent of src/)
PROJECT_ROOT = Path(__file__).parent.parent.parent

# Data directory
DATA_DIR = PROJECT_ROOT / "data"

# Data files
PROXY_FILE = DATA_DIR / "proxy.txt"
USED_PROXY_FILE = DATA_DIR / "used_proxy.txt"
EMAIL_LIST_FILE = DATA_DIR / "email_list.txt"
ACCOUNTS_FILE = DATA_DIR / "accounts.json"
GMAIL_TOKENS_FILE = DATA_DIR / "gmail_tokens.json"
CLIENT_SECRET_FILE = DATA_DIR / "client_secret.json"

# Logs directory
LOGS_DIR = PROJECT_ROOT / "logs"

# Scripts
AWS_IDENTITY_SCRIPT = PROJECT_ROOT / "scripts" / "worker.py"


def ensure_data_dir() -> None:
    """Ensure data directory exists."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def ensure_logs_dir() -> None:
    """Ensure logs directory exists."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
