"""The match announcer: its moments, its taste limits and one real kill in a real server; game-free.

    python -I tools/test.py test_announcer
"""
import struct
import tempfile
import unittest
from pathlib import Path

from aoa.host import features
from aoa.host.config import HostConfig
from aoa.host.features import announcer
from aoa.protocol.arena import player_tag
from tests.driver import Driver
from tests.support import KEY, Run

NAMES = {1: "Kestrel", 2: "Raven", 3: "Falcon", 4: "Osprey"}


class FakeHost:
    def __init__(self):
        self.said, self.flying = [], {}

    def say(self, text, slots=None):
        self.said.append((text, None if slots is None else set(slots)))

    def players(self):
        return dict(self.flying)


class Match:
    """An announcer fed synthetic events on a fake clock."""

    def __init__(self, test, kill_limit=20, time_limit=600, map_name="Arena1a", pilots=(1, 2, 3), **options):
        given = {**announcer.DEFAULTS, **options}
        announcer.check(given, None)
        self.host, self.t = FakeHost(), 1000.0
        self.a = announcer.Announcer(self.host, given, kill_limit, time_limit, map_name, clock=lambda: self.t)
        self.a.on_match_start(1)
        for slot in pilots:
            self.join(slot)
        self.tick()
        self.host.said.clear()

    def join(self, slot):
        self.host.flying[slot] = NAMES[slot]
        self.a.on_join(slot, NAMES[slot])

    def leave(self, slot):
        del self.host.flying[slot]
        self.a.on_leave(slot, NAMES[slot], "quit")

    def kill(self, killer, victim, gap=10.0):
        """A kill after `gap` seconds; gap 0 lands in the same merge window."""
        self.t += gap
        self.tick()
        self.a.on_kill(killer, victim, NAMES.get(killer), NAMES[victim])

    def tick(self, seconds=0.0):
        self.t += seconds
        self.a.on_tick(self.t)

    def lines(self):
        """Lines said since the last call, after the merge window closes."""
        self.tick(1.0)
        said = [text for text, _ in self.host.said]
        self.host.said.clear()
        return said


class MomentTests(unittest.TestCase):
    def test_start_lines_name_the_rules_and_the_map(self):
        host = FakeHost()
        host.flying = {1: "Kestrel"}
        a = announcer.Announcer(host, announcer.DEFAULTS, 20, 600, "Arena1a", clock=lambda: 0.0)
        a.on_match_start(1)
        a.on_join(1, "Kestrel")
        self.assertEqual(host.said, [])  # sent on the next tick, after the server's own lines
        a.on_tick(0.0)
        self.assertEqual([t for t, _ in host.said],
                         ["Match 1: first to 20 kills or 10 minutes.", "Map: Arena1a. 239 objects; main arena"])
        for kills, limit, expected in ((5, 0, "Match 1: first to 5 kills."),
                                       (0, 90, "Match 1: most kills in 90 seconds wins."),
                                       (0, 0, "Match 1: open sky, no limits. Good hunting.")):
            a = announcer.Announcer(host, announcer.DEFAULTS, kills, limit, None)
            a.number = 1
            self.assertEqual(a.start_lines(), [expected])

    def test_late_joiner_hears_the_rules_and_the_score_alone(self):
        m = Match(self)
        m.kill(1, 2)
        m.lines()
        m.join(4)
        self.assertEqual(m.host.said, [("Match 1: first to 20 kills or 10 minutes.", {4}),
                                       ("Map: Arena1a. 239 objects; main arena", {4}),
                                       ("Kestrel leads 1-0.", {4})])

    def test_first_blood_then_lead_change_rides_along(self):
        m = Match(self)
        m.kill(1, 2)
        self.assertEqual(m.lines(), ["First blood! Kestrel downs Raven."])  # no separate lead line
        m.kill(2, 3)
        self.assertEqual(m.lines(), [])  # a plain kill and a tie: silence
        m.kill(2, 1)
        self.assertEqual(m.lines(), ["Raven takes the lead, 2-1."])
        m.kill(1, 3)
        m.kill(1, 3)
        self.assertEqual(m.lines(), ["Kestrel takes the lead, 3-2."])

    def test_streaks_escalate_and_their_end_is_called(self):
        m = Match(self, kill_limit=0)
        said = []
        for _ in range(12):
            m.kill(1, 2)
            said += m.lines()
        self.assertIn("Kestrel is warming up: 3 in a row.", said)
        self.assertIn("Kestrel is on a tear! 5 straight.", said)
        self.assertIn("Kestrel is unstoppable! 8 straight.", said)
        self.assertIn("Kestrel owns this sky! 12 straight!", said)
        self.assertNotIn("4 in a row", " ".join(said))
        m.kill(3, 1)
        self.assertEqual(m.lines(), ["Falcon ends Kestrel's 12-kill streak."])

    def test_a_streak_lost_without_a_killer(self):
        m = Match(self, kill_limit=0)
        for _ in range(3):
            m.kill(1, 2)
        m.lines()
        m.kill(None, 1)
        self.assertEqual(m.lines(), ["Kestrel's 3-kill streak ends in flames."])

    def test_revenge(self):
        m = Match(self)
        m.kill(1, 2)
        m.kill(3, 1)
        m.lines()
        m.kill(2, 1)
        self.assertEqual(m.lines(), ["Payback: Raven settles the score with Kestrel."])
        m.kill(1, 2)
        self.assertEqual(m.lines(), ["Payback: Kestrel settles the score with Raven."])

    def test_multi_kills_escalate_through_the_pilot_gap(self):
        m = Match(self)
        m.kill(1, 2)
        m.kill(1, 3, gap=2.0)
        self.assertEqual(m.lines(), ["First blood! Kestrel downs Raven."])  # a double is smaller news
        m = Match(self)
        m.kill(3, 2)
        m.lines()
        m.kill(1, 2, gap=10.0)
        m.kill(1, 3, gap=2.0)
        self.assertEqual(m.lines(), ["Double kill for Kestrel! Leads 2-1."])
        m.kill(1, 2, gap=0.5)
        m.kill(1, 3, gap=0.5)
        self.assertEqual(m.lines(), ["Triple kill! Kestrel clears the sky.", "Kestrel: 4 kills in a heartbeat!"])

    def test_simultaneous_deaths_are_one_trade_line(self):
        m = Match(self)
        m.kill(3, 1)
        m.lines()
        m.kill(1, 2)
        m.kill(2, 1, gap=0.0)
        self.assertEqual(m.lines(), ["Kestrel and Raven trade shots. Both go down."])

    def test_one_pilot_cannot_flood(self):
        m = Match(self, kill_limit=0, multi_window=10.0)
        said = []
        for _ in range(8):  # eight kills in sixteen seconds
            m.kill(1, 2, gap=1.0)
            said += m.lines()
        self.assertEqual(len(said), 3)  # first blood, then one line per pilot_gap
        self.assertEqual(said[0], "First blood! Kestrel downs Raven.")

    def test_the_arena_cannot_flood(self):
        m = Match(self, kill_limit=0, pilot_gap=0)
        said = []
        for i in range(8):
            m.kill(1 + i % 2, 3, gap=0.5)  # revenge-free kills: streaks, multi-kills, leads
            said += m.lines()
        self.assertLessEqual(len(said), announcer.DEFAULTS["burst"] + 1)  # the burst, then one lead

    def test_a_pilot_leaving_mid_streak(self):
        m = Match(self, kill_limit=0)
        for _ in range(4):
            m.kill(1, 2)
        m.lines()
        m.leave(1)
        m.join(1)  # a new pilot in the same slot does not inherit the streak
        m.kill(1, 2)
        m.kill(1, 2)
        self.assertNotIn("in a row", " ".join(m.lines()))
        m.kill(3, 1)
        self.assertEqual(m.lines(), [])  # a two-kill streak is not worth a line

    def test_final_minute_and_ten_seconds(self):
        m = Match(self, time_limit=300)
        m.kill(1, 2)
        m.lines()
        m.tick(1238 - m.t)  # the match started at 1000; each lines() call moves on 1 s
        self.assertEqual(m.lines(), [])
        self.assertEqual(m.lines(), ["One minute left. Kestrel leads 1-0."])
        m.kill(2, 1, gap=45)
        m.lines()
        m.tick(1289 - m.t)
        self.assertEqual(m.lines(), ["Ten seconds! Tied at 1."])
        m.tick(30)
        self.assertEqual(m.lines(), [])

    def test_short_matches_skip_the_minute_warning(self):
        m = Match(self, time_limit=60)
        m.tick(49)
        self.assertEqual(m.lines(), ["Ten seconds! No kills yet."])

    def test_one_kill_from_victory(self):
        m = Match(self, kill_limit=3)
        m.kill(1, 2)
        m.lines()
        m.kill(1, 3)
        self.assertEqual(m.lines(), ["Kestrel is one kill from victory."])

    def test_summary_follows_the_match_end(self):
        m = Match(self)
        for _ in range(4):
            m.kill(1, 2)
        m.kill(3, 1)
        m.kill(3, 2)
        m.lines()
        m.a.on_match_end(1, {1: 4, 3: 2}, {1: 1, 2: 5}, dict(NAMES), "time limit")
        self.assertEqual(m.host.said, [])
        self.assertEqual(m.lines(), ["MVP: Kestrel, 4 kills, 1 deaths.", "Best streak: Kestrel, 4 in a row.",
                                     "Most shot down: Raven, 5 times."])
        m.kill(1, 2)
        self.assertEqual(m.lines(), [])  # a managed session's final scoreboard stays quiet
        m.a.on_match_start(2)
        m.kill(2, 1)
        self.assertEqual(m.lines()[-1], "First blood! Raven downs Kestrel.")

    def test_a_match_without_kills_has_no_summary(self):
        m = Match(self)
        m.a.on_match_end(1, {}, {}, dict(NAMES), "time limit")
        self.assertEqual(m.lines(), [])

    def test_quiet_mode_keeps_start_lead_and_summary(self):
        m = Match(self, kill_limit=3, time_limit=120, quiet=True)
        m.kill(1, 2)
        m.kill(1, 2, gap=1.0)
        m.kill(2, 3)
        m.kill(2, 1)
        m.kill(2, 1)
        m.tick(120)
        said = m.lines()
        self.assertEqual(said, ["Raven takes the lead, 3-2."])
        m.a.on_match_end(1, {1: 2, 2: 3}, {1: 2, 2: 2, 3: 1}, dict(NAMES), "kill limit")
        self.assertEqual(m.lines()[0], "MVP: Raven, 3 kills, 2 deaths.")

    def test_a_host_can_reword_lines_and_thresholds(self):
        m = Match(self, kill_limit=0, streaks=[2], pilot_gap=0, lines={"streak1": "{killer}: {count}!"})
        m.kill(1, 2)
        m.kill(1, 2)
        self.assertEqual(m.lines(), ["First blood! Kestrel downs Raven.", "Kestrel: 2!"])


class OptionTests(unittest.TestCase):
    def test_every_default_line_is_short(self):
        sample = {name: "Twelve_chars" for name in ("killer", "victim", "pilot", "leader", "map")}
        sample.update(number=12, kills=20, second=19, count=12, deaths=20, time="10 minutes",
                      note="239 objects; main arena", standing="Twelve_chars leads 19-18.")
        for key, text in announcer.LINES.items():
            with self.subTest(key):
                self.assertLessEqual(len(text.format(**sample)), 60)
                self.assertLessEqual(announcer._template_fields(text), announcer.FIELDS.get(key, announcer.KILL_FIELDS))

    def test_bad_options_are_refused(self):
        for bad in ({"quiet": 1}, {"streaks": [5, 3]}, {"streaks": [1]}, {"streaks": []}, {"burst": 0},
                    {"window": -1}, {"merge": "x"}, {"lines": []}, {"lines": {"nope": "x"}},
                    {"lines": {"mvp": "{killer}"}}, {"lines": {"mvp": "{pilot.__class__}"}},
                    {"lines": {"mvp": "{pilot:d}"}}, {"lines": {"mvp": " "}}, {"lines": {"mvp": "x" * 201}}):
            with self.subTest(bad), self.assertRaises(ValueError):
                announcer.check({**announcer.DEFAULTS, **bad}, None)

    def test_the_flag_reaches_the_registry(self):
        name, options = features.parse('announcer={"quiet":true}')
        self.assertEqual((name, options["quiet"], options["burst"]), ("announcer", True, 3))


class InServerTests(unittest.TestCase):
    def test_a_real_kill_produces_first_blood(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root / "key").write_bytes(KEY)
        config = HostConfig(root=root, profile="local-guests", maps=["CTF_arena"], max_players=4,
                            kill_limit=2, time_limit_seconds=600,
                            ports={"station": 0, "arena": 0, "tcp": 0}, features={"announcer": {}},
                            paths={"key": str(root / "key"), "log": str(root / "host.jsonl"),
                                   "status": str(root / "status.json")})
        args = config.validate()["CTF_arena"]
        run = Run(config, "CTF_arena", listeners=features.listeners(args.features, args))
        self.addCleanup(run.close)
        driver = Driver(self, run)
        a = driver.login()
        driver.pump(lambda: any(b"first to 2 kills or 10 minutes" in body for body in a.bodies(0x21)))
        driver.pump(lambda: any(b"Map: CTF_arena. 55 objects" in body for body in a.bodies(0x21)))
        b = driver.login()
        driver.pump(lambda: any(b"first to 2 kills" in body for body in b.bodies(0x21)))  # told alone
        b.send_reliable(run.address("arena"), 0x37, struct.pack("<I", player_tag(a.slot)))
        driver.pump(lambda: all(any(b"First blood!" in body for body in c.bodies(0x21)) for c in (a, b)))
        self.assertNotIn("listener_failed", Path(config.paths["log"]).read_text())


if __name__ == "__main__":
    unittest.main()
