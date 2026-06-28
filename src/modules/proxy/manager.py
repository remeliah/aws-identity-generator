"""Proxy format conversion and management utilities."""

from typing import Optional

from src.models.proxy import ProxyDict


class ProxyManager:
    """Manages proxy format conversion and configuration."""

    @staticmethod
    def format_url(proxy: str) -> str:
        """Convert proxy string to standardized URL format.

        Supports multiple input formats:
        - "username:password@host:port" → "username:password@host:port"
        - "host:port:username:password" → "username:password@host:port"
        - "http://username:password@host:port" → "username:password@host:port"
        - "host:port" → "host:port"

        Args:
            proxy: Proxy string in any supported format

        Returns:
            Standardized proxy URL string (without protocol prefix)
        """
        proxy = proxy.strip()

        # Remove protocol prefix if present
        if "://" in proxy:
            proxy = proxy.split("://", 1)[1]

        # Already in correct format (user:pass@host:port)
        if "@" in proxy:
            return proxy

        # Try to parse host:port:user:pass format
        parts = proxy.split(":")
        if len(parts) == 4:
            host, port, user, pw = parts
            return f"{user}:{pw}@{host}:{port}"

        # Just host:port (no auth)
        return proxy

    @staticmethod
    def to_playwright_dict(proxy: str) -> Optional[ProxyDict]:
        """Convert proxy string to Playwright proxy dict format.

        Args:
            proxy: Proxy string (any supported format)

        Returns:
            Playwright proxy dict with server, username, password
            Returns None if proxy string is invalid
        """
        proxy_url = ProxyManager.format_url(proxy)

        try:
            if "@" in proxy_url:
                auth, server = proxy_url.rsplit("@", 1)
                username, password = auth.split(":", 1)
                return ProxyDict(
                    server=f"http://{server}",
                    username=username,
                    password=password,
                )
            else:
                # No authentication
                return ProxyDict(server=f"http://{proxy_url}")

        except ValueError:
            # Invalid format
            return None

    @staticmethod
    def parse_proxy(proxy: str) -> tuple[str, int, Optional[str], Optional[str]]:
        """Parse proxy string into components.

        Args:
            proxy: Proxy string in any supported format

        Returns:
            Tuple of (host, port, username, password)
            username and password are None if not present

        Raises:
            ValueError: If proxy format is invalid
        """
        proxy_url = ProxyManager.format_url(proxy)

        try:
            if "@" in proxy_url:
                auth, server = proxy_url.rsplit("@", 1)
                username, password = auth.split(":", 1)
            else:
                server = proxy_url
                username = password = None

            host, port_str = server.rsplit(":", 1)
            port = int(port_str)

            return host, port, username, password

        except (ValueError, AttributeError) as e:
            raise ValueError(f"Invalid proxy format: {proxy}") from e
