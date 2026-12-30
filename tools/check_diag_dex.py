"""Reject calls to Kotlin runtime members in the standalone diagnostics DEX."""
from pathlib import Path
import struct
import sys


def check(data):
    if not data.startswith(b'dex\n') or b'Lapp/template/extension/diag/StartupDiag;\0' not in data:
        raise ValueError('Expected the StartupDiag DEX')

    def word(offset):
        return struct.unpack_from('<I', data, offset)[0]

    # Metadata and parameter descriptors can mention Kotlin without executing
    # it. Check the defining classes of field_ids and method_ids instead.
    owners = set()
    for table in (80, 88):
        count, start = struct.unpack_from('<II', data, table)
        for offset in range(start, start + 8 * count, 8):
            owner = struct.unpack_from('<H', data, offset)[0]
            string_id = word(word(68) + 4 * owner)
            pos = word(word(60) + 4 * string_id)
            while data[pos] & 128:  # skip the ULEB128 length
                pos += 1
            descriptor = data[pos + 1:data.index(b'\0', pos + 1)]
            if descriptor.startswith(b'Lkotlin/'):
                owners.add(descriptor.decode('ascii', 'replace'))
    if owners:
        raise ValueError(f'Diagnostics depend on Kotlin runtime members in {sorted(owners)}')


if __name__ == '__main__':
    check(Path(sys.argv[1]).read_bytes())
    print('PASS no Kotlin field or method owners in StartupDiag')
