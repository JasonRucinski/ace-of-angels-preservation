"""Pilot careers that outlast a host process: one SQLite file, the rating and the rank ladder.

A pilot is their name. There are no accounts, so a name is not
authenticated: anyone who flies under a name adds to that name's career.
Names compare without regard to case; the last spelling seen is kept.

The file is schema-versioned (`PRAGMA user_version`, upgraded by MIGRATIONS)
and every write is one short transaction, so the supervisor may stop the
server between maps at any point and a second host may share the file. Any
SQLite fault (corrupt, locked past TIMEOUT, newer schema) is raised as
StoreError, which the career feature turns into "feature off, game goes on".
"""
import datetime
import json
import sqlite3
from pathlib import Path

TIMEOUT = 0.5  # seconds to wait for another host's write; the game loop waits with it

# Each entry upgrades the file from the version before it to its own number.
MIGRATIONS = {
    1: ("""CREATE TABLE pilots (
               name TEXT PRIMARY KEY COLLATE NOCASE,
               first_seen TEXT NOT NULL, last_seen TEXT NOT NULL,
               kills INTEGER NOT NULL DEFAULT 0, deaths INTEGER NOT NULL DEFAULT 0,
               matches INTEGER NOT NULL DEFAULT 0, wins INTEGER NOT NULL DEFAULT 0,
               best_streak INTEGER NOT NULL DEFAULT 0,
               rating REAL NOT NULL, rank INTEGER NOT NULL DEFAULT 0)""",
        """CREATE TABLE matches (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               map TEXT NOT NULL, started TEXT NOT NULL, ended TEXT,
               reason TEXT, winner TEXT, scores TEXT)"""),
}
SCHEMA = max(MIGRATIONS)

# Rating: Elo per kill. Both start at START; a kill moves K * (1 - expected)
# from the victim to the killer, so downing a stronger pilot pays more.
START = 1000.0
K = 24.0

# The rank ladder, lowest first: (name, kills at least, rating at least).
# A pilot holds the highest rank they have reached; ranks are never lost.
RANKS = (
    ("Cadet", 0, 0),
    ("Flight Officer", 5, 0),
    ("Lieutenant", 20, 1000),
    ("Squadron Leader", 50, 1050),
    ("Wing Commander", 100, 1100),
    ("Ace", 200, 1200),
    ("Ace of Angels", 400, 1300),
)


def expected(rating, opponent):
    """Chance that a pilot of `rating` downs one of `opponent` (Elo)."""
    return 1 / (1 + 10 ** ((opponent - rating) / 400))


def exchange(killer, victim):
    """Points the killer gains and the victim loses for one kill."""
    return K * (1 - expected(killer, victim))


def rank_for(kills, rating):
    """Index into RANKS of the highest rank these numbers meet."""
    return max(i for i, (_, need_kills, need_rating) in enumerate(RANKS)
               if kills >= need_kills and rating >= need_rating)


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


class StoreError(Exception):
    """The career file cannot be used; the message names the file and why."""


class CareerStore:
    def __init__(self, path, timeout=TIMEOUT):
        self.path = Path(path)
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.db = sqlite3.connect(self.path, timeout=timeout, isolation_level=None,
                                      check_same_thread=False)  # built by one thread, served by the loop
        except (OSError, sqlite3.Error) as error:
            raise StoreError(f"{self.path}: {error}") from None
        self.db.row_factory = sqlite3.Row
        try:
            self._upgrade()
        except StoreError:
            self.db.close()
            raise

    def _guard(self, work):
        try:
            return work()
        except sqlite3.Error as error:
            raise StoreError(f"{self.path}: {type(error).__name__}: {error}") from None

    def _write(self, work):
        """Run work(db) in one immediate transaction."""
        def transaction():
            self.db.execute("BEGIN IMMEDIATE")
            try:
                result = work(self.db)
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
            self.db.execute("COMMIT")
            return result
        return self._guard(transaction)

    def _upgrade(self):
        def work(db):
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA:
                raise StoreError(f"{self.path}: schema {version} is newer than this host knows ({SCHEMA})")
            for step in range(version + 1, SCHEMA + 1):
                for statement in MIGRATIONS[step]:
                    db.execute(statement)
                db.execute(f"PRAGMA user_version = {step}")
        self._write(work)

    def close(self):
        self.db.close()

    # --- pilots ---------------------------------------------------------
    def _seen(self, db, name, when):
        db.execute("INSERT INTO pilots (name, first_seen, last_seen, rating) VALUES (?, ?, ?, ?) "
                   "ON CONFLICT(name) DO UPDATE SET name = excluded.name, last_seen = excluded.last_seen",
                   (name, when, when, START))
        return dict(db.execute("SELECT * FROM pilots WHERE name = ?", (name,)).fetchone())

    def seen(self, name, when=None):
        """Record a sighting; returns (the pilot's record, True when new)."""
        def work(db):
            new = db.execute("SELECT 1 FROM pilots WHERE name = ?", (name,)).fetchone() is None
            return self._seen(db, name, when or utc_now()), new
        return self._write(work)

    def pilot(self, name):
        row = self._guard(lambda: self.db.execute("SELECT * FROM pilots WHERE name = ?", (name,)).fetchone())
        return None if row is None else dict(row)

    def kill(self, killer, victim, streak=0, when=None):
        """One kill; either name may be None (no valid killer, or a pilot not recorded).

        `streak` is the killer's kills since their last death, this one
        included. Returns {"killer": (rank before, rank after), "victim": ...}
        with rank indexes, for the names given.
        """
        when = when or utc_now()

        def work(db):
            before = {}
            for role, name in (("killer", killer), ("victim", victim)):
                if name is not None:
                    before[role] = self._seen(db, name, when)
            gain = exchange(before["killer"]["rating"], before["victim"]["rating"]) if len(before) == 2 else 0.0
            ranks = {}
            if "killer" in before:
                db.execute("UPDATE pilots SET kills = kills + 1, rating = rating + ?, "
                           "best_streak = MAX(best_streak, ?) WHERE name = ?", (gain, streak, killer))
            if "victim" in before:
                db.execute("UPDATE pilots SET deaths = deaths + 1, rating = rating - ? WHERE name = ?", (gain, victim))
            for role, old in before.items():
                row = db.execute("SELECT kills, rating, rank FROM pilots WHERE name = ?", (old["name"],)).fetchone()
                rank = max(row["rank"], rank_for(row["kills"], row["rating"]))
                db.execute("UPDATE pilots SET rank = ? WHERE name = ?", (rank, old["name"]))
                ranks[role] = (old["rank"], rank)
            return ranks
        return self._write(work)

    def top(self, count=10):
        """Pilots with at least one kill or death, best rating first."""
        return self._guard(lambda: [dict(row) for row in self.db.execute(
            "SELECT * FROM pilots WHERE kills + deaths > 0 ORDER BY rating DESC, kills DESC, name LIMIT ?",
            (count,))])

    # --- matches --------------------------------------------------------
    def match_started(self, map_name, when=None):
        """The new match's id."""
        return self._write(lambda db: db.execute("INSERT INTO matches (map, started) VALUES (?, ?)",
                                                 (map_name, when or utc_now())).lastrowid)

    def match_ended(self, match_id, reason, scores, when=None):
        """Close a match. scores: {pilot name: kills} of the pilots in flight at the end.

        Each of them is credited a match; a single top scorer with at least
        one kill is the winner and is credited a win. Returns the winner or None.
        """
        best = max(scores.values(), default=0)
        leaders = [name for name, kills in scores.items() if kills == best and best]
        winner = leaders[0] if len(leaders) == 1 else None
        when = when or utc_now()

        def work(db):
            for name in scores:
                self._seen(db, name, when)
                db.execute("UPDATE pilots SET matches = matches + 1, wins = wins + ? WHERE name = ?",
                           (int(name == winner), name))
            if match_id is not None:
                db.execute("UPDATE matches SET ended = ?, reason = ?, winner = ?, scores = ? WHERE id = ?",
                           (when, reason, winner, json.dumps(scores, sort_keys=True), match_id))
            return winner
        return self._write(work)

    def recent_matches(self, count=10):
        rows = self._guard(lambda: self.db.execute("SELECT * FROM matches ORDER BY id DESC LIMIT ?",
                                                   (count,)).fetchall())
        return [dict(row, scores=json.loads(row["scores"]) if row["scores"] else None) for row in rows]
