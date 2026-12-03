"""The runner service's HTTP interface: authentication, validation and load limits."""
import json
import os
import urllib.error
import urllib.request

import pytest

from cheetcode.runner.service import (
    BadJob,
    RunnerServer,
    ServiceSettings,
    check_can_switch_user,
    lock_shared_writable_dirs,
    parse_job,
)
from support.runner_service import TOKEN, real_service, serving

JOB = {"code": "def add(a, b):\n    return a + b\n", "entrypoint": "add",
       "inputs": [{"a": 1, "b": 2}], "timeout": 5}


def request(url, path="/run", body=JOB, token=TOKEN, headers=None):
    data = body if isinstance(body, bytes) else json.dumps(body).encode()
    req = urllib.request.Request(url + path, data=data if path == "/run" else None,
                                 headers={**({"Authorization": f"Bearer {token}"} if token else {}),
                                          **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


def test_runs_a_job_and_returns_raw_outputs_only():
    with real_service() as url:
        status, body = request(url)
    assert status == 200
    assert body == {"results": [{"output": 3, "error": None}], "error": None, "time_limit_exceeded": False}


def test_health_check_needs_no_token():
    with real_service() as url:
        assert request(url, "/healthz", token=None) == (200, {"status": "ok"})


@pytest.mark.parametrize("token", [None, "wrong", TOKEN + "x"])
def test_run_needs_the_token(token):
    with real_service() as url:
        assert request(url, token=token)[0] == 401


def test_unknown_paths_are_not_found():
    with real_service() as url:
        assert request(url, "/nope", token=None)[0] == 404


def test_oversized_bodies_are_refused():
    with real_service(max_body_bytes=100) as url:
        assert request(url, body={**JOB, "code": "x" * 200})[0] == 413


def test_invalid_jobs_are_refused():
    with real_service() as url:
        status, body = request(url, body={**JOB, "entrypoint": "not a name"})
    assert status == 400 and "entrypoint" in body["message"]


def test_busy_service_answers_503():
    server = RunnerServer(ServiceSettings(token=TOKEN, host="127.0.0.1", port=0,
                                          concurrency=1, queue_seconds=0.1))
    with serving(server) as url:
        server.slots.acquire()  # a run is in progress
        try:
            assert request(url)[0] == 503
        finally:
            server.slots.release()
        assert request(url)[0] == 200


@pytest.mark.parametrize("job, message", [
    (b"not json", "JSON"),
    ([], "object"),
    ({**JOB, "code": 3}, "code"),
    ({**JOB, "entrypoint": "os.system"}, "entrypoint"),
    ({**JOB, "inputs": [1]}, "inputs"),
    ({**JOB, "inputs": {"a": 1}}, "inputs"),
    ({**JOB, "timeout": 0}, "timeout"),
    ({**JOB, "timeout": True}, "timeout"),
    ({**JOB, "timeout": "5"}, "timeout"),
])
def test_parse_job_rejects(job, message):
    with pytest.raises(BadJob, match=message):
        parse_job(job if isinstance(job, bytes) else json.dumps(job).encode(), 10)


def test_parse_job_caps_the_timeout():
    assert parse_job(json.dumps({**JOB, "timeout": 600}).encode(), 10)["timeout"] == 10


def test_settings_from_env():
    settings = ServiceSettings.from_env({
        "CHEETCODE_RUNNER_TOKEN": TOKEN, "CHEETCODE_RUNNER_USER": "sandbox", "PORT": "10000",
        "CHEETCODE_RUNNER_CONCURRENCY": "3", "CHEETCODE_RUNNER_MAX_TIMEOUT_SECONDS": "7",
    })
    assert (settings.user, settings.port, settings.concurrency, settings.max_timeout_seconds) == (
        "sandbox", 10000, 3, 7.0)
    assert TOKEN not in repr(settings)


@pytest.mark.parametrize("token", [None, "", "short"])
def test_settings_need_a_long_enough_token(token):
    env = {} if token is None else {"CHEETCODE_RUNNER_TOKEN": token}
    with pytest.raises(ValueError, match="CHEETCODE_RUNNER_TOKEN"):
        ServiceSettings.from_env(env)


@pytest.mark.skipif(os.name != "posix" or os.geteuid() == 0, reason="needs a non-root POSIX user")
def test_switching_user_needs_root():
    with pytest.raises(SystemExit, match="root"):
        check_can_switch_user(ServiceSettings(token=TOKEN, user="nobody"))


@pytest.mark.skipif(os.name != "posix", reason="POSIX permissions")
def test_shared_writable_dirs_are_locked_against_other_users(tmp_path):
    shared, private = tmp_path / "shared", tmp_path / "private"
    shared.mkdir(mode=0o777)
    shared.chmod(0o1777)  # like /tmp
    private.mkdir(mode=0o750)

    lock_shared_writable_dirs((str(shared), str(private), str(tmp_path / "missing")))

    assert shared.stat().st_mode & 0o7777 == 0o711
    assert private.stat().st_mode & 0o7777 == 0o750  # not world-writable: left alone
