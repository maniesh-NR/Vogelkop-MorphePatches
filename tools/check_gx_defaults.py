"""Read back GX boolean preference initializers independently of the Kotlin patch."""
import argparse
import re
import struct
import zipfile

from inspect_stock_apk import dex_strings


def defaults(path):
    # new-instance v0, sget-object v1, const/4 v2, const-string v3,
    # invoke-direct {v0,v3,v1,v2}, sput-object v0, return-void
    signature = re.compile(
        rb'\x22\x00..\x62\x01..\x12([\x02\x12])\x1a\x03(..)\x70\x40(..)\x30\x21\x69\x00..\x0e\x00', re.S)
    values = {}
    with zipfile.ZipFile(path) as apk:
        for entry in apk.namelist():
            if not re.fullmatch(r'classes\d*\.dex', entry):
                continue
            dex = apk.read(entry)
            strings = list(dex_strings(dex))
            methods = struct.unpack_from('<I', dex, 92)[0]
            types = struct.unpack_from('<I', dex, 68)[0]
            for m in signature.finditer(dex):
                method = methods + 8 * int.from_bytes(m[3], 'little')
                owner, _, name = struct.unpack_from('<HHI', dex, method)
                if strings[struct.unpack_from('<I', dex, types + 4 * owner)[0]] != b'Lgi8;' or strings[name] != b'<init>':
                    continue
                key = strings[int.from_bytes(m[2], 'little')]
                if key in values:
                    raise ValueError(f'Duplicate preference {key!r}')
                values[key] = m[1][0] >> 4
    return values


def compare(original, candidate):
    old, new = defaults(original), defaults(candidate)
    if old.get(b'ad_blocking') != 0 or old.get(b'promotional_notification') != 1 or old.get(b'show_top_sites') != 1:
        raise ValueError('Unrecognized original GX settings')
    expected = dict(old)
    expected.update({b'ad_blocking': 1, b'promotional_notification': 0})
    if new != expected:
        raise ValueError('Unexpected GX boolean preference delta')
    print(f'PASS GX defaults: ad blocking on, promotions off, {len(new)-2} others unchanged')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original')
    parser.add_argument('candidate')
    compare(**vars(parser.parse_args()))
