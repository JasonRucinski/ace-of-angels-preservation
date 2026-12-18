"""Game events the server raises, for features that live outside it.

Persistent pilot records, announcements, bots and the web dashboard need to
know when a pilot enters flight, leaves, kills or dies, and when a match ends.
Each is a listener: an object with any of the methods below. The server calls
`events.emit(name, **fields)`; a listener without that method is skipped.

    on_join(slot, pilot)              a pilot entered flight
    on_leave(slot, pilot, reason)     a pilot left the arena
    on_kill(killer, victim, killer_pilot, victim_pilot)
                                      victim's slot died; killer is a slot or None
    on_match_start(number)
    on_match_end(number, kills, deaths, pilots, reason)
                                      kills/deaths: {slot: n}; pilots: {slot: name}
    on_tick(now)                      every server loop pass (monotonic seconds)
    on_stop()                         the server is shutting down; release threads
                                      and sockets the listener opened
    on_console(line)                  a host console line no built-in command
                                      took; return the reply text, or None
                                      when the line is not this feature's
    CONSOLE_HELP                      (attribute) text added to `help`, such
                                      as "top | pilot <name>"

A listener may talk back through the `Host` it is given (`say`, `players`),
never by reaching into the server's fields. A listener that raises is logged
and switched off, so a feature fault cannot stop a running game.
"""
import time


class Host:
    """What a listener may do to the running server."""

    def __init__(self, server):
        self._server = server

    def say(self, text, slots=None):
        """Show arena text to every pilot in flight, or only to `slots`."""
        self._server.announce(text, slots)

    def players(self):
        """{slot: pilot name} of the pilots in flight."""
        return self._server.pilots_in_flight()


class Events:
    def __init__(self, log=None):
        self.listeners = []
        self.log = log

    def add(self, listener):
        self.listeners.append(listener)
        return listener

    def emit(self, name, **fields):
        self.ask(name, all_listeners=True, **fields)

    def ask(self, name, all_listeners=False, **fields):
        """The first listener answer that is not None, or None; emit() asks everyone."""
        method = "on_" + name
        for listener in list(self.listeners):
            handler = getattr(listener, method, None)
            if handler is None:
                continue
            try:
                answer = handler(**fields)
            except Exception as error:  # noqa: BLE001 - a feature must never stop the game
                self.listeners.remove(listener)
                if self.log is not None:
                    self.log({"t": round(time.time(), 3), "event": "listener_failed",
                              "listener": type(listener).__name__, "hook": method,
                              "error": f"{type(error).__name__}: {error}"})
                continue
            if answer is not None and not all_listeners:
                return answer
        return None

    def console_help(self):
        """The CONSOLE_HELP texts of the listeners that have one."""
        return [text for text in (getattr(listener, "CONSOLE_HELP", None) for listener in self.listeners) if text]
