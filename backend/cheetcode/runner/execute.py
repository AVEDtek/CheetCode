"""Run a player's code in a resource-limited subprocess and collect its raw outputs.

This never sees expected outputs and decides nothing about what passed: grading
happens in runner.py, on the backend. It is shared by the backend's local runner
and by the runner service (service.py), so it imports only the standard library:
the runner service's image ships this package without the rest of the backend.

The subprocess gets resource limits, an empty environment, isolated mode (-I) and
a throwaway working directory. Given `user`, it also runs as that user, which
needs this process to be root. None of that makes the host a security boundary:
code can still read every file its user can read, and use the network.
"""
import json
import math
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Optional

HARNESS = Path(__file__).resolve().parent / "harness.py"
MAX_ERROR_CHARS = 2000
TIME_LIMIT_EXCEEDED = "Time Limit Exceeded"
UNREADABLE_RESULTS = "Could not read test results"


@dataclass(frozen=True)
class Execution:
    # One {"output": value, "error": str | None} per input, unless the run failed as a whole.
    results: list[dict[str, Any]] = field(default_factory=list)
    # Why the run failed as a whole (syntax error, missing function, crash), shown to the player.
    error: Optional[str] = None
    time_limit_exceeded: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def execute(code: str, entrypoint: str, inputs: list[dict[str, Any]], timeout: float,
            user: Optional[str] = None) -> Execution:
    with tempfile.TemporaryDirectory() as tmp:
        solution = Path(tmp) / "solution.py"
        solution.write_text(code.replace("\r\n", "\n").replace("\r", "\n"))
        job = {
            "solution": str(solution),
            "entrypoint": entrypoint,
            "inputs": inputs,
            "cpu_seconds": math.ceil(timeout) + 1,
        }
        try:
            proc = subprocess.run(
                [sys.executable, "-I", str(HARNESS)],
                input=json.dumps(job), capture_output=True, text=True,
                timeout=timeout, cwd=tmp, env={}, **_run_as(user, Path(tmp), solution),
            )
        except subprocess.TimeoutExpired:
            return Execution(error=TIME_LIMIT_EXCEEDED, time_limit_exceeded=True)

    if proc.returncode != 0:
        return Execution(error=proc.stderr.strip()[-MAX_ERROR_CHARS:]
                         or f"Exited with code {proc.returncode}")
    try:
        results = json.loads(proc.stdout)["results"]
    except (ValueError, KeyError, TypeError):
        return Execution(error=UNREADABLE_RESULTS)
    return Execution(results=results)


def _run_as(user: Optional[str], *paths: Path) -> dict[str, Any]:
    """subprocess.run arguments that start the harness as `user`, with only its own group."""
    if user is None:
        return {}
    import pwd  # POSIX-only, and only needed here

    entry = pwd.getpwnam(user)
    for path in paths:  # the job's files, which this process (root) just created
        shutil.chown(path, entry.pw_uid, entry.pw_gid)
    return {"user": entry.pw_uid, "group": entry.pw_gid, "extra_groups": []}
