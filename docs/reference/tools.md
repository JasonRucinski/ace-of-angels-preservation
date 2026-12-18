# Tools

Run everything from the repository root with the project's Python:
`.venv\Scripts\python.exe -I tools\<script>.py` on Windows, or
`python3 -I tools/<script>.py` on Linux (the [Linux host](../host/linux.md)
uses no venv). The commands people use keep a `tools/<name>.py` script, most
of them a three-line shim for a module of the `aoa` package; every other
module with a command line runs through `tools/run.py`
(`python -I tools/run.py --list` shows them), for example
`python -I tools/run.py aoa.formats.trn --help`. Each module's docstring
gives its usage, and `--help` prints it without doing anything else
(`tests/test_cli_help.py` checks this for every command). `archive/` holds
frozen one-off scripts whose results are committed under `evidence/` (see
`evidence/INDEX.tsv`).

The server, the host tools, `prepare_client.py`, the client launcher and
everything that reads the archive key from the client (`make_map.py install`,
`make_object.py install`, a `texture_pack.py` install) need only the standard
library, so `requirements.txt` lists no packages. `build_texture_pack.py`
needs Pillow (`requirements-texture.txt`). The analysis and emulation scripts
and `verify_local.py` need `requirements-research.txt` (`pefile`, `capstone`,
`unicorn`; `libarchive-c` optionally, for RAR disc images).

Tools write to the ignored `work\` folder. The audits that have a committed
copy under `evidence/` write `work\<same path>` by default and replace the
committed file only when given `--evidence PATH`. Every archive.org and
Wayback Machine request goes through `aoa/research/http.py`, which paces
requests and backs off on HTTP 429 and 5xx.

None of these runs the original installer. Scripts that change a game
executable accept only known, hash-checked builds and record an exact undo.

## Playing and hosting

| Script | Does |
|---|---|
| `fetch_known_builds.py DIR` | Downloads the verified 2.8.2 and 2.9.2 installers and checks their hashes: 2.9.2 from archive.org, 2.8.2 from Discmaster first with archive.org as the mirror ([where each came from](../../manifest/downloads.json)) |
| `setup_game.ps1` | Builds a playable `game\2.9.2` folder: extract, patch, register, wrapper ([play.md](../play/README.md)). Needs `.venv`; stops if a `-Wrapper` path you name is missing |
| `prepare_client.py prepare/check/undo/launch EXE` | Applies every client fix with an exact undo, verifies the result, and launches the game. `prepare` changes only the options you name |
| `Play.cmd` (repository root) | The player window: setup checklist, Play, Join a friend, Options ([play/README.md](../play/README.md), [launcher.md](../play/launcher.md)). `client_launcher.py` and `client_launcher.cmd` open the same window |
| `Host.cmd` (repository root) | The host window: who can join, start, share, watch players, message, kick, change map, stop ([host-window.md](../host/host-window.md)). `host_control.py` and `host_control.cmd` open the same window |
| `aoa_host.py run/check/status SETTINGS` | The headless host: runs, checks or inspects a host from one settings file, with crash restarts and map rotation; the Linux service and `start_lan_dogfight.ps1` run it ([linux.md](../host/linux.md)) |
| `start_lan_dogfight.ps1` | Starts the LAN or VPN dogfight server from the command line |
| `map_viewer.py serve MAP` | Serves one recovered map for flying around |
| `make_object.py install SPEC MODEL.glb CLIENT` | Adds a new object from a glTF model to a play copy's object database ([custom-objects.md](../create/custom-objects.md)) |
| `make_map.py install/serve SPEC CLIENT` | Builds a new map from a JSON spec into a play copy of the client and serves it ([custom-maps.md](../create/custom-maps.md)) |
| `station_stub.py` | The stand-in Station and arena server that all of the above run |
| `dedicated_host.py` | The Linux host's command of before 15 November 2026 (`host.env` and `rotation.json`); it still works ([linux.md](../host/linux.md)) |
| `register_activeskin.ps1` | Registers the game's dialog skin control for the current user (no admin) |
| `make_install.py` / `install_wrapper.py` | The extract and wrapper steps of `setup_game.ps1` |
| `build_texture_pack.py GAME_DIR` | Builds the 2x skin pack from your own archives with Real-ESRGAN ([texture-pack.md](../play/texture-pack.md)) |
| `texture_pack.py` | Installs or removes replacement TGA skins in a game folder |
| `run.py aoa.reel.record SHOTS` / `run.py aoa.reel.edit EDIT` | Films scripted shots of the real client and cuts them into the highlight reel ([hype-reel.md](../create/hype-reel.md)). Their inputs are `aoa/reel/shots.json` and `aoa/reel/edit.json`; `aoa/reel/bot.py` (scripted pilots), `aoa/reel/scout.py` (terrain positions and an F5 capture per map), `aoa/reel/client_mem.py` (camera forced in the running process) and `aoa/reel/window.py` (window helpers) are their parts. Windows only |

## Notes by area

- **Client patches** are modules of `aoa/client/patches/`, one per patch, used
  by `prepare_client.py` through the registry; details, addresses and the
  generated patch table are in [client-patches.md](client-patches.md). They
  have no command line of their own: the standalone commands of the optional
  rendering patches were removed on 13 November 2026 in favour of `prepare`
  options.
- **Arena1a trials** are each opt-in on the server (`--navigation-buoys`,
  `--turret-trial`, `--warp-trial`), with the read-only live memory checks
  `aoa.live.verify_navigation_buoys`, `aoa.live.verify_turret_trial` and
  `aoa.live.verify_warp_trial` ([arena1a-trials.md](../research/arena1a-trials.md)).
- **`ia_disc_find.py`** logs each searched disc in `data/disc_search.tsv`
  with `--log`; a search counts only when the disc's files were listed.
- **Live debugging** (`aoa.live`) and the reel read a running client's
  memory and run on Windows only.

## Every command and module

Generated from the module docstrings; edit those, not this list.

<!-- tools index: generated by python -I tools/run.py aoa.tools_index --write; do not edit by hand -->

### Commands in tools/

| File | What it does |
|---|---|
| `aoa_host.py` | *shim* for `aoa.host.headless`: Run, check or inspect a host from one settings file: the headless host. |
| `aoa_version.py` | *shim* for `aoa.research.version`: Read the compiled-in version of an Ace of Angels client (AOACLIENT.EXE). |
| `aoapack.py` | *shim* for `aoa.formats.aoapack`: Reader for AoA CDataHandler archives (*.aoa) and the CCompress codec. |
| `build_texture_pack.py` | *shim* for `aoa.client.build_texture_pack`: Build the 2x skin pack from your own 2.9.2 game files. |
| `client_launcher.cmd` | Windows shortcut: Kept so existing shortcuts work: the launcher is now Play.cmd in the repository root. |
| `client_launcher.py` | *shim* for `aoa.launchers.play_app`: The player window, "Ace of Angels" (Play.cmd): setup checklist, Play, Join a friend, Options. |
| `dedicated_host.py` | *shim* for `aoa.host.dedicated`: Supervise fresh game sessions, persistent map rotation and a status watchdog. |
| `export_assets.py` | *shim* for `aoa.maps.export_assets`: Turn extracted AoA archive entries into a browsable asset tree. |
| `fetch.py` | *shim* for `aoa.research.fetch`: Download a recovered build listed in manifest/downloads.json and verify it. |
| `fetch_known_builds.py` | *shim* for `aoa.research.fetch.known_builds`: Download the verified 2.8.2 and 2.9.2 installers into the folders docs/play/README.md names. |
| `gob2obj.py` | *shim* for `aoa.formats.gob`: Convert AoA .Gob models (from AoAObjects.odb) to Wavefront OBJ + MTL. |
| `host_control.cmd` | Windows shortcut: Kept so existing shortcuts work: the launcher is now Host.cmd in the repository root. |
| `host_control.py` | *shim* for `aoa.launchers.host_app`: The host window, "Ace of Angels Host" (Host.cmd): set up, start, share, watch, change map. |
| `ia_disc_find.py` | *shim* for `aoa.research.ia_disc_find`: Search inside archive.org disc images for files matching a pattern. |
| `install_wrapper.py` | *shim* for `aoa.client.install_wrapper`: Install the dgVoodoo2 DirectX 7 wrapper and a DPI-aware manifest into a game folder. |
| `make_install.py` | *shim* for `aoa.client.make_install`: Build a playable game folder from a Wise/ZIP installer without running it. |
| `make_map.py` | *shim* for `aoa.maps.make_map`: Build a new map from a JSON spec as a native 2.9.2 terrain file (*.TRN). |
| `make_object.py` | *shim* for `aoa.maps.make_object`: Add a new placeable object to a play copy's object database from a glTF model. |
| `map_viewer.py` | *shim* for `aoa.maps.map_viewer`: Fly around any recovered map in the 2.9.2 client, one map per server run. |
| `prepare_client.py` | *shim* for `aoa.client.prepare`: Prepare/check/undo/launch the supported 2.9.2 client using the user's files. |
| `register_activeskin.ps1` | PowerShell: Register (or unregister) ActiveSkin.ocx for the current user only - no admin. |
| `render_obj.py` | *shim* for `aoa.maps.render_obj`: Render a textured OBJ (as written by tools/gob2obj.py) to a PNG preview. |
| `restore_web_archive.py` | *shim* for `aoa.research.restore_web_archive`: Recover a private, read-only mirror from the documented Wayback captures. |
| `run.py` | Run a module's command line: python -I tools/run.py aoa.analysis.explore ARGS |
| `scene2obj.py` | *shim* for `aoa.formats.scene`: Rebuild AoA scene-layout .Gob files (arenas, bases, asteroid fields) as one OBJ. |
| `setup_game.ps1` | PowerShell: Build a playable Ace of Angels 2.9.2 folder for Windows 10/11 from the original installer. |
| `start_lan_dogfight.ps1` | PowerShell: Start the private LAN or VPN dogfight relay. Does not change firewall or client files. |
| `station_stub.py` | *shim* for `aoa.host.cli`: The stand-in Station and arena server's command line (tools/station_stub.py). |
| `test.py` | *shim* for `tests.runner`: Run test suites, each in its own `python -I` process, and summarize. |
| `texture_pack.py` | *shim* for `aoa.client.texture_pack`: Install or remove replacement TGA skins in a game folder's archives. |
| `verify_local.py` | Run the supported local regression gate; does not launch a real client. |
| `wayback_builds.py` | *shim* for `aoa.research.wayback`: List, and optionally download, every build the Wayback Machine saved from Flying Rock's sites. |

### aoa

Ace of Angels preservation and play tools, as one importable package.

| Module | Command line | What it is |
|---|---|---|
| `aoa.builds` |  | Known client and installer hashes of the recovered builds, keyed by version. |
| `aoa.cli` |  | Shared command-line conventions for the tools in this folder. |
| `aoa.paths` |  | Repository paths: ROOT, the ignored WORK folder, and the tools/ command scripts. |
| `aoa.tools_index` | yes | Write the tool index of docs/reference/tools.md from the module docstrings. |

### aoa.analysis

Disassembly and static-analysis tools for the client executables.

| Module | Command line | What it is |
|---|---|---|
| `aoa.analysis.cache_args` |  | Old command lines that still name a disassembly cache; standard library only. |
| `aoa.analysis.dialogs` | yes | List dialog templates (RT_DIALOG) and their controls from a PE's resources. |
| `aoa.analysis.dispatch_table` | yes | Extract a MSVC two-level switch (byte index table + dword jump table). |
| `aoa.analysis.explore` | yes | Interactive-style static exploration CLI for one client. |
| `aoa.analysis.match_funcs` | yes | Locate 2.7.1 functions in another build by masked byte signatures. |
| `aoa.analysis.message_table` | yes | Merge dispatch tables and send sites into one message-ID table (Markdown). |
| `aoa.analysis.packet_sizes` | yes | Extract the compiled structure-size diagnostics ("SFoo (%d)" log calls). |
| `aoa.analysis.pe_util` |  | Shared static-analysis helpers for the AoA clients (pefile + capstone). |
| `aoa.analysis.send_sites` | yes | Find outgoing-packet construction sites: immediate stores of a type byte to [reg + 0x498] and of a length to [reg + 0x494] (CComm packet object layout, see CComm::SendPacket 0x60DDB0). |

### aoa.client

Client preparation: the prepare engine, its base step, texture pack and install.

| Module | Command line | What it is |
|---|---|---|
| `aoa.client.asm` |  | Just enough of an x86 assembler for the client patches' code caves. |
| `aoa.client.base` |  | Former home of the logger patches (now aoa/client/patches/logger.py). |
| `aoa.client.build_texture_pack` | yes | Build the 2x skin pack from your own 2.9.2 game files. |
| `aoa.client.install_wrapper` | yes | Install the dgVoodoo2 DirectX 7 wrapper and a DPI-aware manifest into a game folder. |
| `aoa.client.layout` |  | Where the client patches put new code and runtime state: one table. |
| `aoa.client.make_install` | yes | Build a playable game folder from a Wise/ZIP installer without running it. |
| `aoa.client.patchdoc` | yes | The patch table of docs/reference/client-patches.md, generated from the patch registry. |
| `aoa.client.prepare` | yes | Prepare/check/undo/launch the supported 2.9.2 client using the user's files. |
| `aoa.client.texture_pack` | yes | Install or remove replacement TGA skins in a game folder's archives. |

### aoa.client.experiments

Bytes of the archived culling experiment, kept for aoa.emulation.render_pipeline.

| Module | Command line | What it is |
|---|---|---|
| `aoa.client.experiments.render_culling_experiment` |  | The offline culling experiment's bytes, as aoa.emulation.render_pipeline's default patch. |

### aoa.client.patches

The registry: every client patch, in the order prepare applies and reports them.

| Module | Command line | What it is |
|---|---|---|
| `aoa.client.patches.archive_terminator` |  | NUL-terminate archive data decompressed by the 2.9.2 client (findings 9.29). |
| `aoa.client.patches.asteroid_render` |  | Opt-in 2.9.2 asteroid mesh rendering instead of distant cached billboards. |
| `aoa.client.patches.background_network` |  | Keep an inactive flying client reading the network (findings 9.24). |
| `aoa.client.patches.base` |  | A client patch as data, and the generic code that reads and writes one. |
| `aoa.client.patches.cursor_warp` |  | 2.9.2 in-game cursor warp fix; library only, reversible known site. |
| `aoa.client.patches.explicit_protection` |  | Opt-in 2.9.2 protection setter prototype; no files written here. |
| `aoa.client.patches.frame_clock` |  | Millisecond game clock from QueryPerformanceCounter, plus a timer-frame gate. |
| `aoa.client.patches.logger` |  | Stability fixes that let the 2.9.2 AoA client run on modern Windows. |
| `aoa.client.patches.menu_aspect` |  | 2.9.2 ship-selection framing fix; library only, reversible known sites. |
| `aoa.client.patches.object_persistence` |  | Keep distant world models visible with their existing authored LODs. |
| `aoa.client.patches.online_terrain` |  | Online terrain hook: the server picks a map with the flight-entry marker. |
| `aoa.client.patches.own_ship_menu` |  | Keep your own hull drawn after the fighter menu previewed its model. |
| `aoa.client.patches.own_ship_model` |  | Give the player's own ship a drawable 3D model for the F2 chase camera. |
| `aoa.client.patches.physics_timestep` |  | Zero-time physics guard for the 2.9.2 client (findings 9.10). |
| `aoa.client.patches.powerup_pickup` |  | Let server-placed power-ups be picked up, and come back after a pickup. |
| `aoa.client.patches.solid_world_render` |  | Keep world model groups on their mesh path to the existing far horizon. |
| `aoa.client.patches.station_detail` |  | Pin Hy_base1 child mesh selection to its original closest detail level. |
| `aoa.client.patches.station_host` |  | The startup Station hostname field of the 2.9.2 client. |
| `aoa.client.patches.texture32` |  | Load 24/32-bit TGA textures as ARGB8888 instead of RGB565/ARGB4444. |
| `aoa.client.patches.third_person` |  | Third-person cameras for the 2.9.2 client: F2 chase, F4 orbit. |
| `aoa.client.patches.visibility_fix` |  | Bounded trigonometry in the 2.9.2 visibility routine (docs/research/rendering/pipeline-audit.md). |
| `aoa.client.patches.world_detail` |  | Select closest authored mesh/texture variants for solid world model groups. |

### aoa.emulation

Original-code emulator and the emulation checks of the local gate.

| Module | Command line | What it is |
|---|---|---|
| `aoa.emulation.check_archive_terminator` | yes | Run 2.9.2 CCompress::Decompress (0x52A630) before and after the archive-terminator patch, in Unicorn (no game process). |
| `aoa.emulation.check_client_extensions` | yes | Prove bounded 2.9.2 extension hooks in isolation, without launching the game. |
| `aoa.emulation.check_motion_state` | yes | Cross-check accumulated movement fields/absolute refresh against 2.9.2. |
| `aoa.emulation.check_movement` | yes | Check filtered movement lengths with the original 2.9.2 decoder. |
| `aoa.emulation.check_ordered_events` | yes | Emulator-only ordered protection dispatch experiment; never installs a patch. |
| `aoa.emulation.check_reliable_history` | yes | Probe the original 2.9.2 reliable receive path in Unicorn (no game process). |
| `aoa.emulation.check_station_aliases` | yes | Verify the synthetic pilot list with the 2.9.2 client's actual handler. |
| `aoa.emulation.check_station_request` | yes | Verify original 2.9.2 player-record copy and TCP request field packing. |
| `aoa.emulation.check_terrain_nodes` | yes | Original 2.9.2 terrain category dispatch and parent-transform probes. |
| `aoa.emulation.emu` |  | Unicorn x86-32 emulator for running original client code offline. |
| `aoa.emulation.render_pipeline` | yes | Bounded original-x86 rendering probes; no client launch, GUI, or network. |
| `aoa.emulation.warp_trial` |  | Headless original-client warp checks with explicit service substitutes. |

### aoa.formats

File formats: archives, cipher, models, scenes, maps and installers (standard library only).

| Module | Command line | What it is |
|---|---|---|
| `aoa.formats.aoacrypt` | yes | Python re-implementation of the AoA client's 256-byte-table packet cipher. |
| `aoa.formats.aoapack` | yes | Reader for AoA CDataHandler archives (*.aoa) and the CCompress codec. |
| `aoa.formats.gob` | yes | Convert AoA .Gob models (from AoAObjects.odb) to Wavefront OBJ + MTL. |
| `aoa.formats.installer` |  | Read the members of a Flying Rock installer without running it; standard library only. |
| `aoa.formats.legacy_layout` | yes | List the nodes of a 2.0.0-format layout Gob (e.g. |
| `aoa.formats.pe` |  | Section mapper for 32-bit Windows executables (PE); standard library only. |
| `aoa.formats.scenario` | yes | Decode a SCENARIOS.AOA mission file (the only known one is Curt3). |
| `aoa.formats.scene` | yes | Rebuild AoA scene-layout .Gob files (arenas, bases, asteroid fields) as one OBJ. |
| `aoa.formats.sco` | yes | Decode AoA .Sco object configs (ships, stations, pods) into JSON + a summary table. |
| `aoa.formats.trn` | yes | Decode a CTerrainObjectHandler terrain map (*.TRN), e.g. |
| `aoa.formats.wise` | yes | List or extract the files packed inside an Ace of Angels Wise installer. |

### aoa.host

Host: the arena server, its configuration, delivery, operations and headless runner.

| Module | Command line | What it is |
|---|---|---|
| `aoa.host.career_store` |  | Pilot careers that outlast a host process: one SQLite file, the rating and the rank ladder. |
| `aoa.host.cli` | yes | The stand-in Station and arena server's command line (tools/station_stub.py). |
| `aoa.host.combat` |  | Combat ledgers of the relay: victim-reported deaths and server-tagged missiles. |
| `aoa.host.config` |  | HostConfig: one host's settings, the only builder of the server command line. |
| `aoa.host.console` |  | The host's operator side: the player table, the status file contents and console commands. |
| `aoa.host.dedicated` | yes | Supervise fresh game sessions, persistent map rotation and a status watchdog. |
| `aoa.host.defaults` |  | The one table of host facts and defaults: profiles, networks, ports, aliases, backdrops, match limits and the managed-session settings. |
| `aoa.host.defaultsdoc` | yes | The host defaults tables of docs/host/README.md, generated from aoa/host/defaults.py. |
| `aoa.host.delivery` |  | Sustained ordered 0x1B delivery within the 2.9.2 client's 30-ID history. |
| `aoa.host.diagnostics` |  | Diagnostic delivery: the bounded 30-event reliable engine. |
| `aoa.host.events` |  | Game events the server raises, for features that live outside it. |
| `aoa.host.flagdoc` | yes | The server flag table of docs/host/server-reference.md, generated from the server's argparse. |
| `aoa.host.headless` | yes | Run, check or inspect a host from one settings file: the headless host. |
| `aoa.host.make_vessel_combat` | yes | Generate aoa/host/vessel_combat.py: per-vessel simple HP and gun damage (findings 9.46). |
| `aoa.host.match` |  | Match limits and results of the relay's dogfight. |
| `aoa.host.net_impair` |  | Metered UDP sockets with optional server-side delay/loss impairment. |
| `aoa.host.object_slots` |  | World-object indices and tags of everything the server places, from one table. |
| `aoa.host.ops` |  | Host operator helpers: atomic status file and a bounded stdin console. |
| `aoa.host.runtime` |  | Bounded local Station configuration, logging and TCP list transport. |
| `aoa.host.server` |  | The stand-in Station and arena server for one host run: ArenaServer. |
| `aoa.host.sessions` |  | Station sessions: admission, guest pilots, aliases and the arena lease. |
| `aoa.host.spawn` |  | Where relay players spawn. |
| `aoa.host.supervisor` |  | Run the server as a child process and keep it running. |
| `aoa.host.transport` |  | UDP transport of one host run: the Station and arena sockets, ingress limits, one reliable envelope per datagram and the client version gate. |
| `aoa.host.turret_trial` |  | Opt-in, inactive five-turret Arena1a placement trial. |
| `aoa.host.vessel_combat` |  | Generated by aoa/host/make_vessel_combat.py; do not edit (findings 9.46). |
| `aoa.host.vessels` |  | The fighters a host offers, and the arena messages that name one. |
| `aoa.host.warp_trial` |  | Opt-in Arena1a gates using recovered native models and destinations. |

### aoa.host.features

Optional game features: each is a module that listens to the server's events.

| Module | Command line | What it is |
|---|---|---|
| `aoa.host.features.announcer` |  | Match announcer: arena text for the moments that make a match. |
| `aoa.host.features.career` |  | Pilot careers: kills, deaths, matches, rating and rank that outlast the host process. |
| `aoa.host.features.dashboard` |  | A read-only web page for the host: who is playing, the leaderboard and how to join. |
| `aoa.host.features.motd` |  | Message of the day: a line of arena text to each pilot when they enter flight. |

### aoa.host.objects

Map objects the host places: power-ups, target ships, navigation buoys and the trials.

| Module | Command line | What it is |
|---|---|---|
| `aoa.host.objects.powerups` |  | Server-placed power-ups. |
| `aoa.host.objects.targets` |  | Passive server-owned target ships. |
| `aoa.host.objects.test_object` |  | The diagnostic passive mission ship (--experimental-object). |

### aoa.host.web

The host's read-only web dashboard: who is playing, the leaderboard and how to join.

| Module | Command line | What it is |
|---|---|---|
| `aoa.host.web.page` |  | The dashboard page: one HTML document from a snapshot (snapshot.py), every value escaped. |
| `aoa.host.web.serve` |  | A small read-only HTTP server for the dashboard, standard library only. |
| `aoa.host.web.snapshot` |  | What the dashboard shows, read from the files the host already writes. |

### aoa.launchers

Launcher windows for players and hosts.

| Module | Command line | What it is |
|---|---|---|
| `aoa.launchers.catalog` |  | What the two windows offer, and the words they use for it. |
| `aoa.launchers.client_launcher` | yes | The client options behind the player window's Options tab: read, check, apply with rollback. |
| `aoa.launchers.game_folder` |  | Look at a game folder and say what state it is in; changes nothing. |
| `aoa.launchers.host_app` | yes | The host window, "Ace of Angels Host" (Host.cmd): set up, start, share, watch, change map. |
| `aoa.launchers.host_control` | yes | The host window's old module name: main() opens aoa/launchers/host_app.py. |
| `aoa.launchers.hosting` |  | The host window's decisions, without a window: settings to HostConfig, the checks before Start, the line to share, the firewall commands, the status text and the map change that validates before it restarts. |
| `aoa.launchers.install` |  | The player's first-run steps, in order. |
| `aoa.launchers.join` |  | Join a friend's server: read what the host shared, decide how the game reaches it, check it. |
| `aoa.launchers.netinfo` |  | This PC's IPv4 addresses, each classified, using the standard library only. |
| `aoa.launchers.play_app` | yes | The player window, "Ace of Angels" (Play.cmd): setup checklist, Play, Join a friend, Options. |
| `aoa.launchers.serve` |  | Serve one map on this PC for viewing: `map_viewer.py serve` and `make_map.py serve`. |
| `aoa.launchers.settings` |  | The launchers' one settings file: work/settings.json. |
| `aoa.launchers.tkcommon` |  | What both windows share: a worker thread for slow work, the error dialog and its log file, hover help, the look, and a start-up guard. |

### aoa.live

Windows process readers and live verifiers for a running client.

| Module | Command line | What it is |
|---|---|---|
| `aoa.live.addresses_292` |  | Addresses in the running 2.9.2 client (image base 0x400000) that the live tools read. |
| `aoa.live.arena` | yes | Read-only 2.9.2 player-slot snapshot for local debugging: <PID>. |
| `aoa.live.crashdbg` | yes | Minimal Win32 debugger for running the 32-bit AoA client and catching crashes. |
| `aoa.live.frame_pacing` | yes | Read-only frame pacing probe for a running 2.9.2 client (no breakpoints). |
| `aoa.live.procmem` |  | Read and write a running client's memory on Windows (ReadProcessMemory / WriteProcessMemory). |
| `aoa.live.sample_rendering` | yes | Read-only bounded sampling of a known 2.9.2 client, without breakpoints. |
| `aoa.live.verify_navigation_buoys` | yes | Read-only live verification: PID Arena1a.Gob output.json. |
| `aoa.live.verify_turret_trial` | yes | Read-only acceptance of the inactive Arena1a placement trial in memory. |
| `aoa.live.verify_warp_trial` | yes | Read-only live gate inventory: PID export-directory output.json. |

### aoa.maps

Maps: placements, custom maps and objects, export and preview.

| Module | Command line | What it is |
|---|---|---|
| `aoa.maps.arena1a_audit` |  | The pinned terrain-creation dispatch of the 2.9.2 client, from the Arena1a audit. |
| `aoa.maps.arena_geometry` | yes | Static CTF_arena export check; does not establish in-game collision. |
| `aoa.maps.export_assets` | yes | Turn extracted AoA archive entries into a browsable asset tree. |
| `aoa.maps.export_legacy_models` | yes | Export verified 2.0.0/2.7.1 Gob geometry; shader bindings remain unresolved. |
| `aoa.maps.lod` | yes | Audit extracted 2.9.2 object mesh variants without launching the client. |
| `aoa.maps.make_map` | yes | Build a new map from a JSON spec as a native 2.9.2 terrain file (*.TRN). |
| `aoa.maps.make_object` | yes | Add a new placeable object to a play copy's object database from a glTF model. |
| `aoa.maps.map_viewer` | yes | Fly around any recovered map in the 2.9.2 client, one map per server run. |
| `aoa.maps.mapdoc` | yes | The map table of docs/reference/maps.md, generated from the map registry. |
| `aoa.maps.navigation` |  | Server-owned navigation placements from the user's original maps. |
| `aoa.maps.registry` |  | The maps the online terrain hook can load, with their markers, spawns and notes. |
| `aoa.maps.render_map_previews` | yes | Render recovered map exports into a local HTML gallery; no game is launched. |
| `aoa.maps.render_obj` | yes | Render a textured OBJ (as written by tools/gob2obj.py) to a PNG preview. |
| `aoa.maps.turret_hierarchy` |  | Decode the Arena1a node hierarchy (parent links and world transforms). |
| `aoa.maps.warp_routes` |  | Decode the Arena1a warp-gate routes (gate, destination node, positions). |

### aoa.protocol

Network protocol: datagram codec, movement and object status messages.

| Module | Command line | What it is |
|---|---|---|
| `aoa.protocol.arena` |  | Arena messages of the 2.9.2 client: ship and player loads, teams, removals, collisions, text. |
| `aoa.protocol.codec` | yes | AoA UDP datagram codec (CComm layer), as implemented by the 2.7.1 client. |
| `aoa.protocol.messages` |  | Constants every message module shares: the NUL pad byte and the log names of datagram types. |
| `aoa.protocol.motion` |  | Recovered 2.9.2 safe movement prefix; not authoritative game physics. |
| `aoa.protocol.station` |  | Station and handshake messages of the 2.9.2 client: connect acks, reliable acks, pilots, pings. |
| `aoa.protocol.tcp_list` |  | Station TCP replies: the game-server list, the custom-config list and the reply framing. |
| `aoa.protocol.turret_groups` |  | Native turret-group status codec; the turret-trial host sends it to keep turrets disabled. |

### aoa.reel

Highlight reel: scripted pilots, recording and editing.

| Module | Command line | What it is |
|---|---|---|
| `aoa.reel.bot` | yes | Scripted pilots for filming: synthetic clients that fly fixed paths. |
| `aoa.reel.client_mem` | yes | Read and write the running 2.9.2 client's memory for scripted filming. |
| `aoa.reel.edit` | yes | Cut the recorded shots into the highlight reel with ffmpeg. |
| `aoa.reel.record` | yes | Film scripted shots of the real 2.9.2 client for the highlight reel. |
| `aoa.reel.scout` | yes | Scout maps for filming: object positions plus an F5 screenshot at the spawn. |
| `aoa.reel.window` | yes | Find, foreground and send messages to the running 2.9.2 client's windows. |

### aoa.research

Archive.org and Wayback research tools behind one polite HTTP helper.

| Module | Command line | What it is |
|---|---|---|
| `aoa.research.compare_version_assets` | yes | Verify known packages and compare pristine decoded assets with 2.9.2. |
| `aoa.research.disc_image` | yes | Get files out of disc images without unpacking them to disk. |
| `aoa.research.fetch` | yes | Download a recovered build listed in manifest/downloads.json and verify it. |
| `aoa.research.http` |  | One polite way to fetch from archive.org and the Wayback Machine. |
| `aoa.research.ia_disc_find` | yes | Search inside archive.org disc images for files matching a pattern. |
| `aoa.research.ia_fulltext` | yes | Full-text search of archive.org's scanned books and magazines (OCR text). |
| `aoa.research.ia_fulltext_context` | yes | *shim*: The old name of `aoa.research.ia_fulltext context`; the research log's tool table of 20 October 2026 names it. |
| `aoa.research.ia_fulltext_search` | yes | *shim*: The old name of `aoa.research.ia_fulltext search`; the research log's tool table of 20 October 2026 names it. |
| `aoa.research.iso_stream_extract` | yes | *shim*: The old name of `aoa.research.disc_image iso`; the research log's tool table of 20 October 2026 names it. |
| `aoa.research.rar_img2iso` | yes | *shim*: The old name of `aoa.research.disc_image rar`; the research log's tool table of 20 October 2026 names it. |
| `aoa.research.restore_web_archive` | yes | Recover a private, read-only mirror from the documented Wayback captures. |
| `aoa.research.version` | yes | Read the compiled-in version of an Ace of Angels client (AOACLIENT.EXE). |
| `aoa.research.version_probe` | yes | *shim*: The old name of `tools/aoa_version.py CLIENT --detail`; kept so older commands keep working. |
| `aoa.research.wayback` | yes | List, and optionally download, every build the Wayback Machine saved from Flying Rock's sites. |

### archive.analysis

Frozen one-off analysis scripts; their output is committed under evidence/.

| Module | Command line | What it is |
|---|---|---|
| `archive.analysis.arena_inventory` | yes | Inventory extracted local scene/scenario assets; does not claim hosting support. |
| `archive.analysis.audit_arena1a` | yes | Account for Arena1a nodes using exported data and pinned client dispatch evidence. |
| `archive.analysis.audit_arena1a_rebuild` | yes | Probe original-client creation gates and inventory Arena1a rebuild work. |
| `archive.analysis.audit_level_data` | yes | Audit every recovered client for level, scenario and mission data. |
| `archive.analysis.audit_map_nodes` | yes | Inventory filled and unfilled nodes in every recovered 2.9.2 layout. |
| `archive.analysis.audit_turret_groups` | yes | Recover Arena1a turret hierarchy and verify transforms in original x86 code. |
| `archive.analysis.audit_warp_gates` | yes | Recover Arena1a warp destinations and exercise original client code offline. |
| `archive.analysis.compare_client_resources` | yes | Inventory/extract PE resources from the clients verified by compare_version_assets. |
| `archive.analysis.config_records` | yes | Dump the client's compiled name/float configuration records. |
| `archive.analysis.emulate_cipher` | yes | Cross-check aoa/formats/aoacrypt.py against the client's own cipher routines. |
| `archive.analysis.emulate_codec_271` | yes | Cross-check aoa/formats/aoapack.py's CCompress codec against the client's code. |
| `archive.analysis.gun_table` | yes | Dump the 2.9.2 client's static gun table (no game process). |
| `archive.analysis.inventory` | yes | Inventory a Wise/ZIP self-extracting installer without executing it. |
| `archive.analysis.offline_refs` | yes | Find code paths that read the client's 'offline' flag. |
| `archive.analysis.pe_facts` | yes | Dump PE identity facts: timestamp, linker, sections, imports, Rich header. |
| `archive.analysis.server_senders` | yes | Server-side senders left in the 2.7.1 client (findings 9.43). |

### archive.offline_baseline

Frozen offline-baseline experiment scripts and their tests.

| Module | Command line | What it is |
|---|---|---|
| `archive.offline_baseline.compare_render_clocks` | yes | Replay measured Windows clocks through the original 2.9.2 camera builder. |
| `archive.offline_baseline.prepare_offline_baseline` | yes | Build an isolated offline diagnostic client; never launch or register it. |
| `archive.offline_baseline.render_clock_experiment` | yes | Offline-only QPC clock experiment (archived). |
| `archive.offline_baseline.render_culling_experiment` | yes | Reversible culling correction restricted to the isolated offline baseline (archived). |
| `archive.offline_baseline.seed_offline_velocity` | yes | Seed one synthetic coast test in the isolated offline baseline only. |
| `archive.offline_baseline.test_render_clock_experiment` | yes | The archived clock experiment's own configure(); needs the game. |
| `archive.offline_baseline.test_render_culling` | yes | Regression tests for the actual offline culling machine-code patch. |
| `archive.offline_baseline.test_render_motion` | yes | Deterministic original-x86 camera and timer regressions; no UI or client launch. |

<!-- end of generated tools index -->

## Tests

How to run the suites, and which run where: [CONTRIBUTING.md](../../CONTRIBUTING.md#tests).
