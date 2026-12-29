#!/usr/bin/env bash
# Run from the repository root. Compare a clean selection with incompatible overrides.
set -euo pipefail
manager=${1:?Provide the Manager 2.13.0 APK}
apkm=${2:?Provide the complete stock Beta 104 APKM}
bundle=${3:?Provide the candidate patch bundle}
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
runner=(python3 -B tools/test_beta_manager.py --beta104 --manager "$manager" --apkm "$apkm"
        --bundle "$bundle" --catalog patches-list.json)
for mode in defaults settings four all restored; do
    args=()
    case "$mode" in
        settings) args=("Disable live scores by default" "Enable ad blocking on first use") ;;
        four|all) args=(--force-snapshot "$mode") ;;
        restored) args=(--force-startup --force-snapshot four) ;;
    esac
    "${runner[@]}" "${args[@]}" >"$tmp/$mode.log" 2>&1 || {
        tail -12 "$tmp/$mode.log" >&2
        exit 1
    }
    grep '^ABP ' "$tmp/$mode.log" >"$tmp/$mode.hashes"
    grep '^DEX ' "$tmp/$mode.log" >>"$tmp/$mode.hashes"
    grep -q '^PASS exact Beta 104 native library delta' "$tmp/$mode.log"
    case "$mode" in
        settings) ! cmp -s "$tmp/defaults.hashes" "$tmp/settings.hashes" || exit 1 ;;
        four|all|restored) cmp "$tmp/settings.hashes" "$tmp/$mode.hashes" ;;
    esac
    echo "PASS Beta 104 $mode selection, engine, DEX and ABP manifest"
done
"${runner[@]}" "Skip welcome screen" >"$tmp/direct.log" 2>&1 || {
    tail -12 "$tmp/direct.log" >&2
    exit 1
}
grep '^PASS direct launch' "$tmp/direct.log"
"${runner[@]}" --force-spoof >"$tmp/forced-spoof.log" 2>&1 || {
    tail -12 "$tmp/forced-spoof.log" >&2
    exit 1
}
grep '^PASS stock Application inheritance retained' "$tmp/forced-spoof.log"
# A forced selection can merge an unused hook extension before execution.
# The original app DEXes must still match the no-spoof defaults exactly.
python3 -B - "$tmp/defaults.log" "$tmp/forced-spoof.log" <<'PYCODE'
import json, sys
from pathlib import Path

def read(path):
    lines = Path(path).read_text().splitlines()
    names = json.loads(next(line[len('STOCK DEX '):] for line in lines if line.startswith('STOCK DEX ')))
    hashes = json.loads(next(line[len('DEX '):] for line in lines if line.startswith('DEX ')))
    return {name: hashes[name] for name in names}

if read(sys.argv[1]) != read(sys.argv[2]):
    raise SystemExit('Forced spoof changed original app DEXes')
print('PASS original app DEX digests unchanged under forced spoof')
PYCODE
# Exercise explicit opt-in separately. Its presence in the catalog does not select it.
"${runner[@]}" "Force ARMv7 engine on Beta 104" >"$tmp/arm.log" 2>&1 || {
    tail -12 "$tmp/arm.log" >&2
    exit 1
}
grep '^PASS exact Beta 104 native library delta' "$tmp/arm.log"
if "${runner[@]}" --strip >"$tmp/strip.log" 2>&1; then
    echo 'Unexpected success on stripped APK' >&2
    exit 1
fi
grep -q 'Patched APK lost the required ARMv7 Opera engine' "$tmp/strip.log" || {
    tail -12 "$tmp/strip.log" >&2
    exit 1
}
echo 'PASS stripped APK rejected for missing engine'
