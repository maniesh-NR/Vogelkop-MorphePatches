"""Offline preflight for a Manager-exported Opera Beta 105.1.5290.91889 APK."""
import argparse
import hashlib
import struct
import zipfile

from check_manager_apk import decode

ENGINE = 'lib/armeabi-v7a/libopera.so'
ENGINE_SHA = 'bfb962542bf43bf234ccef1bc901712d3f26918a55dea26c75797656f9d189ff'


def check_device(primary, abis32, sdk):
    if sdk < 29:
        raise RuntimeError('This Beta requires Android 10 or newer')
    if primary not in ('armeabi-v7a', 'arm64-v8a') or 'armeabi-v7a' not in abis32.split(','):
        raise RuntimeError('Use native ARM Android with 32-bit ARM support for this Beta')


def check_manifest(root):
    if (root.get('package'), root.get('versionCode')) != ('com.opera.browser.beta', '1910506306'):
        raise RuntimeError('Expected Opera Beta 105.1.5290.91889')
    app = root.find('application')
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


def check_apk(apk):
    with open(apk, 'rb') as raw, zipfile.ZipFile(raw) as z:
        check_manifest(decode(z.read('AndroidManifest.xml')))
        if z.namelist().count(ENGINE) != 1:
            raise RuntimeError('Expected one ARMv7 Opera engine. Use the full APKM with native library stripping off')
        check_storage(raw, z.getinfo(ENGINE))
        with z.open(ENGINE) as f:
            if hashlib.file_digest(f, 'sha256').hexdigest() != ENGINE_SHA:
                raise RuntimeError('Opera engine differs from stock Beta 105.1.5290.91889')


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
