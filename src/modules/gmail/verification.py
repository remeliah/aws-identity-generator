"""Gmail verification code retrieval for AWS signup."""

import re
import time
from typing import Optional

from src.modules.gmail.auth import GmailAuth
from src.common.logger import info, ok, warn, error
from src.common.constants import (
    GMAIL_SENDER,
    GMAIL_SUBJECT_KEYWORDS,
    VERIFICATION_CODE_PATTERN,
)
from src.config.settings import (
    VERIFICATION_TIMEOUT,
    VERIFICATION_POLL_INTERVAL,
)


class GmailVerification:
    """Handles Gmail-based email verification for AWS signup."""

    def __init__(self, gmail_auth: Optional[GmailAuth] = None) -> None:
        """Initialize Gmail verification handler.

        Args:
            gmail_auth: GmailAuth instance (creates new one if not provided)
        """
        self.gmail = gmail_auth or GmailAuth()

    def get_verification_code(
        self, email: str, request_time_ms: int, timeout: float = VERIFICATION_TIMEOUT
    ) -> Optional[str]:
        """Poll Gmail API for 6-digit verification code.

        Searches for verification emails sent after request_time_ms and
        extracts the 6-digit code from the message body.

        Args:
            email: Email address to check
            request_time_ms: Request timestamp in milliseconds (filter emails after this)
            timeout: Maximum time to wait for code (seconds)

        Returns:
            6-digit verification code string, or None if timeout

        Raises:
            GmailError: If Gmail API access fails
        """
        info(f"[GMAIL] Polling for verification code to {email}")
        deadline = time.time() + timeout

        while time.time() < deadline:
            try:
                query = (
                    f"from:{GMAIL_SENDER} "
                    f"subject:({GMAIL_SUBJECT_KEYWORDS}) "
                    f"after:{request_time_ms // 1000}"
                )

                messages = self.gmail.search_messages(email, query=query, max_results=5)

                for msg in messages:
                    msg_time = int(msg.get("internalDate", 0))
                    if msg_time <= request_time_ms:
                        continue

                    payload = msg.get("payload", {})
                    headers = {
                        h["name"]: h["value"] for h in payload.get("headers", [])
                    }
                    to_header = headers.get("To", "")

                    if email.lower() not in to_header.lower():
                        continue

                    body = self.gmail.get_message_body(msg)

                    match = re.search(VERIFICATION_CODE_PATTERN, body)
                    if match:
                        code = match.group(1)
                        ok(f"[GMAIL] Found verification code: {code}")
                        return code

            except Exception as e:
                warn(f"[GMAIL] Error polling: {e}")

            time.sleep(VERIFICATION_POLL_INTERVAL)

        error("[GMAIL] Timeout waiting for verification code")
        return None
