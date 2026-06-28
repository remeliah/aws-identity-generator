"""Account creation service - subprocess orchestration and result parsing."""

import json
import os
import queue
import subprocess
import sys
import threading
import time
from typing import Optional

from src.repositories.account_repo import AccountRepository
from src.repositories.proxy_repo import ProxyRepository
from src.modules.proxy.manager import ProxyManager
from src.modules.proxy.validator import ProxyValidator
from src.config.paths import LOGS_DIR, AWS_IDENTITY_SCRIPT, ensure_logs_dir
from src.config.settings import (
    STUCK_TIMEOUT,
    MAX_TOTAL_TIMEOUT,
    RESULT_MARKER,
)
from src.common.logger import warn, error, info
from src.common.utils import mask_email, mask_password
from src.ui.tui import TUI


class AccountService:
    """Manages account creation workflow via subprocess execution."""

    def __init__(
        self,
        account_repo: Optional[AccountRepository] = None,
        proxy_repo: Optional[ProxyRepository] = None,
    ) -> None:
        """Initialize account service.

        Args:
            account_repo: Account repository instance
            proxy_repo: Proxy repository instance
        """
        self.account_repo = account_repo or AccountRepository()
        self.proxy_repo = proxy_repo or ProxyRepository()
        ensure_logs_dir()

    def parse_result(self, output: str) -> dict:
        """Parse subprocess output to extract result JSON.

        Looks for lines containing RESULT_MARKER and parses the JSON.

        Args:
            output: Complete subprocess output

        Returns:
            Parsed result dict, or empty dict if not found
        """
        for line in output.splitlines():
            if RESULT_MARKER in line:
                try:
                    json_str = line.split(RESULT_MARKER, 1)[1].strip()
                    return json.loads(json_str)
                except (json.JSONDecodeError, IndexError):
                    pass
        return {}

    def classify_output(self, output: str, parsed: dict) -> str:
        """Classify subprocess output to determine outcome.

        Args:
            output: Complete subprocess output
            parsed: Parsed result dict

        Returns:
            Outcome string: "success", "proxy-dead", "rate-limited", "access-denied", "error", etc.
        """
        status = parsed.get("status", "").lower()

        if status == "success":
            return "success"

        if status in ("failed", "locked"):
            return status

        output_lower = output.lower()

        if any(
            keyword in output_lower for keyword in ("rate-limited", "too many requests")
        ):
            return "rate-limited"

        if "access denied" in output_lower or "access+denied" in output_lower:
            return "access-denied"

        proxy_errors = (
            "err_no_supported_proxies",
            "err_proxy_auth_unsupported",
            "err_invalid_auth_credentials",
            "err_tunnel_connection_failed",
            "err_proxy_connection_failed",
            "traffic_exhausted",
            " 407 ",
            "proxy_auth",
        )
        if any(keyword in output_lower for keyword in proxy_errors):
            return "proxy-dead"

        return "error"

    def create_account(
        self,
        email: str,
        proxy: str,
        worker_id: int = 0,
        headless: bool = False,
        censor: bool = False,
        verbose: bool = False,
        self_mode: bool = False,
        tui: Optional[TUI] = None,
        check_shutdown: Optional[callable] = None,
        register_process: Optional[callable] = None,
        unregister_process: Optional[callable] = None,
    ) -> str:
        """Create one AWS account via subprocess execution.

        Args:
            email: Email address for account
            proxy: Proxy string
            worker_id: Worker ID for logging
            headless: Run browser in headless mode
            censor: Mask email/password in logs
            verbose: Show subprocess logs
            self_mode: Run without proxy (use own IP)
            tui: Optional TUI instance for updates
            check_shutdown: Optional callable that returns True if shutdown requested
            register_process: Optional callable to register subprocess for tracking
            unregister_process: Optional callable to unregister subprocess after completion

        Returns:
            Outcome string: "success", "proxy-dead", "stuck", "timeout", etc.
        """
        start_time = time.time()
        display_email = mask_email(email) if censor else email

        if tui:
            tui.update_worker(worker_id, "RUNNING", display_email, "signup...")

        timestamp = time.strftime("%Y%m%d_%H%M%S")
        safe_email = email.replace("@", "_at_").replace(".", "_")
        log_file = LOGS_DIR / f"{timestamp}_{safe_email}_w{worker_id}.log"

        cmd = [sys.executable, str(AWS_IDENTITY_SCRIPT), "--email", email]

        if not self_mode:
            proxy_url = ProxyManager.format_url(proxy)
            probe_result = ProxyValidator.probe(proxy_url)

            if probe_result != "ok":
                warn(f"proxy probe failed: {proxy[:40]}... → {probe_result}")
                self.proxy_repo.mark_used(proxy)
                return "proxy-dead"

            cmd.extend(["--proxy", proxy_url])

        if headless:
            cmd.append("--headless")

        env = {**os.environ}
        if not env.get("DISPLAY"):
            env["DISPLAY"] = ":1"

        with log_file.open("w", encoding="utf-8") as f:
            f.write(f"Command: {' '.join(cmd)}\n")
            f.write(f"Email: {email}\n")
            f.write(f"Proxy: {proxy if not self_mode else 'none (self mode)'}\n")
            f.write(f"Started: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("-" * 80 + "\n\n")

        proc = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env
        )

        if register_process:
            register_process(proc)

        output = ""
        try:
            last_progress = time.time()

            output_queue: queue.Queue = queue.Queue()

            def read_output() -> None:
                try:
                    if proc.stdout:
                        for line in proc.stdout:
                            output_queue.put(line)
                except Exception:
                    pass

            reader_thread = threading.Thread(target=read_output, daemon=True)
            reader_thread.start()

            while True:
                if check_shutdown and check_shutdown():
                    warn("Shutdown requested, killing subprocess")
                    proc.kill()
                    return "interrupted"

                if proc.poll() is not None:
                    try:
                        while True:
                            line = output_queue.get_nowait()
                            output += line
                            with log_file.open("a", encoding="utf-8") as f:
                                f.write(line)
                    except queue.Empty:
                        pass
                    break

                try:
                    line = output_queue.get(timeout=0.5)

                    output += line
                    last_progress = time.time()

                    with log_file.open("a", encoding="utf-8") as f:
                        f.write(line)

                    if tui:
                        self._update_tui_from_output(
                            tui, worker_id, display_email, line.strip()
                        )

                    if verbose and any(
                        tag in line for tag in ("INFO", "WARN", "ERR", RESULT_MARKER)
                    ):
                        print(f"  {line.rstrip()}", flush=True)

                except queue.Empty:
                    pass

                if time.time() - last_progress > STUCK_TIMEOUT:
                    if self_mode:
                        warn(f"no progress for {STUCK_TIMEOUT}s, killing process")
                    else:
                        warn(
                            f"no progress for {STUCK_TIMEOUT}s, killing + rotating proxy"
                        )
                        self.proxy_repo.mark_used(proxy)
                    proc.kill()
                    return "stuck"

                if time.time() - start_time > MAX_TOTAL_TIMEOUT:
                    warn(f"total {MAX_TOTAL_TIMEOUT}s timeout, killing process")
                    proc.kill()
                    return "timeout"

        except KeyboardInterrupt:
            warn("Ctrl+C detected, killing subprocess")
            proc.kill()
            raise
        finally:
            if unregister_process:
                unregister_process(proc)

        parsed = self.parse_result(output)
        status = parsed.get("status", "")

        elapsed = time.time() - start_time
        with log_file.open("a", encoding="utf-8") as f:
            f.write("\n" + "-" * 80 + "\n")
            f.write(f"Completed: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Elapsed: {elapsed:.1f}s\n")
            f.write(f"Status: {status}\n")
            f.write(f"Parsed result: {json.dumps(parsed, indent=2)}\n")

        if status != "success" and verbose:
            tail = output[-1200:]
            if tail.strip():
                print("  Last output:", file=sys.stderr, flush=True)
                for ln in tail.splitlines()[-8:]:
                    print(f"    {ln[:160]}", file=sys.stderr, flush=True)

        if status == "success":
            password = parsed.get("password", "")
            name = parsed.get("name", "")
            self.account_repo.save(email, "success", password=password, name=name)

            if tui:
                pwd_display = mask_password(password) if censor else password
                tui.update_worker(
                    worker_id, "SUCCESS", display_email, pwd_display, elapsed
                )

            return "success"

        outcome = self.classify_output(output, parsed)
        self.account_repo.save(email, outcome, error=parsed.get("error", "unknown"))

        error(f"Account {display_email} failed: {outcome}")
        info(f"Full log: {log_file.absolute()}")

        if tui:
            tui.update_worker(worker_id, "FAILED", display_email, outcome, elapsed)

        if outcome == "proxy-dead" and not self_mode:
            self.proxy_repo.mark_used(proxy)

        return outcome

    def _update_tui_from_output(
        self, tui: TUI, worker_id: int, display_email: str, line: str
    ) -> None:
        """Update TUI based on subprocess output line.

        Args:
            tui: TUI instance
            worker_id: Worker ID
            display_email: Display email (possibly masked)
            line: Output line to parse
        """
        if "Navigating to" in line:
            tui.update_worker(worker_id, "RUNNING", display_email, "loading")
        elif "Entering email" in line:
            tui.update_worker(worker_id, "RUNNING", display_email, "email input")
        elif "Redirected to profile" in line:
            tui.update_worker(worker_id, "RUNNING", display_email, "name input")
        elif "verification page" in line:
            tui.update_worker(worker_id, "RUNNING", display_email, "OTP wait")
        elif "verification code found" in line or "Found verification code" in line:
            tui.update_worker(worker_id, "RUNNING", display_email, "OTP found")
        elif "password page" in line:
            tui.update_worker(worker_id, "RUNNING", display_email, "password")
        elif "success page" in line or "workflowResultHandle" in line:
            tui.update_worker(worker_id, "RUNNING", display_email, "success")
