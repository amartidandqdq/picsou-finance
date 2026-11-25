"""Error reports of the app reach the self-hosted Rustrak collector (Sentry protocol).

The upstream app already ships opt-in telemetry (docs/features/telemetry.md upstream): the
backend SDK and the browser tunnel send only to APP_TELEMETRY_DSN, and only once the instance
admin consented (app_setting telemetry.consent = ENABLED). On m720q the nftables hostfilter
drops container -> host traffic except 18800/53, so the app cannot use the loopback port of
Rustrak: it joins the dedicated external Docker network "rustrak-picsou-finance" (internal,
shared only with the rustrak container, compose key "rustrak") and the DSN points at rustrak:8080.
Only the app joins it: the bank sidecars (*-auth) and the database must never be instrumented
nor reach the collector.
Standard library only (python3 -m unittest); needs the docker CLI to render the Compose file.
"""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

COMPOSE = Path(__file__).resolve().parents[1] / "docker-compose.yml"


def config():
    out = subprocess.run(
        ["docker", "compose", "-f", str(COMPOSE), "config", "--no-interpolate", "--format", "json"],
        capture_output=True, text=True, timeout=60, check=True)
    return json.loads(out.stdout)


def networks_of(service):
    nets = service.get("networks") or {}
    return set(nets) if isinstance(nets, dict) else set(nets)


@unittest.skipUnless(shutil.which("docker"), "docker CLI needed to render the Compose file")
class RustrakNetwork(unittest.TestCase):
    def test_rustrak_is_the_existing_external_network(self):
        net = config().get("networks", {}).get("rustrak")
        self.assertIsNotNone(net, "network rustrak not declared")
        self.assertIs(net.get("external"), True, net)
        self.assertEqual(net.get("name"), "rustrak-picsou-finance", net)

    def test_app_joins_rustrak_and_keeps_its_networks(self):
        nets = networks_of(config()["services"]["app"])
        self.assertTrue({"rustrak", "default", "fortuneo-auth-net"} <= nets, nets)

    def test_only_the_app_joins_rustrak(self):
        joined = {name for name, svc in config()["services"].items()
                  if "rustrak" in networks_of(svc)}
        self.assertEqual(joined, {"app"})

    def test_app_reads_the_dsn_from_the_environment_only(self):
        env = config()["services"]["app"].get("environment") or {}
        self.assertEqual(env.get("APP_TELEMETRY_DSN"), "${APP_TELEMETRY_DSN:-}")


if __name__ == "__main__":
    unittest.main()
