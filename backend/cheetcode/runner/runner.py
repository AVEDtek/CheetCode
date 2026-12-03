"""Run a player's code against a problem's test cases and grade the outputs.

Two runners execute code; neither is given the expected outputs, and grading
always happens here, on the backend:

- RemoteRunner sends the code and test inputs to the runner service (service.py)
  on another host. Use it in production.
- LocalRunner runs the code in a subprocess on this host. Code run this way can
  read the backend's files, including every problem's expected outputs, so it is
  for development and tests only.
"""
import json
import logging
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from http.client import HTTPException
from typing import Any, Optional, Protocol

from cheetcode.config import Settings
from cheetcode.problems import Problem
from cheetcode.runner.execute import TIME_LIMIT_EXCEEDED, UNREADABLE_RESULTS, Execution, execute

log = logging.getLogger(__name__)

RUNNER_UNAVAILABLE = "The test runner is unavailable or waking up. Try again in a moment."
RUNNER_BUSY = "The test runner is busy. Try again in a moment."


@dataclass(frozen=True)
class TestReport:
    __test__ = False  # not a pytest test class

    error: bool
    time_limit_exceeded: bool
    outputs: list[Any]
    passed: list[bool]

    @property
    def all_passed(self) -> bool:
        return not self.error and bool(self.passed) and all(self.passed)

    @classmethod
    def failure(cls, n: int, message: str, time_limit_exceeded: bool = False) -> "TestReport":
        return cls(True, time_limit_exceeded, [message] * n, [False] * n)


def grade(problem: Problem, execution: Execution) -> TestReport:
    n = len(problem.tests)
    if execution.time_limit_exceeded:
        return TestReport.failure(n, TIME_LIMIT_EXCEEDED, time_limit_exceeded=True)
    if execution.error is not None:
        return TestReport.failure(n, execution.error)

    results = execution.results
    if len(results) != n or not all(
        isinstance(r, dict) and "output" in r and (r.get("error") is None or isinstance(r["error"], str))
        for r in results
    ):
        return TestReport.failure(n, UNREADABLE_RESULTS)

    # A case that raised shows its error message where the output would be.
    outputs = [r["output"] if r.get("error") is None else r["error"] for r in results]
    passed = [r.get("error") is None and r["output"] == t.expected
              for r, t in zip(results, problem.tests)]
    return TestReport(False, False, outputs, passed)


def run_tests(code: str, problem: Problem, timeout: float) -> TestReport:
    """Run and grade `code` on this host (see LocalRunner)."""
    return grade(problem, execute(code, problem.entrypoint, [t.input for t in problem.tests], timeout))


class Runner(Protocol):
    def __call__(self, code: str, problem: Problem, timeout: float) -> TestReport:
        """Run `code` against `problem`'s tests. Blocks; never raises for the code's or runner's faults."""

    def warm_up(self) -> None:
        """Hint that tests will run soon. Returns at once."""


class LocalRunner:
    """Runs code in a subprocess on this host. Development and tests only."""

    def __call__(self, code: str, problem: Problem, timeout: float) -> TestReport:
        return run_tests(code, problem, timeout)

    def warm_up(self) -> None:
        pass


class RemoteRunner:
    """Runs code on the runner service and grades its outputs here.

    If the service is slow, asleep or down, the run fails with a message telling
    the player to try again; the game carries on.
    """

    # Render's free services take up to about a minute to wake from sleep.
    WARM_UP_TIMEOUT_SECONDS = 90.0
    WARM_UP_INTERVAL_SECONDS = 60.0

    def __init__(self, url: str, token: str, request_timeout: float):
        self._url = url.rstrip("/")
        self._token = token
        self._request_timeout = request_timeout
        self._last_warm_up = -float("inf")
        self._warm_up_lock = threading.Lock()

    def __call__(self, code: str, problem: Problem, timeout: float) -> TestReport:
        n = len(problem.tests)
        body = json.dumps({
            "code": code,
            "entrypoint": problem.entrypoint,
            "inputs": [t.input for t in problem.tests],
            "timeout": timeout,
        }).encode()
        request = urllib.request.Request(f"{self._url}/run", data=body, method="POST", headers={
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
        })
        try:
            with urllib.request.urlopen(request, timeout=self._request_timeout) as response:
                data = json.load(response)
        except urllib.error.HTTPError as e:
            if e.code == 503:
                return TestReport.failure(n, RUNNER_BUSY)
            log.error("Runner service answered HTTP %s%s", e.code,
                      " (check CHEETCODE_RUNNER_TOKEN)" if e.code == 401 else "")
            return TestReport.failure(n, RUNNER_UNAVAILABLE)
        except (OSError, HTTPException) as e:  # unreachable, timed out, connection dropped
            log.warning("Runner service unavailable: %r", e)
            return TestReport.failure(n, RUNNER_UNAVAILABLE)
        except ValueError:
            log.error("Runner service sent a response that isn't JSON")
            return TestReport.failure(n, UNREADABLE_RESULTS)

        execution = _execution_from(data)
        if execution is None:
            log.error("Runner service sent a malformed response")
            return TestReport.failure(n, UNREADABLE_RESULTS)
        return grade(problem, execution)

    def warm_up(self) -> None:
        """Wake the service in the background, so it's up by the time someone runs tests."""
        with self._warm_up_lock:
            now = time.monotonic()
            if now - self._last_warm_up < self.WARM_UP_INTERVAL_SECONDS:
                return
            self._last_warm_up = now
        threading.Thread(target=self._ping, name="runner-warm-up", daemon=True).start()

    def _ping(self) -> None:
        try:
            with urllib.request.urlopen(f"{self._url}/healthz", timeout=self.WARM_UP_TIMEOUT_SECONDS):
                pass
        except (OSError, HTTPException) as e:
            log.warning("Runner service did not answer a warm-up request: %r", e)


def _execution_from(data: Any) -> Optional[Execution]:
    if not isinstance(data, dict):
        return None
    results, error, tle = data.get("results"), data.get("error"), data.get("time_limit_exceeded")
    if not isinstance(results, list) or not isinstance(tle, bool) or not (
            error is None or isinstance(error, str)):
        return None
    return Execution(results=results, error=error, time_limit_exceeded=tle)


def runner_from_settings(settings: Settings) -> Runner:
    if settings.runner_url and settings.runner_token:
        log.info("Running player code on the runner service at %s", settings.runner_url)
        return RemoteRunner(settings.runner_url, settings.runner_token,
                            settings.runner_request_timeout_seconds)
    log.warning("Running player code on this host because CHEETCODE_RUNNER_URL is not set. "
                "It can read the problem bank, so use this only for development.")
    return LocalRunner()
