"""Worker state models for TUI tracking."""

from typing import TypedDict


class WorkerState(TypedDict, total=False):
    """Worker execution state for TUI display."""

    status: str  # "IDLE", "RUNNING", "SUCCESS", "FAILED", "BURNT"
    email: str
    detail: str  # Current step or error detail
    elapsed: float  # Elapsed time in seconds
    start: float  # Start timestamp
