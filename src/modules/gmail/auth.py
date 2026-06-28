"""Gmail OAuth token management and API operations."""

import base64
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.config.paths import GMAIL_TOKENS_FILE, CLIENT_SECRET_FILE, ensure_data_dir
from src.common.exceptions import GmailError


DEFAULT_EMAIL = "yourname@gmail.com"


class GmailAuth:
    """Manages Gmail OAuth tokens for multiple accounts."""

    def __init__(
        self,
        token_file: Path = GMAIL_TOKENS_FILE,
        client_secret_file: Path = CLIENT_SECRET_FILE,
    ) -> None:
        """Initialize Gmail auth manager.

        Args:
            token_file: Path to gmail_tokens.json
            client_secret_file: Path to client_secret.json
        """
        self.token_file = token_file
        self.client_secret_file = client_secret_file
        ensure_data_dir()

    def _load_default_client(self) -> Dict[str, str]:
        """Load default OAuth client credentials from client_secret.json."""
        if self.client_secret_file.exists():
            try:
                data = json.loads(self.client_secret_file.read_text(encoding="utf-8"))
                installed = data["installed"]
                return {
                    "client_id": installed["client_id"],
                    "client_secret": installed["client_secret"],
                }
            except (json.JSONDecodeError, KeyError):
                pass

        return {
            "client_id": "YOUR_CLIENT_ID",
            "client_secret": "YOUR_CLIENT_SECRET",
        }

    def load_tokens(self) -> Dict[str, Any]:
        """Load all account tokens from gmail_tokens.json."""
        if not self.token_file.exists():
            return {"default_client": self._load_default_client(), "accounts": {}}

        try:
            data = json.loads(self.token_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise GmailError(f"Failed to parse gmail_tokens.json: {e}") from e

        if "accounts" not in data:
            legacy = dict(data)
            accounts: Dict[str, Any] = {}
            if "refresh_token" in legacy:
                default_client = self._load_default_client()
                legacy.setdefault("client_id", default_client["client_id"])
                legacy.setdefault("client_secret", default_client["client_secret"])
                accounts[DEFAULT_EMAIL] = legacy
            data = {"default_client": self._load_default_client(), "accounts": accounts}

        if "default_client" not in data:
            data["default_client"] = self._load_default_client()

        return data

    def save_tokens(self, data: Dict[str, Any]) -> None:
        """Save account tokens to gmail_tokens.json (atomic write)."""
        try:
            tmp = self.token_file.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
            tmp.replace(self.token_file)
        except OSError as e:
            raise GmailError(f"Failed to save tokens: {e}") from e

    def _get_account(self, data: Dict[str, Any], email: str) -> Dict[str, Any]:
        return data["accounts"].setdefault(email, {})

    def _get_client_credentials(
        self, data: Dict[str, Any], email: str
    ) -> tuple[str, str]:
        """Get OAuth client credentials for an account."""
        acc = self._get_account(data, email)
        client_id = acc.get("client_id") or data["default_client"]["client_id"]
        client_secret = (
            acc.get("client_secret") or data["default_client"]["client_secret"]
        )
        return client_id, client_secret

    def normalize_gmail(self, email: str) -> str:
        """Normalize Gmail address (remove dots, plus-aliases).

        Gmail treats dot-variants and plus-aliases as the same inbox:
        - user.name@gmail.com == username@gmail.com
        - user+label@gmail.com == user@gmail.com

        Args:
            email: Email address to normalize

        Returns:
            Normalized email address
        """
        try:
            local, domain = email.rsplit("@", 1)
        except ValueError:
            return email

        if domain.lower() in ("gmail.com", "googlemail.com"):
            local = local.replace(".", "")
            if "+" in local:
                local = local.split("+", 1)[0]

        return f"{local}@{domain}"

    def refresh_access_token(
        self, email: str, data: Optional[Dict[str, Any]] = None
    ) -> str:
        """Refresh OAuth access token using refresh token.

        Args:
            email: Account email
            data: Optional token data (loads from file if not provided)

        Returns:
            New access token

        Raises:
            GmailError: If refresh token not found or refresh fails
        """
        if data is None:
            data = self.load_tokens()

        acc = self._get_account(data, email)
        refresh_token = acc.get("refresh_token")

        if not refresh_token:
            raise GmailError(f"No refresh_token for {email}. Run OAuth setup first.")

        client_id, client_secret = self._get_client_credentials(data, email)

        body = urllib.parse.urlencode(
            {
                "client_id": client_id,
                "client_secret": client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            }
        ).encode()

        request = urllib.request.Request(
            "https://oauth2.googleapis.com/token",
            data=body,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )

        try:
            response = urllib.request.urlopen(request)
            resp_data = json.loads(response.read())
        except (urllib.error.URLError, json.JSONDecodeError) as e:
            raise GmailError(f"Failed to refresh token: {e}") from e

        acc["access_token"] = resp_data["access_token"]
        acc["expires_at"] = int(time.time()) + resp_data.get("expires_in", 3600)
        acc["token_type"] = resp_data.get("token_type", "Bearer")

        self.save_tokens(data)
        return acc["access_token"]

    def get_access_token(self, email: str) -> str:
        """Get valid access token for an account (refreshes if expired).

        Args:
            email: Account email

        Returns:
            Valid access token

        Raises:
            GmailError: If no token found or refresh fails
        """
        data = self.load_tokens()
        email = self.normalize_gmail(email)
        acc = self._get_account(data, email)

        # Check if existing token is still valid (with 60s buffer)
        if acc.get("access_token") and acc.get("expires_at", 0) > time.time() + 60:
            return acc["access_token"]

        # Refresh token
        if acc.get("refresh_token"):
            return self.refresh_access_token(email, data)

        raise GmailError(f"No token for {email}. Run OAuth setup first.")

    def get_auth_header(self, email: str) -> Dict[str, str]:
        """Get authorization header for Gmail API requests.

        Args:
            email: Account email

        Returns:
            Dict with Authorization header
        """
        return {"Authorization": f"Bearer {self.get_access_token(email)}"}

    def exchange_code(
        self,
        email: str,
        code: str,
        redirect_uri: str = "http://localhost:8085/callback",
    ) -> Dict[str, Any]:
        """Exchange OAuth authorization code for tokens.

        Args:
            email: Account email
            code: Authorization code from OAuth callback
            redirect_uri: OAuth redirect URI

        Returns:
            Account token data

        Raises:
            GmailError: If code exchange fails
        """
        data = self.load_tokens()
        client_id, client_secret = self._get_client_credentials(data, email)

        body = urllib.parse.urlencode(
            {
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            }
        ).encode()

        request = urllib.request.Request(
            "https://oauth2.googleapis.com/token",
            data=body,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )

        try:
            response = urllib.request.urlopen(request)
            resp_data = json.loads(response.read())
        except (urllib.error.URLError, json.JSONDecodeError) as e:
            raise GmailError(f"Failed to exchange code: {e}") from e

        acc = self._get_account(data, email)
        acc.update(resp_data)
        acc["client_id"] = client_id
        acc["client_secret"] = client_secret
        acc["expires_at"] = int(time.time()) + resp_data.get("expires_in", 3600)

        self.save_tokens(data)
        return acc

    def list_accounts(self) -> List[str]:
        """List all authorized account emails."""
        return list(self.load_tokens().get("accounts", {}).keys())

    def store_token(self, email: str, token_dict: Dict[str, Any]) -> None:
        """Store token data for an account.

        Args:
            email: Account email
            token_dict: Token data to store
        """
        data = self.load_tokens()
        acc = self._get_account(data, email)
        acc.update(token_dict)

        # Set client credentials if not present
        default_client = data["default_client"]
        acc["client_id"] = acc.get("client_id") or default_client["client_id"]
        acc["client_secret"] = (
            acc.get("client_secret") or default_client["client_secret"]
        )

        # Calculate expires_at if not present
        if "expires_in" in acc and "expires_at" not in acc:
            acc["expires_at"] = int(time.time()) + acc["expires_in"]

        self.save_tokens(data)

    def search_messages(
        self, email: str, query: str = "", max_results: int = 10
    ) -> List[Dict[str, Any]]:
        """Search Gmail messages using Gmail API.

        Args:
            email: Account email
            query: Gmail search query
            max_results: Maximum number of messages to return

        Returns:
            List of message objects (with full payload)
        """
        email = self.normalize_gmail(email)
        token = self.get_access_token(email)

        url = (
            f"https://gmail.googleapis.com/gmail/v1/users/me/messages"
            f"?q={urllib.parse.quote(query)}&maxResults={max_results}"
        )
        request = urllib.request.Request(
            url, headers={"Authorization": f"Bearer {token}"}
        )

        try:
            response = urllib.request.urlopen(request)
            resp_data = json.loads(response.read())
            message_ids = resp_data.get("messages", [])

            messages = []
            for msg_meta in message_ids:
                msg_id = msg_meta["id"]
                msg_url = f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{msg_id}?format=full"
                msg_request = urllib.request.Request(
                    msg_url, headers={"Authorization": f"Bearer {token}"}
                )
                msg_data = json.loads(urllib.request.urlopen(msg_request).read())
                messages.append(msg_data)

            return messages

        except (urllib.error.URLError, json.JSONDecodeError):
            return []

    def get_message_body(self, message: Dict[str, Any]) -> str:
        """Extract plain text or HTML body from Gmail message.

        Args:
            message: Gmail message object

        Returns:
            Decoded message body text
        """
        payload = message.get("payload", {})

        def decode_part(part: Dict[str, Any]) -> str:
            """Decode base64url-encoded message part."""
            body = part.get("body", {})
            data = body.get("data", "")
            if data:
                try:
                    return base64.urlsafe_b64decode(data).decode(
                        "utf-8", errors="ignore"
                    )
                except Exception:
                    return ""
            return ""

        def extract_body(payload: Dict[str, Any]) -> str:
            """Recursively extract body from payload."""
            mime_type = payload.get("mimeType", "")

            if mime_type.startswith("text/"):
                return decode_part(payload)

            if mime_type.startswith("multipart/"):
                parts = payload.get("parts", [])
                for part in parts:
                    body = extract_body(part)
                    if body:
                        return body

            return ""

        return extract_body(payload)
