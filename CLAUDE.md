# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

AWS Identity Center Generator: automated account registration for AWS IAM Identity Center using Playwright browser automation, Gmail OAuth email verification, proxy rotation, and multi-threaded execution with real-time TUI dashboard.

**Platform:** Developed and tested on Windows 11. Cross-platform compatible.

## Architecture

**Refactored layered architecture:**
- **Entry points:** `entrypoint.py` (main) and `worker.py` (subprocess entry)
- **Layers:** UI → App (`src/app/main.py`) → Services (`src/services/`) → Modules (`src/modules/`) → Repositories (`src/repositories/`)
- **Data:** All data files in `data/` directory (accounts.json, proxy.txt, email_list.txt, gmail_tokens.json, client_secret.json)
- **Configuration:** `src/config/` (paths.py, settings.py)
- **Models:** TypedDict data structures in `src/models/` (account.py, proxy.py, worker.py)

**Multi-process orchestration pattern** (thread-safety workaround):
- `entrypoint.py` → `src/app/main.py` → `Orchestrator` spawns subprocess instances of `worker.py` (Playwright not thread-safe)
- Main thread: `Orchestrator` manages thread pool, proxy/email claiming (thread-safe locks in repositories), TUI updates, result collection
- Subprocesses: `worker.py` → `src/modules/aws/signup.py:run_signup()` communicates via stdout
- Results persisted via `AccountRepository` to `data/accounts.json`

**Gmail OAuth multi-account system:**
- `src/modules/gmail/auth.py:GmailAuth` manages refresh tokens in `data/gmail_tokens.json`
- Dot-variant emails (e.g., `user@gmail.com`, `u.ser@gmail.com`) route to same inbox but register as separate AWS accounts
- Email verification: `src/modules/gmail/verification.py:GmailVerification` polls Gmail API for 6-digit OTP code

**Proxy rotation:**
- `ProxyRepository` (`src/repositories/proxy_repo.py`) manages proxy pool from `data/proxy.txt`
- Thread-safe claiming, moves used proxies to `data/used_proxy.txt`
- `ProxyManager` (`src/modules/proxy/manager.py`) handles format conversion for Playwright
- Format: `username:password@host:port` or `host:port:username:password` → dict `{server, username, password}`

## Development Commands

```bash
# Setup
pip install -r requirements.txt -r requirements-dev.txt
pre-commit install
playwright install chromium

# Development workflow
ruff check .           # Run Ruff linter checks
ruff format .          # Run Ruff formatter
ruff check . --fix     # Run Ruff with automatic fixes
pytest                 # Run pytest tests
pre-commit run --all-files  # Run pre-commit across entire repository

# Generate email list (if scripts/generate_email_list.py exists)
# IMPORTANT: username only, no @gmail.com
python scripts/generate_email_list.py <base_gmail_user> -o data/email_list.txt

# Gmail OAuth setup (use GmailAuth class directly or see README.md for OAuth flow)
# Tokens stored in data/gmail_tokens.json

# Run automation (use python3.13 on this system)
python3.13 entrypoint.py <target_count>                # Single thread, visible browser
python3.13 entrypoint.py 100 --headless -t 5           # 5 threads, headless
python3.13 entrypoint.py 50 -t 3                       # 3 threads, visible browsers
python3.13 entrypoint.py 400 --headless -t 10 -c       # Censored output (mask emails/passwords in TUI)
python3.13 entrypoint.py 10 --self                     # Self mode (no proxy, use own IP)

# Debug single account (subprocess entry point)
python3.13 scripts/worker.py --email test@gmail.com --proxy user:pass@host:port
python3.13 scripts/worker.py --email test@gmail.com --headless  # Without proxy
```

## Critical Technical Patterns

### Bot Detection Bypass (Manual Stealth Configuration)

AWS CloudScape UI has anti-bot detection. Bypassed using manual stealth config in `worker.py`:

**Browser launch args:**
```python
"args": [
    "--disable-blink-features=AutomationControlled",
    "--disable-features=IsolateOrigins,site-per-process",
]
```

**Context settings:**
```python
viewport={"width": 1920, "height": 1080},
user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
locale="en-US",
timezone_id="America/New_York",
has_touch=False,
device_scale_factor=1.0,
extra_http_headers={
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "sec-ch-ua": '"Not/A)Brand";v="8", "Chromium";v="126", "Google Chrome";v="126"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"Windows"',
    "Upgrade-Insecure-Requests": "1",
},
```

**Init script (enhanced stealth):**
```python
context.add_init_script("""
    Object.defineProperty(navigator, 'webdriver', {
        get: () => undefined
    });

    window.chrome = {
        runtime: {},
        loadTimes: function() {},
        csi: function() {},
        app: {}
    };

    const originalQuery = window.navigator.permissions.query;
    window.navigator.permissions.query = (parameters) => (
        parameters.name === 'notifications' ?
            Promise.resolve({ state: Notification.permission }) :
            originalQuery(parameters)
    );

    Object.defineProperty(navigator, 'plugins', {
        get: () => [1, 2, 3, 4, 5]
    });

    Object.defineProperty(navigator, 'languages', {
        get: () => ['en-US', 'en']
    });

    Object.defineProperty(navigator, 'platform', {
        get: () => 'Win32'
    });

    Object.defineProperty(navigator, 'maxTouchPoints', {
        get: () => 0
    });

    Object.defineProperty(navigator, 'vendor', {
        get: () => 'Google Inc.'
    });

    Object.defineProperty(screen, 'colorDepth', {
        get: () => 24
    });

    Object.defineProperty(screen, 'pixelDepth', {
        get: () => 24
    });
""")
```

Without stealth: AWS shows "ERR-837 - Sorry, there was an error processing your request" at name input step.

### AWS Identity Center Flow

**Start URL**: `https://view.awsapps.com/start/#/` → redirects to `us-east-1.signin.aws/platform/d-9067642ac7/login?workflowStateHandle=<dynamic>`

**Email input page**: 
- Selector: `input[type="email"][aria-labelledby*="formField"]`
- Continue button: `button[data-testid="test-primary-button"][type="submit"]`

**Name input page** (`profile.aws.amazon.com`):
- Selector: `input[type="text"][aria-labelledby*="formField"]`
- Continue button: `button[data-testid="signup-next-button"][type="submit"]`

**Verification page**:
- Selector: `input[placeholder="6-digit"]`
- Continue button: `button[data-testid="email-verification-verify-button"][type="submit"]`

**Password creation page**:
- Password selectors: `input[type="password"][aria-labelledby*="formField"]` (2 fields)
- Continue button: `button[type="submit"]:has-text("Continue")`

**Success indicator**: URL contains `workflowResultHandle`

### Playwright Automation Gotchas

**Dynamic selectors**: AWS uses CloudScape/AWSUI design system with:
- Dynamic class names (hashed suffixes change between builds)
- Stable `data-testid` attributes (preferred for key elements)
- `aria-labelledby` patterns (reliable across builds)
- Form field IDs with timestamps (unstable)

**Gmail search query:** `from:signin.aws subject:(verify OR verification OR code) after:{timestamp}`
- Sender: `no-reply@signin.aws`
- Subject: "Verify your AWS Builder ID email address"
- Code format: 6 digits
- Extraction: `\b(\d{6})\b` regex on email body

### Element Wait Timeouts

All element waits use 30-second timeout (generous for proxy use):
- Name input: `_wait_for(page, name_selector, timeout=30)`
- Verification input: `_wait_for(page, verification_selector, timeout=30)`
- Password inputs: `_wait_for(page, password_selector, timeout=30)`

Navigation waits use 45-60 seconds for multiple redirects:
- Email → profile redirect: 30s
- OTP → password redirect: 45s
- Password → profile redirect: 60s

**Success detection:** Final URL is `https://profile.aws.amazon.com/#/profile/details` (NOT `workflowResultHandle`).

**Wait strategy**: Use explicit waits for navigation (`_wait_for_url`) and element visibility (`_wait_for`). AWS UI loads progressively.

**Proxy format**: Must pass as `{server: "host:port", username: "...", password: "..."}` dict to Playwright browser context, NOT as URL string.

### Subprocess Communication Protocol

`worker.py` emits structured progress to stdout:
- `[INFO] <status>` → parsed by `entrypoint.py` to update TUI worker status
- Final line: `__RESULT__ {"status": "success|failed", "email": "...", "password": "...", "name": "...", ...}`

**Logging:** All subprocess output saved to `logs/<timestamp>_<email>_wN.log` with:
- Command, email, proxy
- All stdout/stderr
- Final result + elapsed time

Stuck detection: if no output for `STUCK_TIMEOUT` (30s), subprocess killed.

Total timeout: `MAX_TOTAL` (300s) per account.

### TUI Implementation

`tui.py` uses raw ANSI escape sequences (no external deps):
- `ALT_ENTER` / `ALT_EXIT` for alternate screen buffer (preserve terminal history)
- Fixed-height frame updates in-place via cursor positioning
- Worker status colors: `RUNNING` (cyan), `SUCCESS` (green), `FAILED` (red), `BURNT` (yellow)
- Censored mode (`-c` flag): `mask_email()` / `mask_password()` replace middle chars with asterisks

### Thread-Safe Resource Claiming

`entrypoint.py` global locks protect shared state:
- `proxy_lock`: claim from `proxy_list`, remove on use
- `email_lock`: claim from `email_list`, remove on use
- `accounts_lock`: update `accounts.json` after successful result
- `tui_lock`: synchronize TUI updates across threads

## Important Files

**Documentation:**
- `README.md` - Project documentation and setup guide
- `CLAUDE.md` - This file (guidance for Claude Code)

**Data files** (in `data/` directory):
- `data/proxy.txt` - Proxy list (consumed during runs, moved to `data/used_proxy.txt`)
- `data/email_list.txt` - Gmail dot-variants (generated via scripts/generate_email_list.py if available)
- `data/gmail_tokens.json` - OAuth refresh tokens (managed by `src/modules/gmail/auth.py:GmailAuth`)
- `data/client_secret.json` - Google Cloud OAuth credentials (download from console)
- `data/accounts.json` - Full account data (email, password, name, status, timestamp)
- `data/used_proxy.txt` - Used proxies (moved from proxy.txt during runs)

**Source code structure:**
- `src/app/main.py` - Main application entry point
- `src/services/orchestrator.py` - Thread pool and worker coordination
- `src/services/account_service.py` - Subprocess management and result parsing
- `src/modules/aws/signup.py` - AWS Identity Center signup flow (run_signup function)
- `src/modules/gmail/auth.py` - Gmail OAuth multi-account management (GmailAuth class)
- `src/modules/gmail/verification.py` - Email verification code retrieval
- `src/modules/proxy/manager.py` - Proxy format conversion and management
- `src/repositories/` - Data persistence layer (account_repo, proxy_repo, email_repo)
- `src/ui/tui.py` - Real-time TUI dashboard

## Password Generation

AWS password requirements:
- Minimum 8 characters
- Must contain uppercase letter
- Must contain lowercase letter
- Must contain digit
- Must contain special character (!@#$%^&*)

`_generate_password()` in `worker.py` ensures all requirements met.

## Code Quality Standards

**Type Hints:**
- All functions must have type hints for parameters and return values
- Use `Optional[T]` for nullable values, not `T | None`
- Import types from `typing` module
- Avoid `Any` unless truly necessary

**Docstrings:**
- All public functions and classes must have docstrings
- Use Google-style docstring format
- Include Args, Returns, and Raises sections where applicable
- Keep docstrings concise and focused

**Code Style:**
- Follow PEP 8 guidelines
- Use Ruff for linting and formatting (`ruff check .`, `ruff format .`)
- Maximum line length: 100 characters
- Use meaningful variable and function names
- Avoid unnecessary complexity and nesting

**Pre-commit Hooks:**
- Run automatically on `git commit`
- Check: trailing whitespace, end-of-file, YAML/JSON syntax
- Run Ruff linting and formatting
- Ensure code quality before commits reach CI

**GitHub Actions:**
- **Lint workflow** (`.github/workflows/lint.yml`): Runs on push/PR, executes Ruff checks and pre-commit
- **Test workflow** (`.github/workflows/test.yml`): Runs on push/PR, executes pytest with coverage
- **Release workflow** (`.github/workflows/release.yml`): Runs on tags, creates release archives

**Repository Files:**
- `LICENSE`: MIT license
- `CONTRIBUTING.md`: Contribution guidelines
- `CHANGELOG.md`: Version history following Keep a Changelog format
- `.editorconfig`: Editor configuration for consistent formatting
- `.gitattributes`: Git attributes for line endings and file types
- `.pre-commit-config.yaml`: Pre-commit hook configuration

## Error Handling

**Proxy errors** (triggers proxy rotation):
- `err_no_supported_proxies`, `err_proxy_auth_unsupported`
- `err_tunnel_connection_failed`, `err_proxy_connection_failed`
- HTTP 407 (proxy auth failed)

**Rate limiting**: Detected via "rate-limited" or "too many requests" in output

**Stuck processes**: Killed after 30s of no output, proxy marked as used

**Verification timeout**: 120s to receive OTP code from Gmail API

## Testing Pattern

No formal test suite. Verification via:
1. Run single account visible mode to observe browser flow
2. Check `accounts.json` for expected results (email, password, status="success")
3. Monitor TUI for worker status progression
4. Test with `--self` flag (no proxy) for debugging

## Security Notes

- `data/accounts.json` contains plaintext passwords — protect this file
- `data/gmail_tokens.json` contains OAuth refresh tokens — protect this file
- `data/client_secret.json` contains OAuth credentials — do not commit to git
- Add to `.gitignore`: `data/accounts.json`, `data/gmail_tokens.json`, `data/client_secret.json`, `data/*.json.tmp`, `logs/`
