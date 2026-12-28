import http.client
from http.server import ThreadingHTTPServer
import threading
import unittest
from unittest.mock import Mock

from beta_browse import BETA, Page, check_installed, foreground


class BrowseTest(unittest.TestCase):
    def test_reject_incompatible_device_and_wrong_version(self):
        for abi, abi32, info in [('x86_64', 'x86,armeabi-v7a', ''),
                                 ('arm64-v8a', '', ''),
                                 ('arm64-v8a', 'armeabi-v7a', 'versionCode=1910506306')]:
            with self.assertRaises(RuntimeError):
                check_installed(Mock(side_effect=[abi, abi32, '30', info]))

    def test_exact_beta_104_version_and_build_code(self):
        device = ['arm64-v8a', 'armeabi-v7a', '30']
        info = 'versionName=104.0.5262.91143 versionCode=1910404306'
        check_installed(Mock(side_effect=device + [info]), '104.0.5262.91143')
        with self.assertRaises(RuntimeError):
            check_installed(Mock(side_effect=device + [info]))
        with self.assertRaises(RuntimeError):
            check_installed(Mock(side_effect=device + [info.replace('1910404306', '1910506306')]),
                            '104.0.5262.91143')

    def test_foreground_requires_same_process_and_package(self):
        resumed = 'mResumedActivity: ActivityRecord{ ' + BETA + '/.MainActivity }'
        foreground(Mock(side_effect=['42', resumed]), '42')
        for pid, window in [('41', resumed), ('42', 'mResumedActivity: other/.Tab')]:
            with self.assertRaises(RuntimeError):
                foreground(Mock(side_effect=[pid, window]), '42')

    def test_old_page_or_plain_request_cannot_complete_restart(self):
        with ThreadingHTTPServer(('127.0.0.1', 0), Page) as server:
            server.challenge = 'first', 'unique-marker', True, threading.Event()
            thread = threading.Thread(target=server.serve_forever, args=(0.02,))
            thread.start()
            try:
                client = http.client.HTTPConnection(*server.server_address, timeout=3)
                client.request('GET', '/first')
                self.assertIn(b"localStorage.setItem('probe', 'unique-marker')", client.getresponse().read())
                client.close()
                server.challenge = 'second', 'unique-marker', False, threading.Event()
                for path, expected in [('/second', 200), ('/rendered/first/unique-marker', 404),
                                       ('/rendered/second/null', 404), ('/rendered/second', 404),
                                       ('/rendered/second/unique-marker', 204)]:
                    client = http.client.HTTPConnection(*server.server_address, timeout=3)
                    try:
                        client.request('GET', path)
                        reply = client.getresponse()
                        self.assertEqual(reply.status, expected)
                        body = reply.read()
                        if path == '/second':
                            self.assertNotIn(b'unique-marker', body)
                            self.assertNotIn(b'setItem', body)
                        self.assertEqual(server.challenge[-1].is_set(), expected == 204)
                    finally:
                        client.close()
            finally:
                server.shutdown()
                thread.join()
