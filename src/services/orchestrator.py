"""Orchestrator service - thread pool management and worker coordination."""

import threading
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError
from typing import List, Optional, Callable

from src.services.account_service import AccountService
from src.repositories.account_repo import AccountRepository
from src.repositories.proxy_repo import ProxyRepository
from src.repositories.email_repo import EmailRepository
from src.common.logger import warn


class WorkerStats:
    """Thread-safe statistics tracking for account creation."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.success_count = 0
        self.failed_count = 0
        self.burnt_count = 0
        self.retry_count = 0
        self.attempted_count = 0

    def increment_success(self) -> None:
        with self.lock:
            self.success_count += 1

    def increment_failed(self) -> None:
        with self.lock:
            self.failed_count += 1

    def increment_burnt(self) -> None:
        with self.lock:
            self.burnt_count += 1

    def increment_attempted(self) -> None:
        with self.lock:
            self.attempted_count += 1

    def get_counts(self) -> tuple[int, int, int, int, int]:
        """Get all counts (thread-safe).

        Returns:
            Tuple of (success, failed, burnt, retry, attempted)
        """
        with self.lock:
            return (
                self.success_count,
                self.failed_count,
                self.burnt_count,
                self.retry_count,
                self.attempted_count,
            )


class Orchestrator:
    """Manages multi-threaded account creation workflow."""

    def __init__(
        self,
        account_repo: Optional[AccountRepository] = None,
        proxy_repo: Optional[ProxyRepository] = None,
        email_repo: Optional[EmailRepository] = None,
        account_service: Optional[AccountService] = None,
    ) -> None:
        """Initialize orchestrator.

        Args:
            account_repo: Account repository instance
            proxy_repo: Proxy repository instance
            email_repo: Email repository instance
            account_service: Account service instance
        """
        self.account_repo = account_repo or AccountRepository()
        self.proxy_repo = proxy_repo or ProxyRepository()
        self.email_repo = email_repo or EmailRepository()
        self.account_service = account_service or AccountService(
            account_repo=self.account_repo,
            proxy_repo=self.proxy_repo,
        )

        self.emails: List[str] = []
        self.proxies: List[str] = []
        self.email_lock = threading.Lock()
        self.proxy_lock = threading.Lock()

        self.active_processes: List[any] = []
        self.process_lock = threading.Lock()

        self.stats = WorkerStats()

        self._shutdown_event = threading.Event()

    def load_resources(
        self, self_mode: bool = False, target: int = 0
    ) -> tuple[int, int]:
        """Load emails and proxies from repositories.

        Args:
            self_mode: If True, don't load proxies (use self IP)
            target: Target number of accounts (used for self mode proxy count)

        Returns:
            Tuple of (email_count, proxy_count)
        """
        all_emails = self.email_repo.load()
        self.emails = [
            email for email in all_emails if not self.account_repo.is_done(email)
        ]

        if self_mode:
            self.proxies = ["self"] * target
        else:
            self.proxies = self.proxy_repo.load()

        return len(self.emails), len(self.proxies)

    def claim_email(self) -> Optional[str]:
        """Claim an email from the pool (thread-safe).

        Returns:
            Email string or None if pool is empty
        """
        with self.email_lock:
            if self.emails:
                return self.emails.pop(0)
            return None

    def claim_proxy(self) -> Optional[str]:
        """Claim a proxy from the pool (thread-safe).

        Returns:
            Proxy string or None if pool is empty
        """
        with self.proxy_lock:
            if self.proxies:
                return self.proxies.pop(0)
            return None

    def get_remaining_proxies(self) -> int:
        """Get count of remaining proxies (thread-safe).

        Returns:
            Number of proxies remaining in pool
        """
        with self.proxy_lock:
            return len(self.proxies)

    def register_process(self, proc: any) -> None:
        """Register an active subprocess for immediate kill on Ctrl+C.

        Args:
            proc: subprocess.Popen instance
        """
        with self.process_lock:
            self.active_processes.append(proc)

    def unregister_process(self, proc: any) -> None:
        """Unregister a subprocess after it completes.

        Args:
            proc: subprocess.Popen instance
        """
        with self.process_lock:
            if proc in self.active_processes:
                self.active_processes.remove(proc)

    def kill_all_processes(self) -> None:
        """Kill all active subprocesses immediately on Ctrl+C."""
        with self.process_lock:
            for proc in self.active_processes[:]:
                try:
                    proc.kill()
                except Exception:
                    pass
            self.active_processes.clear()

    def run(
        self,
        target: int,
        n_threads: int = 1,
        headless: bool = False,
        censor: bool = False,
        verbose: bool = False,
        self_mode: bool = False,
        tui: Optional[any] = None,
        on_stats_update: Optional[Callable] = None,
    ) -> int:
        """Run multi-threaded account creation.

        Args:
            target: Target number of successful accounts
            n_threads: Number of concurrent worker threads
            headless: Run browsers in headless mode
            censor: Mask emails/passwords in output
            verbose: Show subprocess logs
            self_mode: Run without proxy (use own IP)
            tui: Optional TUI instance for updates
            on_stats_update: Optional callback for stats updates

        Returns:
            Number of successful accounts created
        """

        def worker(worker_id: int) -> None:
            """Worker function for account creation.

            Args:
                worker_id: Unique worker ID
            """
            while True:
                if self._shutdown_event.is_set():
                    break

                success_count, _, _, _, _ = self.stats.get_counts()
                if success_count >= target:
                    break

                email = self.claim_email()
                if not email:
                    break

                if self._shutdown_event.is_set():
                    break

                proxy = self.claim_proxy() if not self_mode else "self"
                if not proxy:
                    warn(f"[W{worker_id}] No more proxies, stopping")
                    break

                if self._shutdown_event.is_set():
                    break

                with self.stats.lock:
                    self.stats.attempted_count += 1

                if on_stats_update:
                    on_stats_update()

                result = self.account_service.create_account(
                    email=email,
                    proxy=proxy,
                    worker_id=worker_id,
                    headless=headless,
                    censor=censor,
                    verbose=verbose,
                    self_mode=self_mode,
                    tui=tui,
                    check_shutdown=lambda: self._shutdown_event.is_set(),
                    register_process=self.register_process,
                    unregister_process=self.unregister_process,
                )

                if self._shutdown_event.is_set():
                    break

                if result == "interrupted":
                    break

                if result == "success":
                    self.stats.increment_success()
                elif result in ("proxy-dead", "rate-limited", "access-denied"):
                    self.stats.increment_burnt()
                else:
                    self.stats.increment_failed()

                if on_stats_update:
                    on_stats_update()

                if tui:
                    tui.update_worker_done(worker_id)

                if self._shutdown_event.is_set():
                    break

                success_count, _, _, _, _ = self.stats.get_counts()
                if success_count >= target:
                    break

        with ThreadPoolExecutor(max_workers=n_threads) as executor:
            futures = []
            for i in range(1, n_threads + 1):
                futures.append(executor.submit(worker, i))

            remaining = list(futures)
            while remaining:
                done = []
                try:
                    for future in as_completed(remaining, timeout=1.0):
                        done.append(future)
                        try:
                            future.result()
                        except Exception as e:
                            from src.common.logger import error

                            error(f"Worker error: {e}")
                except TimeoutError:
                    pass
                except KeyboardInterrupt:
                    warn("\nCtrl+C detected, shutting down...")
                    self._shutdown_event.set()
                    self.kill_all_processes()
                    warn("Killed subprocesses, waiting for workers...")
                    break

                for future in done:
                    remaining.remove(future)

        success_count, _, _, _, _ = self.stats.get_counts()
        return success_count
