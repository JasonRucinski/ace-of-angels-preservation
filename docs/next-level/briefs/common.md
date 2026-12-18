# Rules for every next-level agent

Read `docs/restructure/briefs/RULES.md` first and follow it (safety,
quality bar, commits, report format). Then `docs/next-level/PLAN.md`,
`aoa/host/events.py`, `aoa/host/features/__init__.py` and
`aoa/host/features/motd.py` (the model feature), and `CONTRIBUTING.md`'s
design rules.

- Work in your own git worktree. First step: `git reset --hard <BASE>`
  (the commit named in your task), confirm `aoa/host/events.py` exists.
- Features are listeners. Do not add per-feature code to
  `aoa/host/server.py`. If a feature truly needs a new event or a new `Host`
  method, add it in `events.py`/`server.py` in its own small commit, with a
  test, and say so in the report: the architect merges those first.
- Game-free tests only, against the real in-process server
  (`tests.support.Run` and `tests.driver.Driver`, see `tests/test_events.py`).
  Every behaviour gets a test that fails before and passes after.
- Arena text is the only way to show players words. Keep lines short
  (under about 60 characters reads well in the client) and plain.
- Do not claim anything about how it looks in the real client. Add a row to
  `docs/STATUS.md` under "Implemented but not tested" for your feature.
- Document the feature for hosts in one section of `docs/host/README.md` or
  its own page under `docs/host/`, and make sure `python3 -I tools/test.py
  --tier ci` passes (regenerate tables with the commands its failures name).
- Commit after every working step. Do not push. Report with the RULES.md
  format plus your worktree path and branch.
