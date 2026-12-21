"""Admission boundary/failure tests. Live sampler verification is recorded in LOG.md."""
import importlib.machinery
import importlib.util
import io
import json
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import _bridge_load as load

loader = importlib.machinery.SourceFileLoader("bridge_ram_check", str(SCRIPTS / "bridge-ram-check"))
spec = importlib.util.spec_from_loader(loader.name, loader)
gate = importlib.util.module_from_spec(spec)
loader.exec_module(gate)


class AdmissionTests(unittest.TestCase):
    def test_exact_threshold_and_one_byte_below(self):
        self.assertEqual(load.admission(3 * 1024**3, "task"), (0, ""))
        code, text = load.admission(3 * 1024**3 - 1, "task")
        self.assertEqual(code, 1)
        self.assertIn("2.9 GB free, needs 3 GB", text)

    def test_requested_message(self):
        self.assertEqual(load.admission(int(1.2 * 1024**3), "katana-export"),
                         (1, "Can't start katana-export: PC is low on memory "
                          "(1.2 GB free, needs 3 GB). Close some apps."))

    def test_invalid_windows_reading_fails_closed(self):
        for value in (None, True, -1, "4000000000", 3.1):
            with self.subTest(value=value), patch.object(load, "collector_command", return_value=["collector"]), \
                    patch.object(load.subprocess, "run", return_value=subprocess.CompletedProcess(
                        [], 0, stdout=json.dumps({"available_bytes": value}))):
                with self.assertRaises(ValueError):
                    load.available_bytes()

    def test_check_messages_on_measurement_failure(self):
        for error in (OSError(), subprocess.TimeoutExpired("collector", 15),
                      ValueError("bad JSON"), KeyError("missing reading")):
            with self.subTest(error=type(error).__name__), patch.object(sys, "argv", ["gate", "test"]), \
                    patch.object(gate, "available_bytes", side_effect=error):
                output = io.StringIO()
                with redirect_stdout(output):
                    self.assertEqual(gate.main(), 2)
                self.assertEqual(output.getvalue(), "Can't start test: couldn't check PC memory. Try again.\n")

    def test_check_success_is_silent(self):
        with patch.object(sys, "argv", ["gate", "test"]), \
                patch.object(gate, "available_bytes", return_value=3 * 1024**3):
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(gate.main(), 0)
            self.assertEqual(output.getvalue(), "")

    def test_name_cannot_inject_extra_popup_lines(self):
        with patch.object(sys, "argv", ["gate", "test\n\r name"]), \
                patch.object(gate, "available_bytes", return_value=0):
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(gate.main(), 1)
            self.assertEqual(len(output.getvalue().splitlines()), 1)
            self.assertIn("test name", output.getvalue())


if __name__ == "__main__":
    unittest.main()
