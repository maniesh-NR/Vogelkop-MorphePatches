"""Offline preflight for a Manager-exported Opera Beta 104 or 105 APK."""
import argparse
import hashlib
import struct
import zipfile

from check_manager_apk import manifest

BETA = 'com.opera.browser.beta'
VERSION = '105.1.5290.91889'
VERSION_104 = '104.0.5262.91143'
ENGINE_SHA_104 = 'c5a0a0053a99a6ae3d8b92fb882563d40134c85bc2d44541d9e4a04062d8da79'
VERSION_CODES = {VERSION_104: '1910404306', VERSION: '1910506306'}
REPATCH = 'Repatch the complete APKM with Strip unused native libraries off.'
ENGINE = 'lib/armeabi-v7a/libopera.so'
ARMV7_PATCH = 'Force ARMv7 engine on Beta 104'
ENGINE_SHA = 'bfb962542bf43bf234ccef1bc901712d3f26918a55dea26c75797656f9d189ff'


def check_device(primary, abis32, sdk):
    if sdk < 29:
        raise RuntimeError('This Beta requires Android 10 or newer')
    if primary == 'arm64-v8a' and 'armeabi-v7a' not in abis32.split(','):
        raise RuntimeError('This build needs 32-bit ARM support. Changing the stripping setting cannot add it.')
    if primary not in ('armeabi-v7a', 'arm64-v8a') or 'armeabi-v7a' not in abis32.split(','):
        raise RuntimeError('Use native ARM Android with 32-bit ARM support for this Beta')


def check_manifest(root):
    version = root.get('versionName')
    if (root.tag != 'manifest' or root.get('package') != BETA or version not in VERSION_CODES
            or root.get('versionCode') != VERSION_CODES[version]):
        raise RuntimeError(f'Expected Opera Beta {VERSION_104} or {VERSION} with its matching build code')
    if root.get('split') or root.get('requiredSplitTypes') or len(root.findall('application')) != 1:
        raise RuntimeError('Expected a merged export with no required splits. ' + REPATCH)
    app = root.find('application')
    if app.get('isSplitRequired') == 'true' or root.find('uses-split') is not None:
        raise RuntimeError('This package requires additional splits. ' + REPATCH)
    for key, value in [('multiArch', 'true'), ('use32bitAbi', 'true'), ('extractNativeLibs', 'false')]:
        if app is None or app.get(key) != value:
            raise RuntimeError(f'Expected stock android:{key}={value}')


def check_storage(raw, entry):
    if entry.compress_type != zipfile.ZIP_STORED:
        raise RuntimeError('Opera engine must be uncompressed')
    raw.seek(entry.header_offset + 26)
    name_size, extra_size = struct.unpack('<HH', raw.read(4))
    if (raw.tell() + name_size + extra_size) % 16384:
        raise RuntimeError('Opera engine lost its 16 KiB ZIP alignment')


def check_apk(apk, armv7_only=False):
    with open(apk, 'rb') as raw, zipfile.ZipFile(raw) as z:
        names = z.namelist()
        if len(set(names)) != len(names) or sum(e.file_size for e in z.infolist()) > 1024**3:
            raise RuntimeError('Duplicate entries or oversized APK')
        root = manifest(z)
        check_manifest(root)
        version = root.get('versionName')
        expected = ENGINE_SHA_104 if version == VERSION_104 else ENGINE_SHA
        if armv7_only and (version != VERSION_104 or any(
                n.startswith('lib/') and n.endswith('.so') and not n.startswith('lib/armeabi-v7a/')
                for n in names)):
            raise RuntimeError('Expected Beta 104 ARMv7-only native layout after the ABI fix')
        if ENGINE not in names:
            raise RuntimeError('Missing ARMv7 Opera engine. ' + REPATCH)
        if any(n.endswith('/libopera.so') and n != ENGINE and n.startswith('lib/') for n in names):
            raise RuntimeError('Unexpected additional Opera engine')
        if not {'classes.dex', 'resources.arsc'} <= set(names):
            raise RuntimeError('Incomplete APK. ' + REPATCH)
        check_storage(raw, z.getinfo(ENGINE))
        with z.open(ENGINE) as f:
            if hashlib.file_digest(f, 'sha256').hexdigest() != expected:
                raise RuntimeError(f'Opera engine differs from stock Beta {version}')
        if z.testzip() is not None:
            raise RuntimeError('APK failed ZIP integrity checks')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('apk')
    parser.add_argument('--device', nargs=3, metavar=('PRIMARY_ABI', 'ABIS32', 'SDK'))
    args = parser.parse_args()
    check_apk(args.apk)
    print('Stock ABI flags, ARMv7 engine and ZIP layout verified')
    if args.device:
        check_device(*args.device[:2], int(args.device[2]))
        print('Device ABI and Android version meet the minimum requirements')
    print('Startup, browsing and restart still require device tests')
