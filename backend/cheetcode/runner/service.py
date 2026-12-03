"""The runner service: runs player code on behalf of a backend on another host.

Start it with `python -m cheetcode.runner.service`; see runner/Dockerfile and the
README for deployment. It holds no problems and no expected outputs: the backend
sends code, the entrypoint name and test inputs, and gets back the raw outputs to
grade itself. Its only secret is the token, and player code runs as a separate,
unprivileged user (CHEETCODE_RUNNER_USER) so that it can't read it.

    POST /run       Authorization: Bearer <token>
                    {"code": str, "entrypoint": str, "inputs": [{...}], "timeout": number}
                 →  200 {"results": [...], "error": str | null, "time_limit_exceeded": bool}
                    400 bad job, 401 bad token, 413 too large, 503 busy
    GET  /healthz   200, no token needed: Render's health check, and how the backend wakes it

Only the standard library is used, so the image needs nothing but this package.
"""
import hmac
import json
import logging
import os
import stat
import sys
import threading
from dataclasses import dataclass, field
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Optional

from cheetcode.runner.execute import execute

log = logging.getLogger("cheetcode.runner.service")

MIN_TOKEN_LENGTH = 16
# Directories every user can write to, in the image or mounted by the host. Player code
# may write only to its own job directory.
# Not /opt/render-ssh, which Render mounts writable by everyone: locking it broke Render's
# port detection, so deploys failed with "no open ports detected" though the service was up.
SHARED_WRITABLE_DIRS = ("/tmp", "/var/tmp", "/dev/shm", "/run/lock", "/dev/mqueue")


@dataclass(frozen=True)
class ServiceSettings:
    token: str = field(repr=False)
    # Run player code as this user. Needs this process to be root. None runs it as
    # this process's own user, which can read the token: development only.
    user: Optional[str] = None
    host: str = "0.0.0.0"
    port: int = 8080
    max_timeout_seconds: float = 10.0
    # Runs at once; each may use up to 512 MiB (harness.MEMORY_BYTES).
    concurrency: int = 2
    # How long a request waits for a free slot before getting 503.
    queue_seconds: float = 10.0
    max_body_bytes: int = 256 * 1024

    @classmethod
    def from_env(cls, env: Any = os.environ) -> "ServiceSettings":
        defaults = cls(token="")
        token = env.get("CHEETCODE_RUNNER_TOKEN", "")
        if len(token) < MIN_TOKEN_LENGTH:
            raise ValueError(f"CHEETCODE_RUNNER_TOKEN must be set, at least {MIN_TOKEN_LENGTH} characters")
        return cls(
            token=token,
            user=env.get("CHEETCODE_RUNNER_USER") or None,
            host=env.get("HOST", defaults.host),
            port=int(env.get("PORT", defaults.port)),
            max_timeout_seconds=float(env.get("CHEETCODE_RUNNER_MAX_TIMEOUT_SECONDS",
                                              defaults.max_timeout_seconds)),
            concurrency=int(env.get("CHEETCODE_RUNNER_CONCURRENCY", defaults.concurrency)),
        )


class BadJob(ValueError):
    pass


def parse_job(body: bytes, max_timeout: float) -> dict[str, Any]:
    try:
        job = json.loads(body)
    except ValueError:
        raise BadJob("body is not JSON") from None
    if not isinstance(job, dict):
        raise BadJob("body must be an object")
    code, entrypoint, inputs, timeout = (job.get(k) for k in ("code", "entrypoint", "inputs", "timeout"))
    if not isinstance(code, str):
        raise BadJob("code must be a string")
    if not isinstance(entrypoint, str) or not entrypoint.isidentifier():
        raise BadJob("entrypoint must be a function name")
    if not isinstance(inputs, list) or not all(isinstance(i, dict) for i in inputs):
        raise BadJob("inputs must be a list of objects")
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not timeout > 0:
        raise BadJob("timeout must be a positive number")
    return {"code": code, "entrypoint": entrypoint, "inputs": inputs,
            "timeout": min(float(timeout), max_timeout)}


class RunnerServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, settings: ServiceSettings):
        self.settings = settings
        self.slots = threading.BoundedSemaphore(settings.concurrency)
        super().__init__((settings.host, settings.port), Handler)


class Handler(BaseHTTPRequestHandler):
    server: RunnerServer
    protocol_version = "HTTP/1.1"

    def do_GET(self) -> None:
        if self.path == "/healthz":
            self._reply(HTTPStatus.OK, {"status": "ok"})
        else:
            self._reply(HTTPStatus.NOT_FOUND, {"message": "Not found"})

    def do_POST(self) -> None:
        settings = self.server.settings
        if self.path != "/run":
            self._reply(HTTPStatus.NOT_FOUND, {"message": "Not found"})
            return
        expected = f"Bearer {settings.token}".encode()
        if not hmac.compare_digest(self.headers.get("Authorization", "").encode(), expected):
            self._reply(HTTPStatus.UNAUTHORIZED, {"message": "Bad token"})
            return
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            self._reply(HTTPStatus.LENGTH_REQUIRED, {"message": "Content-Length required"})
            return
        if not 0 <= length <= settings.max_body_bytes:
            self._reply(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"message": "Body too large"})
            return
        try:
            job = parse_job(self.rfile.read(length), settings.max_timeout_seconds)
        except BadJob as e:
            self._reply(HTTPStatus.BAD_REQUEST, {"message": str(e)})
            return

        if not self.server.slots.acquire(timeout=settings.queue_seconds):
            self._reply(HTTPStatus.SERVICE_UNAVAILABLE, {"message": "Busy"})
            return
        try:
            execution = execute(job["code"], job["entrypoint"], job["inputs"], job["timeout"],
                                user=settings.user)
        finally:
            self.server.slots.release()
        self._reply(HTTPStatus.OK, execution.to_dict())

    def _reply(self, status: HTTPStatus, body: dict[str, Any]) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        if status != HTTPStatus.OK:
            self.send_header("Connection", "close")
            self.close_connection = True
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args: Any) -> None:
        log.info("%s %s", self.address_string(), format % args)


def check_can_switch_user(settings: ServiceSettings) -> None:
    if settings.user is None:
        log.warning("CHEETCODE_RUNNER_USER is not set: player code runs as this process's user "
                    "and can read CHEETCODE_RUNNER_TOKEN. Use this only for development.")
    elif os.geteuid() != 0:
        raise SystemExit(f"CHEETCODE_RUNNER_USER={settings.user} needs the service to run as root")


def lock_shared_writable_dirs(paths: tuple[str, ...] = SHARED_WRITABLE_DIRS) -> None:
    """Take away other users' write access to `paths`, so player code can't leave files behind.

    The Dockerfile locks /tmp and /var/tmp too, but hosts mount fresh, world-writable
    directories when the container starts (Render does for /tmp), so this runs
    as root at startup. Root, and so the host's own tooling, can still write to them.
    """
    for path in paths:
        try:
            if os.stat(path).st_mode & stat.S_IWOTH:
                os.chmod(path, 0o711)
                log.info("Made %s writable by root only", path)
        except FileNotFoundError:
            continue
        except OSError as e:
            log.warning("Player code can write to %s: %s", path, e)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    try:
        settings = ServiceSettings.from_env()
    except ValueError as e:
        sys.exit(str(e))
    check_can_switch_user(settings)
    if settings.user is not None:
        lock_shared_writable_dirs()
    server = RunnerServer(settings)
    log.info("Runner service on http://%s:%s", settings.host, settings.port)
    server.serve_forever()


if __name__ == "__main__":
    main()
