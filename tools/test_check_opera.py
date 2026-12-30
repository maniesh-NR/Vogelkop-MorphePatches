"""Offline regression fixtures. No vendor APKs, credentials or network required."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import warnings
import xml.etree.ElementTree as ET
import zipfile

from check_beta_startup import ARMV7_PATCH, BETA, ENGINE, REPATCH, VERSION, VERSION_104
from check_opera import ROOT, check, main, selection
from check_snapshot_catalog import index


class PreflightTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.apk = Path(tmp.name) / 'private-name.apk'
        self.catalog = json.loads((ROOT / 'patches-list.json').read_bytes())
        self.root = ET.Element('manifest', package=BETA, versionName=VERSION, versionCode='1910506306')
        self.app = ET.SubElement(self.root, 'application', multiArch='true', use32bitAbi='true',
                                 extractNativeLibs='false')

    def fixture(self, engine=b'engine', compression=zipfile.ZIP_STORED, offset=0):
        with zipfile.ZipFile(self.apk, 'w') as z:
            z.writestr('AndroidManifest.xml', b'mocked')
            z.writestr('classes.dex', b'dex')
            z.writestr('resources.arsc', b'arsc')
            if engine is not None:
                entry = zipfile.ZipInfo(ENGINE)
                size = 16384 - z.fp.tell() - 30 - len(ENGINE) - 4 + offset
                entry.extra = struct.pack('<HH', 0xffff, size) + bytes(size)
                z.writestr(entry, engine, compression)

    def report(self, **kwargs):
        with patch('check_manager_apk.decode', return_value=self.root), \
                patch('check_beta_startup.ENGINE_SHA', hashlib.sha256(b'engine').hexdigest()):
            return check(self.apk, self.catalog, **kwargs)

    def test_static_only(self):
        self.fixture()
        r = self.report()
        self.assertEqual((r['status'], r['device'], r['launch'], r['signature']),
                         ('static_checks_passed', 'untested', 'untested', 'unchecked'))
        self.assertEqual((r['artifact'], r['catalog_input']), ('APK', 'APKM'))
        self.assertIsNone(r['requested'])
        r = self.report(defaults=True, patches=['Hide VPN Pro banners'],
                        device=('arm64-v8a', 'armeabi-v7a', '36'))
        self.assertEqual((len(r['defaults']), len(r['optional']), len(r['requested'])), (6, 12, 7))
        self.assertEqual(r['status'], 'static_checks_passed')
        self.assertEqual(r['launch'], 'untested')

    def test_beta_104_engine_and_selection_are_build_specific(self):
        self.root.attrib.update(versionName=VERSION_104, versionCode='1910404306')
        self.fixture(b'104')
        with patch('check_beta_startup.ENGINE_SHA_104', hashlib.sha256(b'104').hexdigest()):
            result = self.report(defaults=True)
            self.assertEqual(result['status'], 'static_checks_passed')
            self.assertEqual(len(result['defaults']), 6)
            self.assertEqual(result['launch'], 'untested')
            four = ['Disable live scores by default', 'Enable ad blocking on first use',
                    'Hide VPN Pro banners', 'Local appearance without daily check-ins']
            result = self.report(defaults=True, patches=four)
            self.assertEqual(result['status'], 'blocked')
            self.assertEqual(result['unavailable'], sorted(four[2:]))
            self.assertNotIn(ARMV7_PATCH, result['defaults'])
            self.assertTrue(set(four[:2]) <= set(result['optional']))
            with patch.dict(self.root.attrib, versionCode='1910506306'):
                self.assertEqual(self.report()['status'], 'blocked')
            with patch.dict(self.root.attrib, requiredSplitTypes='base__density'):
                self.assertEqual(self.report()['status'], 'blocked')
            self.fixture(b'engine')
            self.assertIn('differs from stock Beta 104', self.report()['issues'][0])
            self.fixture(None)
            self.assertIn('Missing ARMv7', self.report()['issues'][0])

    def test_beta104_abi_fix_requires_armv7_only(self):
        self.root.attrib.update(versionName=VERSION_104, versionCode='1910404306')
        self.fixture(b'104')
        with patch('check_beta_startup.ENGINE_SHA_104', hashlib.sha256(b'104').hexdigest()):
            self.assertEqual(self.report(patches=[ARMV7_PATCH])['status'], 'static_checks_passed')
            with zipfile.ZipFile(self.apk, 'a') as z:
                z.writestr('lib/arm64-v8a/libdummy.so', b'placeholder')
            self.assertEqual(self.report()['status'], 'static_checks_passed')
            self.assertIn('ARMv7-only', self.report(patches=[ARMV7_PATCH])['issues'][0])

    def test_stripped_altered_compressed_and_misaligned(self):
        for args, issue in [((None,), 'Missing ARMv7'), ((b'other',), 'differs'),
                            ((b'engine', zipfile.ZIP_DEFLATED), 'uncompressed'),
                            ((b'engine', zipfile.ZIP_STORED, -1), 'alignment')]:
            with self.subTest(args=args):
                self.fixture(*args)
                r = self.report()
                self.assertEqual(r['status'], 'blocked')
                self.assertIn(issue, r['issues'][0])
                self.assertIn(REPATCH, r['actions'])

    def test_device_block_does_not_blame_stripping(self):
        self.fixture()
        r = self.report(device=('arm64-v8a', '', '36'))
        self.assertEqual(r['status'], 'blocked')
        self.assertIn('Changing the stripping setting cannot add it.', r['issues'][0])
        self.assertNotIn(REPATCH, r['actions'])
        for row in [('', '', ''), ('arm64-v8a', 'armeabi-v7a', '28'), ('x86_64', 'armeabi-v7a', '36')]:
            self.assertEqual(self.report(device=row)['status'], 'blocked')

    def test_wrong_flags_version_or_split(self):
        self.fixture()
        for element, key, value in [(self.app, 'multiArch', 'false'), (self.root, 'versionCode', '1'),
                                    (self.root, 'requiredSplitTypes', 'base__density'),
                                    (self.root, 'split', 'config.en'), (self.root, 'versionName', '999.0')]:
            with patch.dict(element.attrib, {key: value}):
                self.assertEqual(self.report()['status'], 'blocked')

    def test_duplicate_entries(self):
        self.fixture()
        with warnings.catch_warnings(), zipfile.ZipFile(self.apk, 'a') as z:
            warnings.simplefilter('ignore', UserWarning)
            z.writestr('classes.dex', b'two')
        self.assertEqual(self.report()['status'], 'blocked')

    def test_unsupported_patch_and_opt_in_only(self):
        self.fixture()
        r = self.report(patches=['External download manager'])
        self.assertEqual(r['status'], 'blocked')
        self.assertEqual(r['unavailable'], ['External download manager'])
        r = self.report(patches=['Hide VPN Pro banners'])
        self.assertEqual(r['requested'], ['Hide VPN Pro banners'])
        self.assertEqual(r['status'], 'static_checks_passed')

    def test_same_name_separate_inputs_and_mini_limit(self):
        for pkg, v in [('com.opera.gx', '3.3.19'), ('com.opera.browser', '105.1.5290.92006')]:
            r = selection(self.catalog, pkg, v, True, [])
            self.assertEqual(r['defaults'].count('Remove sponsored Speed Dial'), 1)
        r = selection(self.catalog, 'com.opera.mini.native', '99.9.2254.3456', True, [])
        self.assertEqual(r['defaults'] + r['optional'],
                         ['Remove ad & tracking permissions', 'Limit Mini measurement endpoints', 'Mini ad blocking on first use (99.9)', 'Mini quiet sports defaults 99.9', 'Skip welcome screen'])

    def test_welcome_selection_has_exact_version_and_format(self):
        name = 'Skip welcome screen'
        for pkg, version in (
            ('com.opera.browser', '103.3.5234.91185'),
            ('com.opera.browser', '105.1.5290.92006'),
            ('com.opera.browser.beta', VERSION_104),
            ('com.opera.browser.beta', VERSION),
            ('com.opera.gx', '3.3.19'),
            ('com.opera.mini.native', '99.8.2254.3041'),
            ('com.opera.mini.native', '99.9.2254.3456'),
        ):
            with self.subTest(package=pkg, version=version):
                r = selection(self.catalog, pkg, version, True, [name])
                self.assertNotIn(name, r['defaults'])
                self.assertIn(name, r['requested'])
                self.assertEqual(r['unavailable'], [])
        for pkg, version in (('com.opera.gx', '3.3.18'),
                             ('com.opera.mini.native', '99.7.0'),
                             ('com.opera.browser', '106.0.0.0')):
            self.assertEqual(selection(self.catalog, pkg, version, False, [name])['unavailable'], [name])

    def test_duplicate_selection(self):
        self.fixture()
        r = self.report(defaults=True, patches=['Startup diagnostics'])
        self.assertEqual(r['status'], 'blocked')
        self.assertIn('Duplicate patch selection.', r['issues'])

    def test_missing_catalog(self):
        with patch('check_opera.ROOT', self.apk.parent), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main([str(self.apk), '--json']), 1)
        self.assertEqual(json.loads(out.getvalue())['status'], 'blocked')

    def test_stock_review(self):
        self.fixture()
        self.root.attrib.update(package='com.opera.gx', versionName='3.3.19')
        snapshot = json.loads((ROOT / 'evidence/stock-1.5/gx.json').read_bytes())[0]
        with patch('check_opera.inspect', return_value=snapshot):
            self.assertEqual(self.report()['status'], 'static_checks_passed')
            snapshot['sha256'] = '0' * 64
            self.assertEqual(self.report()['status'], 'review')

    def test_bad_input_json_and_text(self):
        for member in ['AndroidManifest.xml', 'base.apk']:
            with zipfile.ZipFile(self.apk, 'w') as z:
                z.writestr(member, b'bad')
            stream = io.StringIO()
            with contextlib.redirect_stdout(stream):
                self.assertEqual(main([str(self.apk), '--json']), 1)
            self.assertEqual(json.loads(stream.getvalue())['status'], 'blocked')
            self.assertNotIn(self.apk.name, stream.getvalue())
        self.apk.write_bytes(b'broken')
        with contextlib.redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(main([str(self.apk)]), 1)
        self.assertIn('Unreadable APK', stream.getvalue())

    def test_v161_catalog_delta_is_limited_to_startup_and_settings(self):
        # Canonical v1.6.1 array, excluding signature spoof (separately checked
        # by test_signature_startup_policy).
        self.assertEqual(len(index(self.catalog)), 33)
        recovery = next(p for p in self.catalog['patches'] if p['name'] == 'Recover Beta 104 engine')
        self.assertFalse(recovery['default'])
        self.assertEqual([(o['key'], o['default'], o['required']) for o in recovery['options']],
                         [('stockApkm', None, False)])
        self.assertEqual({(a['packageName'], a['apkFileType'], t['version'], t['isExperimental'])
                          for a in recovery['compatiblePackages'] for t in a['targets']},
                         {(BETA, 'APKM', VERSION_104, True)})
        self.catalog['patches'].remove(recovery)
        arm = next(p for p in self.catalog['patches'] if p['name'] == ARMV7_PATCH)
        self.assertFalse(arm['default'])
        self.assertEqual({(a['packageName'], a['apkFileType'], t['version'], t['isExperimental'])
                          for a in arm['compatiblePackages'] for t in a['targets']},
                         {(BETA, 'APKM', VERSION_104, True)})
        self.catalog['patches'].remove(arm)
        skip = next(p for p in self.catalog['patches'] if p['name'] == 'Skip welcome screen')
        self.assertFalse(skip['default'])
        self.assertEqual({(a['packageName'], a['apkFileType'], t['version'], t['isExperimental'])
                          for a in skip['compatiblePackages'] for t in a['targets']}, {
            (BETA, 'APKM', VERSION_104, True), (BETA, 'APKM', VERSION, True),
            ('com.opera.browser', 'APK', '103.3.5234.91185', True),
            ('com.opera.browser', 'APK', '105.1.5290.92006', True),
            ('com.opera.gx', 'APK', '3.3.19', True),
            ('com.opera.mini.native', 'APK', '99.8.2254.3041', True),
            ('com.opera.mini.native', 'APK', '99.9.2254.3456', True),
        })
        # Reverse the documented changes to compare the rest of the catalog byte for byte.
        self.catalog['patches'].remove(skip)
        for name in ('Mini ad blocking on first use (99.9)', 'Mini quiet sports defaults 99.9'):
            row = next(p for p in self.catalog['patches'] if p['name'] == name)
            self.assertFalse(row['default'])
            self.assertEqual({(a['packageName'], a['apkFileType'], t['version'], t['isExperimental'])
                              for a in row['compatiblePackages'] for t in a['targets']},
                             {('com.opera.mini.native', 'APK', '99.9.2254.3456', True)})
            self.catalog['patches'].remove(row)
        for name in ('Disable live scores by default', 'Enable ad blocking on first use'):
            row = next(p for p in self.catalog['patches'] if p['name'] == name)
            self.assertFalse(row['default'])
            stable = next(pkg for pkg in row['compatiblePackages'] if pkg['packageName'] == 'com.opera.browser')
            self.assertEqual(stable['targets'].pop(0), dict(version='103.3.5234.91185',
                             versionCodes=None, isExperimental=True, minSdk=None, description=None))
            beta = next(pkg for pkg in row['compatiblePackages'] if pkg['packageName'] == BETA)
            self.assertEqual(beta['targets'].pop(0), dict(version=VERSION_104, versionCodes=None,
                             isExperimental=True, minSdk=None, description=None))
        for name in ('Ignore browser boot failures', 'Hide broken installation dialog'):
            row = next(p for p in self.catalog['patches'] if p['name'] == name)
            self.assertFalse(row['default'])
            row['default'] = True
            row['compatiblePackages'].append(dict(
                packageName=BETA, name='Opera Browser Beta', description=None, apkFileType='APKM',
                appIconColor='#C15746', signatures=None, formFactor='MOBILE',
                targets=[dict(version=VERSION_104, versionCodes=None, isExperimental=False,
                              minSdk=None, description=None)]))
        spoof = next(p for p in self.catalog['patches'] if p['name'] == 'Spoof app signature')
        self.assertFalse(spoof['default'])
        self.catalog['patches'].remove(spoof)
        data = json.dumps(self.catalog['patches'], sort_keys=True, separators=(',', ':')).encode()
        self.assertEqual(hashlib.sha256(data).hexdigest(),
                         '8e2604ad4c57ded32bf5a2378a79583929320030df98174a35d5dea132620a7f')
