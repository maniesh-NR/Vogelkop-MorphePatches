"""Smoke-test an installed build on a named Android emulator. No install or data reset."""
import argparse
import re
import subprocess
import time

PACKAGES = ("com.opera.browser", "com.opera.browser.beta", "com.opera.mini.native", "com.opera.gx")


def run(serial, package, version, seconds=35):
    if not re.fullmatch(r"emulator-[0-9]+", serial) or package not in PACKAGES:
        raise ValueError("Select an emulator and a supported package")

    def adb(*args, optional=False):
        return subprocess.run(["adb", "-s", serial, "shell", *args], text=True,
                              timeout=20, check=not optional, stdout=subprocess.PIPE).stdout.strip()

    if adb("getprop", "ro.kernel.qemu") != "1":
        raise RuntimeError("Emulator required")
    info = adb("dumpsys", "package", package)
    if "versionName=" + version not in info.split():
        raise RuntimeError("Missing or wrong package version")
    print(package, version, adb("getprop", "ro.product.cpu.abilist"))
    for attempt in range(2):
        adb("am", "force-stop", package)
        result = adb("am", "start", "-W", "-a", "android.intent.action.MAIN",
                     "-c", "android.intent.category.LAUNCHER", "-p", package)
        if "Status: ok" not in result:
            raise RuntimeError("Launch failed")
        pid = adb("pidof", package)
        if not pid:
            raise RuntimeError("Missing main process")
        for _ in range(seconds):
            time.sleep(1)
            if adb("pidof", package, optional=True) != pid:
                raise RuntimeError("Exited or restarted during startup")
        activity = adb("dumpsys", "activity", "activities")
        if not any(("mResumedActivity" in line or "topResumedActivity" in line)
                   and package + "/" in line for line in activity.splitlines()):
            raise RuntimeError("Expected activity is not foreground, inspect emulator")
        print("PASS startup only", attempt + 1, pid)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("serial")
    parser.add_argument("package", choices=PACKAGES)
    parser.add_argument("version")
    run(**vars(parser.parse_args()))
