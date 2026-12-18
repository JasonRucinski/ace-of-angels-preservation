"""What the dashboard shows, read from the files the host already writes.

The dashboard never reaches into the server: it reads the status file
(aoa/host/ops.py, rewritten every two seconds) and, when it exists,
`leaderboard.json` in the same folder (written by the career feature).
snapshot() returns the dict that /api/status.json serves and the page
renders. Its shape, schema 1 (a server list reads it; add fields, do not
change these):

    schema          1
    title           the host's name (the feature's `title` option)
    state           "running", "starting" (no status yet) or "not responding"
                    (the status is more than STALE_S seconds old)
    updated_utc     when the server last wrote its status, or null
    map, map_note   the map and its registry note ("239 objects; main arena"), or null
    match           the match number, or null
    match_started   true while a match is running (it starts with the first pilot)
    time_left_s     seconds left in the match, or null with no time limit or no match
    time_limit_s, kill_limit
                    the match limits; 0 means none
    restart_in_s    seconds to a scheduled restart (map change), or null
    players         [{slot, pilot, kills, deaths, ping_ms, flying}], best first
    max_players
    join            {share_line, alias, address, note}: share_line and alias
                    are null for a host that takes players on its own PC only
    leaderboard     null, or {pilots: [...], matches: [...]} as below

leaderboard.json, as the dashboard reads it (other fields are ignored, bad
entries skipped, at most PILOTS pilots and MATCHES matches shown):

    {"pilots":  [{"name": str, "rank": str, "kills": int, "deaths": int, "rating": number}, ...],
     "matches": [{"map": str, "ended_utc": ISO 8601 str, "winner": str or null}, ...]}

Pilots are listed in the file's order (best first); matches newest first.
Pilot names are whatever the client sent: they are cut to NAME_LIMIT
characters here and escaped by the page.
"""
import json
import re
from pathlib import Path

from aoa.host import defaults, ops
from aoa.maps import registry

SCHEMA = 1
STALE_S = 8          # the status is rewritten every 2 s
NAME_LIMIT = 40
PILOTS, MATCHES, PLAYERS = 20, 10, 64
LEADERBOARD = "leaderboard.json"
CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def share_line(address, alias):
    """The line the host window gives its players (aoa/launchers/join.py, share_line())."""
    return f"Ace of Angels server {address} (name {alias}) - paste this into Play.cmd, Join a friend"


def join_info(profile, address):
    alias = defaults.ALIASES.get(profile)
    if alias is None:
        return {"share_line": None, "alias": None, "address": None,
                "note": "This host takes players on its own PC only."}
    return {"share_line": share_line(address, alias), "alias": alias, "address": address,
            "note": "Open Play.cmd, choose Join a friend and paste the line."}


def text(value, limit=NAME_LIMIT):
    """Printable text of at most `limit` characters, or None."""
    if not isinstance(value, str):
        return None
    return CONTROL.sub("", value)[:limit]


def number(value):
    """An int or float from the file, or None (bool is not a number here)."""
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def players(rows):
    found = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict) or text(row.get("pilot")) is None:
            continue
        found.append({"slot": number(row.get("slot")), "pilot": text(row["pilot"]),
                      "kills": number(row.get("kills")) or 0, "deaths": number(row.get("deaths")) or 0,
                      "ping_ms": number(row.get("ping_ms")), "flying": bool(row.get("loaded"))})
    found.sort(key=lambda p: (-p["kills"], p["deaths"], p["slot"] or 0))
    return found[:PLAYERS]


def leaderboard(path):
    """The pilots and recent matches of leaderboard.json, or None when it is absent or unreadable."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    pilots, matches = [], []
    for entry in data.get("pilots") if isinstance(data.get("pilots"), list) else []:
        if isinstance(entry, dict) and text(entry.get("name")):
            pilots.append({"name": text(entry["name"]), "rank": text(entry.get("rank")) or "",
                           "kills": number(entry.get("kills")) or 0, "deaths": number(entry.get("deaths")) or 0,
                           "rating": number(entry.get("rating"))})
    for entry in data.get("matches") if isinstance(data.get("matches"), list) else []:
        if isinstance(entry, dict) and text(entry.get("map")):
            matches.append({"map": text(entry["map"]), "ended_utc": text(entry.get("ended_utc"), 40),
                            "winner": text(entry.get("winner"))})
    if not pilots and not matches:
        return None
    return {"pilots": pilots[:PILOTS], "matches": matches[:MATCHES]}


def snapshot(status_file, title, join, pid=None):
    """The dashboard's data (the module docstring gives its shape)."""
    status, age = ops.read_status(status_file, pid)
    data = {"schema": SCHEMA, "title": title, "state": "starting", "updated_utc": None,
            "map": None, "map_note": None, "match": None, "match_started": False,
            "time_left_s": None, "time_limit_s": None, "kill_limit": None, "restart_in_s": None,
            "players": [], "max_players": None, "join": join,
            "leaderboard": leaderboard(Path(status_file).with_name(LEADERBOARD))}
    if status is None:
        return data
    lifecycle = status.get("lifecycle") if isinstance(status.get("lifecycle"), dict) else {}
    name = text(status.get("map"), 64)
    limit, elapsed = number(lifecycle.get("time_limit_s")), number(lifecycle.get("match_elapsed_s"))
    left = None
    if limit and elapsed is not None:
        left = max(0, round(limit - elapsed - (age or 0)))
    restart = number(lifecycle.get("restart_in_s"))
    data.update(state="not responding" if age is not None and age > STALE_S else "running",
                updated_utc=text(status.get("updated_utc"), 40), map=name,
                map_note=registry.NOTES.get(name) if name else None,
                match=number(status.get("match")), match_started=elapsed is not None,
                time_left_s=left, time_limit_s=limit or 0, kill_limit=number(lifecycle.get("kill_limit")) or 0,
                restart_in_s=None if restart is None else max(0, round(restart - (age or 0))),
                players=players(status.get("players")), max_players=number(status.get("max_players")))
    return data
