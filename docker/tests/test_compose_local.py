"""What docker-compose.yml must keep on m720q, checked on the file as Compose renders it.

Standard library only (python3 -m unittest); needs the docker CLI.
"""
import functools
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

COMPOSE = Path(__file__).resolve().parents[1] / "docker-compose.yml"
ENV_EXAMPLE = COMPOSE.with_name(".env.example")


@functools.cache
def config():
    out = subprocess.run(
        ["docker", "compose", "-f", str(COMPOSE), "config", "--no-interpolate", "--format", "json"],
        capture_output=True, text=True, timeout=60, check=True)
    return json.loads(out.stdout)


def services():
    return config()["services"]


def networks_of(service):
    return set(service.get("networks") or {})


def connectors():
    return {name: svc for name, svc in services().items() if name.endswith("-auth")}


@unittest.skipUnless(shutil.which("docker"), "docker CLI needed to render the Compose file")
class Rustrak(unittest.TestCase):
    """Why: see networks.rustrak in docker-compose.yml."""

    def test_rustrak_is_the_existing_external_network(self):
        net = config().get("networks", {}).get("rustrak")
        self.assertIsNotNone(net, "network rustrak not declared")
        self.assertIs(net.get("external"), True, net)
        self.assertEqual(net.get("name"), "rustrak-picsou-finance", net)

    def test_app_joins_rustrak_and_keeps_its_networks(self):
        nets = networks_of(services()["app"])
        self.assertTrue({"rustrak", "default", "fortuneo-auth-net", "tls-proxy"} <= nets, nets)

    def test_only_the_app_joins_rustrak(self):
        joined = {name for name, svc in services().items() if "rustrak" in networks_of(svc)}
        self.assertEqual(joined, {"app"})

    def test_the_dsn_is_never_written_in_this_public_file(self):
        self.assertEqual(services()["app"]["environment"]["APP_TELEMETRY_DSN"], "${APP_TELEMETRY_DSN:-}")


@unittest.skipUnless(shutil.which("docker"), "docker CLI needed to render the Compose file")
class Connectors(unittest.TestCase):
    def test_every_connector_gets_the_key_the_app_sends_and_restarts(self):
        key = services()["app"]["environment"]["APP_SIDECAR_API_KEY"]
        self.assertIn(":?", key, "the stack must refuse to start without the key")
        self.assertTrue(connectors())
        for name, svc in connectors().items():
            self.assertEqual(svc.get("environment", {}).get("APP_SIDECAR_API_KEY"), key, name)
            self.assertEqual(svc.get("restart"), "unless-stopped", name)

    def test_camoufox_connectors_run_the_image_command_and_reap_their_children(self):
        # A restarted container keeps its /tmp, so a stale Xvfb lock blocked revolut-auth
        # (2026-11-22 -> 25). Since 1.3.x the image entrypoint clears it: a command override
        # would bypass it.
        for name in ("revolut-auth", "amex-auth"):
            service = services()[name]
            self.assertIs(service.get("init"), True, name)
            self.assertFalse(service.get("command"), name)

    def test_every_picsou_image_is_pinned_by_digest(self):
        for name, service in services().items():
            if "picsou" in service.get("image", ""):
                self.assertIn("@sha256:", service["image"], name)

    def test_connector_healthchecks_use_lightweight_python_socket(self):
        for name, svc in connectors().items():
            test_cmd = svc.get("healthcheck", {}).get("test", [])
            self.assertIn("-S", test_cmd, name)
            self.assertNotIn("urllib.request", " ".join(test_cmd), name)

    def test_db_has_ssd_oltp_tuning(self):
        cmd = services()["db"].get("command", [])
        self.assertIn("jit=off", cmd)
        self.assertIn("random_page_cost=1.1", cmd)


@unittest.skipUnless(shutil.which("docker"), "docker CLI needed to render the Compose file")
class TlsProxy(unittest.TestCase):
    def test_the_app_trusts_the_address_the_proxy_gets(self):
        proxy = services()["proxy"]["networks"]["tls-proxy"]["ipv4_address"]
        self.assertEqual(services()["app"]["environment"]["PICSOU_PROXY_IP"], proxy)


def values_when_unset():
    """{variable: {values when unset}} for every ${...} the Compose file interpolates."""
    found = {}
    for name, op, default in re.findall(r"\$\{(\w+)(?::?([-?])([^}]*))?\}", json.dumps(config())):
        found.setdefault(name, set()).add(default if op == "-" else "")
    return found


def listed_in_env_example():
    lines = ENV_EXAMPLE.read_text(encoding="utf-8").splitlines()
    return dict(m.groups() for m in map(re.compile(r"# ?([A-Z][A-Z0-9_]*)=(.*)").fullmatch, lines) if m)


@unittest.skipUnless(shutil.which("docker"), "docker CLI needed to render the Compose file")
class EnvExample(unittest.TestCase):
    def test_each_variable_has_one_value_when_unset(self):
        several = {name: values for name, values in values_when_unset().items() if len(values) > 1}
        self.assertEqual(several, {})

    def test_lists_exactly_the_variables_compose_reads_with_their_value_when_unset(self):
        expected = {name: min(values) for name, values in values_when_unset().items()}
        self.assertTrue(expected)
        # COMPOSE_PROFILES is read by the Compose CLI itself, never interpolated in the file.
        self.assertEqual(listed_in_env_example(), {**expected, "COMPOSE_PROFILES": ""})


if __name__ == "__main__":
    unittest.main()
