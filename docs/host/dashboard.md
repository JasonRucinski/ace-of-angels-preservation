# The host's web page (dashboard)

An optional feature that serves a small, read-only web page from the host:
the server's name, map, match and time left, who is flying and their
scores, the leaderboard when the career feature writes one, and a "How to
join" box with the same share line the host window gives players. The
same data is served as JSON for a future server list. It is **off by
default**. Implemented and tested with synthetic clients only
([STATUS.md](../STATUS.md#implemented-but-not-tested)).

![The dashboard at desktop width, from fixture files](../next-level/screens/dashboard-desktop.png)

> **It is public on whatever network the host binds.** The page listens on
> the host's own address (its `--bind-address`), so anyone who can reach
> the game can open it: everyone on your home network for a LAN host,
> everyone on the VPN for a VPN host. It shows pilot names, scores, the
> map and the host's address, nothing else. Do not forward its port
> through your router, for the same reason as the game ports
> ([README.md](README.md#ports-and-the-firewall)).

## Switch it on

On the server command line, or as a feature of the headless host:

```text
--feature dashboard
--feature dashboard={"port": 8080, "title": "Friday Night Dogfight"}
```

In a host settings file (the Linux service's `/etc/ace-of-angels/host.json`,
or the `host` object of `work/settings.json`), add it to the `features`
object:

```json
"features": {"dashboard": {"port": 8080, "title": "Friday Night Dogfight"}}
```

| Option | Default | Meaning |
|---|---|---|
| `port` | `8080` | TCP port on the host's bind address; `0` picks a free one (the console prints it) |
| `title` | `Ace of Angels host` | the server's name at the top of the page (1 to 60 printable characters) |

It needs the status file, which the host window, the headless host and
the Linux service always write (`--status-file` on a bare server command
line). When the server starts it prints `dashboard on
http://ADDRESS:PORT/`; if the port is taken it prints `dashboard not
started` and the game runs on without it. The page goes away with the
server process, so it blinks out for a moment at each map change of a
supervised host.

On Windows, players on other PCs reach it only after a firewall rule for
that TCP port, like the game ports' rules in [lan.md](lan.md#host-setup)
and [vpn.md](vpn.md#host-setup), with the port number changed.

## What it serves

| Path | What |
|---|---|
| `/` | the page; it refreshes itself every 5 seconds (every 10 with scripts off) |
| `/api/status.json` | the same data as JSON; its fields are listed in `aoa/host/web/snapshot.py` |
| `/dashboard.css`, `/dashboard.js` | the page's style and refresh script |

Anything else is refused: other paths get 404, other methods than GET get
405. The page reads only the status file and `leaderboard.json` in the
same folder; it never lists or serves other files. Each request may send
at most 8 KiB of headers within 5 seconds, and at most 16 are served at
once. Pilot names are cut to 40 characters and escaped, and the page
loads nothing from outside the host.

The leaderboard section appears only when `leaderboard.json` exists next
to the status file and holds pilots or matches. The fields the page reads
are in the same module.
