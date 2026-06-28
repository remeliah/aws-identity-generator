"""Playwright browser automation utilities for AWS signup."""

import time
from typing import Optional, Any

from playwright.sync_api import Browser, BrowserContext, Page

from src.config.settings import (
    ELEMENT_WAIT_TIMEOUT,
    URL_WAIT_TIMEOUT,
    BROWSER_WIDTH,
    BROWSER_HEIGHT,
    BROWSER_USER_AGENT,
    BROWSER_LOCALE,
    BROWSER_TIMEZONE,
)
from src.models.proxy import ProxyDict


def wait_for_element(
    page: Page,
    selector: str,
    timeout: float = ELEMENT_WAIT_TIMEOUT,
    state: str = "visible",
) -> bool:
    """Poll for element every 1s until found or timeout.

    Args:
        page: Playwright page object
        selector: CSS selector to wait for
        timeout: Maximum wait time in seconds
        state: Element state to wait for ("visible", "attached", "hidden")

    Returns:
        True if element found in desired state, False on timeout
    """
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            locator = page.locator(selector).first
            if locator.count() == 0:
                time.sleep(1)
                continue

            if state == "visible":
                if locator.is_visible():
                    return True
            elif state == "attached":
                return True
            elif state == "hidden":
                return True
        except Exception:
            pass

        time.sleep(1)

    return False


def wait_for_url(page: Page, pattern: str, timeout: float = URL_WAIT_TIMEOUT) -> bool:
    """Poll for URL pattern every 1s until found or timeout.

    Args:
        page: Playwright page object
        pattern: URL substring pattern to match
        timeout: Maximum wait time in seconds

    Returns:
        True if URL contains pattern, False on timeout
    """
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if pattern in page.url:
                return True
        except Exception:
            pass

        time.sleep(1)

    return False


def launch_browser(
    playwright: Any, headless: bool = False, proxy: Optional[ProxyDict] = None
) -> Browser:
    """Launch Chromium browser with stealth configuration.

    Args:
        playwright: Playwright sync API instance
        headless: Run browser in headless mode
        proxy: Optional proxy configuration

    Returns:
        Launched browser instance
    """
    browser_args = {
        "headless": headless,
        "args": [
            "--disable-blink-features=AutomationControlled",
            "--disable-features=IsolateOrigins,site-per-process",
        ],
    }

    if proxy:
        browser_args["proxy"] = proxy

    return playwright.chromium.launch(**browser_args)


def create_stealth_context(browser: Browser) -> BrowserContext:
    """Create browser context with stealth settings to bypass bot detection.

    Configures:
    - Realistic viewport size
    - Chrome user agent
    - US locale and timezone
    - Webdriver property hiding

    Args:
        browser: Playwright browser instance

    Returns:
        Configured browser context
    """
    context = browser.new_context(
        viewport={"width": BROWSER_WIDTH, "height": BROWSER_HEIGHT},
        user_agent=BROWSER_USER_AGENT,
        locale=BROWSER_LOCALE,
        timezone_id=BROWSER_TIMEZONE,
    )

    # Hide webdriver property to avoid bot detection
    context.add_init_script("""
        Object.defineProperty(navigator, 'webdriver', {
            get: () => undefined
        });
    """)

    return context
