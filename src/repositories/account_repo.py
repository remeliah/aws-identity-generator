"""Account data persistence repository."""

import json
import time
from pathlib import Path
from typing import Dict, Optional

from src.config.paths import ACCOUNTS_FILE, ensure_data_dir
from src.models.account import AccountDict
from src.common.exceptions import RepositoryError


class AccountRepository:
    """Handles accounts.json persistence operations."""

    def __init__(self, accounts_file: Path = ACCOUNTS_FILE) -> None:
        """Initialize account repository.

        Args:
            accounts_file: Path to accounts.json file
        """
        self.accounts_file = accounts_file
        ensure_data_dir()

    def load(self) -> Dict[str, AccountDict]:
        """Load all accounts from accounts.json.

        Returns:
            Dictionary mapping email to account data
        """
        if not self.accounts_file.exists():
            return {}

        try:
            with self.accounts_file.open("r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            raise RepositoryError(f"Failed to load accounts: {e}") from e

    def save(self, email: str, status: str, **extra: str) -> None:
        """Save or update an account record.

        Uses atomic write (tmp file + replace) for safety.

        Args:
            email: Account email
            status: Account status (success, failed, locked, etc.)
            **extra: Additional fields (password, name, error, timestamp)
        """
        try:
            db = self.load()
            entry = db.get(email, {})
            entry["email"] = email
            entry["status"] = status
            entry.update(extra)
            entry["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

            db[email] = entry

            # Atomic write using tmp file
            tmp_file = self.accounts_file.with_suffix(".json.tmp")
            with tmp_file.open("w", encoding="utf-8") as f:
                json.dump(db, f, indent=2)
            tmp_file.replace(self.accounts_file)

        except (OSError, json.JSONDecodeError) as e:
            raise RepositoryError(f"Failed to save account {email}: {e}") from e

    def is_done(self, email: str) -> bool:
        """Check if account should be skipped.

        An account is "done" if:
        - Status is "success" AND has password
        - Status is "locked" or "failed"

        Args:
            email: Account email to check

        Returns:
            True if account should be skipped, False otherwise
        """
        db = self.load()
        entry = db.get(email)

        if not entry:
            return False

        status = entry.get("status")

        # Success with password = done
        if status == "success" and entry.get("password"):
            return True

        # Locked or failed = done
        if status in ("locked", "failed"):
            return True

        return False

    def get(self, email: str) -> Optional[AccountDict]:
        """Get account by email.

        Args:
            email: Account email

        Returns:
            Account data or None if not found
        """
        db = self.load()
        return db.get(email)
