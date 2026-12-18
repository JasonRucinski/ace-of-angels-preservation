# Next level: from preserved to worth playing

Started 18 December 2026 on branch `next-level`. Goal: make a host something
people would want to join today, with the original 2004 client. Everything
here is server-side or tooling, because the client is a closed binary we
patch, not code we own. A new client (a modern engine) is a separate,
larger decision and is not part of this round.

## Why these five

A small player base needs three things before anything else: **someone to
fight when only one or two people are online** (AI pilots), **a reason to
come back** (a career that persists, ranks, a leaderboard), and **a match
that feels alive** (announcer, streaks, a clear finish). A host also needs
to be **deployable and visible** (a verified persistent server and a web
page that shows who is playing). Everything plugs into the server through
two seams added first:

- `aoa/host/events.py`: the server raises join, leave, kill, match start,
  match end and tick; listeners talk back through `Host.say()` and
  `Host.players()`. A listener that raises is switched off and logged.
- `aoa/host/features/`: a registry of optional features, switched on with
  `--feature NAME[=JSON]` or a host config's `features` object. `motd` is
  the first, and the model for the rest.

## Workstreams (run in parallel, each in its own worktree)

| Brief | What | Owns |
|---|---|---|
| [A](briefs/a-deploy.md) | Persistent Linux server: verify it is ready to deploy, fix the blockers, write the upgrade runbook | `aoa/host/{dedicated,headless,supervisor}.py`, `deploy/`, `docs/host/linux.md` |
| [B](briefs/b-career.md) | Pilot careers: persistent stats, ranks, rating, leaderboard file | `aoa/host/features/career.py`, `aoa/host/career_store.py` |
| [C](briefs/c-announcer.md) | Match announcer: first blood, streaks, revenge, lead changes, last minute, MVP summary | `aoa/host/features/announcer.py` |
| [D](briefs/d-bots.md) | AI pilots that fly, chase, fire and can be shot down, filling empty slots | `aoa/host/bots/`, `aoa/host/features/bots.py` |
| [E](briefs/e-dashboard.md) | Live web dashboard: who is on, scores, map, leaderboard, how to join | `aoa/host/features/dashboard.py`, `aoa/host/web/` |
| [F](briefs/f-pilot-names.md) | Pilots keep the name they type, with optional name claims (added after B found careers followed login order) | `aoa/host/sessions.py`, pilot naming |

Shared files every brief may touch only by adding lines: the `FEATURES`
dict in `aoa/host/features/__init__.py`, `tests/tiers.py`, and
`docs/STATUS.md` (one row each). The architect merges and resolves those.

## Second wave (after the first merges)

- Game modes on the same seams: team battles by nation, survival waves
  against bots and target ships, king of the hill.
- Both windows: feature checkboxes in the host window; a server list in
  the player window's Join tab, fed by the dashboard's JSON.
- The project web page links to live public hosts.

## What cannot be verified here

No game client and no Windows: every feature is tested with synthetic
clients against a real in-process server. How a feature looks and feels in
the real client, above all the AI pilots, needs a real session, and
`docs/STATUS.md` says so for each.
