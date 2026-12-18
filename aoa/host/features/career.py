"""Pilot careers: kills, deaths, matches, rating and rank that outlast the host process.

The record lives in aoa/host/career_store.py (one SQLite file, `path`).
Pilots are their names, which are not authenticated; the slot names a
server gives when it has none (LocalPilot<slot>) are never recorded.

On flight entry a pilot is greeted with their rank and record, a promotion
is announced to everyone, and `top` and `pilot <name>` answer on the host
console. After each match, and at most every WRITE_EVERY seconds while
pilots score, the feature replaces `leaderboard.json` (next to the status
file, or next to `path` without one; the `leaderboard` option overrides)
for the web dashboard. Its shape, schema 1, only ever gains fields:

    {"schema": 1,
     "updated_utc": "2026-12-18T20:15:00+00:00",
     "ranks":   [{"name": "Cadet", "kills": 0, "rating": 0}, ...],    lowest first
     "pilots":  [{"place": 1, "name": "Raven", "rank": "Lieutenant",
                  "rating": 1043, "kills": 42, "deaths": 30, "matches": 9,
                  "wins": 3, "best_streak": 6,
                  "first_seen_utc": "...", "last_seen_utc": "..."}, ...],
                                    best rating first; pilots with a kill or death
     "matches": [{"id": 17, "map": "CTF_arena", "started_utc": "...",
                  "ended_utc": "..." or null, "reason": "kill limit" or null,
                  "winner": "Raven" or null, "scores": {"Raven": 5, ...} or null},
                 ...]}                  newest first; ended_utc null: in progress,
                                    or the host stopped mid-match
"""
import json
import os
import re
from pathlib import Path

from aoa.host import career_store
from aoa.host.career_store import RANKS, CareerStore, StoreError
from aoa.paths import ROOT

SUMMARY = "keep pilot careers (kills, rating, rank) across matches and restarts; write leaderboard.json"
DEFAULTS = {"path": "work/host/career.sqlite", "leaderboard": "", "top": 10, "matches": 10}
WRITE_EVERY = 10.0  # seconds between leaderboard writes while pilots score
SCHEMA = 1
PLACEHOLDER = re.compile(r"LocalPilot\d+")


def check(options, args):
    for name in ("path", "leaderboard"):
        if not isinstance(options[name], str):
            raise ValueError(f"{name} must be text")
    if not options["path"].strip():
        raise ValueError("path must be nonempty text")
    for name in ("top", "matches"):
        value = options[name]
        if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 100:
            raise ValueError(f"{name} must be a whole number from 1 to 100")


def resolve(text):
    path = Path(text)
    return path if path.is_absolute() else ROOT / path


def leaderboard_path(options, args):
    if options["leaderboard"]:
        return resolve(options["leaderboard"])
    if getattr(args, "status_file", None):
        return Path(args.status_file).parent / "leaderboard.json"
    return resolve(options["path"]).parent / "leaderboard.json"


def record_line(pilot):
    kills = pilot["kills"]
    return f"{RANKS[pilot['rank']][0]}, {kills} kill{'' if kills == 1 else 's'}"


def describe(pilot):
    """The console's `pilot NAME` answer."""
    return (f"{pilot['name']}: {RANKS[pilot['rank']][0]}, rating {round(pilot['rating'])}, "
            f"{pilot['kills']} kills, {pilot['deaths']} deaths, {pilot['matches']} matches, "
            f"{pilot['wins']} wins, best streak {pilot['best_streak']}; "
            f"first seen {pilot['first_seen']}, last seen {pilot['last_seen']}")


def top_table(pilots):
    if not pilots:
        return "no pilot careers yet"
    rows = ["  # pilot               rank              rating   K    D"]
    for place, pilot in enumerate(pilots, 1):
        rows.append(f"{place:>3} {pilot['name'][:19]:<19} {RANKS[pilot['rank']][0]:<16} "
                    f"{round(pilot['rating']):>7} {pilot['kills']:>4} {pilot['deaths']:>4}")
    return "\n".join(rows)


class Career:
    CONSOLE_HELP = "top (pilot careers) | pilot <name>"

    def __init__(self, host, store, map_name, leaderboard, top=10, matches=10):
        self.host, self.store, self.map_name = host, store, map_name
        self.leaderboard, self.top_count, self.match_count = Path(leaderboard), top, matches
        self.match_id = None
        self.streaks = {}  # pilot name (casefolded) -> kills since their last death
        self.dirty, self.write_due = True, 0.0

    @staticmethod
    def recorded(name):
        return name if name and not PLACEHOLDER.fullmatch(name) else None

    def on_join(self, slot, pilot):
        name = self.recorded(pilot)
        if name is None:
            return
        record, new = self.store.seen(name)
        if new:
            self.host.say(f"Welcome, {name}. Your career starts as a Cadet.", {slot})
        else:
            self.host.say(f"Welcome back, {name}. {record_line(record)}.", {slot})

    def on_match_start(self, number):
        self.match_id = self.store.match_started(self.map_name)
        self.streaks.clear()
        self.dirty = True

    def on_kill(self, killer, victim, killer_pilot, victim_pilot):
        killer_name, victim_name = self.recorded(killer_pilot), self.recorded(victim_pilot)
        if killer == victim:
            killer_name = None  # a pilot who downs themself only dies
        streak = 0
        if killer_name is not None:
            streak = self.streaks.get(killer_name.casefold(), 0) + 1
            self.streaks[killer_name.casefold()] = streak
        if victim_name is not None:
            self.streaks.pop(victim_name.casefold(), None)
        if killer_name is None and victim_name is None:
            return
        ranks = self.store.kill(killer_name, victim_name, streak)
        for role, name in (("killer", killer_name), ("victim", victim_name)):
            if role in ranks and ranks[role][1] > ranks[role][0]:
                self.host.say(f"{name} is promoted to {RANKS[ranks[role][1]][0]}!")
        self.dirty = True

    def on_match_end(self, number, kills, deaths, pilots, reason):
        scores = {}
        for slot, pilot in pilots.items():
            name = self.recorded(pilot)
            if name is not None:
                scores[name] = kills.get(slot, 0)
        self.store.match_ended(self.match_id, reason, scores)
        self.match_id = None
        self.write()

    def on_tick(self, now):
        if self.dirty and now >= self.write_due:
            self.write()
            self.write_due = now + WRITE_EVERY

    def on_console(self, line):
        words = line.split(maxsplit=1)
        if words and words[0].lower() == "top" and len(words) == 1:
            return top_table(self.store.top(self.top_count))
        if words and words[0].lower() == "pilot":
            if len(words) == 1:
                return "pilot <name>: one pilot's career"
            pilot = self.store.pilot(words[1].strip())
            return describe(pilot) if pilot else f"no career for {words[1].strip()!r}"
        return None

    def snapshot(self):
        """The leaderboard document (shape in the module docstring)."""
        pilots = [{"place": place, "name": p["name"], "rank": RANKS[p["rank"]][0], "rating": round(p["rating"]),
                   "kills": p["kills"], "deaths": p["deaths"], "matches": p["matches"], "wins": p["wins"],
                   "best_streak": p["best_streak"], "first_seen_utc": p["first_seen"], "last_seen_utc": p["last_seen"]}
                  for place, p in enumerate(self.store.top(self.top_count), 1)]
        matches = [{"id": m["id"], "map": m["map"], "started_utc": m["started"], "ended_utc": m["ended"],
                    "reason": m["reason"], "winner": m["winner"], "scores": m["scores"]}
                   for m in self.store.recent_matches(self.match_count)]
        return {"schema": SCHEMA, "updated_utc": career_store.utc_now(),
                "ranks": [{"name": name, "kills": kills, "rating": rating} for name, kills, rating in RANKS],
                "pilots": pilots, "matches": matches}

    def write(self):
        """Replace leaderboard.json atomically; a failed write is retried later, never fatal."""
        document = self.snapshot()
        temporary = self.leaderboard.with_name(self.leaderboard.name + ".tmp")
        try:
            self.leaderboard.parent.mkdir(parents=True, exist_ok=True)
            temporary.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
            os.replace(temporary, self.leaderboard)
        except OSError as error:
            print(f"career: leaderboard not written: {error}", flush=True)
            return
        self.dirty = False


class Off:
    """The career file could not be opened: report it through the event log and stay off."""

    def __init__(self, error):
        self.error = error

    def on_tick(self, now):
        raise self.error


def listener(options, args):
    def make(host):
        try:
            store = CareerStore(resolve(options["path"]))
        except StoreError as error:
            print(f"career: feature off: {error}", flush=True)
            return Off(error)
        return Career(host, store, args.map, leaderboard_path(options, args), options["top"], options["matches"])
    return make
