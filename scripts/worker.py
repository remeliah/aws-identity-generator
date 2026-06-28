"""AWS Identity Center auto-signup automation (subprocess entry point).

Usage:
    python worker.py --email user@gmail.com --proxy user:pass@host:port
    python worker.py --email user@gmail.com --headless

Output (final line):
    __RESULT__ {"status": "success", "email": "...", "password": "...", "timestamp": "..."}
"""

import argparse
import json
import random
import re
import string
import sys
import time
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.common.logger import info, ok, warn, error
from src.modules.gmail.auth import GmailAuth

# TODO: better route to start?
START_URL = "https://view.awsapps.com/start/#/"


def _now() -> float:
    return time.time()


def _sleep(t: float):
    time.sleep(t)


def _random_sleep(min_sec: float, max_sec: float):
    """Sleep for random duration to mimic human behavior."""
    time.sleep(random.uniform(min_sec, max_sec))


def _wait_for(
    page, selector: str, timeout: float = 30.0, state: str = "visible"
) -> bool:
    """Poll for element every 1s. Returns True if found, False on timeout."""
    deadline = _now() + timeout
    while _now() < deadline:
        try:
            loc = page.locator(selector).first
            if loc.count() == 0:
                _sleep(1)
                continue
            if state == "visible":
                if loc.is_visible():
                    return True
            elif state == "attached":
                return True
            elif state == "hidden":
                return True
        except Exception:
            pass
        _sleep(1)
    return False


def _wait_for_url(page, pattern: str, timeout: float = 30.0) -> bool:
    """Poll for URL pattern every 1s."""
    deadline = _now() + timeout
    while _now() < deadline:
        try:
            if pattern in page.url:
                return True
        except Exception:
            pass
        _sleep(1)
    return False


def _generate_password() -> str:
    """Generate AWS-compliant password (8+ chars, upper, lower, number, symbol)."""
    chars = string.ascii_letters + string.digits + "!@#$%^&*"
    password = [
        random.choice(string.ascii_uppercase),
        random.choice(string.ascii_lowercase),
        random.choice(string.digits),
        random.choice("!@#$%^&*"),
    ]
    password += [random.choice(chars) for _ in range(random.randint(8, 12))]
    random.shuffle(password)
    return "".join(password)


def _generate_name() -> str:
    """Generate random full name."""
    first_names = [
        "James",
        "Mary",
        "John",
        "Patricia",
        "Robert",
        "Jennifer",
        "Michael",
        "Linda",
        "William",
        "Barbara",
        "David",
        "Elizabeth",
        "Richard",
        "Susan",
        "Joseph",
        "Jessica",
        "Thomas",
        "Sarah",
        "Christopher",
        "Karen",
        "Charles",
        "Nancy",
        "Daniel",
        "Lisa",
        "Matthew",
        "Betty",
        "Anthony",
        "Margaret",
        "Mark",
        "Sandra",
        "Donald",
        "Ashley",
        "Steven",
        "Kimberly",
        "Paul",
        "Emily",
        "Andrew",
        "Donna",
        "Joshua",
        "Michelle",
        "Kenneth",
        "Carol",
        "Kevin",
        "Amanda",
        "Brian",
        "Dorothy",
        "George",
        "Melissa",
        "Timothy",
        "Deborah",
        "Ronald",
        "Stephanie",
        "Edward",
        "Rebecca",
        "Jason",
        "Sharon",
        "Jeffrey",
        "Laura",
        "Ryan",
        "Cynthia",
        "Jacob",
        "Kathleen",
    ]
    last_names = [
        "Smith",
        "Johnson",
        "Williams",
        "Brown",
        "Jones",
        "Garcia",
        "Miller",
        "Davis",
        "Rodriguez",
        "Martinez",
        "Hernandez",
        "Lopez",
        "Gonzalez",
        "Wilson",
        "Anderson",
        "Thomas",
        "Taylor",
        "Moore",
        "Jackson",
        "Martin",
        "Lee",
        "Perez",
        "Thompson",
        "White",
        "Harris",
        "Sanchez",
        "Clark",
        "Ramirez",
        "Lewis",
        "Robinson",
        "Walker",
        "Young",
        "Allen",
        "King",
        "Wright",
        "Scott",
        "Torres",
        "Nguyen",
        "Hill",
        "Flores",
        "Green",
        "Adams",
        "Nelson",
        "Baker",
        "Hall",
        "Rivera",
        "Campbell",
        "Mitchell",
        "Carter",
        "Roberts",
        "Gomez",
        "Phillips",
        "Evans",
        "Turner",
        "Diaz",
        "Parker",
        "Cruz",
        "Edwards",
        "Collins",
        "Reyes",
        "Stewart",
        "Morris",
        "Morales",
        "Murphy",
    ]
    return f"{random.choice(first_names)} {random.choice(last_names)}"


def _get_verification_code(
    email: str, request_time_ms: int, timeout: float = 120.0
) -> Optional[str]:
    """Poll Gmail API for 6-digit verification code."""
    info(f"[GMAIL] Polling for verification code to {email}")
    deadline = _now() + timeout

    gmail = GmailAuth()

    while _now() < deadline:
        try:
            messages = gmail.search_messages(
                email,
                query=f"from:signin.aws subject:(verify OR verification OR code) after:{request_time_ms // 1000}",
                max_results=5,
            )

            for msg in messages:
                msg_time = int(msg.get("internalDate", 0))
                if msg_time <= request_time_ms:
                    continue

                payload = msg.get("payload", {})
                headers = {h["name"]: h["value"] for h in payload.get("headers", [])}
                to_header = headers.get("To", "")

                if email.lower() not in to_header.lower():
                    continue

                body = gmail.get_message_body(msg)

                match = re.search(r"\b(\d{6})\b", body)
                if match:
                    code = match.group(1)
                    ok(f"[GMAIL] Found verification code: {code}")
                    return code

        except Exception as e:
            warn(f"[GMAIL] Error polling: {e}")

        _sleep(5)

    error("[GMAIL] Timeout waiting for verification code")
    return None


def run_signup(email: str, proxy_dict: Optional[dict], headless: bool = False) -> dict:
    """Execute AWS Identity Center signup flow."""
    from playwright.sync_api import sync_playwright

    info(f"[SIGNUP] Starting for {email}")
    request_time_ms = int(_now() * 1000)

    password = _generate_password()
    name = _generate_name()

    with sync_playwright() as p:
        browser_args = {
            "headless": headless,
            "args": [
                "--disable-blink-features=AutomationControlled",
                "--disable-features=IsolateOrigins,site-per-process",
            ],
        }
        if proxy_dict:
            browser_args["proxy"] = proxy_dict

        browser = p.chromium.launch(**browser_args)

        context = browser.new_context(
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
        )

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
                get: () => {
                    const arr = [];
                    arr.item = function(index) { return null; };
                    arr.namedItem = function(name) { return null; };
                    arr.refresh = function() {};
                    return arr;
                }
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

            Object.defineProperty(navigator, 'hardwareConcurrency', {
                get: () => 8
            });

            Object.defineProperty(navigator, 'deviceMemory', {
                get: () => 8
            });

            Object.defineProperty(screen, 'colorDepth', {
                get: () => 24
            });

            Object.defineProperty(screen, 'pixelDepth', {
                get: () => 24
            });
        """)

        page = context.new_page()

        try:
            info(f"[STEP 1] Navigating to {START_URL}")
            page.goto(START_URL, timeout=60000)

            if not _wait_for_url(page, "signin.aws/platform", timeout=30):
                error("[STEP 1] Failed to redirect to login page")
                return {"status": "failed", "error": "redirect_timeout"}

            info(f"[STEP 1] Redirected to: {page.url}")

            info("[STEP 2] Entering email")
            email_selector = 'input[type="email"][aria-labelledby*="formField"]'

            if not _wait_for(page, email_selector, timeout=10):
                error("[STEP 2] Email input not found")
                return {"status": "failed", "error": "email_input_not_found"}

            email_input = page.locator(email_selector).first
            email_input.click()
            _random_sleep(0.3, 0.5)
            email_input.fill(email)
            email_input.dispatch_event("input")
            email_input.dispatch_event("change")
            _random_sleep(0.4, 0.7)
            email_input.blur()
            _random_sleep(0.8, 1.5)

            continue_btn = 'button[data-testid="test-primary-button"][type="submit"]'

            page.locator(continue_btn).click()
            try:
                page.wait_for_url("**/profile.aws.amazon.com/**", timeout=30000)
                info("[STEP 3] Redirected to profile page")
            except Exception:
                error("[STEP 3] Failed to redirect to profile page")
                return {"status": "failed", "error": "profile_redirect_timeout"}

            info("[STEP 3] Redirected to profile page")

            name_selector = 'input[type="text"][aria-labelledby*="formField"]'
            if not _wait_for(page, name_selector, timeout=30):
                error("[STEP 3] Name input not found")
                return {"status": "failed", "error": "name_input_not_found"}

            name_input = page.locator(name_selector).first
            name_input.click()
            _random_sleep(0.2, 0.4)
            name_input.fill(name)
            name_input.dispatch_event("input")
            name_input.dispatch_event("change")
            _random_sleep(0.3, 0.6)
            name_input.blur()
            _random_sleep(2.0, 3.0)

            next_btn = 'button[data-testid="signup-next-button"][type="submit"]'
            page.locator(next_btn).click()

            info("[STEP 4] Waiting for verification page")
            _sleep(3)

            verification_selector = 'input[placeholder="6-digit"]'
            if not _wait_for(page, verification_selector, timeout=30):
                error("[STEP 4] Verification input not found")
                return {"status": "failed", "error": "verification_input_not_found"}

            info("[STEP 4] Verification page loaded, fetching code")

            code = _get_verification_code(email, request_time_ms, timeout=120)
            if not code:
                error("[STEP 4] Failed to get verification code")
                return {"status": "failed", "error": "verification_code_timeout"}

            verification_input = page.locator(verification_selector).first
            verification_input.click()
            _random_sleep(0.2, 0.4)
            verification_input.fill(code)
            verification_input.dispatch_event("input")
            verification_input.dispatch_event("change")
            _random_sleep(0.3, 0.6)
            verification_input.blur()
            _random_sleep(0.6, 1.2)

            verify_btn = (
                'button[data-testid="email-verification-verify-button"][type="submit"]'
            )
            page.locator(verify_btn).click()

            try:
                page.wait_for_url("**/signup?registrationCode=**", timeout=45000)
                info("[STEP 5] Redirected to password page")
            except Exception:
                error("[STEP 5] Failed to redirect to password page")
                return {"status": "failed", "error": "password_redirect_timeout"}

            info("[STEP 5] Redirected to password page")

            password_selector = 'input[type="password"][aria-labelledby*="formField"]'
            if not _wait_for(page, password_selector, timeout=30):
                error("[STEP 5] Password inputs not found")
                return {"status": "failed", "error": "password_inputs_not_found"}

            password_selectors = page.locator(password_selector)

            if password_selectors.count() < 2:
                error("[STEP 5] Not enough password inputs (need 2)")
                return {"status": "failed", "error": "password_inputs_not_found"}

            password_selectors.nth(0).click()
            _random_sleep(0.2, 0.4)
            password_selectors.nth(0).fill(password)
            password_selectors.nth(0).dispatch_event("input")
            password_selectors.nth(0).dispatch_event("change")
            _random_sleep(0.3, 0.5)
            password_selectors.nth(0).blur()
            _random_sleep(0.5, 0.9)

            password_selectors.nth(1).click()
            _random_sleep(0.2, 0.3)
            password_selectors.nth(1).fill(password)
            password_selectors.nth(1).dispatch_event("input")
            password_selectors.nth(1).dispatch_event("change")
            _random_sleep(0.3, 0.5)
            password_selectors.nth(1).blur()
            _random_sleep(0.8, 1.4)

            final_continue = 'button[type="submit"]:has-text("Continue")'
            page.locator(final_continue).click()

            try:
                page.wait_for_url("**/profile.aws.amazon.com/**", timeout=60000)
                info("[STEP 6] Reached profile page")
            except Exception:
                error("[STEP 6] Failed to reach success page")
                return {"status": "failed", "error": "success_redirect_timeout"}

            ok(f"[SUCCESS] Account created: {email}")

            result = {
                "status": "success",
                "email": email,
                "password": password,
                "name": name,
                "timestamp": int(_now()),
            }

            return result

        except Exception as e:
            error(f"[ERROR] Signup failed: {e}")
            return {"status": "failed", "error": str(e)}

        finally:
            browser.close()


def main():
    parser = argparse.ArgumentParser(description="AWS Identity Center auto-signup")
    parser.add_argument("--email", required=True, help="Email address")
    parser.add_argument("--proxy", help="Proxy URL (user:pass@host:port)")
    parser.add_argument("--headless", action="store_true", help="Run in headless mode")
    args = parser.parse_args()

    proxy_dict = None
    if args.proxy:
        proxy = args.proxy.strip()
        if "://" in proxy:
            proxy = proxy.split("://", 1)[1]

        if "@" in proxy:
            auth, server = proxy.rsplit("@", 1)
            username, password = auth.split(":", 1)
            proxy_dict = {
                "server": f"http://{server}",
                "username": username,
                "password": password,
            }

    result = run_signup(args.email, proxy_dict, args.headless)

    print(f"__RESULT__ {json.dumps(result)}")

    if result["status"] == "success":
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
