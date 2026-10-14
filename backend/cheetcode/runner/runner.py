"""Run a player's code against a problem's test cases in a separate Python process.

The subprocess gets resource limits, an empty environment, isolated mode (-I) and
a throwaway working directory. That stops accidents and casual abuse; it is not
a security boundary against a determined attacker. Deploy the backend in a
container without network access, as a non-root user, for real isolation.
"""
import json
import math
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cheetcode.problems import Problem

HARNESS = Path(__file__).resolve().parent / "harness.py"
MAX_ERROR_CHARS = 2000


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


def run_tests(code: str, problem: Problem, timeout: float) -> TestReport:
    n = len(problem.tests)
    with tempfile.TemporaryDirectory() as tmp:
        solution = Path(tmp) / "solution.py"
        solution.write_text(code.replace("\r\n", "\n").replace("\r", "\n"))
        job = {
            "solution": str(solution),
            "entrypoint": problem.entrypoint,
            "inputs": [t.input for t in problem.tests],
            "cpu_seconds": math.ceil(timeout) + 1,
        }
        try:
            proc = subprocess.run(
                [sys.executable, "-I", str(HARNESS)],
                input=json.dumps(job), capture_output=True, text=True,
                timeout=timeout, cwd=tmp, env={},
            )
        except subprocess.TimeoutExpired:
            return TestReport.failure(n, "Time Limit Exceeded", time_limit_exceeded=True)

    if proc.returncode != 0:
        message = proc.stderr.strip()[-MAX_ERROR_CHARS:] or f"Exited with code {proc.returncode}"
        return TestReport.failure(n, message)

    try:
        results = json.loads(proc.stdout)["results"]
        if len(results) != n:
            raise ValueError("wrong number of results")
    except (ValueError, KeyError, TypeError):
        return TestReport.failure(n, "Could not read test results")

    # A case that raised shows its error message where the output would be.
    outputs = [r["output"] if r["error"] is None else r["error"] for r in results]
    passed = [r["error"] is None and r["output"] == t.expected
              for r, t in zip(results, problem.tests)]
    return TestReport(False, False, outputs, passed)
