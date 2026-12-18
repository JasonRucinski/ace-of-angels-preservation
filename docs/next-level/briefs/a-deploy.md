# A. Is the persistent Linux server ready to deploy?

The Linux host (`tools/aoa_host.py` with `aoa/host/headless.py`,
`supervisor.py`, `dedicated.py`, `deploy/linux/`, guide
`docs/host/linux.md`) was deployed once on 26 October 2026 and has been
rebuilt since (one HostConfig, the Supervisor, `host.json`). It has not
been deployed in its current form. Answer: can the owner deploy it today,
and upgrade the 26 October machine, without surprises?

1. **Audit, then fix the blockers.** Read every path the service takes:
   systemd unit, config loading (new `host.json` and the old
   `rotation.json` + `host.env` pair), argument building, the supervisor
   (restart budget, rotation, recycling, watchdog, planned exit 75), the
   rotation state file across reboots, log rotation and disk use, status
   file, signal handling and shutdown, file permissions and the service
   user, bind address checks. Severity-rank what you find.
2. **Run it like production, here.** Without systemd, start
   `tools/aoa_host.py run` on a temp config with loopback and ephemeral
   ports, drive it with synthetic clients (`tests/support.py`) through at
   least two map rotations, kill the child process mid-match, stop and
   restart the supervisor and check it resumes the right map, fill the log
   past its rotation size, and run for at least 15 minutes measuring CPU,
   memory and open files. Turn the repeatable parts into a game-free test
   (keep it under two minutes for CI; a longer soak may be a separate,
   opt-in suite).
3. **`systemd-analyze verify`** the unit if available; if not, read it
   against the systemd documentation and say so.
4. **Upgrade path.** Write `docs/host/linux.md` section "Upgrading a host
   deployed before December 2026": exact commands, what changes
   (ExecStart, config file, status path), how to roll back.
5. **Preflight.** Add a deployment preflight to the headless host's `check` command (a new option or a stricter `check`)
   that a host runs before enabling the service: config valid, key file
   present, bind address assigned to this machine, ports free, state and
   log directories writable, the service user can read the game folder.
6. **Go/no-go.** End your report with a clear verdict and the list of
   things only a real deployment can confirm (real clients over the LAN,
   the VPN, a real reboot).

Base commit: given in your task. Scratch: your own folder in the scratchpad.
