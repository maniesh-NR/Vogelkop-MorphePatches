import collections
import unittest
import zipfile
import tempfile
from pathlib import Path
from verify_family_export import verify_inventory, inventory

class FamilyExportTest(unittest.TestCase):
    def test_inventory_requires_all_classes_and_native_bytes(self):
        old = collections.Counter({'A': 1, 'B': 1})
        libs = {'lib/arm64-v8a/libfoo.so': 'one'}
        verify_inventory((old, libs), (old + collections.Counter({'C': 1}), libs))
        for after in ((collections.Counter({'A': 1}), libs),
                      (collections.Counter({'A': 2, 'B': 1}), libs),
                      (old, {}), (old, {next(iter(libs)): 'two'})):
            with self.subTest(after=after), self.assertRaises(ValueError):
                verify_inventory((old, libs), after)

    def test_duplicate_zip_entry(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'duplicate.apk'
            with zipfile.ZipFile(path, 'w') as z:
                z.writestr('asset', b'one')
                with self.assertWarns(UserWarning):
                    z.writestr('asset', b'two')
            with zipfile.ZipFile(path) as z, self.assertRaisesRegex(ValueError, 'Duplicate ZIP'):
                inventory(z)
