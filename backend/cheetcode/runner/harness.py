"""Runs inside the test subprocess, started with `python -I harness.py`.

Reads a job from stdin, applies resource limits, imports the player's solution
and calls its entrypoint once per test input. Writes only *outputs* back; the
parent process decides what passed, so code that prints a fake result can't
mark itself correct. Anything the solution prints is discarded.

Job:    {"solution": path, "entrypoint": name, "inputs": [{...}], "cpu_seconds": int}
Result: {"results": [{"output": value, "error": str | null}, ...]}
"""
import contextlib
import copy
import importlib.util
import json
import os
import sys
import traceback

MEMORY_BYTES = 512 * 1024 * 1024
FILE_BYTES = 1024 * 1024


def apply_limits(cpu_seconds):
    try:
        import resource
    except ImportError:  # not available on Windows
        return
    limits = [
        ("RLIMIT_CPU", cpu_seconds),
        ("RLIMIT_AS", MEMORY_BYTES),
        ("RLIMIT_FSIZE", FILE_BYTES),
        ("RLIMIT_NPROC", 0),  # no fork/exec
        ("RLIMIT_NOFILE", 64),
    ]
    for name, value in limits:
        limit = getattr(resource, name, None)
        if limit is None:
            continue
        with contextlib.suppress(ValueError, OSError):  # macOS refuses some limits
            resource.setrlimit(limit, (value, value))


def to_json_value(value):
    try:
        json.dumps(value)
        return value
    except (TypeError, ValueError):
        return repr(value)


def fail_with_solution_traceback(exc, solution_path):
    """Exit with a traceback that shows only the player's code, not the harness."""
    frames = [f for f in traceback.extract_tb(exc.__traceback__) if f.filename == solution_path]
    lines = ["Traceback (most recent call last):\n", *traceback.format_list(frames)] if frames else []
    lines += traceback.format_exception_only(type(exc), exc)
    sys.stderr.write("".join(lines))
    sys.exit(1)


def main():
    job = json.load(sys.stdin)
    apply_limits(job["cpu_seconds"])

    # Keep a private handle on stdout for the results, then send fd 1 and
    # sys.stdout to /dev/null so the solution's prints go nowhere.
    results_out = os.fdopen(os.dup(1), "w")
    devnull = os.open(os.devnull, os.O_WRONLY)
    os.dup2(devnull, 1)
    sys.stdout = open(os.devnull, "w")  # noqa: SIM115 - must outlive this function

    spec = importlib.util.spec_from_file_location("solution", job["solution"])
    solution = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(solution)
    except BaseException as e:
        fail_with_solution_traceback(e, job["solution"])

    func = getattr(solution, job["entrypoint"], None)
    if not callable(func):
        sys.exit(f"Function '{job['entrypoint']}' is not defined")

    results = []
    for args in job["inputs"]:
        try:
            output = func(**copy.deepcopy(args))
            results.append({"output": to_json_value(output), "error": None})
        except (Exception, SystemExit) as e:
            results.append({"output": None, "error": f"{type(e).__name__}: {e}"})

    results_out.write(json.dumps({"results": results}))
    results_out.flush()


if __name__ == "__main__":
    main()
