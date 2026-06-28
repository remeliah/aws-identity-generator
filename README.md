# AWS Identity Center Generator

🚀 Automated AWS IAM Identity Center account registration with multi-threading, TUI dashboard, proxy rotation, and Gmail OAuth

**Platform:** Developed and tested on Windows 11. Cross-platform compatible (Windows/Linux/macOS).

---

## Features

- **Multi-threaded execution** — Spawn N concurrent browser instances for parallel account creation (`-t N` flag). Thread-safe resource management prevents proxy/email conflicts across workers.
- **Real-time TUI dashboard** — Live monitoring of all worker statuses, aggregate progress tracking, time estimation, and system resource utilization (CPU/memory). Updates in-place using ANSI escape sequences with no external dependencies.
- **Headless browser mode** — Run Playwright automation without visible browser windows (`--headless` flag), ideal for server deployments and high-throughput scenarios.
- **Anti-bot stealth configuration** — Comprehensive fingerprint masking (navigator properties, user agent, window.chrome object) and human-like behavioral patterns (character-by-character typing with random delays) to bypass AWS CloudScape detection.
- **Proxy rotation with thread-safe claiming** — Each account receives a unique proxy from the pool with no reuse. Used proxies are moved to separate file to prevent conflicts in subsequent runs.
- **Gmail OAuth multi-account system** — Manage refresh tokens for multiple Gmail accounts with automatic access token refresh. Supports dot-variant emails routing to the same inbox while registering as distinct AWS accounts.
- **Comprehensive logging** — Every subprocess execution writes full stdout/stderr to timestamped log files in `logs/` directory. Includes command, timing, and parsed results for debugging.
- **Intelligent flow detection** — Monitors subprocess output to detect and display current automation state (email input, name entry, OTP verification, password creation, success confirmation) in real-time TUI.

## Prerequisites

| Requirement | Install |
|---|---|
| Python 3.13+ | [python.org](https://python.org) |
| Playwright | `pip install -r requirements.txt && playwright install chromium` |

## Setup

### 1. Clone & install

```bash
git clone <your-repo-url>
cd <repo-directory>
pip install -r requirements.txt
playwright install chromium
```

### 2. Add proxies

Edit `data/proxy.txt` — one proxy per line:
```
username:password@host:port
```

### 3. Generate email list

**IMPORTANT:** Use Gmail username ONLY (not full email address):

```bash
# If scripts/generate_email_list.py exists:
# CORRECT - username only
python scripts/generate_email_list.py yourgmailuser -o data/email_list.txt

# WRONG - includes @gmail.com (creates double @gmail.com@gmail.com)
python scripts/generate_email_list.py yourgmailuser@gmail.com -o data/email_list.txt
```

The script automatically appends `@gmail.com` to each variant.

### 4. Set up Gmail OAuth

The script needs Gmail API access to read verification emails. Here's how to set it up:

#### 4a. Create Google Cloud credentials

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project (any name)
3. Go to **APIs & Services → Library** → search "Gmail API" → **Enable**
4. Go to **APIs & Services → Credentials** → **Create Credentials** → **OAuth client ID**
5. Application type: **Desktop app** → Create
6. Download the JSON file (`client_secret_*.json`)
7. Rename it to `client_secret.json` and place it in the `data/` directory

#### 4b. Authorize your Gmail account(s)

Use the setup script for each Gmail account:

```bash
# Base account
python scripts/setup_gmail_oauth.py yourgmailuser@gmail.com

# Dot variants (same inbox, different AWS accounts)
python scripts/setup_gmail_oauth.py your.gmail.user@gmail.com
python scripts/setup_gmail_oauth.py yo.ur.g.mail.user@gmail.com
```

The script automatically:
- Opens browser for Google OAuth consent
- Starts local server to receive callback
- Exchanges authorization code for refresh token
- Saves token to `data/gmail_tokens.json`

## Usage

### Register new accounts

```bash
# Single thread, browser visible
python3.13 entrypoint.py 10

# 5 threads, headless
python3.13 entrypoint.py 100 --headless -t 5

# Without proxy (use own IP)
python3.13 entrypoint.py 10 --self
```

### Flags

| Flag | Description | Default |
|---|---|---|
| `N` | Target number of successful accounts | 5 |
| `--headless` | Run via Xvfb (invisible browser) | off |
| `-t N` | Number of concurrent threads | 1 |
| `--log` | Show full subprocess logs | off |
| `--self` | Run without proxy (use own IP) | off |

## How It Works

```mermaid
flowchart LR
    A[data/email_list.txt]
    B[data/proxy.txt]

    C["entrypoint.py<br/>Main Orchestrator<br/>TUI Dashboard<br/>Thread Pool<br/>Resource Management"]

    D["scripts/worker.py<br/>• Launch Browser<br/>• Navigate to Registration<br/>• Fill Email & Name<br/>• Retrieve OTP from Gmail<br/>• Set Password<br/>• Complete Registration"]

    E[data/accounts.json]

    A --> C
    B --> C
    C --> D
    D --> E
```

1. Each thread claims a unique email + proxy (thread-safe)
2. Spawns `scripts/worker.py` as subprocess (Playwright is not thread-safe)
3. Monitors subprocess output for progress updates → TUI
4. Parses `__RESULT__` JSON from stdout
5. Saves account data to `data/accounts.json`

## Files

| File | Purpose |
|---|---|
| `entrypoint.py` | Main entry point — loads app/main.py orchestrator |
| `scripts/worker.py` | Subprocess entry point — spawns browser automation |
| `scripts/generate_email_list.py` | Generate Gmail dot-variants (optional utility) |
| `src/app/main.py` | Application entry point with arg parsing and setup |
| `src/services/orchestrator.py` | Thread pool management and worker coordination |
| `src/services/account_service.py` | Subprocess orchestration and result parsing |
| `src/modules/aws/signup.py` | AWS Identity Center signup flow implementation |
| `src/modules/gmail/` | Gmail OAuth multi-account token management and verification |
| `src/repositories/` | Data persistence layer (accounts, proxies, emails) |
| `src/ui/tui.py` | Terminal UI dashboard (ANSI escape codes, no dependencies) |

## Flow Details

The automation follows this sequence:

1. **Start page** (`view.awsapps.com/start/#/`) → redirects to AWS signin
2. **Email input** → enter email → click Continue
3. **Name input** → enter name → click Continue
4. **Email verification** → fetch 6-digit code from Gmail → enter code → click Continue
5. **Password creation** → generate & enter password → click Continue
6. **Success page** → account created

Each step is monitored and displayed in the TUI with real-time status updates.

## Notes

- Each browser instance gets 1 unique proxy — no reuse
- Gmail dot-variants work as separate AWS Identity accounts
- Stuck processes are killed after 30s of no output
- Total timeout per account: 300s
- Element wait timeouts: 30s (generous for slow proxies)
- Verification codes must arrive within 120s
- Passwords are auto-generated (8+ chars, meets AWS requirements)
- All subprocess output logged to `logs/` directory with timestamps
- Stealth configuration hides automation signals from AWS bot detection

## Troubleshooting

### "No proxies available"
- Check `data/proxy.txt` has valid proxies (one per line)
- Format: `username:password@host:port`

### "Gmail API error"
- Verify `data/client_secret.json` exists
- Check `data/gmail_tokens.json` has authorized accounts
- Re-authorize if token expired (see Gmail OAuth setup)

### "Stuck timeout"
- Proxy may be too slow or blocked
- Try different proxies or use `--self` mode to test without proxy

### "Verification code timeout"
- Gmail may be slow to deliver
- Check Gmail inbox manually
- Verify Gmail OAuth token is valid

## Development

### Setup Development Environment

```bash
# Install all dependencies including dev tools
pip install -r requirements.txt -r requirements-dev.txt
pre-commit install
```

### Code Quality

```bash
# Run linter
ruff check .

# Format code
ruff format .

# Auto-fix issues
ruff check . --fix

# Run all checks (pre-commit)
pre-commit run --all-files
```

### Testing

```bash
# Run tests
pytest

# Run tests with coverage
pytest -v --cov=src --cov-report=term
```

### Pre-commit Hooks

Pre-commit hooks run automatically on `git commit` and check:
- Trailing whitespace
- End of file fixing
- YAML/JSON syntax
- Ruff linting and formatting

Hooks ensure code quality before commits reach CI.

### GitHub Actions

CI/CD workflows run automatically on push and pull requests:
- **Lint**: Ruff checks and pre-commit validation
- **Test**: pytest with coverage reporting
- **Release**: Creates archives for tagged releases

## Security Notes

- `data/accounts.json` contains plaintext passwords — protect this file
- `data/gmail_tokens.json` contains OAuth refresh tokens — protect this file
- `data/client_secret.json` contains OAuth credentials — do not commit to git
- Use `.gitignore` to exclude sensitive files

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for contribution guidelines.

## License

MIT — see [LICENSE](LICENSE) for details.
