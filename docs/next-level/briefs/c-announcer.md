# C. A match that feels alive

Feature `announcer` (`aoa/host/features/announcer.py`): arena text that
turns a silent scoreboard into a match.

- **Moments**: match start with its rules ("First to 20 kills or 10
  minutes"), first blood, kill streaks at 3/5/8/12 with escalating words,
  streak ended ("Kestrel ends Raven's 5-kill streak"), revenge, a
  multi-kill within a short window, lead changes, the final minute and
  final 10 seconds (time limit) or one kill from victory (kill limit), and
  a match summary: winner, MVP by kills, most deaths, longest streak.
- **Map intro**: on match start, the map's name and its one-line note from
  `aoa/maps/registry.py`.
- **Taste**: never flood. Rate-limit per pilot and overall, merge moments
  that coincide, keep every line under about 60 characters, and make the
  wording and thresholds data (one table) so a host can tune them through
  feature options. A quiet mode option keeps only start, lead and summary.
- **Timing**: the feature needs the match's time limit and start; take
  them from the server settings (`args`) and the events, not from server
  internals. If an event is missing (for example match time remaining),
  add it as the common rules say.
- **Tests**: unit tests of the logic with synthetic event sequences
  (streaks, ties, simultaneous deaths, a pilot leaving mid-streak), plus
  one in-process server test that a real kill produces the line.

Base commit: given in your task.
