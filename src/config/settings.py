"""Application settings and constants."""

# Timeouts
STUCK_TIMEOUT: int = 30  # seconds - kill process if no output
MAX_TOTAL_TIMEOUT: int = 300  # seconds - maximum time per account

# Browser settings
BROWSER_WIDTH: int = 1920
BROWSER_HEIGHT: int = 1080
BROWSER_USER_AGENT: str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
BROWSER_LOCALE: str = "en-US"
BROWSER_TIMEZONE: str = "America/New_York"

# Element wait timeouts (Playwright)
ELEMENT_WAIT_TIMEOUT: float = 30.0  # seconds - generous for proxy use
URL_WAIT_TIMEOUT: float = 30.0  # seconds
NAVIGATION_TIMEOUT: int = 60000  # milliseconds
SHORT_NAVIGATION_TIMEOUT: int = 30000  # milliseconds
LONG_NAVIGATION_TIMEOUT: int = 60000  # milliseconds

# Gmail verification
VERIFICATION_TIMEOUT: float = 120.0  # seconds - wait for OTP email
VERIFICATION_POLL_INTERVAL: float = 5.0  # seconds - check Gmail API every 5s

# Password generation
PASSWORD_MIN_LENGTH: int = 8
PASSWORD_MAX_LENGTH: int = 12
PASSWORD_SPECIAL_CHARS: str = "!@#$%^&*"

# Proxy validation
PROXY_PROBE_TIMEOUT: int = 5  # seconds

# Subprocess communication
RESULT_MARKER: str = "__RESULT__"  # Marker in subprocess stdout

# Process poll interval
PROCESS_POLL_INTERVAL: float = 0.5  # seconds
