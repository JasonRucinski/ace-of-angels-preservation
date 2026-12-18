# E. A live web page for every host

Feature `dashboard` (`aoa/host/features/dashboard.py`, page assets in
`aoa/host/web/`): a small read-only web server, standard library only
(`http.server` in a daemon thread), so anyone can see who is playing and
how to join.

- **Pages**: `/` a single page in the style of the project web page
  (`site/index.html`: black, gold small-caps titles, blue bracketed
  headers) showing server name, map and its note, match number and time
  left, the live scoreboard, the leaderboard (from brief B's
  `leaderboard.json` next to the status file, if present; hide the section
  if not), and a "How to join" box with the share line the host window
  uses (`aoa/launchers/hosting.py`). It refreshes itself every few seconds
  with a small script; it must also work with scripts off.
  `/api/status.json` serves the same data as JSON (document its shape; a
  future server list will read it).
- **Data**: read the server's status file and `leaderboard.json`; do not
  reach into server internals. If you need data the status file lacks,
  add it to the status writer in its own commit with a test.
- **Safety**: GET only, fixed routes, everything HTML-escaped, no
  directory listing, bounded request size and time, binds the host's bind
  address on an option `port` (default 8080), off by default, a clear
  warning in the docs that it is public on whatever network the host
  binds.
- **Tests**: render the page from fixture status and leaderboard files
  (including hostile pilot names: `<script>`, quotes, very long), the JSON
  shape, refusal of other methods and unknown paths, and the feature
  starting and stopping with a real in-process server.

Base commit: given in your task.
