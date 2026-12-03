"""RemoteRunner against the real runner service, and against a service that is slow, down or broken."""
import json
import logging
import time

import pytest

from cheetcode.config import Settings
from cheetcode.runner.execute import Execution
from cheetcode.runner.runner import (
    RUNNER_BUSY,
    RUNNER_UNAVAILABLE,
    LocalRunner,
    RemoteRunner,
    TestReport,
    grade,
    runner_from_settings,
)
from support.factories import ADD
from support.runner_service import TOKEN, FakeService, real_service, serving

UNREADABLE = TestReport.failure(2, "Could not read test results")


def remote(url, token=TOKEN, request_timeout=10.0):
    return RemoteRunner(url, token, request_timeout)


# --- With the real service


def test_correct_solution_passes():
    with real_service() as url:
        report = remote(url)("def add(a, b):\n    return a + b\n", ADD, 5.0)
    assert report == TestReport(False, False, [3, 0], [True, True])


def test_wrong_answers_and_exceptions_are_graded_here():
    with real_service() as url:
        report = remote(url)("def add(a, b):\n    if a < 0:\n        raise ValueError('neg')\n"
                             "    return a - b\n", ADD, 5.0)
    assert report == TestReport(False, False, [-1, "ValueError: neg"], [False, False])


def test_syntax_error_is_reported():
    with real_service() as url:
        report = remote(url)("def add(a, b:\n", ADD, 5.0)
    assert report.error and "SyntaxError" in report.outputs[0]


@pytest.mark.slow
def test_time_limit_is_reported():
    with real_service() as url:
        report = remote(url)("def add(a, b):\n    while True:\n        pass\n", ADD, 1.0)
    assert report == TestReport.failure(2, "Time Limit Exceeded", time_limit_exceeded=True)


def test_wrong_token_fails_the_run(caplog):
    with real_service() as url, caplog.at_level(logging.ERROR):
        report = remote(url, token="wrong-token-0123456789")("def add(a, b):\n    return a + b\n", ADD, 5.0)
    assert report == TestReport.failure(2, RUNNER_UNAVAILABLE)
    assert "CHEETCODE_RUNNER_TOKEN" in caplog.text


# --- What the backend sends


def test_sends_code_entrypoint_and_inputs_but_never_expected_outputs():
    service = FakeService(body=Execution(results=[{"output": 3, "error": None}] * 2).to_dict())
    with serving(service) as url:
        remote(url)("my code", ADD, 4.0)

    [(method, path, headers, body)] = service.requests
    assert (method, path) == ("POST", "/run")
    assert headers["Authorization"] == f"Bearer {TOKEN}"
    assert json.loads(body) == {"code": "my code", "entrypoint": "add",
                                "inputs": [{"a": 1, "b": 2}, {"a": -1, "b": 1}], "timeout": 4.0}
    assert b"expected" not in body


# --- When the service misbehaves


def test_service_down_fails_the_run_quickly(unused_url):
    start = time.monotonic()
    assert remote(unused_url)("code", ADD, 5.0) == TestReport.failure(2, RUNNER_UNAVAILABLE)
    assert time.monotonic() - start < 2


def test_slow_service_fails_the_run_after_the_request_timeout():
    with serving(FakeService(delay=3)) as url:
        start = time.monotonic()
        report = remote(url, request_timeout=0.5)("code", ADD, 5.0)
        assert time.monotonic() - start < 2
    assert report == TestReport.failure(2, RUNNER_UNAVAILABLE)


def test_busy_service_asks_the_player_to_try_again():
    with serving(FakeService(status=503)) as url:
        assert remote(url)("code", ADD, 5.0) == TestReport.failure(2, RUNNER_BUSY)


@pytest.mark.parametrize("status", [404, 500, 502])
def test_other_http_errors_fail_the_run(status):
    with serving(FakeService(status=status)) as url:
        assert remote(url)("code", ADD, 5.0) == TestReport.failure(2, RUNNER_UNAVAILABLE)


@pytest.mark.parametrize("body", [
    b"<html>not json</html>",
    [],
    {"results": "nope", "error": None, "time_limit_exceeded": False},
    {"results": [], "error": 3, "time_limit_exceeded": False},
    {"results": [], "error": None},
    {"results": [{"output": 3, "error": None}], "error": None, "time_limit_exceeded": False},  # 1 of 2
    {"results": [{"error": None}, {"error": None}], "error": None, "time_limit_exceeded": False},
    {"results": [1, 2], "error": None, "time_limit_exceeded": False},
])
def test_malformed_responses_fail_the_run(body):
    with serving(FakeService(body=body)) as url:
        assert remote(url)("code", ADD, 5.0) == UNREADABLE


# --- Waking the service


def test_warm_up_pings_the_health_check_once_a_minute():
    service = FakeService()
    with serving(service) as url:
        runner = remote(url)
        runner.warm_up()
        runner.warm_up()
        deadline = time.monotonic() + 5
        while not service.requests and time.monotonic() < deadline:
            time.sleep(0.01)
    assert [(m, p) for m, p, _, _ in service.requests] == [("GET", "/healthz")]


def test_warm_up_returns_at_once_and_ignores_a_dead_service(unused_url):
    start = time.monotonic()
    remote(unused_url).warm_up()
    assert time.monotonic() - start < 0.5


# --- Grading and choosing a runner


def test_grade_uses_the_problems_expected_outputs():
    execution = Execution(results=[{"output": 3, "error": None}, {"output": 1, "error": None}])
    assert grade(ADD, execution) == TestReport(False, False, [3, 1], [True, False])


def test_runner_from_settings():
    assert isinstance(runner_from_settings(Settings()), LocalRunner)
    remote_settings = Settings(runner_url="https://runner.example", runner_token=TOKEN)
    assert isinstance(runner_from_settings(remote_settings), RemoteRunner)
