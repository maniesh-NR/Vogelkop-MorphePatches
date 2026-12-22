#!/usr/bin/env bash
# From a Vogelkop clone, rehearse both PRs in a disposable worktree.
# Requires Android SDK, JDK 21, Python 3 and Gradle access to GitHub Packages.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
root=$PWD
base=d63dd5b8ca6e7263181ea40e50951eebfe48b04f
family=100a4c13fa3d6064fbe42c9ad9c622e7a30e0b4f
downloads=efff90731a1a27995729010c5fc4a624a3e30213
git fetch --no-tags origin main maintenance/codespaces-mini fix/android16-and-downloads
for ref in "$base" "$family" "$downloads"; do git cat-file -e "$ref^{commit}"; done
tmp=$(mktemp -d)
trap 'git -C "$root" worktree remove --force "$tmp/source" || true; rmdir "$tmp"' EXIT
git worktree add --detach "$tmp/source" "$base"
cd "$tmp/source"
for rev in "$family" "$downloads"; do
    git -c user.name=Rehearsal -c user.email=local@example.invalid -c commit.gpgSign=false merge --no-edit --no-ff "$rev"
done
bash tools/build_downloads.sh --check
for test in tools/test_{custom_ofa,emulator_startup,inspect_stock_apk,manager_apk,manifest_property_nesting,patch_list_generator,verify_variant_assets}.py sandbox-backup/v14/scripts/test_{miniverify_bo3,updater_hardening}.py; do
    python3 "$test"
done
java tools/DomRemovalJvmTest.java
python3 tools/check_startup_superclass.py
./gradlew :patches:generatePatchesList
./gradlew buildAndroid
python3 - <<'PY'
from pathlib import Path
import json, zipfile
entries = json.loads(Path("patches-list.json").read_text())["patches"]
targets = [e for e in entries if e["name"] == "External download manager"]
if len(entries) != 28 or len(targets) != 1 or targets[0]["default"] is not False:
    raise SystemExit("Unexpected catalog or default")
bundles = [p for p in Path("patches/build/libs").glob("patches-*.mpp")
           if not p.name.endswith(("-sources.mpp", "-javadoc.mpp"))]
if len(bundles) != 1:
    raise SystemExit(f"Unexpected bundles {bundles}")
with zipfile.ZipFile(bundles[0]) as z:
    if z.testzip() or not z.read("classes.dex").startswith(b"dex\n"):
        raise SystemExit("Invalid bundle")
    if z.read("extensions/downloads.mpe") != Path("patches/src/main/resources/extensions/downloads.mpe").read_bytes():
        raise SystemExit("Packaged download extension differs from verified DEX")
print("PASS catalog, bundle, and embedded downloads.mpe")
PY
