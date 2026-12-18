"""A read-only web page for the host: who is playing, the leaderboard and how to join.

The page and its JSON (/api/status.json) are built from the status file and
leaderboard.json beside it (aoa/host/web/snapshot.py), never from the
server's fields. It is public on whatever network the host binds: anyone
who can reach the host's address can read it. It shows pilot names and
scores, never addresses other than the host's own.
"""
import os

from aoa.host.web import snapshot
from aoa.host.web.serve import DashboardServer

SUMMARY = "a read-only web page and JSON of who is playing and how to join"
DEFAULTS = {"port": 8080, "title": "Ace of Angels host"}
TITLE_LIMIT = 60


def check(options, args):
    port, title = options["port"], options["title"]
    if not isinstance(port, int) or isinstance(port, bool) or not 0 <= port <= 65535:
        raise ValueError("port must be a whole number 0..65535 (0 picks a free one)")
    if port and port == getattr(args, "tcp", None):
        raise ValueError(f"port {port} is the server-list TCP port")
    if not isinstance(title, str) or not title.strip() or len(title) > TITLE_LIMIT or not title.isprintable():
        raise ValueError(f"title must be printable text of 1..{TITLE_LIMIT} characters")
    if getattr(args, "status_file", None) is None:
        raise ValueError("needs the status file (--status-file; the host window and headless host set it)")


class Dashboard:
    """Starts the web server on the first tick, stops it with the server."""

    def __init__(self, options, args):
        self.address, self.port = args.bind_address, options["port"]
        status_file, join = args.status_file, snapshot.join_info(args.profile, args.bind_address)
        title, pid = options["title"].strip(), os.getpid()
        self.data = lambda: snapshot.snapshot(status_file, title, join, pid)
        self.web, self.tried = None, False

    def on_tick(self, now):
        if self.tried:
            return
        self.tried = True
        try:
            self.web = DashboardServer(self.address, self.port, self.data).start()
        except OSError as error:
            print(f"dashboard not started on {self.address}:{self.port}: {error}", flush=True)
            return
        print(f"dashboard on http://{self.address}:{self.web.port}/", flush=True)

    def on_stop(self):
        if self.web is not None:
            self.web.stop()
            self.web = None


def listener(options, args):
    return lambda host: Dashboard(options, args)
