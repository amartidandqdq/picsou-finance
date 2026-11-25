"""Sidecars that start Xvfb themselves must survive a container restart.

A restarted container keeps its /tmp: the lock and socket of the previous Xvfb are still
there, the new Xvfb exits on "Server is already active for display 99", and the readiness
loop of the entrypoint sees the stale socket and starts uvicorn without any display
(m720q, 2026-11-22 -> 2026-11-25). amex-auth already clears its lock in its image; the
pinned revolut-auth image does not, so Compose does it before the image entrypoint.

Standard library only (python3 -m unittest); needs the docker CLI to render the Compose file.
"""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

COMPOSE = Path(__file__).resolve().parents[1] / "docker-compose.yml"


def service(name):
    out = subprocess.run(
        ["docker", "compose", "-f", str(COMPOSE), "config", "--no-interpolate", "--format", "json"],
        capture_output=True, text=True, timeout=60, check=True)
    return json.loads(out.stdout)["services"][name]


@unittest.skipUnless(shutil.which("docker"), "docker CLI needed to render the Compose file")
class RevolutAuthDisplay(unittest.TestCase):
    def test_reaps_its_children(self):
        self.assertIs(service("revolut-auth").get("init"), True)

    def test_clears_the_stale_display_lock_then_runs_the_image_entrypoint(self):
        command = service("revolut-auth").get("command")
        self.assertEqual((command or [])[:2], ["sh", "-c"], command)
        script = command[2]
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            (root / ".X11-unix").mkdir()
            (root / ".X99-lock").write_text("stale")
            (root / ".X11-unix" / "X99").write_text("stale")
            (root / "entrypoint.sh").write_text(
                f'test -e {root}/.X99-lock && echo lock-left; '
                f'test -e {root}/.X11-unix/X99 && echo socket-left; echo started\n')
            # Same script, pointed at a scratch directory instead of the real /tmp.
            self.assertIn("/tmp/.X99-lock", script)
            self.assertIn("/tmp/.X11-unix/X99", script)
            out = subprocess.run(["sh", "-c", script.replace("/tmp/", f"{root}/")], cwd=root,
                                 capture_output=True, text=True, timeout=10)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout.strip(), "started")


if __name__ == "__main__":
    unittest.main()
