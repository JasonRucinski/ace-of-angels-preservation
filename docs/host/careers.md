# Pilot careers

The `career` feature keeps each pilot's kills, deaths, matches, wins, best
streak, rating and rank in one file, so they survive match ends, map
changes, crash restarts and reboots. It is off unless a host switches it on.
Tested only with synthetic clients on one machine; how its lines read in
the real client has not been seen ([STATUS](../STATUS.md#implemented-but-not-tested)).

**A pilot is a name, and names are not authenticated.** There are no
accounts: whoever flies under a name adds to that name's career. Names
compare without regard to case. The slot names the server uses when it has
no name (`LocalPilot3`) are never recorded.

**What a name is today.** The server, not the player, picks pilot names. A
guest profile (`local-guests`, `lan-dogfight`, `vpn-dogfight`) names pilots
`testpilot-01`, `testpilot-02` … in the order they log in, starting again at
01 in every server process; the other profiles have only slot names, so
nothing is recorded there. Until the server takes the name a player types
at login, a career belongs to a login order, not to a person. Read a
leaderboard with that in mind.

## Switch it on

In a host config (`deploy/linux/host.json.example`, or the file the host
window writes), add `"features": {"career": {}}`, with options inside the
braces, for example `{"career": {"path": "/srv/aoa/career.sqlite"}}`. For
one run of the headless host, pass it to the server after `--`:

```
python3 -I tools/aoa_host.py run --profile vpn-dogfight -- --feature career
```

| Option | Default | Meaning |
|---|---|---|
| `path` | `work/host/career.sqlite` | The career file (SQLite); a relative path is under the repository |
| `leaderboard` | next to the status file | Where `leaderboard.json` goes; without a status file, next to `path` |
| `top` | 10 | Pilots in `top` and in `leaderboard.json` (1–100) |
| `matches` | 10 | Recent matches in `leaderboard.json` (1–100) |

Every host process of a rotation may share one file; so may two hosts.
Each write is one short transaction. If the file is corrupt, from a newer
version, or held locked by another program for more than half a second,
the feature switches itself off and the host log says why
(`"event": "listener_failed"`); the game goes on without it. Back the file
up like any other data; deleting it starts every career again.

## What pilots see

- On flight entry, to that pilot: `Welcome back, Raven. Lieutenant, 42 kills.`
  (a new name: `Welcome, Raven. Your career starts as a Cadet.`).
- To everyone, on a promotion: `Raven is promoted to Wing Commander!`

## Rating and ranks

The rating is Elo per kill. Every pilot starts at 1000. A kill moves
`24 × (1 − expected)` points from the victim to the killer, where `expected`
is the chance the killer had of winning that duel by rating
(`1 / (1 + 10^((victim − killer) / 400))`): downing an equal gives 12,
downing a stronger pilot more, a weaker one less. A death with no valid
killer, or a pilot who downs themself, counts only the death and moves no
points. A kill of a pilot who is not recorded counts the kill, without points.

A rank needs both a number of kills and a rating, and is never lost once
reached (a rating may still fall). The table is `RANKS` in
`aoa/host/career_store.py`:

| Rank | Kills at least | Rating at least |
|---|---|---|
| Cadet | 0 | 0 |
| Flight Officer | 5 | 0 |
| Lieutenant | 20 | 1000 |
| Squadron Leader | 50 | 1050 |
| Wing Commander | 100 | 1100 |
| Ace | 200 | 1200 |
| Ace of Angels | 400 | 1300 |

A match counts for the pilots in flight when it ends; its single top scorer
with at least one kill gets the win (a tie has no winner). A streak is kills
without dying within one match.

## Console

With the host console (`aoa_host.py run --console`), two more commands:

- `top`: the best pilots by rating.
- `pilot NAME`: one pilot's rank, rating, record, first and last seen.

## leaderboard.json

Replaced atomically after every match and at most every 10 seconds while
pilots score, for the web dashboard or any page. Schema 1; later versions
only add fields. The shape is in the docstring of
`aoa/host/features/career.py`; in short: `schema`, `updated_utc`, `ranks`
(the table above), `pilots` (best rating first, those with a kill or death:
place, name, rank, rating, kills, deaths, matches, wins, best_streak,
first_seen_utc, last_seen_utc) and `matches` (newest first: id, map,
started_utc, ended_utc, reason, winner, scores). A match whose `ended_utc`
is null is in progress, or its host stopped before it ended.
