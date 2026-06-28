"""Email list persistence repository."""

from pathlib import Path
from typing import List

from src.config.paths import EMAIL_LIST_FILE, ensure_data_dir
from src.common.exceptions import RepositoryError


class EmailRepository:
    """Handles email_list.txt persistence operations."""

    def __init__(self, email_file: Path = EMAIL_LIST_FILE) -> None:
        """Initialize email repository.

        Args:
            email_file: Path to email_list.txt
        """
        self.email_file = email_file
        ensure_data_dir()

    def load(self) -> List[str]:
        """Load email list from email_list.txt.

        Returns:
            List of email addresses (one per line, stripped)

        Raises:
            RepositoryError: If email list file doesn't exist or can't be read
        """
        if not self.email_file.exists():
            raise RepositoryError(
                f"{self.email_file} not found. "
                f"Run: python scripts/generate_email_list.py <base_user> -o {self.email_file}"
            )

        try:
            text = self.email_file.read_text(encoding="utf-8")
            emails = [e.strip() for e in text.splitlines() if e.strip()]

            if not emails:
                raise RepositoryError(f"{self.email_file} is empty")

            return emails

        except OSError as e:
            raise RepositoryError(f"Failed to load email list: {e}") from e

    def count(self) -> int:
        """Count number of emails in list.

        Returns:
            Number of emails in email_list.txt
        """
        if not self.email_file.exists():
            return 0

        try:
            return len(self.load())
        except RepositoryError:
            return 0
