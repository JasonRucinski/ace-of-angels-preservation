"""Pilot careers: the store, the rating and ranks, the feature, and careers across a server restart; game-free.

    python -I tools/test.py test_career
"""
import json
import sqlite3
import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from aoa.host import career_store, features
from aoa.host.career_store import RANKS, CareerStore, StoreError
from aoa.host.config import HostConfig
from aoa.host.events import Events
from aoa.host.features import career
from aoa.protocol.arena import player_tag
from tests.driver import Driver
from tests.support import KEY, Run


class Temp(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "career.sqlite"

    def store(self, **kwargs):
        store = CareerStore(self.path, **kwargs)
        self.addCleanup(store.close)
        return store


class StoreTests(Temp):
    def test_schema_of_a_new_file(self):
        self.store()
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], career_store.SCHEMA)
            tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        self.assertLessEqual({"pilots", "matches"}, tables)

    def test_a_career_survives_reopening(self):
        store = self.store()
        record, new = store.seen("Raven")
        self.assertTrue(new)
        self.assertEqual((record["kills"], record["rating"], record["rank"]), (0, career_store.START, 0))
        store.kill("Raven", "Kestrel", streak=1)
        match = store.match_started("CTF_arena")
        self.assertEqual(store.match_ended(match, "kill limit", {"Raven": 1, "Kestrel": 0}), "Raven")
        store.close()
        again = self.store()
        self.assertFalse(again.seen("raven")[1])  # names compare without case
        raven = again.pilot("RAVEN")
        self.assertEqual((raven["name"], raven["kills"], raven["deaths"], raven["matches"], raven["wins"],
                          raven["best_streak"]), ("raven", 1, 0, 1, 1, 1))  # the last spelling is kept
        self.assertEqual(again.pilot("Kestrel")["deaths"], 1)
        [recent] = again.recent_matches()
        self.assertEqual((recent["map"], recent["reason"], recent["winner"], recent["scores"]),
                         ("CTF_arena", "kill limit", "Raven", {"Kestrel": 0, "Raven": 1}))
        self.assertIsNotNone(recent["ended"])

    def test_ties_and_empty_matches_have_no_winner(self):
        store = self.store()
        self.assertIsNone(store.match_ended(store.match_started("m"), "time limit", {"A": 2, "B": 2}))
        self.assertIsNone(store.match_ended(store.match_started("m"), "time limit", {"A": 0}))
        self.assertIsNone(store.match_ended(None, "time limit", {}))
        self.assertEqual(store.pilot("A")["wins"], 0)
        self.assertEqual(store.pilot("A")["matches"], 2)

    def test_upgrade_from_an_older_schema_keeps_the_data(self):
        self.store().seen("Raven")
        newer = {**career_store.MIGRATIONS, 2: ("ALTER TABLE pilots ADD COLUMN callsign TEXT",)}
        with mock.patch.object(career_store, "MIGRATIONS", newer), mock.patch.object(career_store, "SCHEMA", 2):
            store = self.store()
            self.assertEqual(store.pilot("Raven")["callsign"], None)
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 2)

    def test_a_newer_schema_is_refused(self):
        with sqlite3.connect(self.path) as db:
            db.execute("PRAGMA user_version = 99")
        with self.assertRaisesRegex(StoreError, "newer than this host knows"):
            CareerStore(self.path)

    def test_a_corrupt_file_is_refused(self):
        self.path.write_bytes(b"not a database, " * 100)
        with self.assertRaisesRegex(StoreError, "career.sqlite"):
            CareerStore(self.path)

    def test_two_hosts_share_one_file(self):
        first, second = self.store(), self.store()  # an old server still closing as the next one opens
        for _ in range(3):
            first.kill("Raven", "Kestrel", streak=1)
            second.kill("Kestrel", "Raven", streak=1)
        self.assertEqual(first.pilot("Raven")["kills"], 3)
        self.assertEqual(second.pilot("Raven")["deaths"], 3)

    def test_a_locked_file_fails_fast(self):
        store = self.store(timeout=0.1)
        holder = sqlite3.connect(self.path, isolation_level=None)
        self.addCleanup(holder.close)
        holder.execute("BEGIN IMMEDIATE")
        with self.assertRaisesRegex(StoreError, "locked"):
            store.kill("Raven", "Kestrel")
        holder.execute("ROLLBACK")
        store.kill("Raven", "Kestrel")
        self.assertEqual(store.pilot("Raven")["kills"], 1)


class RatingTests(Temp):
    def test_elo_exchange(self):
        self.assertAlmostEqual(career_store.exchange(1000, 1000), career_store.K / 2)
        self.assertGreater(career_store.exchange(1000, 1200), career_store.exchange(1200, 1000))
        self.assertAlmostEqual(career_store.expected(1100, 1000) + career_store.expected(1000, 1100), 1)

    def test_rating_moves_from_victim_to_killer(self):
        store = self.store()
        store.kill("Raven", "Kestrel")
        self.assertAlmostEqual(store.pilot("Raven")["rating"], 1012)
        self.assertAlmostEqual(store.pilot("Kestrel")["rating"], 988)
        store.kill("Raven", None)  # a victim not recorded: the kill counts, the rating does not move
        store.kill(None, "Kestrel")  # no valid killer: only the death counts
        self.assertEqual((store.pilot("Raven")["kills"], store.pilot("Raven")["rating"]), (2, 1012))
        self.assertEqual(store.pilot("Kestrel")["deaths"], 2)

    def test_rank_ladder(self):
        self.assertEqual([r[0] for r in RANKS][0], "Cadet")
        self.assertEqual(RANKS[-1][0], "Ace of Angels")
        self.assertEqual(career_store.rank_for(0, 0), 0)
        self.assertEqual(career_store.rank_for(5, 900), 1)
        self.assertEqual(career_store.rank_for(20, 999), 1)  # enough kills, not enough rating
        self.assertEqual(career_store.rank_for(20, 1000), 2)
        self.assertEqual(career_store.rank_for(10_000, 5_000), len(RANKS) - 1)
        for (_, kills, rating), (_, next_kills, next_rating) in zip(RANKS, RANKS[1:]):
            self.assertTrue(next_kills >= kills and next_rating >= rating)

    def test_promotion_and_a_rank_is_never_lost(self):
        store = self.store()
        ranks = [store.kill("Raven", "Kestrel")["killer"] for _ in range(5)]
        self.assertEqual(ranks[3], (0, 0))
        self.assertEqual(ranks[4], (0, 1))  # fifth kill: Flight Officer
        for _ in range(30):
            store.kill("Kestrel", "Raven")
        self.assertLess(store.pilot("Raven")["rating"], 1000)
        self.assertEqual(store.pilot("Raven")["rank"], 1)


class FakeHost:
    def __init__(self):
        self.said = []

    def say(self, text, slots=None):
        self.said.append((text, slots))


class FeatureTests(Temp):
    def feature(self, **options):
        options = {**career.DEFAULTS, "path": str(self.path), "leaderboard": str(self.root / "lb/leaderboard.json"),
                   **options}
        career.check(options, None)
        host = FakeHost()
        listener = career.listener(options, type("Args", (), {"map": "CTF_arena"})())(host)
        if isinstance(listener, career.Career):
            self.addCleanup(listener.store.close)
        return host, listener

    def test_options(self):
        for bad in ({"path": ""}, {"path": 3}, {"top": 0}, {"top": True}, {"matches": 101}, {"leaderboard": None}):
            with self.subTest(bad), self.assertRaises(ValueError):
                career.check({**career.DEFAULTS, **bad}, None)
        name, options = features.parse('career={"path": "x.sqlite"}')
        self.assertEqual((name, options["path"], options["top"]), ("career", "x.sqlite", 10))

    def test_leaderboard_goes_next_to_the_status_file(self):
        args = type("Args", (), {"status_file": "/srv/aoa/work/host/vpn-dogfight-status.json"})()
        self.assertEqual(career.leaderboard_path(career.DEFAULTS, args), Path("/srv/aoa/work/host/leaderboard.json"))
        args.status_file = None
        self.assertEqual(career.leaderboard_path({**career.DEFAULTS, "path": "/x/c.sqlite"}, args),
                         Path("/x/leaderboard.json"))

    def test_greeting_promotion_and_placeholders(self):
        host, feature = self.feature()
        feature.on_match_start(1)
        feature.on_join(1, "Raven")
        feature.on_join(2, "LocalPilot2")
        self.assertEqual(host.said, [("Welcome, Raven. Your career starts as a Cadet.", {1})])
        for _ in range(5):
            feature.on_kill(1, 3, "Raven", "Kestrel")
        feature.on_kill(1, 2, "Raven", "LocalPilot2")
        feature.on_kill(3, 3, "Kestrel", "Kestrel")  # downed themself
        self.assertIn(("Raven is promoted to Flight Officer!", None), host.said)
        self.assertIsNone(feature.store.pilot("LocalPilot2"))
        raven, kestrel = feature.store.pilot("Raven"), feature.store.pilot("Kestrel")
        self.assertEqual((raven["kills"], raven["best_streak"]), (6, 6))
        self.assertEqual((kestrel["kills"], kestrel["deaths"]), (0, 6))
        feature.on_join(1, "Raven")
        self.assertEqual(host.said[-1], ("Welcome back, Raven. Flight Officer, 6 kills.", {1}))
        for text, _ in host.said:
            self.assertLessEqual(len(text), 64)

    def test_streak_resets_on_death_and_each_match(self):
        host, feature = self.feature()
        feature.on_match_start(1)
        for _ in range(3):
            feature.on_kill(1, 2, "Raven", "Kestrel")
        feature.on_kill(2, 1, "Kestrel", "Raven")
        feature.on_kill(1, 2, "Raven", "Kestrel")
        feature.on_match_start(2)
        feature.on_kill(2, 1, "Kestrel", "Raven")
        self.assertEqual(feature.store.pilot("Raven")["best_streak"], 3)
        self.assertEqual(feature.store.pilot("Kestrel")["best_streak"], 1)

    def test_console(self):
        host, feature = self.feature()
        self.assertEqual(feature.on_console("top"), "no pilot careers yet")
        feature.on_kill(1, 2, "Raven", "Kestrel")
        table = feature.on_console("TOP")
        self.assertIn("Raven", table.splitlines()[1])
        self.assertIn("Kestrel", table.splitlines()[2])
        self.assertIn("Raven: Cadet, rating 1012, 1 kills, 0 deaths", feature.on_console("pilot raven"))
        self.assertEqual(feature.on_console("pilot Nobody"), "no career for 'Nobody'")
        self.assertIn("pilot <name>", feature.on_console("pilot"))
        self.assertIsNone(feature.on_console("status"))

    def test_leaderboard_shape_and_write_rate(self):
        host, feature = self.feature()
        path = self.root / "lb/leaderboard.json"
        feature.on_tick(100.0)
        first = json.loads(path.read_text())
        self.assertEqual((first["schema"], first["pilots"], first["matches"]), (1, [], []))
        self.assertEqual(first["ranks"][0], {"name": "Cadet", "kills": 0, "rating": 0})
        feature.on_match_start(1)
        feature.on_kill(1, 2, "Raven", "Kestrel")
        feature.on_tick(105.0)  # inside WRITE_EVERY: not yet
        self.assertEqual(json.loads(path.read_text())["pilots"], [])
        feature.on_tick(110.0)
        self.assertEqual(json.loads(path.read_text())["pilots"][0]["name"], "Raven")
        feature.on_kill(1, 2, "Raven", "Kestrel")
        feature.on_match_end(1, {1: 2, 2: 0}, {2: 2}, {1: "Raven", 2: "Kestrel"}, "kill limit")  # at once
        board = json.loads(path.read_text())
        self.assertEqual(set(board), {"schema", "updated_utc", "ranks", "pilots", "matches"})
        self.assertEqual(set(board["pilots"][0]), {"place", "name", "rank", "rating", "kills", "deaths", "matches",
                                                   "wins", "best_streak", "first_seen_utc", "last_seen_utc"})
        self.assertEqual({k: board["pilots"][0][k] for k in ("place", "name", "kills", "wins", "matches")},
                         {"place": 1, "name": "Raven", "kills": 2, "wins": 1, "matches": 1})
        self.assertIsInstance(board["pilots"][0]["rating"], int)
        match = board["matches"][0]
        self.assertEqual(set(match), {"id", "map", "started_utc", "ended_utc", "reason", "winner", "scores"})
        self.assertEqual((match["map"], match["winner"], match["scores"]), ("CTF_arena", "Raven", {"Kestrel": 0, "Raven": 2}))
        self.assertEqual(list(path.parent.iterdir()), [path])  # no temporary left behind

    def test_an_unwritable_leaderboard_does_not_stop_the_feature(self):
        blocker = self.root / "file"
        blocker.write_text("")
        host, feature = self.feature(leaderboard=str(blocker / "leaderboard.json"))
        feature.on_tick(0.0)
        feature.on_kill(1, 2, "Raven", "Kestrel")
        self.assertEqual(feature.store.pilot("Raven")["kills"], 1)

    def test_a_corrupt_file_switches_the_feature_off_and_the_log_says_why(self):
        self.path.write_bytes(b"\x00garbage" * 200)
        host, feature = self.feature()
        self.assertIsInstance(feature, career.Off)
        logged = []
        events = Events(logged.append)
        events.add(feature)
        events.emit("tick", now=0.0)
        events.emit("tick", now=1.0)
        self.assertEqual(len(logged), 1)
        self.assertEqual((logged[0]["event"], logged[0]["listener"]), ("listener_failed", "Off"))
        self.assertIn("career.sqlite", logged[0]["error"])

    def test_a_store_fault_mid_game_switches_the_feature_off(self):
        host, feature = self.feature()
        logged = []
        events = Events(logged.append)
        events.add(feature)
        feature.store.close()
        events.emit("kill", killer=1, victim=2, killer_pilot="Raven", victim_pilot="Kestrel")
        self.assertEqual(events.listeners, [])
        self.assertIn("StoreError", logged[0]["error"])


class RestartTests(Temp):
    """Two synthetic pilots fight, the server restarts, and their careers carry on."""

    def run_server(self, name):
        folder = self.root / name
        folder.mkdir()
        (folder / "key").write_bytes(KEY)
        config = HostConfig(root=folder, profile="local-guests", maps=["CTF_arena"], kill_limit=1,
                            time_limit_seconds=0, max_players=4, ports={"station": 0, "arena": 0, "tcp": 0},
                            features={"career": {"path": str(self.path)}},
                            paths={"key": str(folder / "key"), "log": str(folder / "host.jsonl"),
                                   "status": str(folder / "status.json")})
        args = config.validate()["CTF_arena"]
        run = Run(config, "CTF_arena", listeners=features.listeners(args.features, args))
        self.addCleanup(run.close)
        return run, folder / "leaderboard.json"

    def fight(self, run):
        driver = Driver(self, run)
        a, b = driver.login(), driver.login()
        driver.pump(lambda: all(c.bodies(0x2C) for c in (a, b)))
        b.send_reliable(run.address("arena"), 0x37, struct.pack("<I", player_tag(a.slot)))
        return driver, a, b

    @staticmethod
    def ended(board, count):
        """True once the leaderboard lists `count` ended matches."""
        try:
            matches = json.loads(board.read_text())["matches"]
        except (OSError, ValueError):
            return False
        return sum(1 for match in matches if match["ended_utc"]) >= count

    def test_careers_carry_on_across_a_restart(self):
        run, board = self.run_server("first")
        driver, a, b = self.fight(run)
        driver.pump(lambda: self.ended(board, 1))
        first = json.loads(board.read_text())
        self.assertEqual([(p["name"], p["kills"], p["wins"]) for p in first["pilots"]],
                         [("testpilot-01", 1, 1), ("testpilot-02", 0, 0)])
        self.assertTrue(any(b"career starts" in body for body in a.bodies(0x21)))
        run.close()

        run, board = self.run_server("second")  # a new process numbers its guests from 01 again
        driver, a, b = self.fight(run)
        driver.pump(lambda: any(b"Welcome back, testpilot-01. Cadet, 1 kill." in body for body in a.bodies(0x21)))
        driver.pump(lambda: self.ended(board, 2))
        second = json.loads(board.read_text())
        leader = second["pilots"][0]
        self.assertEqual((leader["name"], leader["kills"], leader["wins"], leader["matches"]),
                         ("testpilot-01", 2, 2, 2))
        self.assertGreater(leader["rating"], first["pilots"][0]["rating"])


if __name__ == "__main__":
    unittest.main()
