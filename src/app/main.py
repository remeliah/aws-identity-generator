"""Main application entry point for AWS Identity Generator."""

import argparse
import sys
import time

from src.services.orchestrator import Orchestrator
from src.repositories.account_repo import AccountRepository
from src.repositories.proxy_repo import ProxyRepository
from src.repositories.email_repo import EmailRepository
from src.ui.tui import TUI
from src.common.logger import info, warn, ok, error
from src.common.exceptions import RepositoryError


def main() -> int:
    """Main entry point for AWS Identity Generator.

    Returns:
        Exit code (0 for success, 1 for failure)
    """
    parser = argparse.ArgumentParser(
        description="AWS Identity Center account generator"
    )
    parser.add_argument("target", type=int, help="Target number of successful accounts")
    parser.add_argument(
        "--headless", action="store_true", help="Run via Xvfb (invisible browser)"
    )
    parser.add_argument(
        "-t", "--threads", type=int, default=1, help="Number of concurrent threads"
    )
    parser.add_argument(
        "-c", "--censor", action="store_true", help="Mask emails/passwords in output"
    )
    parser.add_argument(
        "--log", dest="verbose", action="store_true", help="Show subprocess logs"
    )
    parser.add_argument(
        "--self",
        dest="self_mode",
        action="store_true",
        help="Run without proxy (use own IP)",
    )
    args = parser.parse_args()

    account_repo = AccountRepository()
    proxy_repo = ProxyRepository()
    email_repo = EmailRepository()

    orchestrator = Orchestrator(
        account_repo=account_repo,
        proxy_repo=proxy_repo,
        email_repo=email_repo,
    )

    try:
        email_count, proxy_count = orchestrator.load_resources(
            self_mode=args.self_mode, target=args.target
        )
    except RepositoryError as e:
        error(str(e))
        return 1

    if not args.self_mode and proxy_count == 0:
        error("No proxies available")
        return 1

    if email_count == 0:
        error("No emails available")
        return 1

    actual_workers = min(args.target, args.threads)

    info(f"Target: {args.target} accounts")
    info(f"Emails: {email_count} available")
    info(f"Proxies: {proxy_count} available")
    info(f"Threads: {args.threads} (spawning {actual_workers} workers)")
    info(f"Mode: {'SELF (no proxy)' if args.self_mode else 'PROXY'}")

    if email_count < args.target:
        warn(f"Only {email_count} emails available, but target is {args.target}")

    if not args.self_mode and proxy_count < args.target:
        warn(f"Only {proxy_count} proxies available, but target is {args.target}")

    tui = TUI(
        target=args.target,
        total_emails=email_count,
        total_proxies=proxy_count,
        n_threads=actual_workers,
        headless=args.headless,
        censor=args.censor,
        verbose=args.verbose,
    )

    def update_stats() -> None:
        """Update TUI with current stats."""
        success, failed, burnt, retry, attempted = orchestrator.stats.get_counts()
        tui.update_stats(
            success=success,
            failed=failed,
            burnt=burnt,
            retry=retry,
            attempted=attempted,
            remaining_proxies=orchestrator.get_remaining_proxies(),
        )

    tui.start()
    time.sleep(0.5)

    try:
        success_count = orchestrator.run(
            target=args.target,
            n_threads=actual_workers,
            headless=args.headless,
            censor=args.censor,
            verbose=args.verbose,
            self_mode=args.self_mode,
            tui=tui,
            on_stats_update=update_stats,
        )
    except KeyboardInterrupt:
        warn("\nInterrupted by user")
        success_count = orchestrator.stats.get_counts()[0]
    finally:
        time.sleep(0.5)
        tui.stop()
        tui.print_summary()

    if success_count >= args.target:
        ok(f"\nTarget reached: {success_count}/{args.target} accounts created")
        from src.config.paths import ACCOUNTS_FILE

        info(f"Accounts saved to: {ACCOUNTS_FILE}")
        return 0
    else:
        warn(f"\nTarget not reached: {success_count}/{args.target} accounts created")
        return 1


if __name__ == "__main__":
    sys.exit(main())
