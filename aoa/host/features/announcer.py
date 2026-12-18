"""Match announcer: arena text for the moments that make a match.

Match start with its rules and map, first blood, kill streaks, the end of a
streak, revenge, multi-kills, trades, lead changes, the final minute, one
kill from victory, and a summary after the server's result line. Every line
is a template in LINES; a host overrides any of them, the streak thresholds
and the limits through options. Quiet mode keeps only the start, lead
changes and the summary.

Taste rules: kills that land within `merge` seconds of each other are judged
together and give at most `per_batch` lines (one per kill, the best moment
wins; a lead change rides along when it fits); within `pilot_gap` seconds
of a line about a pilot, only a bigger moment for them is said (a triple
kill after a double, not a double after first blood); and the arena gets at most
`burst` such lines per `window` seconds. Lines over the limit are dropped,
not queued: a late "double kill" is worse than none. Start, countdown and
summary lines are not rate-limited. Everything is sent on the next tick, so
it follows the server's own "Match over" and "Match started" lines.
"""
import string
import time

from aoa.maps.registry import NOTES

SUMMARY = "announce first blood, streaks, revenge, lead changes, the final minute and a match summary"

# Every line a pilot can see, by key. Fields in braces are filled in; keep
# each under about 60 characters with 12-character pilot names.
LINES = {
    "start_both": "Match {number}: first to {kills} kills or {time}.",
    "start_kills": "Match {number}: first to {kills} kills.",
    "start_time": "Match {number}: most kills in {time} wins.",
    "start_open": "Match {number}: open sky, no limits. Good hunting.",
    "map": "Map: {map}. {note}",
    "first_blood": "First blood! {killer} downs {victim}.",
    "streak1": "{killer} is warming up: {count} in a row.",
    "streak2": "{killer} is on a tear! {count} straight.",
    "streak3": "{killer} is unstoppable! {count} straight.",
    "streak4": "{killer} owns this sky! {count} straight!",
    "streak_end": "{killer} ends {victim}'s {count}-kill streak.",
    "streak_lost": "{victim}'s {count}-kill streak ends in flames.",
    "revenge": "Payback: {killer} settles the score with {victim}.",
    "multi2": "Double kill for {killer}!",
    "multi3": "Triple kill! {killer} clears the sky.",
    "multi_more": "{killer}: {count} kills in a heartbeat!",
    "trade": "{killer} and {victim} trade shots. Both go down.",
    "lead": "{killer} takes the lead, {kills}-{second}.",
    "lead_suffix": "Leads {kills}-{second}.",
    "one_kill": "{killer} is one kill from victory.",
    "one_minute": "One minute left. {standing}",
    "ten_seconds": "Ten seconds! {standing}",
    "standing_lead": "{leader} leads {kills}-{second}.",
    "standing_tie": "Tied at {kills}.",
    "standing_none": "No kills yet.",
    "mvp": "MVP: {pilot}, {kills} kills, {deaths} deaths.",
    "best_streak": "Best streak: {pilot}, {count} in a row.",
    "most_deaths": "Most shot down: {pilot}, {deaths} times.",
}
FIELDS = {
    "start_both": {"number", "kills", "time"}, "start_kills": {"number", "kills"},
    "start_time": {"number", "time"}, "start_open": {"number"}, "map": {"map", "note"},
    "one_minute": {"standing"}, "ten_seconds": {"standing"},
    "standing_lead": {"leader", "kills", "second"}, "standing_tie": {"kills"}, "standing_none": set(),
    "lead": {"killer", "kills", "second"}, "lead_suffix": {"kills", "second"},
    "streak_lost": {"victim", "count"}, "mvp": {"pilot", "kills", "deaths"}, "best_streak": {"pilot", "count"}, "most_deaths": {"pilot", "deaths"},
}
KILL_FIELDS = {"killer", "victim", "count"}  # every other line

# How much each moment matters when kills coincide; the best one is shown.
PRIORITY = {"one_kill": 90, "first_blood": 80, "streak4": 75, "streak3": 70, "multi_more": 68,
            "multi3": 66, "streak2": 60, "streak_end": 55, "trade": 50, "multi2": 45,
            "streak1": 40, "revenge": 35, "streak_lost": 30, "lead": 20}
BIG_STREAK_END = 5  # ending a streak this long outranks most moments

DEFAULTS = {
    "quiet": False,
    "streaks": [3, 5, 8, 12],   # one threshold per streak line, ascending
    "multi_window": 4.0,        # seconds between kills that count as a multi-kill
    "merge": 0.4,               # seconds over which coinciding kills are judged together
    "per_batch": 2,
    "pilot_gap": 8.0,
    "burst": 3,
    "window": 10.0,
    "lines": {},                # {key: template} overrides of LINES
}
START = object()     # outbox marker: the start lines, to everyone in flight when sent
LIMIT = 200          # arena text field; templates are checked against it
SAMPLE = "P" * 19    # the longest pilot name


def _template_fields(text):
    return {name for _, name, _, _ in string.Formatter().parse(text) if name is not None}


def check(options, args):
    if not isinstance(options["quiet"], bool):
        raise ValueError("quiet must be true or false")
    streaks = options["streaks"]
    if (not isinstance(streaks, list) or not 1 <= len(streaks) <= 4
            or not all(type(n) is int and n >= 2 for n in streaks) or streaks != sorted(set(streaks))):
        raise ValueError("streaks must be 1 to 4 ascending whole numbers of at least 2")
    for name in ("multi_window", "merge", "pilot_gap", "window"):
        value = options[name]
        if type(value) not in (int, float) or not 0 <= value <= 600:
            raise ValueError(f"{name} must be a number of seconds from 0 to 600")
    for name in ("per_batch", "burst"):
        if type(options[name]) is not int or not 1 <= options[name] <= 10:
            raise ValueError(f"{name} must be a whole number from 1 to 10")
    lines = options["lines"]
    if not isinstance(lines, dict):
        raise ValueError("lines must be an object of {key: text}")
    unknown = sorted(set(lines) - set(LINES))
    if unknown:
        raise ValueError(f"unknown lines {', '.join(unknown)}")
    for key, text in lines.items():
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"line {key} must be nonempty text")
        try:
            extra = _template_fields(text) - FIELDS.get(key, KILL_FIELDS)
        except ValueError as error:
            raise ValueError(f"line {key}: {error}") from None
        if extra:
            raise ValueError(f"line {key} uses unknown fields {', '.join(sorted(extra))}")
        try:
            sample = text.format(**{name: SAMPLE for name in FIELDS.get(key, KILL_FIELDS)})
        except (ValueError, IndexError) as error:
            raise ValueError(f"line {key}: {error}") from None
        if len(sample) > LIMIT:
            raise ValueError(f"line {key} is too long (at most {LIMIT} characters with pilot names)")


def duration(seconds):
    seconds = int(round(seconds))
    if seconds % 60 == 0:
        minutes = seconds // 60
        return f"{minutes} minute{'s' if minutes != 1 else ''}"
    if seconds < 120:
        return f"{seconds} seconds"
    return f"{seconds // 60}:{seconds % 60:02d}"


class Announcer:
    def __init__(self, host, options, kill_limit=0, time_limit=0, map_name=None, clock=time.monotonic):
        self.host, self.clock = host, clock
        self.lines = {**LINES, **options["lines"]}
        self.quiet = options["quiet"]
        self.streaks = list(options["streaks"])
        self.multi_window, self.merge = options["multi_window"], options["merge"]
        self.per_batch, self.pilot_gap = options["per_batch"], options["pilot_gap"]
        self.burst, self.window = options["burst"], options["window"]
        self.kill_limit, self.time_limit, self.map_name = kill_limit or 0, time_limit or 0, map_name
        self.outbox = []        # (text, slots) to send on the next tick
        self.batch = []         # [(moments, killer, victim)] waiting out the merge window
        self.batch_since = None
        self.sent = []          # times of rate-limited lines in the last window
        self.spoke = {}         # slot -> (time, priority) of its last kill line
        self.briefed = set()    # slots that saw this match's start lines
        self.number, self.started = None, None
        self.names = {}
        self.reset_match()

    # ----- state

    def reset_match(self):
        self.kills, self.deaths = {}, {}
        self.streak, self.best = {}, {}         # slot -> n; slot -> (n, name)
        self.multi = {}                         # slot -> (count, time of last kill)
        self.nemesis = {}                       # victim slot -> who last killed them
        self.leader = None
        self.warned = set()                     # "one_minute", "ten_seconds", ("one_kill", slot)
        self.over = False

    def line(self, key, **fields):
        return self.lines[key].format(**fields).strip()

    def standing(self):
        board = sorted(self.kills.values(), reverse=True)
        if not board or board[0] == 0:
            return self.line("standing_none")
        if len(board) > 1 and board[0] == board[1]:
            return self.line("standing_tie", kills=board[0])
        return self.line("standing_lead", leader=self.names.get(self.leader, f"Pilot{self.leader}"),
                         kills=board[0], second=board[1] if len(board) > 1 else 0)

    def start_lines(self):
        number, kills, limit = self.number, self.kill_limit, self.time_limit
        if kills and limit:
            text = [self.line("start_both", number=number, kills=kills, time=duration(limit))]
        elif kills:
            text = [self.line("start_kills", number=number, kills=kills)]
        elif limit:
            text = [self.line("start_time", number=number, time=duration(limit))]
        else:
            text = [self.line("start_open", number=number)]
        if self.map_name:
            text.append(self.line("map", map=self.map_name, note=NOTES.get(self.map_name, "")))
        return text

    # ----- events

    def on_match_start(self, number):
        if number != self.number:
            self.reset_match()
        else:  # the arena emptied and refilled: same match and scores, streaks begin again
            self.streak, self.multi, self.warned = {}, {}, set()
            self.over = False
        self.number, self.started = number, self.clock()
        self.briefed = set()
        self.outbox.append((START, None))

    def on_join(self, slot, pilot):
        self.names[slot] = pilot
        self.streak.pop(slot, None)
        self.multi.pop(slot, None)
        if self.started is None or self.over or slot in self.briefed:
            return
        if any(text is START for text, _ in self.outbox):
            return  # the pending start lines reach this pilot too
        self.briefed.add(slot)
        for text in self.start_lines() + ([self.standing()] if any(self.kills.values()) else []):
            self.host.say(text, {slot})

    def on_leave(self, slot, pilot, reason):
        self.streak.pop(slot, None)
        self.multi.pop(slot, None)
        self.nemesis.pop(slot, None)
        for victim, killer in list(self.nemesis.items()):
            if killer == slot:
                del self.nemesis[victim]
        self.briefed.discard(slot)

    def on_kill(self, killer, victim, killer_pilot, victim_pilot):
        if self.over:
            return
        now = self.clock()
        self.names[victim] = victim_pilot
        self.deaths[victim] = self.deaths.get(victim, 0) + 1
        lost = self.streak.pop(victim, 0)
        self.multi.pop(victim, None)
        if killer is None:
            moments = []
            if lost >= self.streaks[0]:
                moments.append(("streak_lost", None, {"victim": victim_pilot, "count": lost}))
            self.queue(moments, now)
            return
        self.names[killer] = killer_pilot
        first = not any(self.kills.values())
        self.kills[killer] = self.kills.get(killer, 0) + 1
        count = self.streak[killer] = self.streak.get(killer, 0) + 1
        if count > self.best.get(killer, (0, ""))[0]:
            self.best[killer] = (count, killer_pilot)
        names = {"killer": killer_pilot, "victim": victim_pilot, "count": count}
        moments = []
        if first:
            moments.append(("first_blood", killer, names))
        if count in self.streaks:
            moments.append((f"streak{self.streaks.index(count) + 1}", killer, names))
        if lost >= self.streaks[0]:
            moments.append(("streak_end", killer, {**names, "count": lost}))
        if self.nemesis.pop(killer, None) == victim:
            moments.append(("revenge", killer, names))
        self.nemesis[victim] = killer
        chain, last = self.multi.get(killer, (0, None))
        chain = chain + 1 if last is not None and now - last <= self.multi_window else 1
        self.multi[killer] = (chain, now)
        if chain >= 2:
            key = "multi2" if chain == 2 else "multi3" if chain == 3 else "multi_more"
            moments.append((key, killer, {**names, "count": chain}))
        if self.kill_limit >= 3 and self.kills[killer] == self.kill_limit - 1 and ("one_kill", killer) not in self.warned:
            self.warned.add(("one_kill", killer))
            moments.append(("one_kill", killer, names))
        board = sorted(self.kills.values(), reverse=True)
        if board[0] == self.kills[killer] and board[1:2] != board[:1]:  # the killer alone on top
            if self.leader != killer and not first:
                second = board[1] if len(board) > 1 else 0
                moments.append(("lead", killer, {"killer": killer_pilot, "kills": board[0], "second": second}))
            self.leader = killer
        self.queue(moments, now, killer, victim)

    def on_match_end(self, number, kills, deaths, pilots, reason):
        self.flush_batch()
        self.over = True
        names = {**self.names, **pilots}
        name = lambda slot: names.get(slot, f"Pilot{slot}")  # noqa: E731
        scored = [slot for slot, n in kills.items() if n]
        if not scored:
            return
        mvp = max(scored, key=lambda slot: (kills[slot], -deaths.get(slot, 0)))
        self.outbox.append((self.line("mvp", pilot=name(mvp), kills=kills[mvp], deaths=deaths.get(mvp, 0)), None))
        best = max(self.best.items(), key=lambda item: item[1][0], default=None)
        if best is not None and best[1][0] >= 2:
            self.outbox.append((self.line("best_streak", pilot=best[1][1], count=best[1][0]), None))
        loser = max(deaths, key=lambda slot: deaths[slot], default=None)
        if loser is not None and loser != mvp and deaths[loser] >= 2:
            self.outbox.append((self.line("most_deaths", pilot=name(loser), deaths=deaths[loser]), None))

    def on_tick(self, now):
        if self.batch and now - self.batch_since >= self.merge:
            self.flush_batch(now)
        if not self.over and not self.quiet and self.started is not None and self.time_limit:
            left = self.started + self.time_limit - now
            for key, mark, shortest in (("one_minute", 60, 120), ("ten_seconds", 10, 30)):
                if self.time_limit >= shortest and left <= mark and key not in self.warned:
                    self.warned.add(key)
                    if left > 0 and (key == "ten_seconds" or left > 10):
                        self.outbox.append((self.line(key, standing=self.standing()), None))
        outbox, self.outbox = self.outbox, []
        for text, slots in outbox:
            if text is START:
                self.briefed |= set(self.host.players())
                for line in self.start_lines():
                    self.host.say(line)
            else:
                self.host.say(text, slots)

    # ----- choosing kill lines

    def queue(self, moments, now, killer=None, victim=None):
        if self.quiet:
            moments = [m for m in moments if m[0] == "lead"]
        if not self.batch:
            self.batch_since = now
        self.batch.append((moments, killer, victim))

    def priority(self, key, fields):
        if key == "streak_end" and fields["count"] >= BIG_STREAK_END:
            return PRIORITY["streak3"] + 1
        return PRIORITY[key]

    def flush_batch(self, now=None):
        """Turn the kills of one merge window into at most per_batch lines."""
        now = self.clock() if now is None else now
        batch, self.batch = self.batch, []
        candidates, leads = [], {}  # (priority, key, subject, fields, kill indexes); index -> lead
        for index, (moments, killer, victim) in enumerate(batch):
            for key, subject, fields in moments:
                if key == "lead":
                    leads[index] = (subject, fields)
                else:
                    candidates.append((self.priority(key, fields), key, subject, fields, {index}))
            for other, (_, killer_b, victim_b) in enumerate(batch[:index]):
                if killer is not None and (killer, victim) == (victim_b, killer_b) and not self.quiet:
                    fields = {"killer": self.names[killer_b], "victim": self.names[killer], "count": 0}
                    candidates.append((PRIORITY["trade"], "trade", killer_b, fields, {other, index}))
        candidates.sort(key=lambda c: -c[0])
        used, shown = set(), 0
        for _, key, subject, fields, kills in candidates:
            if shown >= self.per_batch:
                break
            if kills & used or not self.allowed(subject, now, PRIORITY[key], essential=key == "one_kill"):
                continue
            text = self.line(key, **fields)
            for index in sorted(kills):
                lead = leads.get(index)
                if lead is not None and lead[0] == subject:
                    suffix = self.line("lead_suffix", kills=lead[1]["kills"], second=lead[1]["second"])
                    if len(text) + 1 + len(suffix) <= 60:
                        text = f"{text} {suffix}"
                        del leads[index]
            used |= kills
            shown += 1
            self.outbox.append((text, None))
        if leads and shown < self.per_batch:
            subject, fields = leads[max(leads)]
            if subject == self.leader and self.allowed(None, now, PRIORITY["lead"]):
                self.outbox.append((self.line("lead", **fields), None))

    def allowed(self, subject, now, priority, essential=False):
        """Within the arena's burst, and the pilot's first line in pilot_gap or a louder one."""
        self.sent = [t for t in self.sent if now - t < self.window]
        if not essential:
            if len(self.sent) >= self.burst:
                return False
            last, loudness = self.spoke.get(subject, (-1e9, 0))
            if subject is not None and now - last < self.pilot_gap and priority <= loudness:
                return False
        self.sent.append(now)
        if subject is not None:
            self.spoke[subject] = (now, priority)
        return True


def listener(options, args):
    kill_limit = getattr(args, "kill_limit", 0)
    time_limit = getattr(args, "time_limit", 0)
    map_name = getattr(args, "map", None)
    return lambda host: Announcer(host, options, kill_limit, time_limit, map_name)
