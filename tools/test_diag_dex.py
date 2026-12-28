from pathlib import Path
import unittest

from check_diag_dex import check


class StartupDiagnosticsTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.data = (self.root / 'extensions/diag.mpe').read_bytes()

    def test_packaged_extension(self):
        self.assertEqual(self.data, (self.root / 'patches/src/main/resources/extensions/diag.mpe').read_bytes())
        check(self.data)

    def test_runtime_member_reference_is_rejected(self):
        # Substitute a same-length class descriptor so DEX offsets stay valid.
        for target in (b'Ljava/lang/System;', b'Ljava/io/File;'):
            self.assertIn(target, self.data)
            corrupted = self.data.replace(target, b'Lkotlin/' + target[8:])
            with self.assertRaisesRegex(ValueError, 'Kotlin runtime members'):
                check(corrupted)
