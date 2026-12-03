"""Runner services for tests: the real one in a thread, and a fake that misbehaves on cue."""
import contextlib
import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from cheetcode.runner.service import RunnerServer, ServiceSettings

TOKEN = "test-token-0123456789"


@contextlib.contextmanager
def serving(server):
    """Serve `server` from a thread; yields its base URL."""
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = server.server_address[:2]
        yield f"http://{host}:{port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)


def real_service(**overrides):
    return serving(RunnerServer(ServiceSettings(token=TOKEN, host="127.0.0.1", port=0, **overrides)))


class FakeService(ThreadingHTTPServer):
    """Answers every request with `status` and `body` after `delay` seconds; records requests."""

    daemon_threads = True

    def __init__(self, status=200, body=b"{}", delay=0.0):
        self.status, self.body, self.delay = status, body, delay
        self.requests = []  # (method, path, headers, body)
        super().__init__(("127.0.0.1", 0), _FakeHandler)


class _FakeHandler(BaseHTTPRequestHandler):
    server: FakeService

    def do_GET(self):
        self._answer(b"")

    def do_POST(self):
        self._answer(self.rfile.read(int(self.headers.get("Content-Length", 0))))

    def _answer(self, request_body):
        self.server.requests.append((self.command, self.path, dict(self.headers), request_body))
        time.sleep(self.server.delay)
        body = self.server.body
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        try:
            self.send_response(self.server.status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except OSError:  # the client gave up waiting
            pass

    def log_message(self, *args):
        pass


def unused_url():
    """A URL nothing listens on."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return f"http://127.0.0.1:{s.getsockname()[1]}"
