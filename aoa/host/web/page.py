"""The dashboard page: one HTML document from a snapshot (snapshot.py), every value escaped.

The page works with scripts off (a <noscript> refresh every NOSCRIPT_REFRESH_S
seconds); with them on, dashboard.js swaps in a fresh <main> every few seconds.
"""
import datetime
from html import escape

PROJECT = "https://github.com/JasonRucinski/ace-of-angels-preservation"
PLAY_GUIDE = PROJECT + "/blob/main/docs/play/README.md"
NOSCRIPT_REFRESH_S = 10
STATE = {"running": ("live", "Live"), "starting": ("wait", "Starting"),
         "not responding": ("down", "Not responding")}


def e(value):
    return escape("" if value is None else str(value), quote=True)


def clock(seconds):
    seconds = int(seconds)
    return f"{seconds // 60}:{seconds % 60:02}" if seconds < 3600 else \
        f"{seconds // 3600}:{seconds % 3600 // 60:02}:{seconds % 60:02}"


def when(iso):
    """'18 Dec 14:02 UTC' from an ISO 8601 time, or the text as it is."""
    try:
        moment = datetime.datetime.fromisoformat(iso).astimezone(datetime.timezone.utc)
    except (TypeError, ValueError):
        return iso or ""
    return f"{moment.day} {moment:%b %H:%M} UTC"


def th(label, short=None, css="num"):
    """A column heading; `short` replaces the label on narrow screens."""
    if short is None:
        return f'<th class="{css}">{e(label)}</th>'
    return f'<th class="{css}"><span class="long">{e(label)}</span><span class="short">{e(short)}</span></th>'


def header(title):
    return f'<h2><span>{e(title)}</span></h2>'


def facts(data):
    if data["state"] == "starting":
        return '<p class="note">The host is starting. This page fills in when it is up.</p>'
    if not data["match_started"]:
        clock_text, clock_note = "Waiting", "starts with the first pilot"
    elif data["time_left_s"] is not None:
        clock_text, clock_note = clock(data["time_left_s"]), "left in the match"
    else:
        clock_text, clock_note = "No limit", "on time"
    kills = f"first to {data['kill_limit']} kills" if data["kill_limit"] else "no kill limit"
    seats = f"of {data['max_players']}" if data["max_players"] else "in the arena"
    cards = [("Map", data["map"] or "unknown", data["map_note"] or ""),
             ("Match", f"#{data['match']}" if data["match"] is not None else "-", kills),
             ("Time", clock_text, clock_note),
             ("Pilots", str(len(data["players"])), seats)]
    html = '<div class="facts">' + "".join(
        f'<div class="fact"><div class="label">{e(label)}</div><div class="value gold">{e(value)}</div>'
        f'<div class="sub">{e(sub)}</div></div>' for label, value, sub in cards) + "</div>"
    if data["restart_in_s"] is not None:
        html += f'<p class="note warn">The host restarts for the next map in {e(clock(data["restart_in_s"]))}.</p>'
    return html


def scoreboard(data):
    if data["state"] == "starting":
        return ""
    if not data["players"]:
        body = '<p class="empty">No pilots in the arena right now. Be the first.</p>'
    else:
        rows = "".join(
            f'<tr><td class="num">{place}</td><td class="pilot">{e(p["pilot"])}'
            f'{"" if p["flying"] else " <span class=tag>joining</span>"}</td>'
            f'<td class="num">{e(p["kills"])}</td><td class="num">{e(p["deaths"])}</td>'
            f'<td class="num dim">{"-" if p["ping_ms"] is None else e(p["ping_ms"])}</td></tr>'
            for place, p in enumerate(data["players"], 1))
        heads = th("#") + th("Pilot", css="pilot") + th("Kills", "K") + th("Deaths", "D") + th("Ping", "ms")
        body = f'<table class="scores"><thead><tr>{heads}</tr></thead><tbody>{rows}</tbody></table>'
    return f'<section>{header("Scoreboard")}{body}</section>'


def join_box(join):
    if join["share_line"] is None:
        body = f'<p>{e(join["note"])}</p>'
    else:
        body = (f'<div class="share"><code id="share">{e(join["share_line"])}</code>'
                '<button type="button" data-copy="share" hidden>Copy</button></div>'
                '<ol><li>Set up the game with <strong>Play.cmd</strong> '
                f'(<a href="{e(PLAY_GUIDE)}">the player guide</a> shows how).</li>'
                '<li>Choose <strong>Join a friend</strong> and paste the line above.</li>'
                '<li>Pick <strong>Play Online</strong> in the game and this host\'s arena.</li></ol>')
    return f'<section>{header("How to join")}<div class="box">{body}</div></section>'


def leaders(board):
    if board is None:
        return ""
    html = f'<section>{header("Leaderboard")}'
    if board["pilots"]:
        rows = "".join(
            f'<tr><td class="num">{place}</td><td class="pilot">{e(p["name"])}<span class="under">{e(p["rank"])}</span></td>'
            f'<td class="rank wide">{e(p["rank"])}</td>'
            f'<td class="num">{"-" if p["rating"] is None else e(round(p["rating"]))}</td>'
            f'<td class="num">{e(p["kills"])}</td><td class="num wide">{e(p["deaths"])}</td></tr>'
            for place, p in enumerate(board["pilots"], 1))
        heads = (th("#") + th("Pilot", css="pilot") + th("Rank", css="rank wide") + th("Rating", "Rtg")
                 + th("Kills", "K") + th("Deaths", css="num wide"))
        html += f'<table class="leaders"><thead><tr>{heads}</tr></thead><tbody>{rows}</tbody></table>'
    if board["matches"]:
        items = "".join(
            f'<li><span class="dim">{e(when(m["ended_utc"]))}</span> {e(m["map"])}: '
            + (f'won by <strong>{e(m["winner"])}</strong>' if m["winner"] else "no winner") + "</li>"
            for m in board["matches"])
        html += f'<h3>Recent matches</h3><ul class="matches">{items}</ul>'
    return html + "</section>"


def render(data):
    css, label = STATE.get(data["state"], STATE["starting"])
    updated = when(data["updated_utc"]) if data["updated_utc"] else "not yet"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark">
<meta name="robots" content="noindex">
<title>{e(data["title"])} - Ace of Angels</title>
<noscript><meta http-equiv="refresh" content="{NOSCRIPT_REFRESH_S}"></noscript>
<link rel="stylesheet" href="/dashboard.css">
<script src="/dashboard.js" defer></script>
</head>
<body>
<header><div class="wrap">
<div class="game gold">Ace of Angels</div>
<h1 class="gold">{e(data["title"])}</h1>
<span class="badge {css}" id="badge">{e(label)}</span>
</div></header>
<main class="wrap">
<section>{header("Now playing")}{facts(data)}</section>
{scoreboard(data)}
{join_box(data["join"])}
{leaders(data["leaderboard"])}
<p class="small">Status written {e(updated)}. This page refreshes itself.
The same data as JSON: <a href="/api/status.json">/api/status.json</a>.</p>
</main>
<footer><div class="wrap"><a href="{e(PROJECT)}">Ace of Angels preservation project</a></div></footer>
</body>
</html>
"""
