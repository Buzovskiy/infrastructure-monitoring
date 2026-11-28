"""Regression tests for Docker Compose 2.6 first-run discovery."""
import importlib.util
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "reconcile", str(Path(__file__).resolve().parents[1] /
                     "scripts/reconcile-blackbox.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class DiscoveryTests(unittest.TestCase):
    def test_first_run(self):
        with patch.object(mod, "docker", return_value=subprocess.CompletedProcess(
                [], 0, "", "")) as call:
            self.assertIsNone(mod.current_sidecar())
            self.assertEqual(call.call_args[0][:2], ("ps", "-a"))

    def test_existing_sidecar(self):
        with patch.object(mod, "docker", return_value=subprocess.CompletedProcess(
                [], 0, "abc\n", "")), patch.object(mod, "inspect",
                return_value={"Id": "abc"}) as inspect:
            self.assertEqual(mod.current_sidecar(), {"Id": "abc"})
            inspect.assert_called_once_with("abc")

    def test_duplicate_sidecars(self):
        with patch.object(mod, "docker", return_value=subprocess.CompletedProcess(
                [], 0, "abc\ndef\n", "")):
            with self.assertRaises(RuntimeError):
                mod.current_sidecar()

    def test_docker_error_includes_stderr(self):
        with patch.object(mod.subprocess, "run", return_value=subprocess.CompletedProcess(
                ["docker", "ps"], 1, "", "permission denied")):
            with self.assertRaisesRegex(RuntimeError, "permission denied"):
                mod.docker("ps")

    def test_missing_application_does_not_stop_nonexistent_sidecar(self):
        with patch.object(mod, "inspect", return_value=None), \
                patch.object(mod, "publish"), \
                patch.object(mod, "current_sidecar", return_value=None), \
                patch.object(mod, "docker") as docker:
            mod.reconcile({"container": "example"})
            docker.assert_not_called()


if __name__ == "__main__":
    unittest.main()
