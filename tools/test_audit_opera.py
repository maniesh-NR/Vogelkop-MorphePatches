import json
import unittest

from unittest.mock import patch

from audit_opera import ROOT, audit, select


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

    def test_split_marker_order(self):
        for fields in ("split='config.en' versionName='3.3.19'",
                       "versionName='3.3.19' split='config.en'"):
            line = "package: name='com.opera.gx' versionCode='1' " + fields
            with patch("audit_opera.subprocess.check_output", return_value=line):
                with self.assertRaisesRegex(ValueError, "standalone"):
                    audit(ROOT / "split.apk", "aapt")

    def test_different_digest_requires_review(self):
        line = "package: name='com.opera.gx' versionCode='1' versionName='3.3.19'"
        row = json.loads((ROOT / "evidence/stock-1.5/gx.json").read_text())[0]
        row["sha256"] = "0" * 64
        with patch("audit_opera.subprocess.check_output", return_value=line), \
                patch("audit_opera.inspect", return_value=row):
            report = audit(ROOT / "gx.apk", "aapt")
        self.assertTrue(report["needs_review"])
        self.assertEqual(report["runtime"], "untested")
        self.assertFalse(report["lost"])

    def test_snapshot_boundaries(self):
        boot = "Ignore browser boot failures"
        for version, group in (("103.3.5234.91185", "pinned"), ("105.1.5290.92006", "excluded"),
                               ("999.1", "excluded")):
            self.assertIn(boot, select(self.catalog, "com.opera.browser", version)[group])
        mini = select(self.catalog, "com.opera.mini.native", "99.9.2254.3456")
        self.assertEqual(set(mini["pinned"]), {"Limit Mini measurement endpoints",
                                               "Remove ad & tracking permissions"})
        self.assertIn("Mini private defaults", mini["excluded"])
