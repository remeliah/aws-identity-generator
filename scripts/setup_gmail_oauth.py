"""Gmail OAuth setup script.

Usage:
    python scripts/setup_gmail_oauth.py user@gmail.com
    python scripts/setup_gmail_oauth.py u.ser@gmail.com

Opens browser for Google authorization, receives callback on localhost:8085,
and saves refresh token to data/gmail_tokens.json.
"""

import sys
import http.server
import webbrowser
from pathlib import Path
from urllib.parse import urlparse, parse_qs

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.modules.gmail.auth import GmailAuth

REDIRECT_URI = "http://localhost:8085/callback"
PORT = 8085


class OAuthCallbackHandler(http.server.BaseHTTPRequestHandler):
    """Handle OAuth callback and extract authorization code."""

    code = None

    def do_GET(self):
        """Handle GET request from OAuth redirect."""
        query = parse_qs(urlparse(self.path).query)

        if "code" in query:
            OAuthCallbackHandler.code = query["code"][0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(
                b"<h1>Authorization successful!</h1><p>You can close this window.</p>"
            )
        elif "error" in query:
            self.send_response(400)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(
                f"<h1>Authorization failed: {query['error'][0]}</h1>".encode()
            )
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        """Suppress default logging."""
        pass


def get_authorization_url(auth: GmailAuth, email: str) -> str:
    """Generate Google OAuth authorization URL."""
    data = auth._load_default_client()
    client_id = data["client_id"]

    params = {
        "client_id": client_id,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": "https://www.googleapis.com/auth/gmail.readonly",
        "access_type": "offline",
        "prompt": "consent",
    }

    from urllib.parse import urlencode

    url = f"https://accounts.google.com/o/oauth2/auth?{urlencode(params)}"
    return url


def setup_account(email: str) -> bool:
    """Set up Gmail OAuth for a single account."""
    auth = GmailAuth()

    data = auth.load_tokens()
    if data["default_client"]["client_id"] == "YOUR_CLIENT_ID":
        print("Error: client_secret.json not found or invalid.")
        print("Place client_secret.json in data/ directory.")
        print("See README.md for Google Cloud Console setup instructions.")
        return False

    existing = auth.list_accounts()
    if email in existing:
        print(f"Account {email} already authorized.")
        choice = input("Re-authorize? (y/N): ").strip().lower()
        if choice != "y":
            return True

    url = get_authorization_url(auth, email)

    print(f"Setting up OAuth for: {email}")
    print("Opening browser for authorization...")

    try:
        webbrowser.open(url)
    except Exception:
        print("\nCould not open browser. Visit this URL manually:")
        print(f"\n{url}\n")

    server = http.server.HTTPServer(("localhost", PORT), OAuthCallbackHandler)
    print(f"Waiting for callback on http://localhost:{PORT}...")

    try:
        while OAuthCallbackHandler.code is None:
            server.handle_request()
    finally:
        server.server_close()

    if OAuthCallbackHandler.code is None:
        print("Error: No authorization code received.")
        return False

    print("Authorization code received. Exchanging for tokens...")

    try:
        auth.exchange_code(email, OAuthCallbackHandler.code)
    except Exception as e:
        print(f"Error exchanging code: {e}")
        return False

    print(f"Success! Token saved for {email}")

    accounts = auth.list_accounts()
    print(f"Total authorized accounts: {len(accounts)}")
    for acc in accounts:
        print(f"  - {acc}")

    return True


def main():
    """Main entry point."""
    if len(sys.argv) < 2:
        print("Usage: python scripts/setup_gmail_oauth.py <email@gmail.com>")
        print("Example: python scripts/setup_gmail_oauth.py user@gmail.com")
        print("Example: python scripts/setup_gmail_oauth.py u.ser@gmail.com")
        sys.exit(1)

    email = sys.argv[1].strip()

    if "@" not in email or not email.lower().endswith("@gmail.com"):
        print(f"Error: {email} is not a valid Gmail address.")
        sys.exit(1)

    success = setup_account(email)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
