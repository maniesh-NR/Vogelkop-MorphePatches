import json
import unittest

from audit_opera import ROOT, select


class CatalogAudit(unittest.TestCase):
    def setUp(self):
        self.catalog = json.loads((ROOT / "patches-list.json").read_text())

    def test_distinct_inputs(self):
        for package, version in (("com.opera.browser", "105.1.5290.92006"), ("com.opera.gx", "3.3.19")):
            result = select(self.catalog, package, version)
            self.assertEqual(result["pinned"].count("Remove sponsored Speed Dial"), 1)

    def test_unknown_version_is_never_pinned(self):
        result = select(self.catalog, "com.opera.browser", "999.1")
        self.assertFalse(result["pinned"])
        self.assertIn("Remove ad & tracking permissions", result["wildcard_only"])
        self.assertIn("Disable bundled Opera Site Fixes", result["excluded"])

    def test_reject_other_formats(self):
        with self.assertRaises(ValueError):
            select(self.catalog, "com.opera.browser.beta", "105.1.5290.91889")
