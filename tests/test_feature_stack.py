"""Every feature on at once in a real in-process server: they work together; game-free.

Two synthetic pilots fight with motd, career, announcer and dashboard on.
The dashboard's JSON must show the career feature's leaderboard, and the
announcer's and career's lines must reach the pilots.

    python -I tools/test.py test_feature_stack
"""
import json
import re
import struct
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path

from aoa.host import features
from aoa.host.config import HostConfig
from aoa.protocol.arena import player_tag
from tests.driver import Driver
from tests.support import KEY, Run


class FeatureStackTests(unittest.TestCase):
    def test_all_features_together(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root / "key").write_bytes(KEY)
        config = HostConfig(
            root=root, profile="local-guests", maps=["CTF_arena"], max_players=4, kill_limit=1,
            time_limit_seconds=0, ports={"station": 0, "arena": 0, "tcp": 0},
            features={"motd": {}, "announcer": {}, "dashboard": {"port": 0},
                      "career": {"path": str(root / "career.sqlite")}},
            paths={"key": str(root / "key"), "log": str(root / "host.jsonl"),
                   "status": str(root / "status.json")})
        args = config.validate()["CTF_arena"]
        self.assertEqual(sorted(args.features), ["announcer", "career", "dashboard", "motd"])
        run = Run(config, "CTF_arena", listeners=features.listeners(args.features, args))
        self.addCleanup(run.close)
        driver = Driver(self, run)
        a, b = driver.login(), driver.login()
        driver.pump(lambda: all(c.bodies(0x2C) for c in (a, b)))
        texts = lambda c: b"\n".join(c.bodies(0x21))
        driver.pump(lambda: b"Welcome to Ace of Angels" in texts(a))     # motd
        driver.pump(lambda: b"Cadet" in texts(a))                        # career greeting
        b.send_reliable(run.address("arena"), 0x37, struct.pack("<I", player_tag(a.slot)))
        driver.pump(lambda: b"First blood" in texts(b))                  # announcer
        # The dashboard reads the status file and the career feature's leaderboard.json.
        match = None
        deadline = time.monotonic() + 15
        while match is None and time.monotonic() < deadline:
            match = re.search(r"dashboard on (http://[^/]+/)", run.output.getvalue())
            driver.pump(lambda: True, timeout=1)
        self.assertIsNotNone(match, run.output.getvalue())
        data, deadline = {}, time.monotonic() + 20
        while time.monotonic() < deadline:
            with urllib.request.urlopen(match.group(1) + "api/status.json", timeout=3) as reply:
                data = json.load(reply)
            if (data.get("leaderboard") or {}).get("pilots"):
                break
            driver.pump(lambda: True, timeout=1)
        pilots = data["leaderboard"]["pilots"]
        self.assertEqual(len(pilots), 2, data)
        self.assertEqual(sorted((p["kills"], p["deaths"]) for p in pilots), [(0, 1), (1, 0)])


if __name__ == "__main__":
    unittest.main()
