"""Proxy data persistence repository."""

from pathlib import Path
from typing import List

from src.config.paths import PROXY_FILE, USED_PROXY_FILE, ensure_data_dir
from src.common.exceptions import RepositoryError


class ProxyRepository:
    """Handles proxy.txt and used_proxy.txt persistence operations."""

    def __init__(
        self, proxy_file: Path = PROXY_FILE, used_proxy_file: Path = USED_PROXY_FILE
    ) -> None:
        """Initialize proxy repository.

        Args:
            proxy_file: Path to proxy.txt (available proxies)
            used_proxy_file: Path to used_proxy.txt (consumed proxies)
        """
        self.proxy_file = proxy_file
        self.used_proxy_file = used_proxy_file
        ensure_data_dir()

    def load(self) -> List[str]:
        """Load available proxies from proxy.txt.

        Returns:
            List of proxy strings (one per line, stripped)

        Raises:
            RepositoryError: If proxy file doesn't exist or can't be read
        """
        if not self.proxy_file.exists():
            raise RepositoryError(f"{self.proxy_file} not found")

        try:
            text = self.proxy_file.read_text(encoding="utf-8")
            return [p.strip() for p in text.splitlines() if p.strip()]
        except OSError as e:
            raise RepositoryError(f"Failed to load proxies: {e}") from e

    def mark_used(self, proxy: str) -> None:
        """Mark a proxy as used (move from proxy.txt to used_proxy.txt).

        Atomically:
        1. Appends proxy to used_proxy.txt
        2. Removes proxy from proxy.txt

        Args:
            proxy: Proxy string to mark as used
        """
        try:
            # Append to used_proxy.txt
            with self.used_proxy_file.open("a", encoding="utf-8") as f:
                f.write(proxy + "\n")

            # Remove from proxy.txt
            lines = self.proxy_file.read_text(encoding="utf-8").splitlines()
            remaining = [line for line in lines if line.strip() != proxy]

            # Write back with newline at end if non-empty
            content = "\n".join(remaining) + ("\n" if remaining else "")
            self.proxy_file.write_text(content, encoding="utf-8")

        except OSError as e:
            raise RepositoryError(f"Failed to mark proxy as used: {e}") from e

    def count_available(self) -> int:
        """Count number of available proxies.

        Returns:
            Number of proxies in proxy.txt
        """
        if not self.proxy_file.exists():
            return 0
        return len(self.load())

    def count_used(self) -> int:
        """Count number of used proxies.

        Returns:
            Number of proxies in used_proxy.txt
        """
        if not self.used_proxy_file.exists():
            return 0

        try:
            text = self.used_proxy_file.read_text(encoding="utf-8")
            return len([line for line in text.splitlines() if line.strip()])
        except OSError:
            return 0
