"""Sidecars that start Xvfb themselves must survive a container restart.

A restarted container keeps its /tmp: the lock and socket of the previous Xvfb are still
there and the new Xvfb refuses to start (m720q, 2026-11-22 -> 2026-11-25). Up to 1.1.0 the
Compose file cleared them for revolut-auth; since 1.3.x the shared Camoufox entrypoint of
the image does it. An override of the image command would now point at a script that no
longer exists, and a floating tag could bring back an image without the fix.

Standard library only (python3 -m unittest); needs the docker CLI to render the Compose file.
"""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

COMPOSE = Path(__file__).resolve().parents[1] / "docker-compose.yml"


def services():
    out = subprocess.run(
        ["docker", "compose", "-f", str(COMPOSE), "config", "--no-interpolate", "--format", "json"],
        capture_output=True, text=True, timeout=60, check=True)
    return json.loads(out.stdout)["services"]


@unittest.skipUnless(shutil.which("docker"), "docker CLI needed to render the Compose file")
class Sidecars(unittest.TestCase):
    def test_camoufox_sidecars_run_the_image_command_and_reap_their_children(self):
        for name in ("revolut-auth", "amex-auth"):
            service = services()[name]
            self.assertIs(service.get("init"), True, name)
            self.assertFalse(service.get("command"), name)

    def test_every_picsou_image_is_pinned_by_digest(self):
        for name, service in services().items():
            if "picsou" in service.get("image", ""):
                self.assertIn("@sha256:", service["image"], name)


if __name__ == "__main__":
    unittest.main()
