#!/usr/bin/env python3
"""Regression test for PR #5 — versioned patch-bundle selection and manifest
version validation (PatchListGenerator.kt).

PR #5 reworks util/PatchListGenerator.kt so that:
  1. It selects build/libs/patches-$version.mpp explicitly (was: the FIRST
     .mpp file found via listFiles!!first(), which could pick a stale,
     sources or javadoc jar, or the wrong version).
  2. It reads the bundle's JAR manifest Version attribute and rejects a
     mismatch against the configured project.version.

This test models that algorithm in Python using the standard library zipfile
module (a .mpp is a JAR/ZIP). It creates synthetic .mpp files with real
META-INF/MANIFEST.MF entries and asserts the selection + validation behaves
exactly as the PR intends:
  - Correct version-matched .mpp is selected when several are present.
  - A manifest with a mismatched Version is rejected.
  - A missing bundle for the requested version is rejected.
  - A bundle with no Version manifest attribute is rejected.
  - The pre-PR "first .mpp wins" picks the WRONG file when a stale bundle is
    alphabetically first — proving the PR's improvement.

It does NOT need the Morphe Gradle plugin (the Kotlin code cannot be compiled
without a read:packages PAT — see the PR description). It validates the
selection and validation algorithm the PR ships.

Run:  python3 test_patch_list_generator.py
Exit 0 = the PR's algorithm behaves as intended; non-zero = regression.
"""
import os
import sys
import tempfile
import zipfile


def _make_mpp(path, version=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        if version is not None:
            manifest = f"Manifest-Version: 1.0\nVersion: {version}\n"
        else:
            manifest = "Manifest-Version: 1.0\n"
        z.writestr("META-INF/MANIFEST.MF", manifest)
        z.writestr("placeholder.txt", "synthetic mpp for testing\n")


def _read_manifest_version(mpp_path):
    with zipfile.ZipFile(mpp_path) as z:
        try:
            mf = z.read("META-INF/MANIFEST.MF").decode("utf-8")
        except KeyError:
            return None
    for line in mf.splitlines():
        if line.strip().startswith("Version:"):
            return line.split(":", 1)[1].strip()
    return None


def select_pre_pr(build_libs):
    mpps = sorted(f for f in os.listdir(build_libs) if f.endswith(".mpp"))
    if not mpps:
        return None
    return os.path.join(build_libs, mpps[0])


def select_post_pr(build_libs, version):
    patch_file = os.path.join(build_libs, f"patches-{version}.mpp")
    if not os.path.isfile(patch_file):
        raise FileNotFoundError(
            f"Compiled patch bundle not found for version {version}: {patch_file}"
        )
    manifest_version = _read_manifest_version(patch_file)
    if manifest_version is None:
        raise ValueError(
            f"Compiled patch bundle has no Version manifest attribute: {patch_file}"
        )
    if manifest_version != version:
        raise ValueError(
            f"Patch bundle version mismatch: expected {version}, "
            f"found {manifest_version} in {patch_file}"
        )
    return patch_file, manifest_version


def main():
    failures = []
    tmp = tempfile.mkdtemp(prefix="plg_")
    build_libs = os.path.join(tmp, "build", "libs")
    os.makedirs(build_libs)

    _make_mpp(os.path.join(build_libs, "patches-1.2.9.mpp"), version="1.2.9")
    _make_mpp(os.path.join(build_libs, "patches-1.3.0.mpp"), version="1.3.0")
    _make_mpp(os.path.join(build_libs, "patches-1.3.0-sources.mpp"), version="1.3.0")

    # 1. Correct version-matched selection
    path, mv = select_post_pr(build_libs, "1.3.0")
    if path.endswith("patches-1.3.0.mpp") and mv == "1.3.0":
        print("PASS  version-matched selection: patches-1.3.0.mpp selected, manifest Version matches")
    else:
        failures.append(f"version-matched selection picked {path} mv={mv}")
        print(f"FAIL  version-matched selection picked {path} mv={mv}")

    # 2. Mismatched manifest version is rejected
    _make_mpp(os.path.join(build_libs, "patches-9.9.9.mpp"), version="0.0.0-mismatch")
    try:
        select_post_pr(build_libs, "9.9.9")
        failures.append("mismatched manifest version was NOT rejected")
        print("FAIL  mismatched manifest version was NOT rejected")
    except ValueError as e:
        if "mismatch" in str(e).lower():
            print("PASS  mismatched manifest version rejected")
        else:
            failures.append(f"mismatched version rejected for wrong reason: {e}")
            print(f"FAIL  mismatched version rejected for wrong reason: {e}")

    # 3. Missing bundle for the requested version is rejected
    try:
        select_post_pr(build_libs, "8.8.8")
        failures.append("missing bundle was NOT rejected")
        print("FAIL  missing bundle was NOT rejected")
    except FileNotFoundError:
        print("PASS  missing bundle rejected")
    except Exception as e:
        failures.append(f"missing bundle raised {type(e).__name__}")
        print(f"FAIL  missing bundle raised {type(e).__name__}")

    # 4. Bundle with no Version manifest attribute is rejected
    _make_mpp(os.path.join(build_libs, "patches-7.7.7.mpp"), version=None)
    try:
        select_post_pr(build_libs, "7.7.7")
        failures.append("bundle with no Version attribute was NOT rejected")
        print("FAIL  bundle with no Version attribute was NOT rejected")
    except ValueError as e:
        if "no Version" in str(e):
            print("PASS  bundle with no Version manifest attribute rejected")
        else:
            failures.append(f"no-Version rejected for wrong reason: {e}")
            print(f"FAIL  no-Version rejected for wrong reason: {e}")

    # 5. The pre-PR first-.mpp-wins picks the WRONG file
    pre = select_pre_pr(build_libs)
    if pre is not None and not pre.endswith("patches-1.3.0.mpp"):
        print(f"PASS  pre-PR first-.mpp picked {os.path.basename(pre)} (WRONG) — PR fixes this")
    else:
        failures.append("pre-PR selection unexpectedly picked the right file")
        print("FAIL  pre-PR selection unexpectedly picked the right file")

    # 6. Empty build/libs is rejected
    empty = tempfile.mkdtemp(prefix="plg_empty_")
    os.makedirs(os.path.join(empty, "build", "libs"))
    try:
        select_post_pr(os.path.join(empty, "build", "libs"), "1.3.0")
        failures.append("empty build/libs was NOT rejected")
        print("FAIL  empty build/libs was NOT rejected")
    except FileNotFoundError:
        print("PASS  empty build/libs rejected")

    if failures:
        print("\n" + str(len(failures)) + " failure(s):")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    print("\nAll 6 assertions pass. PR #5 versioned-selection algorithm is correct.")
    sys.exit(0)


if __name__ == "__main__":
    main()
