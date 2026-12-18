"""Optional game features: each is a module that listens to the server's events.

A feature is switched on per host with `--feature NAME` or
`--feature NAME={"option": value}` (JSON), or in a host config's `features`
object ({"NAME": {options}}). Each feature module has:

    SUMMARY                     one line for --help and the docs
    DEFAULTS                    {option: default value}
    check(options, args)        raise ValueError (one line) for bad options;
                                args are the server settings, for cross-checks
    listener(options, args)     a callable taking an aoa.host.events.Host and
                                returning the listener object (see events.py)

`options` reaching check() and listener() are DEFAULTS updated with the given
ones; unknown option names are refused here. Add a feature by writing its
module and one line in FEATURES.
"""
import json

from aoa.host.features import announcer, career, dashboard, motd

FEATURES = {
    "announcer": announcer,
    "motd": motd,
    "career": career,
    "dashboard": dashboard,
}


def parse(text):
    """(name, options) from `NAME` or `NAME={json}`; raises ValueError."""
    name, sep, raw = text.partition("=")
    if name not in FEATURES:
        raise ValueError(f"unknown feature {name!r} (known: {', '.join(sorted(FEATURES))})")
    given = {}
    if sep:
        try:
            given = json.loads(raw)
        except ValueError:
            raise ValueError(f"feature {name}: options must be a JSON object") from None
        if not isinstance(given, dict):
            raise ValueError(f"feature {name}: options must be a JSON object")
    defaults = FEATURES[name].DEFAULTS
    unknown = sorted(set(given) - set(defaults))
    if unknown:
        raise ValueError(f"feature {name}: unknown options {', '.join(unknown)} (known: {', '.join(defaults) or 'none'})")
    return name, {**defaults, **given}


def check_all(enabled, args):
    """Validate every enabled feature; enabled is {name: options}."""
    for name, options in enabled.items():
        try:
            FEATURES[name].check(options, args)
        except ValueError as error:
            raise ValueError(f"feature {name}: {error}") from None


def listeners(enabled, args):
    """The listener factories of the enabled features, in a stable order."""
    return [FEATURES[name].listener(options, args) for name, options in sorted(enabled.items())]
