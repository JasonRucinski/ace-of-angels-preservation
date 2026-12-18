# The match announcer

An optional feature (since 18 December 2026) that turns the scoreboard into
a match: short arena text lines for the moments that matter. It needs the
relay, like every feature. It has been tested only with synthetic clients;
how it reads in the real client's arena message window is untested
([status](../STATUS.md#implemented-but-not-tested)).

Switch it on with `--feature announcer` on the server or `tools/aoa_host.py`
command line, or in a host config:

```json
"features": {"announcer": {}}
```

## What pilots see

| Moment | Example |
|---|---|
| Match start, to everyone; a pilot who joins later gets it alone, with the score | `Match 1: first to 20 kills or 10 minutes.` |
| Map intro, from the map registry's note | `Map: Arena1a. 239 objects; main arena` |
| First blood | `First blood! Kestrel downs Raven.` |
| Kill streaks at 3, 5, 8 and 12 | `Kestrel is on a tear! 5 straight.` |
| A streak ended (3 or more) | `Falcon ends Kestrel's 5-kill streak.` |
| A streak lost to no killer | `Kestrel's 3-kill streak ends in flames.` |
| Revenge on your last killer | `Payback: Raven settles the score with Kestrel.` |
| Multi-kills, each kill within 4 s of the last | `Double kill for Kestrel!` |
| Two pilots killing each other at once | `Kestrel and Raven trade shots. Both go down.` |
| Lead change (ties are not announced) | `Raven takes the lead, 6-5.` or appended: `... Leads 6-5.` |
| One kill from victory (kill limit 3 or more) | `Kestrel is one kill from victory.` |
| Final minute and final 10 seconds (time limit) | `One minute left. Kestrel leads 7-5.` |
| Summary, after the server's own "Match over" line | `MVP: Kestrel, 20 kills, 3 deaths.` / `Best streak: ...` / `Most shot down: ...` |

The winner is already named by the server's result line, so the summary
does not repeat it. In a managed session the last match ends the session,
and kills reported after the end are not announced.

## Taste rules

- Kills within `merge` seconds of each other are judged together, and give
  at most `per_batch` lines, one per kill: the biggest moment wins (first
  blood over a streak over revenge), and a lead change is appended when the
  line stays under 60 characters.
- Within `pilot_gap` seconds of a line about a pilot, only a bigger moment
  for that pilot is said: a triple kill after a double, not a double right
  after first blood.
- The arena gets at most `burst` kill lines per `window` seconds. Lines over
  the limit are dropped, not queued. Start, countdown, one-kill and summary
  lines are not limited.
- `quiet` keeps only the start lines, lead changes and the summary.

## Options

| Option | Default | Meaning |
|---|---|---|
| `quiet` | `false` | Only start, lead changes and summary |
| `streaks` | `[3, 5, 8, 12]` | Streak thresholds, 1 to 4 ascending; each uses the next streak line |
| `multi_window` | `4.0` | Seconds between kills that count as a multi-kill |
| `merge` | `0.4` | Seconds over which coinciding kills are judged together |
| `per_batch` | `2` | Most lines from one merge window |
| `pilot_gap` | `8.0` | Seconds before a pilot's next line, unless it is bigger news |
| `burst`, `window` | `3`, `10.0` | Most kill lines in any `window` seconds |
| `lines` | `{}` | Rewording: `{key: text}` over the table `LINES` in `aoa/host/features/announcer.py` |

Every line is a template in `LINES`. A reworded line may use only the
fields its key offers (for example `{killer}`, `{victim}`, `{count}` for
kill lines; `{pilot}`, `{kills}`, `{deaths}` for `mvp`); anything else is
refused when the host starts. Streaks from 4, with a first streak line of
the host's own:

```
--feature 'announcer={"streaks": [4, 8], "lines": {"streak1": "{killer} is hot: {count} kills!"}}'
```
