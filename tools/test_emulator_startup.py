import subprocess
import unittest
from unittest.mock import patch
from emulator_startup import run, PACKAGES


class SmokeChecks(unittest.TestCase):
    def test_real_device_refused(self):
        with self.assertRaises(ValueError):
            run("physical", PACKAGES[0], "1")

    @patch("emulator_startup.time.sleep")
    @patch("emulator_startup.subprocess.run")
    def test_launch_and_restart(self, command, sleep):
        def replies(seq):
            return [subprocess.CompletedProcess([], 0, stdout=s) for s in seq]
        for package in PACKAGES:
            initial = ["1", "versionName=1", "arm64-v8a"]
            attempt = ["", "Status: ok", "9", "9", "mResumedActivity: " + package + "/.Main"]
            command.side_effect = replies(initial + attempt * 2)
            run("emulator-5554", package, "1", 1)
            command.side_effect = replies(initial + attempt[:3] + ["10"])
            with self.assertRaisesRegex(RuntimeError, "restarted"):
                run("emulator-5554", package, "1", 1)


if __name__ == "__main__":
    unittest.main()
