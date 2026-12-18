"""The server's game events reach listeners, and a failing listener cannot stop the game; game-free.

    python -I tools/test.py test_events
"""
import struct
import tempfile
import unittest
from pathlib import Path

from aoa.host import console, ops
from aoa.host.config import HostConfig
from aoa.host.events import Events
from aoa.protocol.arena import player_tag
from tests.support import KEY, Run
from tests.driver import Driver


class Recorder:
    def __init__(self, host):
        self.host, self.seen = host, []

    def on_join(self, slot, pilot):
        self.seen.append(("join", slot))
        self.host.say(f"welcome {pilot}", {slot})

    def on_kill(self, killer, victim, killer_pilot, victim_pilot):
        self.seen.append(("kill", killer, victim))

    def on_match_start(self, number):
        self.seen.append(("match_start", number))

    def on_match_end(self, number, kills, deaths, pilots, reason):
        self.seen.append(("match_end", number, kills, deaths, reason))

    def on_leave(self, slot, pilot, reason):
        self.seen.append(("leave", slot))

    def on_stop(self):
        self.seen.append(("stop",))


class Broken:
    def __init__(self, host):
        self.calls = 0

    def on_tick(self, now):
        self.calls += 1
        raise RuntimeError("feature bug")


class EventsTests(unittest.TestCase):
    def test_failing_listener_is_removed_and_logged(self):
        logged = []
        events = Events(logged.append)
        broken = events.add(Broken(None))
        events.emit("tick", now=1.0)
        events.emit("tick", now=2.0)
        self.assertEqual(broken.calls, 1)
        self.assertEqual(logged[0]["event"], "listener_failed")
        self.assertIn("feature bug", logged[0]["error"])

    def test_listener_without_a_hook_is_skipped(self):
        events = Events()
        events.add(object())
        events.emit("kill", killer=1, victim=2, killer_pilot="a", victim_pilot="b")

    def test_console_lines_reach_a_feature_after_the_built_in_commands(self):
        class Top:
            CONSOLE_HELP = "top"

            def on_console(self, line):
                return "1. Raven" if line == "top" else None

        class Faulty:
            def on_console(self, line):
                raise RuntimeError("console bug")

        logged = []
        server = type("Server", (), {})()
        server.events = Events(logged.append)
        server.events.add(Faulty())
        server.events.add(Top())
        self.assertEqual(console.command(server, " top \n", 0), "1. Raven")
        self.assertEqual(logged[0]["hook"], "on_console")  # the faulty one is off; the game went on
        self.assertEqual(console.command(server, "nope", 0), ops.HELP)
        self.assertEqual(console.command(server, "help", 0), ops.HELP + " | top")
        self.assertIsNone(server.events.ask("console", line="other"))

    def test_events_from_a_real_server(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root / "key").write_bytes(KEY)
        config = HostConfig(root=root, profile="local-guests", maps=["CTF_arena"], terrain=True,
                            sustained_delivery=True, kill_limit=1, time_limit_seconds=0, max_players=4,
                            ports={"station": 0, "arena": 0, "tcp": 0},
                            paths={"key": str(root / "key"), "log": str(root / "host.jsonl"),
                                   "status": str(root / "status.json")})
        recorders, brokens = [], []
        run = Run(config, "CTF_arena", listeners=[lambda h: recorders.append(Recorder(h)) or recorders[-1],
                                                  lambda h: brokens.append(Broken(h)) or brokens[-1]])
        self.addCleanup(run.close)
        driver = Driver(self, run)
        a, b = driver.login(), driver.login()
        driver.pump(lambda: all(c.bodies(0x2C) for c in (a, b)))
        driver.pump(lambda: any(b"welcome" in body for body in a.bodies(0x21)))
        b.send_reliable(run.address("arena"), 0x37, struct.pack("<I", player_tag(a.slot)))
        driver.pump(lambda: any(e[0] == "match_end" for e in recorders[0].seen))
        seen = recorders[0].seen
        self.assertEqual([e for e in seen if e[0] == "join"], [("join", a.slot), ("join", b.slot)])
        self.assertIn(("kill", a.slot, b.slot), seen)
        end = next(e for e in seen if e[0] == "match_end")
        self.assertEqual((end[2], end[3], end[4]), ({a.slot: 1}, {b.slot: 1}, "kill limit"))
        self.assertEqual([e for e in seen if e[0] == "match_start"], [("match_start", 1), ("match_start", 2)])
        self.assertEqual(brokens[0].calls, 1)  # removed after its first fault; the game went on
        self.assertIn('"listener_failed"', Path(config.paths["log"]).read_text())
        self.assertNotIn(("stop",), seen)
        run.close()
        self.assertEqual(recorders[0].seen[-1], ("stop",))


if __name__ == "__main__":
    unittest.main()
