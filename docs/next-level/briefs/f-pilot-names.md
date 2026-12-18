# F. Pilots keep the name they type

Careers (brief B) follow a name, but today the server ignores the name a
player types at the Station login and hands out `testpilot-01`, `-02` in
login order. So a career follows a login order, not a person. Fix that.

Read first: `docs/research/findings.md` sections 4 (the connect request:
"the login block starts with the handle (20 bytes) and holds the password
at +0x14"), 9.2 and 9.3 (the handle gate and the 0x9A alias list), 9.20
(guest ownership), and `aoa/host/sessions.py`, which assigns names today.

1. **Use the typed handle.** In the guest profiles, take the pilot name
   from the Station connect request's login block, cleaned to what the
   client can show and the 0x9A list and arena player records can carry
   (printable ASCII, the field widths in the code). Empty or unusable
   handles fall back to today's `testpilot-NN`. Two pilots with the same
   name at once: the second gets a short suffix, and both are told. The
   arena-admission check that compares the login block's name must keep
   working (`sessions.py` compares `payload[31:51]` to the pilot).
2. **Name claims (option).** A server option, off by default and on in the
   Linux example config, lets the first login with a name claim it with
   that login's password; a later login with the same name and a different
   password gets the fallback name and an arena message saying the name is
   taken. Store only a salted `hashlib.scrypt` hash, in its own file under
   `work/host/` (not the career database, so careers stay readable). Be
   plain in the docs: the 2004 client sends the password under a fixed
   cipher, so this keeps friends from taking each other's names, not
   attackers; players must not reuse a real password. A host can release a
   name from the console.
3. **Tests** with synthetic clients whose login block carries a chosen
   handle and password (`tests/support.py` builds the request): typed name
   used end to end (alias list, arena player record, career, status file),
   duplicates, hostile names (control bytes, overlong, non-ASCII), claims
   and releases, and the server-config snapshot updated only where the
   behaviour changed.
4. **Docs**: `docs/host/careers.md` (if present on your base, else
   `docs/host/README.md`), `docs/play/README.md` (what to type at login),
   `docs/STATUS.md` (implemented, untested with a real client).

Real-client checks you cannot do here, list them: the handle field really
holds the typed name in 2.9.2 (the research is static), and how the
Station dialog shows a renamed or suffixed pilot.
