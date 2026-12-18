"""Message of the day: a line of arena text to each pilot when they enter flight."""

SUMMARY = "greet each pilot with a message when they enter flight"
DEFAULTS = {"text": "Welcome to Ace of Angels, {pilot}."}
LIMIT = 200  # arena text is a fixed-size field; keep well inside it


def check(options, args):
    text = options["text"]
    if not isinstance(text, str) or not text.strip():
        raise ValueError("text must be nonempty text")
    if len(text.format(pilot="P" * 19)) > LIMIT:
        raise ValueError(f"text is too long (at most {LIMIT} characters with the pilot name)")


class Motd:
    def __init__(self, host, text):
        self.host, self.text = host, text

    def on_join(self, slot, pilot):
        self.host.say(self.text.format(pilot=pilot), {slot})


def listener(options, args):
    return lambda host: Motd(host, options["text"])
