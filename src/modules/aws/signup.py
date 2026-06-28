"""AWS Identity Center signup automation flow."""

import time
from typing import Optional

from playwright.sync_api import sync_playwright

from src.modules.aws.browser import (
    launch_browser,
    create_stealth_context,
    wait_for_element,
    wait_for_url,
)
from src.modules.identity.generator import generate_password, generate_name
from src.modules.gmail.verification import GmailVerification
from src.models.account import SignupResult
from src.models.proxy import ProxyDict
from src.common.constants import (
    START_URL,
    SIGNIN_PLATFORM_PATTERN,
    EMAIL_INPUT_SELECTOR,
    EMAIL_CONTINUE_BUTTON,
    NAME_INPUT_SELECTOR,
    NAME_CONTINUE_BUTTON,
    VERIFICATION_INPUT_SELECTOR,
    VERIFICATION_CONTINUE_BUTTON,
    PASSWORD_INPUT_SELECTOR,
    PASSWORD_CONTINUE_BUTTON,
)
from src.config.settings import (
    NAVIGATION_TIMEOUT,
    SHORT_NAVIGATION_TIMEOUT,
    LONG_NAVIGATION_TIMEOUT,
)
from src.common.logger import info, ok, error


def run_signup(
    email: str, proxy: Optional[ProxyDict] = None, headless: bool = False
) -> SignupResult:
    """Execute AWS Identity Center signup flow.

    Steps:
    1. Navigate to AWS Identity Center start page
    2. Enter email and continue
    3. Enter name and continue
    4. Get verification code from Gmail and enter it
    5. Create and enter password
    6. Verify success

    Args:
        email: Email address for signup
        proxy: Optional proxy configuration
        headless: Run browser in headless mode

    Returns:
        SignupResult with status, email, password, name, timestamp
    """
    info(f"[SIGNUP] Starting for {email}")
    request_time_ms = int(time.time() * 1000)

    password = generate_password()
    name = generate_name()

    gmail_verifier = GmailVerification()

    with sync_playwright() as p:
        browser = launch_browser(p, headless=headless, proxy=proxy)
        context = create_stealth_context(browser)
        page = context.new_page()

        try:
            info(f"[STEP 1] Navigating to {START_URL}")
            page.goto(START_URL, timeout=NAVIGATION_TIMEOUT)

            if not wait_for_url(page, SIGNIN_PLATFORM_PATTERN, timeout=30):
                error("[STEP 1] Failed to redirect to login page")
                return SignupResult(
                    status="failed", error="redirect_timeout", email=email
                )

            info(f"[STEP 1] Redirected to: {page.url}")

            info("[STEP 2] Entering email")

            if not wait_for_element(page, EMAIL_INPUT_SELECTOR, timeout=10):
                error("[STEP 2] Email input not found")
                return SignupResult(
                    status="failed", error="email_input_not_found", email=email
                )

            page.locator(EMAIL_INPUT_SELECTOR).fill(email)
            time.sleep(0.5)

            page.locator(EMAIL_CONTINUE_BUTTON).click()
            try:
                page.wait_for_url(
                    "**/profile.aws.amazon.com/**", timeout=SHORT_NAVIGATION_TIMEOUT
                )
                info("[STEP 3] Redirected to profile page")
            except Exception:
                error("[STEP 3] Failed to redirect to profile page")
                return SignupResult(
                    status="failed", error="profile_redirect_timeout", email=email
                )

            info(f"[STEP 3] Entering name: {name}")

            if not wait_for_element(page, NAME_INPUT_SELECTOR, timeout=30):
                error("[STEP 3] Name input not found")
                return SignupResult(
                    status="failed", error="name_input_not_found", email=email
                )

            page.locator(NAME_INPUT_SELECTOR).fill(name)
            time.sleep(0.5)

            page.locator(NAME_CONTINUE_BUTTON).click()

            info("[STEP 4] Waiting for verification page")
            time.sleep(3)

            if not wait_for_element(page, VERIFICATION_INPUT_SELECTOR, timeout=30):
                error("[STEP 4] Verification input not found")
                return SignupResult(
                    status="failed", error="verification_input_not_found", email=email
                )

            info("[STEP 4] Verification page loaded, fetching code")

            code = gmail_verifier.get_verification_code(
                email, request_time_ms, timeout=120
            )
            if not code:
                error("[STEP 4] Failed to get verification code")
                return SignupResult(
                    status="failed", error="verification_code_timeout", email=email
                )

            page.locator(VERIFICATION_INPUT_SELECTOR).fill(code)
            time.sleep(0.5)

            page.locator(VERIFICATION_CONTINUE_BUTTON).click()

            try:
                page.wait_for_url("**/signup?registrationCode=**", timeout=45000)
                info("[STEP 5] Redirected to password page")
            except Exception:
                error("[STEP 5] Failed to redirect to password page")
                return SignupResult(
                    status="failed", error="password_redirect_timeout", email=email
                )

            info("[STEP 5] Creating password")

            if not wait_for_element(page, PASSWORD_INPUT_SELECTOR, timeout=30):
                error("[STEP 5] Password inputs not found")
                return SignupResult(
                    status="failed", error="password_inputs_not_found", email=email
                )

            password_selectors = page.locator(PASSWORD_INPUT_SELECTOR)

            if password_selectors.count() < 2:
                error("[STEP 5] Not enough password inputs (need 2)")
                return SignupResult(
                    status="failed", error="password_inputs_not_found", email=email
                )

            password_selectors.nth(0).fill(password)
            time.sleep(0.3)
            password_selectors.nth(1).fill(password)
            time.sleep(0.5)

            page.locator(PASSWORD_CONTINUE_BUTTON).click()

            try:
                page.wait_for_url(
                    "**/profile.aws.amazon.com/**", timeout=LONG_NAVIGATION_TIMEOUT
                )
                info("[STEP 6] Reached profile page")
            except Exception:
                error("[STEP 6] Failed to reach success page")
                return SignupResult(
                    status="failed", error="success_redirect_timeout", email=email
                )

            ok(f"[SUCCESS] Account created: {email}")

            return SignupResult(
                status="success",
                email=email,
                password=password,
                name=name,
                timestamp=int(time.time()),
            )

        except Exception as e:
            error(f"[ERROR] Signup failed: {e}")
            return SignupResult(status="failed", error=str(e), email=email)

        finally:
            browser.close()
