"""Optional features: the registry, the --feature flag, HostConfig.features and a feature in a real server; game-free.

    python -I tools/test.py test_features
"""
import tempfile
import unittest
from pathlib import Path

from aoa.host import features
from aoa.host.config import ConfigError, HostConfig
from aoa.host.runtime import parse_args
from tests.driver import Driver
from tests.support import KEY, Run


class RegistryTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(features.parse("motd"), ("motd", dict(features.FEATURES["motd"].DEFAULTS)))
        self.assertEqual(features.parse('motd={"text":"Hi"}'), ("motd", {"text": "Hi"}))
        for bad in ("nope", "motd={", 'motd=[1]', 'motd={"x":1}'):
            with self.assertRaises(ValueError, msg=bad):
                features.parse(bad)

    def test_every_feature_has_the_module_surface(self):
        for name, module in features.FEATURES.items():
            with self.subTest(name):
                self.assertTrue(module.SUMMARY)
                self.assertIsInstance(module.DEFAULTS, dict)
                self.assertTrue(callable(module.check) and callable(module.listener))

    def test_flag_validation(self):
        base = ["k", "l", "--profile", "local-guests"]
        self.assertEqual(parse_args(base + ["--feature", "motd"], raise_errors=True).features,
                         {"motd": features.FEATURES["motd"].DEFAULTS})
        with self.assertRaisesRegex(ConfigError, "given twice"):
            parse_args(base + ["--feature", "motd", "--feature", "motd"], raise_errors=True)
        with self.assertRaisesRegex(ConfigError, "too long"):
            parse_args(base + ["--feature", 'motd={"text":"' + "x" * 300 + '"}'], raise_errors=True)
        with self.assertRaisesRegex(ConfigError, "requires the relay"):
            parse_args(["k", "l", "--profile", "diagnostic", "--feature", "motd"], raise_errors=True)

    def test_host_config_round_trip(self):
        config = HostConfig(features={"motd": {"text": "Hello {pilot}"}})
        argv = config.to_argv()
        self.assertEqual(argv[argv.index("--feature") + 1], 'motd={"text":"Hello {pilot}"}')
        self.assertEqual(HostConfig.from_json(config.to_json()).features, config.features)
        with self.assertRaises(ConfigError):
            HostConfig.from_json({**config.to_json(), "features": {"motd": "on"}})


class InServerTests(unittest.TestCase):
    def test_motd_reaches_a_pilot_entering_flight(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root / "key").write_bytes(KEY)
        config = HostConfig(root=root, profile="local-guests", maps=["CTF_arena"], max_players=4,
                            ports={"station": 0, "arena": 0, "tcp": 0},
                            features={"motd": {"text": "Hello {pilot}, good hunting"}},
                            paths={"key": str(root / "key"), "log": str(root / "host.jsonl"),
                                   "status": str(root / "status.json")})
        args = config.validate()["CTF_arena"]
        run = Run(config, "CTF_arena", listeners=features.listeners(args.features, args))
        self.addCleanup(run.close)
        driver = Driver(self, run)
        a = driver.login()
        driver.pump(lambda: any(b"good hunting" in body for body in a.bodies(0x21)))


if __name__ == "__main__":
    unittest.main()
