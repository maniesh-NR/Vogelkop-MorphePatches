import hashlib
import pathlib
import tempfile
import unittest
import zipfile
from test_beta_manager import ENGINE, check_host, check_selection, release_defaults


class BetaManagerGateTest(unittest.TestCase):
    def test_beta_105_keeps_startup_warnings(self):
        import json
        catalog = pathlib.Path(__file__).resolve().parents[1] / 'patches-list.json'
        patches = json.loads(catalog.read_text())['patches']
        for name in ('Hide broken installation dialog', 'Ignore browser boot failures'):
            patch = next(p for p in patches if p['name'] == name)
            beta = [t['version'] for p in patch['compatiblePackages']
                    if p['packageName'] == 'com.opera.browser.beta'
                    for t in p['targets']]
            self.assertEqual(beta, ['104.0.5262.91143'])

    def test_catalog_defaults_are_specific_to_beta_105(self):
        def patch(name, enabled=True, version='105.1.5290.91889', package='com.opera.browser.beta'):
            return dict(name=name, default=enabled, compatiblePackages=[
                dict(packageName=package, apkFileType='APKM', targets=[dict(version=version)])])
        good = patch('diagnostics')
        catalog = dict(patches=[good, patch('optional', False), patch('old', version='104'),
                                patch('stable', package='com.opera.browser'),
                                patch('wildcard', version=None)])
        self.assertEqual(release_defaults(catalog), ['diagnostics'])
        for patches in ([], [good, good]):
            with self.assertRaises(RuntimeError):
                release_defaults(dict(patches=patches))

    def test_requested_patches_must_each_succeed_once(self):
        a = {'type': 'patch', 'name': 'a'}
        b = {'type': 'patch', 'name': 'b'}
        done = {'type': 'patches_done', 'count': 2}
        warning = {'type': 'log', 'level': 'WARN', 'message': 'fixture'}
        check_selection([b, warning, a, done], ['a', 'b'])
        for events in ([a, b, done, dict(warning, level='ERROR')], [a, done], [a, a, done], [a, b], [a, b, done, done],
                       [a, b, dict(done, count=1)], [a, b, done, dict(a, type='patch_failed')]):
            with self.subTest(events=events), self.assertRaises(RuntimeError):
                check_selection(events, ['a', 'b'])
        for requested in ([], ['a', 'a']):
            with self.assertRaises(RuntimeError):
                check_selection([a, a, done], requested)

    def test_success_and_negative_controls(self):
        good = [{'type': 'finished', 'failure': None}]
        digest = hashlib.sha256(b'engine').hexdigest()
        with tempfile.TemporaryDirectory() as temp:
            apk = pathlib.Path(temp) / 'test.apk'
            with zipfile.ZipFile(apk, 'w') as z:
                z.writestr(ENGINE, b'engine')
            check_host(good, apk, digest)
            for events in ([], good * 2, [{'type': 'finished', 'failure': 'error'}]):
                with self.assertRaisesRegex(RuntimeError, 'did not finish'):
                    check_host(events, apk, digest)
            with self.assertRaisesRegex(RuntimeError, 'changed'):
                check_host(good, apk, 'wrong')
            with zipfile.ZipFile(apk, 'w') as z:
                z.writestr('lib/arm64-v8a/libdummy.so', b'placeholder')
            with self.assertRaisesRegex(RuntimeError, 'lost the required'):
                check_host(good, apk, digest)


if __name__ == '__main__':
    unittest.main()
