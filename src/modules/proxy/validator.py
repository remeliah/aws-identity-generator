"""Proxy validation utilities."""

import base64
import socket
from typing import Tuple

from src.config.settings import PROXY_PROBE_TIMEOUT
from src.models.proxy import ProxyStatus


class ProxyValidator:
    """Validates proxy connectivity and authentication."""

    @staticmethod
    def probe(proxy: str, timeout: int = PROXY_PROBE_TIMEOUT) -> str:
        """Test proxy connectivity and authentication.

        Attempts to establish a CONNECT tunnel through the proxy to verify:
        1. Proxy is reachable
        2. Proxy accepts connections
        3. Authentication (if required) works

        Args:
            proxy: Proxy string in format "username:password@host:port" or "host:port"
            timeout: Connection timeout in seconds

        Returns:
            Status string: "ok", "auth-failed", "unreachable: <reason>", or "unknown: <reason>"
        """
        try:
            # Parse proxy format
            if "@" in proxy:
                auth, server = proxy.rsplit("@", 1)
                user, pw = auth.split(":", 1)
            else:
                server = proxy
                user = pw = ""

            host, port = server.rsplit(":", 1)

            # Attempt connection
            sock = socket.create_connection((host, int(port)), timeout=timeout)

            # Send CONNECT request
            token = base64.b64encode(f"{user}:{pw}".encode()).decode()
            request = (
                f"CONNECT api.ipify.org:443 HTTP/1.1\r\n"
                f"Host: api.ipify.org\r\n"
                f"Proxy-Authorization: Basic {token}\r\n\r\n"
            )
            sock.sendall(request.encode())

            # Read response
            response = sock.recv(64).decode(errors="ignore")
            sock.close()

            # Parse response status
            if "200" in response:
                return ProxyStatus.OK.value
            if "407" in response:
                return ProxyStatus.AUTH_FAILED.value

            return f"{ProxyStatus.UNKNOWN.value}: {response[:40]}"

        except Exception as e:
            return f"{ProxyStatus.UNREACHABLE.value}: {str(e)[:50]}"

    @staticmethod
    def parse_result(probe_result: str) -> Tuple[ProxyStatus, str]:
        """Parse probe result string into status enum and detail.

        Args:
            probe_result: Result string from probe()

        Returns:
            Tuple of (ProxyStatus, detail_message)
        """
        if probe_result == ProxyStatus.OK.value:
            return ProxyStatus.OK, ""
        if probe_result == ProxyStatus.AUTH_FAILED.value:
            return ProxyStatus.AUTH_FAILED, "Proxy authentication failed (407)"

        if probe_result.startswith(ProxyStatus.UNREACHABLE.value):
            detail = (
                probe_result.split(":", 1)[1].strip() if ":" in probe_result else ""
            )
            return ProxyStatus.UNREACHABLE, detail

        if probe_result.startswith(ProxyStatus.UNKNOWN.value):
            detail = (
                probe_result.split(":", 1)[1].strip() if ":" in probe_result else ""
            )
            return ProxyStatus.UNKNOWN, detail

        return ProxyStatus.UNKNOWN, probe_result
