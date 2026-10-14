import os

import pytest

from cheetcode.problems import TestCase
from cheetcode.runner.runner import TestReport, run_tests
from support.factories import ADD


def run(code, timeout=5.0):
    return run_tests(code, ADD, timeout)


def test_correct_solution_passes():
    report = run("def add(a, b):\n    return a + b\n")
    assert report == TestReport(False, False, [3, 0], [True, True])
    assert report.all_passed


def test_wrong_answer_reports_outputs():
    report = run("def add(a, b):\n    return a - b\n")
    assert (report.outputs, report.passed, report.all_passed) == ([-1, -2], [False, False], False)


def test_exception_message_is_shown_as_output():
    report = run("def add(a, b):\n    return a / 0\n")
    assert report.outputs == ["ZeroDivisionError: division by zero"] * 2
    assert report.passed == [False, False] and not report.error


def test_prints_do_not_break_results():
    report = run("print('module')\ndef add(a, b):\n    print('debug', a, b)\n    return a + b\n")
    assert report.all_passed


def test_windows_line_endings_are_normalized():
    assert run("def add(a, b):\r\n    return a + b\r\n").all_passed


def test_tuples_compare_equal_to_expected_lists():
    problem = ADD.model_copy(update={"tests": [TestCase(input={"a": 1, "b": 2}, expected=[3])]})
    report = run_tests("def add(a, b):\n    return (a + b,)\n", problem, 5.0)
    assert report.all_passed


def test_unserializable_output_fails_without_crashing():
    report = run("def add(a, b):\n    return {a, b}\n")
    assert report.error is False and report.passed == [False, False]
    assert isinstance(report.outputs[0], str)


def test_syntax_error_shows_only_the_players_code():
    report = run("def add(a, b:\n")
    assert report.error and not report.time_limit_exceeded
    assert "SyntaxError" in report.outputs[0]
    assert "harness" not in report.outputs[0]


def test_missing_entrypoint():
    report = run("def helper():\n    pass\n")
    assert report.outputs == ["Function 'add' is not defined"] * 2


def test_helper_defined_before_entrypoint_is_fine():
    # The old runner called whichever function came first.
    assert run("def helper(x):\n    return x\ndef add(a, b):\n    return helper(a) + b\n").all_passed


def test_forged_stdout_cannot_pass():
    forged = (
        "import json, os, sys\n"
        "print(json.dumps({'results': [{'output': 3, 'error': None}, {'output': 0, 'error': None}]}))\n"
        "sys.stdout.flush()\n"
        "os._exit(0)\n"
    )
    assert not run(forged).all_passed


def test_solution_does_not_see_the_servers_environment(monkeypatch):
    monkeypatch.setenv("CHEETCODE_SECRET", "hunter2")
    report = run("import os\ndef add(a, b):\n    return os.environ.get('CHEETCODE_SECRET')\n")
    assert report.outputs == [None, None]


@pytest.mark.skipif(os.name != "posix", reason="process limits are POSIX-only")
def test_solution_cannot_spawn_processes(tmp_path):
    marker = tmp_path / "spawned"
    run(f"import os\nos.system('touch {marker}')\ndef add(a, b):\n    return a + b\n")
    assert not marker.exists()


@pytest.mark.slow
def test_infinite_loop_times_out():
    report = run("def add(a, b):\n    while True:\n        pass\n", timeout=1.0)
    assert report == TestReport(True, True, ["Time Limit Exceeded"] * 2, [False, False])
