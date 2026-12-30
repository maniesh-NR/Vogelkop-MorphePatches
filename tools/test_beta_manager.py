#!/usr/bin/env python3
"""Run the pinned Manager host against a caller-supplied Beta 104 or 105 APKM.
No private APKs are downloaded or committed. Requires Python 3.11+ and Java 25.
"""
import argparse
from collections import Counter
import hashlib
import json
import pathlib
import subprocess
import tempfile
import zipfile
import lzma

from check_beta_startup import ENGINE, ENGINE_SHA, ENGINE_SHA_104, VERSION, VERSION_104
from check_snapshot_catalog import SNAPSHOT
from check_opera import ROOT, check
from check_startup_superclass import verify_stock_application_inheritance

APKM_SHA_104 = 'bdc02299e88ac7c106f4d28b6125d79108736c4cbeee58c220c4ca2f19b86326'
HOST_SHA_213 = '4b710e248d00f4cd72a6cf92249db3b9de319aacea469b6f5b4e4eb76cb35bbb'
REPORTED_OPTIONS = ['Disable live scores by default', 'Enable ad blocking on first use',
                    'Hide VPN Pro banners', 'Local appearance without daily check-ins']
SUPPORTED_104 = REPORTED_OPTIONS[:2]
APKM_SHA = '139b3e522e76c5a78b7e125fa1206523bd2fbd8ad17100c799b08ed6dfb6bbb4'
HOST_SHA = '1b4f5abfb4e624478cbd536b7644f2be36090cf5e39c00455e7de490ff7d619c'


def digest(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def engine_digest(apk):
    with zipfile.ZipFile(apk) as z:
        with z.open(ENGINE) as f:
            return hashlib.file_digest(f, 'sha256').hexdigest()


def release_defaults(catalog, version=VERSION):
    names = [
        patch['name'] for patch in catalog['patches']
        if patch['default'] and any(
            package['packageName'] == 'com.opera.browser.beta'
            and package['apkFileType'] == 'APKM'
            and any(target['version'] == version for target in package['targets'])
            for package in patch.get('compatiblePackages') or []
        )
    ]
    if not names or len(set(names)) != len(names):
        raise RuntimeError('Expected unique defaults for the exact Beta snapshot')
    return names


def check_selection(events, requested, version=VERSION):
    # Manager filters bundle keys before executing. A successful output file
    # alone does not prove all requested patches were present and executed.
    if not requested or len(set(requested)) != len(requested):
        raise RuntimeError('Expected a non-empty list of unique patch names')
    if any(e.get('type') == 'log' and e.get('level') in ('ERROR', 'SEVERE') for e in events):
        raise RuntimeError('Manager logged an error')
    failed = [e.get('name') for e in events if e.get('type') == 'patch_failed']
    if failed:
        raise RuntimeError(f'Manager reported patch failures: {failed}')
    route = 'Opera: selected the direct browser route for launch and incoming links.'
    reports = [str(e.get('message', '')).removeprefix('[STDIO]: ') for e in events
               if e.get('type') == 'log']
    if reports.count(route) != int('Skip welcome screen' in requested):
        raise RuntimeError('Unexpected or missing direct browser route')
    if 'Disable analytics & tracking' in requested:
        # This test pins the APKM hash, so a partial rewrite is a regression
        # even if the patch found enough strings to finish without an error.
        prefix = 'Opera analytics: neutralized '
        counts = [message.split(' endpoint constant(s):', 1)[0].removeprefix(prefix)
                  for message in reports if message.startswith(prefix)]
        expected = {VERSION_104: '112', VERSION: '88'}[version]
        if counts != [expected]:
            raise RuntimeError(f'Expected {expected} analytics endpoints on stock Beta, got {counts}')
    completed = [e.get('name') for e in events if e.get('type') == 'patch']
    counts = [e.get('count') for e in events if e.get('type') == 'patches_done']
    if Counter(completed) != Counter(requested) or counts != [len(requested)]:
        raise RuntimeError(f'Manager selection mismatch: expected {requested}, got {completed}, counts {counts}')


# A saved selection can request both former Beta defaults. Manager filters
# whole packages before execution, even with an Expert mode version override.
STARTUP_GUARDS = ('Hide broken installation dialog', 'Ignore browser boot failures')


def check_guards(events, expected, version=VERSION):
    if set(expected).intersection(STARTUP_GUARDS):
        raise RuntimeError('Baseline unexpectedly includes a Beta startup rewrite')
    # Require the exact remaining set and count. Neither retired patch may run,
    # and dropping any of the supported patches must still fail the test.
    check_selection(events, expected, version)


def check_snapshot_skips(events, forced):
    expected = Counter(f'Skipped {name} on com.opera.browser.beta {VERSION_104}. '
                       f'Requires Opera 105.1.5290.92006 or Opera Beta {VERSION}.' for name in forced if name not in SUPPORTED_104)
    actual = Counter(e.get('message') for e in events if e.get('type') == 'log'
                     and e.get('level') in ('WARN', 'WARNING'))
    if actual != expected:
        raise RuntimeError(f'Unexpected or missing skip warnings: {actual}')


def dex_digests(apk):
    with zipfile.ZipFile(apk) as z:
        entries = {}
        for name in z.namelist():
            if name.endswith('.dex'):
                with z.open(name) as f:
                    entries[name] = hashlib.file_digest(f, 'sha256').hexdigest()
        if 'classes.dex' not in entries:
            raise RuntimeError('No primary DEX')
        return entries


def check_host(events, apk, expected):
    finished = [event for event in events if event.get('type') == 'finished']
    if len(finished) != 1 or 'failure' not in finished[0] or finished[0]['failure'] is not None:
        raise RuntimeError('Manager host did not finish successfully: ' + repr(finished))
    with zipfile.ZipFile(apk) as z:
        if z.testzip() is not None:
            raise RuntimeError('Patched APK failed ZIP CRC validation')
    try:
        if engine_digest(apk) != expected:
            raise RuntimeError('Patched APK changed the stock Opera engine')
    except KeyError as e:
        raise RuntimeError('Patched APK lost the required ARMv7 Opera engine; disable native library stripping') from e


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manager', type=pathlib.Path, required=True)
    p.add_argument('--apkm', type=pathlib.Path, required=True)
    p.add_argument('--bundle', type=pathlib.Path, required=True)
    p.add_argument('--strip', action='store_true', help='Exercise Manager native library stripping (not recommended for device use)')
    p.add_argument('--beta104', action='store_true', help='Use the pinned Beta 104 APKM and Manager 2.13.0')
    p.add_argument('--force-snapshot', choices=('four', 'all'),
                   help='Force incompatible 105-only options on Beta 104 and verify every skip')
    p.add_argument('--force-spoof', action='store_true',
                   help='Request retired Beta 104 signature spoof in Expert mode')
    p.add_argument('--force-startup', action='store_true',
                   help='Exercise both unsupported startup patches as in an Expert mode override')
    p.add_argument('--catalog', type=pathlib.Path,
                   help='Include exact Beta defaults from the matching release patches-list.json')
    p.add_argument('patches', nargs='*')
    args = p.parse_args()
    version = VERSION_104 if args.beta104 else VERSION
    if args.force_snapshot and not args.beta104:
        p.error('Use --force-snapshot with --beta104')
    if args.catalog:
        args.patches = release_defaults(json.loads(args.catalog.read_text()), version) + args.patches
    if not args.patches or len(set(args.patches)) != len(args.patches):
        p.error('Select at least one patch and avoid duplicates with catalog defaults')
    requested = list(args.patches)
    forced = []
    if args.force_spoof:
        if not args.beta104 or 'Spoof app signature' in requested:
            p.error('Use --force-spoof for Beta 104 with a no-spoof baseline')
        requested.append('Spoof app signature')
    if args.force_startup:
        if set(requested).intersection(STARTUP_GUARDS):
            p.error('Use a selection without startup overrides as the comparison baseline')
        requested.extend(STARTUP_GUARDS)
    if args.force_snapshot:
        if SNAPSHOT.intersection(requested):
            p.error('Use a selection without snapshot options as the comparison baseline')
        forced = REPORTED_OPTIONS if args.force_snapshot == 'four' else sorted(SNAPSHOT)
        requested.extend(forced)
    if digest(args.apkm) != (APKM_SHA_104 if args.beta104 else APKM_SHA):
        raise RuntimeError('Unexpected stock Beta APKM SHA-256')
    if args.beta104 and digest(args.manager) != 'c8f847ae9db0736288bc31a26a986000f1d7e1f91d237a9411443360d21b4daf':
        raise RuntimeError('Expected the official Manager 2.13.0 APK for the Beta 104 test')
    with tempfile.TemporaryDirectory(prefix='beta-manager-') as tmp:
        d = pathlib.Path(tmp)
        host = d / 'host.jar'
        with zipfile.ZipFile(args.manager) as z:
            host.write_bytes(lzma.decompress(z.read('assets/jvm/patcher-host.jar.xz')))
        if digest(host) != (HOST_SHA_213 if args.beta104 else HOST_SHA):
            raise RuntimeError('Unexpected Manager host SHA-256. Use 2.13.0 for Beta 104 or 2.12.0 for Beta 105.')
        with zipfile.ZipFile(args.apkm) as splits:
            if sum(n.endswith('.apk') for n in splits.namelist()) != 47:
                raise RuntimeError('Expected 47 APKs')
        for name in ('temp', 'workspace'):
            (d / name).mkdir()
        req = dict(packageName='com.opera.browser.beta', inputFile=str(args.apkm.resolve()), outputFile=str(d/'patched.apk'), mergedApkFile=str(d/'merged.apk'), temporaryDir=str(d/'temp'), workspaceDir=str(d/'workspace'), bundles=[dict(uid=1, patchesFile=str(args.bundle.resolve()), patches=requested, options={})], stripUnusedNativeLibs=args.strip, device=dict(supportedAbis=['arm64-v8a','armeabi-v7a'], localeTags=['en-US'], densityDpi=480))
        (d/'request.json').write_text(json.dumps(req))
        (d/'commands').write_text(json.dumps(dict(type='run',requestFile=str(d/'request.json'))) + '\n')
        # Frameworks are packaged in the APK, not in the extracted host JAR.
        subprocess.run(['java','-Xmx2g','-cp',str(host)+':'+str(args.manager.resolve()),'app.morphe.manager.patcher.host.HostMainKt',str(d/'commands'),str(d/'events')], check=True, timeout=360)
        events = [json.loads(line) for line in (d/'events').read_text().splitlines()]
        for event in events:
            if event.get('type') == 'log' and event.get('level') in ('WARN', 'WARNING', 'ERROR', 'SEVERE'):
                print(event['level'], event.get('message', ''))
        if args.force_startup:
            check_guards(events, args.patches + forced, version)
        else:
            check_selection(events, requested, version)
        if args.beta104:
            check_snapshot_skips(events, forced)
        if args.force_spoof:
            messages = [e.get('message', '') for e in events if e.get('type') == 'log']
            if sum('unsupported Beta build; preserving stock Application inheritance.' in m
                   for m in messages) != 1:
                raise RuntimeError('Expected the signature-spoof runtime guard')
        expected = engine_digest(d/'merged.apk')
        if expected != (ENGINE_SHA_104 if args.beta104 else ENGINE_SHA):
            raise RuntimeError('Merged APK engine does not match the pinned stock engine')
        catalog = json.loads((args.catalog or ROOT / 'patches-list.json').read_bytes())
        report = check(d/'patched.apk', catalog, patches=args.patches,
                       device=('arm64-v8a', 'armeabi-v7a', '36'))
        if report.get('version') != version:
            raise RuntimeError('Unexpected output version')
        abi_fix = args.beta104 and 'Force ARMv7 engine on Beta 104' in requested
        if args.strip and not abi_fix and not (report['status'] == 'blocked' and
                               any('Missing ARMv7 Opera engine' in issue for issue in report['issues'])):
            raise RuntimeError(f'Expected preflight to reject a stripped output: {report}')
        check_host(events, d/'patched.apk', expected)
        if 'Spoof app signature' not in requested or args.force_spoof:
            verify_stock_application_inheritance(d/'merged.apk', d/'patched.apk')
            print('PASS stock Application inheritance retained')
        if args.beta104:
            def native_hashes(path):
                with zipfile.ZipFile(path) as apk:
                    return {n: hashlib.file_digest(apk.open(n), 'sha256').hexdigest()
                            for n in apk.namelist()
                            if n.startswith('lib/') and n.endswith('.so')}
            before = native_hashes(d/'merged.apk')
            after = native_hashes(d/'patched.apk')
            removed = {'lib/arm64-v8a/libdummy.so', 'lib/arm64-v8a/libdummy_pangle.so'} if abi_fix else set()
            if before.keys() - after.keys() != removed or after != {
                    name: sha for name, sha in before.items() if name not in removed}:
                raise RuntimeError('Native library delta differs from the pinned Beta 104 fix')
            print('PASS exact Beta 104 native library delta')
        if report['status'] != 'static_checks_passed':
            raise RuntimeError(f'Output check failed: {report}')
        mode = 'direct' if 'Skip welcome screen' in requested else 'stock'
        subprocess.run(['java', '-cp', str(host), str(ROOT / 'tools/CheckWelcomeRoute.java'),
                        str(d/'patched.apk'), mode], check=True, timeout=90)
        with zipfile.ZipFile(d/'patched.apk') as apk:
            print('ABP', hashlib.sha256(apk.read('assets/op/abp.manifest')).hexdigest())
        print('STOCK DEX', json.dumps(sorted(dex_digests(d/'merged.apk'))))
        print('DEX', json.dumps(dex_digests(d/'patched.apk'), sort_keys=True))
        print('PASS: exact Manager host completed, ZIP valid, ARMv7 engine unchanged:', expected)


if __name__ == '__main__':
    main()
