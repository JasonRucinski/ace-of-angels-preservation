"""A small read-only HTTP server for the dashboard, standard library only.

GET on four fixed routes; every other method gets 405 and every other path
404. Nothing is read from disk by request path. Each request may send at
most REQUEST_BYTES of request line and headers within REQUEST_S seconds,
and at most CONNECTIONS are served at once (more are closed unanswered).
"""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from aoa.host.web import page

HERE = Path(__file__).resolve().parent
REQUEST_BYTES = 8192
REQUEST_S = 5.0
CONNECTIONS = 16
HEADERS = {
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": "default-src 'none'; style-src 'self'; script-src 'self'; connect-src 'self'; "
                               "base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
}


class Limited:
    """The request's input stream, cut off after REQUEST_BYTES or REQUEST_S."""

    def __init__(self, stream, connection):
        self.stream, self.connection = stream, connection
        self.deadline, self.left = time.monotonic() + REQUEST_S, REQUEST_BYTES

    def readline(self, limit=-1):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0 or self.left <= 0:
            raise TimeoutError("request too slow or too large")  # the handler closes the connection
        self.connection.settimeout(remaining)
        limit = self.left if limit is None or limit < 0 else min(limit, self.left)
        line = self.stream.readline(limit)
        self.left -= len(line)
        return line

    def __getattr__(self, name):
        return getattr(self.stream, name)


class Handler(BaseHTTPRequestHandler):
    server_version = "aoa-dashboard"
    sys_version = ""
    timeout = REQUEST_S

    def setup(self):
        super().setup()
        self.rfile = Limited(self.rfile, self.connection)

    def log_message(self, format, *args):  # noqa: A002 - the base class's name
        pass

    def send(self, code, body, content_type, extra=()):
        self.send_response(code)
        for name, value in [*HEADERS.items(), ("Content-Type", content_type),
                            ("Content-Length", str(len(body))), *extra]:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802 - the base class's name
        route = self.path.split("?", 1)[0]
        if route not in ROUTES:
            self.send(404, b"Not found\n", "text/plain; charset=utf-8")
            return
        try:
            code, body, content_type, extra = ROUTES[route](self.server)
        except Exception:  # noqa: BLE001 - a page fault must not reach the game
            code, body, content_type, extra = 500, b"Dashboard error\n", "text/plain; charset=utf-8", ()
        self.send(code, body, content_type, extra)

    def refuse(self):
        self.send(405, b"Only GET\n", "text/plain; charset=utf-8", [("Allow", "GET")])

    do_HEAD = do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = do_TRACE = do_CONNECT = refuse


def asset(name, content_type):
    body = (HERE / name).read_bytes()
    return lambda server: (200, body, content_type, ())


ROUTES = {
    "/": lambda server: (200, page.render(server.data()).encode("utf-8"), "text/html; charset=utf-8", ()),
    "/api/status.json": lambda server: (200, (json.dumps(server.data(), indent=1) + "\n").encode("utf-8"),
                                        "application/json", [("Access-Control-Allow-Origin", "*")]),
    "/dashboard.css": asset("dashboard.css", "text/css; charset=utf-8"),
    "/dashboard.js": asset("dashboard.js", "text/javascript; charset=utf-8"),
}


class DashboardServer(ThreadingHTTPServer):
    """Serves `data()` (a snapshot.snapshot callable) on address:port from a daemon thread."""

    daemon_threads = True
    request_queue_size = CONNECTIONS

    def __init__(self, address, port, data):
        super().__init__((address, port), Handler)
        self.data = data
        self.slots = threading.BoundedSemaphore(CONNECTIONS)
        self.thread = threading.Thread(target=self.serve_forever, kwargs={"poll_interval": 0.25},
                                       name="host-dashboard", daemon=True)

    @property
    def port(self):
        return self.server_address[1]

    def start(self):
        self.thread.start()
        return self

    def stop(self):
        if self.thread.is_alive():
            self.shutdown()
            self.thread.join(5)
        self.server_close()

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()

    def handle_error(self, request, client_address):
        pass  # a broken connection is the client's problem; keep the host's output clean
