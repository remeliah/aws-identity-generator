"""Colored logging utilities."""

import sys
from typing import Any

# ANSI color codes
RESET = "\033[0m"
BOLD = "\033[1m"
RED = "\033[91m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
CYAN = "\033[96m"
WHITE = "\033[97m"


def info(msg: Any) -> None:
    """Log info message in cyan."""
    print(f"{CYAN}[INFO]{RESET} {msg}", file=sys.stderr, flush=True)


def ok(msg: Any) -> None:
    """Log success message in green."""
    print(f"{GREEN}[OK]{RESET} {msg}", file=sys.stderr, flush=True)


def warn(msg: Any) -> None:
    """Log warning message in yellow."""
    print(f"{YELLOW}[WARN]{RESET} {msg}", file=sys.stderr, flush=True)


def error(msg: Any) -> None:
    """Log error message in red."""
    print(f"{RED}[ERROR]{RESET} {msg}", file=sys.stderr, flush=True)
