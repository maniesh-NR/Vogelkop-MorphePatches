"""Check stock APK/APKM vs a no-spoof, no-stripping Manager export."""
import argparse
import collections
import hashlib
import io
import re
import zipfile
from pathlib import Path
from check_manager_apk import manifest
from check_startup_superclass import classes, application_parents
from verify_variant_assets import compare

def inventory(z):
    dex, native = collections.Counter(), {}
    if len(z.namelist()) != len(set(z.namelist())):
        raise ValueError('Duplicate ZIP entry')
    for name in z.namelist():
        if re.fullmatch(r'classes[0-9]*\.dex', name):
            dex.update(row[0] for row in classes(z.read(name), all_classes=True))
        elif name.startswith('lib/') and name.endswith('.so'):
            with z.open(name) as f:
                native[name] = hashlib.file_digest(f, 'sha256').hexdigest()
    return dex, native

def verify_inventory(before, after):
    old, old_libs = before
    new, new_libs = after
    if not old or not old_libs or old - new or any(v != 1 for v in new.values()):
        raise ValueError('Missing or duplicate DEX classes')
    if old_libs != new_libs:
        raise ValueError('Native library set or content changed')

def check(stock, output, base=None, merged=None):
    with zipfile.ZipFile(stock) as z:
        if stock.suffix == '.apkm':
            old, libs = collections.Counter(), {}
            for name in z.namelist():
                if name.endswith('.apk'):
                    with zipfile.ZipFile(io.BytesIO(z.read(name))) as split:
                        c, n = inventory(split)
                    old.update(c)
                    if libs.keys() & n.keys():
                        raise ValueError('Duplicate native library across splits')
                    libs.update(n)
            if base is None or merged is None:
                raise ValueError('APKM check requires base and Manager merged APK')
            before = old, libs
        else:
            before = inventory(z)
            base = merged = stock
    with zipfile.ZipFile(base) as z:
        original = manifest(z)
    with zipfile.ZipFile(output) as z:
        patched = manifest(z)
        after = inventory(z)
        if z.testzip() is not None:
            raise ValueError('Corrupt APK')
    for k in ('package', 'versionName', 'versionCode'):
        if original.get(k) != patched.get(k):
            raise ValueError('Package identity changed')
    if any(original.find('application').get(k) != patched.find('application').get(k)
           for k in ('name', 'use32bitAbi', 'multiArch', 'extractNativeLibs')):
        raise ValueError('Application flags changed')
    verify_inventory(before, after)
    if application_parents(merged) != application_parents(output):
        raise ValueError('Application hierarchy changed')
    variant = {'com.opera.browser': 'stable', 'com.opera.browser.beta': 'beta',
               'com.opera.gx': 'gx'}.get(original.get('package'))
    if variant:
        compare(base, output, variant)
    print(f'PASS {original.get("package")} {original.get("versionName")}: '
          f'{len(before[0])} stock classes and {len(before[1])} native libraries retained')

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('stock', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--base', type=Path)
    p.add_argument('--merged', type=Path)
    check(**vars(p.parse_args()))
