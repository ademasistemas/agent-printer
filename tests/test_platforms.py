import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agent_printer.platforms import linux  # noqa: E402


def _result(returncode=0, stdout=b"", stderr=b""):
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr=stderr)


class LinuxPrintingTests(unittest.TestCase):
    def test_lists_cups_queues(self):
        with patch.object(linux.subprocess, "run", return_value=_result(stdout=b"zebra\nTICKET\n")):
            self.assertEqual(linux.list_usb_printers(), ["TICKET", "zebra"])

    def test_no_destinations_is_an_empty_list(self):
        error = _result(1, stderr=b"lpstat: No destinations added.")
        with patch.object(linux.subprocess, "run", return_value=error):
            self.assertEqual(linux.list_usb_printers(), [])

    def test_other_lpstat_errors_are_raised(self):
        error = _result(1, stderr=b"lpstat: Scheduler is not running")
        with patch.object(linux.subprocess, "run", return_value=error):
            with self.assertRaises(RuntimeError):
                linux.list_usb_printers()

    def test_prints_raw_bytes_to_the_queue(self):
        with patch.object(linux.subprocess, "run", return_value=_result()) as run:
            self.assertEqual(linux.print_usb_raw("TICKET", b"\x1b@hola"), 6)
        self.assertEqual(run.call_args.args[0][:5], ["lp", "-d", "TICKET", "-o", "raw"])
        self.assertEqual(run.call_args.kwargs["input"], b"\x1b@hola")

    def test_failed_print_is_raised(self):
        error = _result(1, stderr=b"lp: The printer or class does not exist.")
        with patch.object(linux.subprocess, "run", return_value=error):
            with self.assertRaisesRegex(RuntimeError, "does not exist"):
                linux.print_usb_raw("NOPE", b"x")

    def test_missing_cups_client_has_a_clear_message(self):
        with patch.object(linux.subprocess, "run", side_effect=FileNotFoundError):
            with self.assertRaisesRegex(RuntimeError, "cups-client"):
                linux.print_usb_raw("TICKET", b"x")


if __name__ == "__main__":
    unittest.main()
