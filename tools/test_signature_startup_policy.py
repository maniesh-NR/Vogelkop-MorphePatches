"""Regression for Beta signature startup policy."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from check_startup_superclass import APP, BASE, HOOK, verify_stock_application_inheritance
from check_opera import selection

ROOT = Path(__file__).resolve().parents[1]
NAME = 'Spoof app signature'
BETA = 'com.opera.browser.beta'


class StartupPolicyTest(unittest.TestCase):
    def test_catalog_has_no_beta104_signature_spoof_or_default_spoof(self):
        catalog = json.loads((ROOT / 'patches-list.json').read_text())
        spoof, = [p for p in catalog['patches'] if p['name'] == NAME]
        self.assertFalse(spoof['default'])
        beta, = [p for p in spoof['compatiblePackages'] if p['packageName'] == BETA]
        self.assertEqual([t['version'] for t in beta['targets']], ['105.1.5290.91889'])
        for version in ('104.0.5262.91143', '105.1.5290.91889'):
            result = selection(catalog, BETA, version, True, [])
            self.assertNotIn(NAME, result['defaults'])
            if version.startswith('104'):
                self.assertNotIn(NAME, result['optional'])
            else:
                self.assertIn(NAME, result['optional'])

    def test_application_graph_stays_stock(self):
        old = {APP: BASE, 'Lcom/leanplum/LeanplumApplication;': BASE}
        for new in (dict(old), dict(old, **{APP: HOOK}),
                    {APP: BASE}, dict(old, **{'Lnew;': HOOK})):
            with self.subTest(new=new), patch('check_startup_superclass.application_parents',
                                               side_effect=[old, new]):
                if new == old:
                    self.assertEqual(verify_stock_application_inheritance('a', 'b'), old)
                else:
                    with self.assertRaisesRegex(ValueError, 'inheritance changed'):
                        verify_stock_application_inheritance('a', 'b')


if __name__ == '__main__':
    unittest.main()
