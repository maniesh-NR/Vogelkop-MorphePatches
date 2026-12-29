import hashlib
import pathlib
import tempfile
import unittest
import zipfile
from test_beta_manager import (ENGINE, VERSION_104, check_guards, check_host, check_selection,
                               check_snapshot_skips,
                               dex_digests, release_defaults)


class BetaManagerGateTest(unittest.TestCase):
    def test_all_beta_versions_keep_startup_warnings(self):
        import json
        catalog = pathlib.Path(__file__).resolve().parents[1] / 'patches-list.json'
        patches = json.loads(catalog.read_text())['patches']
        for name in ('Hide broken installation dialog', 'Ignore browser boot failures'):
            patch = next(p for p in patches if p['name'] == name)
            beta = [t['version'] for p in patch['compatiblePackages']
                    if p['packageName'] == 'com.opera.browser.beta'
                    for t in p['targets']]
            self.assertEqual(beta, [])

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

    def test_direct_route_requires_an_explicit_selection_and_both_edits(self):
        name = 'Skip welcome screen'
        selected = [dict(type='patch', name=name), dict(type='patches_done', count=1)]
        log = dict(type='log', level='INFO',
                   message='Opera: selected the direct browser route for launch and incoming links.')
        check_selection(selected + [log], [name])
        for extra in ([], [log, log]):
            with self.assertRaisesRegex(RuntimeError, 'direct browser route'):
                check_selection(selected + extra, [name])
        other = 'Startup diagnostics'
        with self.assertRaisesRegex(RuntimeError, 'direct browser route'):
            check_selection([dict(type='patch', name=other), selected[1], log], [other])

    def test_pinned_beta_requires_complete_analytics_rewrite(self):
        name = 'Disable analytics & tracking'
        success = [dict(type='patch', name=name), dict(type='patches_done', count=1)]
        message = 'Opera analytics: neutralized 88 endpoint constant(s): fixture'
        report = dict(type='log', level='INFO', message=message)
        check_selection(success + [report], [name])
        check_selection(success + [dict(report, level='WARN', message='[STDIO]: ' + message)], [name])
        for logs in ([], [report, report], [dict(report, message=message.replace('88', '87'))]):
            with self.assertRaisesRegex(RuntimeError, '88 analytics'):
                check_selection(success + logs, [name])

    def test_beta_104_counts_and_forced_option_warnings(self):
        name = 'Disable analytics & tracking'
        events = [dict(type='patch', name=name), dict(type='patches_done', count=1),
                  dict(type='log', level='INFO', message='Opera analytics: neutralized 112 endpoint constant(s): fixture')]
        check_selection(events, [name], VERSION_104)
        with self.assertRaisesRegex(RuntimeError, '88 analytics'):
            check_selection(events, [name])
        option = 'Hide VPN Pro banners'
        skip = dict(type='log', level='WARN',
                    message='Skipped Hide VPN Pro banners on com.opera.browser.beta 104.0.5262.91143. '
                            'Requires Opera 105.1.5290.92006 or Opera Beta 105.1.5290.91889.')
        check_snapshot_skips([skip], [option])
        for bad in ([], [skip, skip], [dict(skip, level='INFO')], [dict(skip, message='Skipped something')]):
            with self.assertRaises(RuntimeError):
                check_snapshot_skips(bad, [option])

    def test_manager_filters_only_the_two_retired_startup_patches(self):
        keep = ['Startup diagnostics']
        patch = dict(type='patch', name=keep[0])
        done = dict(type='patches_done', count=1)
        check_guards([patch, done], keep)
        with self.assertRaises(RuntimeError):
            check_guards([dict(done, count=0)], keep)
        for name in ('Hide broken installation dialog', 'Ignore browser boot failures'):
            extra = dict(patch, name=name)
            with self.assertRaises(RuntimeError):
                check_guards([patch, extra, dict(done, count=2)], keep)
            with self.assertRaises(RuntimeError):
                check_guards([extra, done], [name])

    def test_guard_comparison_includes_secondary_dex_and_excludes_zip_metadata(self):
        with tempfile.TemporaryDirectory() as temp:
            apk = pathlib.Path(temp) / 'test.apk'

            def digests(second, reverse=False):
                entries = [('classes.dex', b'one'), ('classes2.dex', second)]
                with zipfile.ZipFile(apk, 'w') as z:
                    for name, data in reversed(entries) if reverse else entries:
                        z.writestr(name, data)
                    z.writestr('META-INF/test', str(reverse))
                return dex_digests(apk)

            self.assertEqual(digests(b'two'), digests(b'two', reverse=True))
            self.assertNotEqual(digests(b'two'), digests(b'edit'))
            with zipfile.ZipFile(apk, 'w') as z:
                z.writestr('classes2.dex', b'secondary only')
            with self.assertRaises(RuntimeError):
                dex_digests(apk)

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
