# D. AI pilots: someone to fight at any hour

The hardest and most valuable piece. Server-side pilots that the real
clients see as ordinary players: they fly, chase, fire and can be shot
down, and they fill empty slots so one person can play.

Read first, closely: `docs/research/findings.md` sections 9.25 to 9.32
(how movement, gunfire state, damage and deaths travel; damage is computed
by the victim's client), 9.45 and 9.46 (server-spawned ships and how
shooters' clients report damage they deal, "perceived damage"), and
`aoa/reel/bot.py` (scripted pilots that log in like a client). The relay's
own packet builders are in `aoa/protocol/` and `aoa/host/vessels.py`.

1. **Research note first** (`docs/research/bots.md`): from the findings and
   the code, how a server-side pilot appears to clients (player record,
   motion snapshots, orientation, the gun-fire block), how it can hurt a
   human (its fire state and orientation make the victim's client compute
   hits), and how the server can know when a human hits a bot (which
   message carries damage the shooter's client perceives, if any, for a
   player-type target). Mark each point verified (with the section) or
   assumed. If bots cannot be damaged by any known message, say so and
   design around it (for example the server decides hits geometrically
   from both ships' reported motion and fire state).
2. **Engine** (`aoa/host/bots/`): steering in the server's world units at
   a fixed tick (chase the nearest human, keep a firing range, break off
   and turn, avoid flying through the map centre spawn), aiming with lead,
   firing in bursts when the target is in a cone, three difficulty levels
   (reaction, accuracy, aggression), names from the game's own AI callsign
   list (`docs/research/level-data.md`) or the lore, and a death and
   respawn path that goes through the same scoring as humans so careers
   and the announcer just work.
3. **Feature `bots`**: options `count` (fixed) or `fill_to` (keep this
   many combatants; bots leave as humans join), `difficulty`, `hull`.
   Bots occupy real slots, count toward `max_players` honestly, and are
   marked as bots in the status file and the log.
4. **Tests**: steering and aiming as pure functions; an in-process server
   where a synthetic human sees the bot's player record and moving motion
   snapshots, receives its fire state when in the cone, and a bot death
   reaches the scoreboard.

You may need new events or `Host` methods (spawn a pilot, send motion, send
a death): add them in their own commits as the common rules say. Say
plainly in the report and in STATUS that no real client has seen a bot.

Base commit: given in your task.
