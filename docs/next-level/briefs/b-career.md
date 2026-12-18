# B. Pilot careers: a reason to come back

Today pilots, scores and bans last one host process. Give each pilot a
career that survives map changes, restarts and reboots.

- **Store** (`aoa/host/career_store.py`, standard-library `sqlite3`): one
  file (default `work/host/career.sqlite`, set by the feature's `path`
  option), schema-versioned, safe when the supervisor restarts the server
  between maps. Per pilot: name (the identity: there are no accounts, so
  say plainly that names are not authenticated), first and last seen,
  kills, deaths, matches, wins, best streak, rating. Per match: map, start,
  end, result. Writes are small transactions; a locked or corrupt file
  logs and disables the feature, never stops the game.
- **Rating and ranks**: a simple, explainable rating (Elo-style per kill
  is fine) and a rank ladder with names that fit the game's world
  (for example Cadet, Flight Officer, Lieutenant, Wing Commander, Ace,
  Ace of Angels). Put the thresholds in one table.
- **Feature `career`** (`aoa/host/features/career.py`): records joins,
  kills, deaths and match results; on join greets with rank and record
  ("Welcome back, Raven. Lieutenant, 42 kills."); announces rank-ups to
  everyone; writes `leaderboard.json` (top pilots, recent matches) next to
  the status file after each match and at most every 10 s, atomically, for
  the dashboard (brief E) to read. Document the JSON shape in the module.
- **Console**: if the host console exists (`aoa/host/console.py`), add
  `top` and `pilot NAME`; else report that it needs one.
- **Tests**: the store (schema, upgrades, concurrent restarts, corrupt
  file), the rating, and a real in-process server where two synthetic
  pilots fight, the server restarts (new `Run`), and the career carries on.

Base commit: given in your task.
