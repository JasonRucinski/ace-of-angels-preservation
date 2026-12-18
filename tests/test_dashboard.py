"""The host's web dashboard: the page and JSON from fixture files, the HTTP rules, and the feature in a real server; game-free.

    python -I tools/test.py test_dashboard
"""
import http.client
import json
import socket
import tempfile
import time
import unittest
from unittest import mock
from html.parser import HTMLParser
from pathlib import Path

from aoa.host import features, ops
from aoa.host.config import ConfigError, HostConfig
from aoa.host.runtime import parse_args
from aoa.host.web import page, serve, snapshot
from aoa.launchers import join
from tests.driver import Driver
from tests.support import KEY, Run

HOSTILE = ['<script>alert(1)</script>', 'Ra"ven\' onmouseover=x', "&amp;<b>", "W" * 300, "tab\tand\x00null"]


def status(**changes):
    data = {"schema": 1, "pid": 4242, "profile": "lan-dogfight", "map": "Arena1a", "match": 3, "max_players": 8,
            "players": [{"slot": 1, "pilot": "Raven", "loaded": True, "kills": 2, "deaths": 1, "ping_ms": 31},
                        {"slot": 2, "pilot": "Kestrel", "loaded": False, "kills": 5, "deaths": 0, "ping_ms": None}],
            "lifecycle": {"kill_limit": 20, "time_limit_s": 600, "match_elapsed_s": 100,
                          "restart_in_s": None, "restart_reason": None}}
    data.update(changes)
    return data


BOARD = {"pilots": [{"name": "Kestrel", "rank": "Wing Commander", "kills": 140, "deaths": 60, "rating": 1612.4},
                    {"name": "Raven", "rank": "Lieutenant", "kills": 42, "deaths": 51, "rating": 1488},
                    {"rank": "no name: skipped"}, "not an object"],
         "matches": [{"map": "Arena1a", "ended_utc": "2026-12-18T14:02:00+00:00", "winner": "Kestrel"},
                     {"map": "CTF_arena", "ended_utc": "2026-12-18T13:40:00+00:00", "winner": None}]}


class Tags(HTMLParser):
    """Every start tag and every script, to prove pilot text never becomes markup."""

    def __init__(self):
        super().__init__()
        self.tags, self.attrs, self.text = [], [], []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.attrs.extend(name for name, _ in attrs)

    def handle_data(self, data):
        self.text.append(data)


class Files(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.status_file = self.root / "lan-dogfight-status.json"
        self.join = snapshot.join_info("lan-dogfight", "192.168.1.5")

    def write(self, data=None, board=None):
        if data is not None:
            ops.write_status(self.status_file, data)
        if board is not None:
            (self.root / "leaderboard.json").write_text(board if isinstance(board, str) else json.dumps(board))

    def data(self):
        return snapshot.snapshot(self.status_file, "Friday Night", self.join)


class SnapshotTests(Files):
    def test_shape(self):
        self.write(status(), BOARD)
        data = self.data()
        self.assertEqual(json.loads(json.dumps(data)), data)  # plain JSON all the way down
        self.assertEqual(set(data), {"schema", "title", "state", "updated_utc", "map", "map_note", "match",
                                     "match_started", "time_left_s", "time_limit_s", "kill_limit", "restart_in_s",
                                     "players", "max_players", "join", "leaderboard"})
        self.assertEqual((data["schema"], data["state"], data["map"], data["map_note"], data["match"]),
                         (1, "running", "Arena1a", "239 objects; main arena", 3))
        self.assertTrue(data["match_started"])
        self.assertIn(data["time_left_s"], (499, 500))
        self.assertEqual([p["pilot"] for p in data["players"]], ["Kestrel", "Raven"])  # best first
        self.assertEqual(data["players"][1], {"slot": 1, "pilot": "Raven", "kills": 2, "deaths": 1,
                                              "ping_ms": 31, "flying": True})
        self.assertEqual([p["name"] for p in data["leaderboard"]["pilots"]], ["Kestrel", "Raven"])
        self.assertEqual(data["leaderboard"]["matches"][1]["winner"], None)

    def test_share_line_is_the_one_the_join_tab_reads(self):
        line = self.join["share_line"]
        self.assertEqual(line, join.share_line("192.168.1.5", "aoalan"))
        target = join.parse(line)
        self.assertEqual((target.address, target.alias), ("192.168.1.5", "aoalan"))
        self.assertIsNone(snapshot.join_info("local-guests", "127.0.0.1")["share_line"])

    def test_missing_stale_and_foreign_status(self):
        self.assertEqual(self.data()["state"], "starting")
        self.assertIsNone(self.data()["leaderboard"])
        self.write(status())
        self.assertEqual(snapshot.snapshot(self.status_file, "x", self.join, pid=1)["players"], [])
        self.assertEqual(snapshot.snapshot(self.status_file, "x", self.join, pid=1)["state"], "starting")
        old = json.loads(self.status_file.read_text())
        old["updated_utc"] = "2020-01-01T00:00:00+00:00"
        self.status_file.write_text(json.dumps(old))
        self.assertEqual(self.data()["state"], "not responding")

    def test_no_match_and_no_limit(self):
        self.write(status(players=[], lifecycle={"kill_limit": 0, "time_limit_s": 0, "match_elapsed_s": None}))
        data = self.data()
        self.assertEqual((data["match_started"], data["time_left_s"], data["players"]), (False, None, []))
        self.assertIn("Be the first", page.render(data))

    def test_bad_leaderboard_is_hidden(self):
        self.write(status())
        for bad in ("{", "[]", '{"pilots": "x"}', "{}"):
            self.write(board=bad)
            self.assertIsNone(self.data()["leaderboard"], bad)
            self.assertNotIn("Leaderboard", page.render(self.data()))

    def test_hostile_names_are_cut_and_escaped(self):
        rows = [{"slot": n, "pilot": name, "loaded": True, "kills": 0, "deaths": 0, "ping_ms": 1}
                for n, name in enumerate(HOSTILE, 1)]
        board = {"pilots": [{"name": name, "rank": name, "kills": 1, "deaths": 1, "rating": 1}
                            for name in HOSTILE],
                 "matches": [{"map": name, "ended_utc": name, "winner": name} for name in HOSTILE]}
        self.write(status(players=rows), board)
        data = self.data()
        names = {p["pilot"] for p in data["players"]}
        self.assertIn("W" * snapshot.NAME_LIMIT, names)
        self.assertIn("tabandnull", names)
        html = page.render(data)
        parser = Tags()
        parser.feed(html)
        self.assertEqual(parser.tags.count("script"), 1)  # the page's own, nothing from a name
        self.assertNotIn("b", parser.tags)
        self.assertNotIn("onmouseover", parser.attrs)
        self.assertIn("<script>alert(1)</script>", "".join(parser.text))
        self.assertNotIn("<script>alert", html)

    def test_title_is_escaped(self):
        html = page.render(snapshot.snapshot(self.status_file, "</title><script>x</script>", self.join))
        self.assertNotIn("<script>x", html)


class HttpTests(Files):
    def setUp(self):
        super().setUp()
        self.write(status(), BOARD)
        self.web = serve.DashboardServer("127.0.0.1", 0, self.data).start()
        self.addCleanup(self.web.stop)

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.web.port, timeout=10)
        self.addCleanup(connection.close)
        connection.request(method, path, body, headers or {})
        response = connection.getresponse()
        return response, response.read()

    def test_routes(self):
        response, body = self.request("GET", "/")
        self.assertEqual(response.status, 200)
        self.assertEqual(response.getheader("Content-Type"), "text/html; charset=utf-8")
        self.assertIn("script-src 'self'", response.getheader("Content-Security-Policy"))
        self.assertEqual(response.getheader("X-Content-Type-Options"), "nosniff")
        self.assertNotIn("Python", response.getheader("Server"))
        html = body.decode()
        for expected in ("Friday Night", "Arena1a", "239 objects; main arena", "Kestrel", "Wing Commander",
                         "Ace of Angels server 192.168.1.5 (name aoalan)", "Recent matches"):
            self.assertIn(expected, html)
        response, body = self.request("GET", "/api/status.json?x=1")
        self.assertEqual((response.status, response.getheader("Content-Type")), (200, "application/json"))
        self.assertEqual(json.loads(body)["players"][0]["pilot"], "Kestrel")
        for path, kind in (("/dashboard.css", "text/css"), ("/dashboard.js", "text/javascript")):
            response, body = self.request("GET", path)
            self.assertEqual(response.status, 200)
            self.assertTrue(response.getheader("Content-Type").startswith(kind))
            self.assertTrue(body)

    def test_unknown_paths_and_other_methods(self):
        for path in ("/index.html", "/api", "/../aoa/host/web/serve.py", "/dashboard.css/", "/serve.py",
                     "/%2e%2e/", "http://example.com/"):
            self.assertEqual(self.request("GET", path)[0].status, 404, path)
        for method in ("POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"):
            response, _ = self.request(method, "/", body=b"x" if method != "HEAD" else None)
            self.assertEqual(response.status, 405, method)
            self.assertEqual(response.getheader("Allow"), "GET")

    def test_oversized_request_is_cut_off(self):
        with self.assertRaises(ConnectionError):  # hung up on, unanswered
            self.request("GET", "/", headers={f"X-Pad-{n}": "p" * 1000 for n in range(20)})
        self.assertEqual(self.request("GET", "/", headers={"X-Pad": "p" * 1000})[0].status, 200)

    def test_slow_request_is_cut_off(self):
        start = time.monotonic()
        with mock.patch.object(serve, "REQUEST_S", 1.0), \
                socket.create_connection(("127.0.0.1", self.web.port), timeout=10) as raw:
            raw.sendall(b"GET / HTTP/1.1\r\nHost: x\r\n")
            self.assertEqual(raw.recv(100), b"")  # the server hangs up without an answer
        self.assertLess(time.monotonic() - start, 4)

    def test_stop_frees_the_port(self):
        port = self.web.port
        self.web.stop()
        with self.assertRaises(OSError):
            socket.create_connection(("127.0.0.1", port), timeout=2).close()


class FeatureTests(unittest.TestCase):
    def test_options(self):
        base = ["k", "l", "--profile", "local-guests", "--status-file", "s.json"]
        self.assertEqual(parse_args(base + ["--feature", "dashboard"], raise_errors=True).features,
                         {"dashboard": {"port": 8080, "title": "Ace of Angels host"}})
        for options, message in (('{"port":"80"}', "port"), ('{"port":70000}', "port"), ('{"port":true}', "port"),
                                 ('{"title":""}', "title"), ('{"title":"' + "x" * 61 + '"}', "title")):
            with self.assertRaisesRegex(ConfigError, message):
                parse_args(base + ["--feature", "dashboard=" + options], raise_errors=True)
        with self.assertRaisesRegex(ConfigError, "status file"):
            parse_args(["k", "l", "--profile", "local-guests", "--feature", "dashboard"], raise_errors=True)
        with self.assertRaisesRegex(ConfigError, "server-list TCP"):
            parse_args(base + ["--tcp", "5034", "--feature", 'dashboard={"port":5034}'], raise_errors=True)

    def test_starts_and_stops_with_a_real_server(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root / "key").write_bytes(KEY)
        config = HostConfig(root=root, profile="local-guests", maps=["CTF_arena"], max_players=4,
                            ports={"station": 0, "arena": 0, "tcp": 0},
                            features={"dashboard": {"port": 0, "title": "Test <host>"}},
                            paths={"key": str(root / "key"), "log": str(root / "host.jsonl"),
                                   "status": str(root / "status.json")})
        args = config.validate()["CTF_arena"]
        made = []
        factories = [lambda host, make=make: made.append(make(host)) or made[-1]
                     for make in features.listeners(args.features, args)]
        run = Run(config, "CTF_arena", listeners=factories)
        self.addCleanup(run.close)
        driver = Driver(self, run)
        pilot = driver.login()
        dashboard = made[0]
        seen = {}

        def fetch():
            if dashboard.web is None:
                return False
            connection = http.client.HTTPConnection("127.0.0.1", dashboard.web.port, timeout=5)
            try:
                connection.request("GET", "/api/status.json")
                seen["data"] = json.loads(connection.getresponse().read())
            finally:
                connection.close()
            return bool(seen["data"]["players"])

        driver.pump(fetch)
        data = seen["data"]
        self.assertEqual(data["state"], "running")
        self.assertEqual(data["title"], "Test <host>")
        self.assertEqual([p["slot"] for p in data["players"]], [pilot.slot])
        self.assertIsNone(data["join"]["share_line"])
        port = dashboard.web.port
        self.assertIn(f"dashboard on http://127.0.0.1:{port}/", run.output.getvalue())
        run.close()
        self.assertIsNone(dashboard.web)
        with self.assertRaises(OSError):
            socket.create_connection(("127.0.0.1", port), timeout=2).close()


if __name__ == "__main__":
    unittest.main()
