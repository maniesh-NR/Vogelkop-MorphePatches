"""Test an installed, onboarded Beta on a dedicated Android device over USB.

Force-stops Opera twice and opens two localhost tabs. No install, data reset,
screenshots or persistent logs. Requires an unlocked test device and adb.
"""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import re
import secrets
import subprocess
import threading
import time

from check_beta_startup import BETA, VERSION, VERSION_CODES, check_device


class Page(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        token, marker, write, rendered = self.server.challenge
        if self.path == '/' + token:
            seed = f"localStorage.setItem('probe', '{marker}');" if write else ""
            body = f"""<!doctype html><title>Opera test</title>
                <h1>Opera Beta test</h1><p>{token}</p>
                <script>
                {seed}
                requestAnimationFrame(() => requestAnimationFrame(() => {{
                    if (document.visibilityState === 'visible' &&
                        document.querySelector('h1').offsetWidth > 0)
                        fetch('/rendered/{token}/' + localStorage.getItem('probe'));
                }}));
                </script>""".encode()
            self.send_response(200)
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Type', 'text/html')
            self.end_headers()
            self.wfile.write(body)
        elif self.path == f'/rendered/{token}/{marker}':
            rendered.set()
            self.send_response(204)
            self.end_headers()
        else:
            self.send_error(404)


def check_installed(shell, version=VERSION):
    check_device(shell('getprop', 'ro.product.cpu.abi'),
                 shell('getprop', 'ro.product.cpu.abilist32'),
                 int(shell('getprop', 'ro.build.version.sdk')))
    info = shell('dumpsys', 'package', BETA).split()
    if not {'versionName=' + version, 'versionCode=' + VERSION_CODES[version]} <= set(info):
        raise RuntimeError(f'Install the exact Beta {version} test build first')


def foreground(shell, pid):
    if not pid or shell('pidof', BETA) != pid:
        raise RuntimeError('Opera process exited or restarted')
    if not any(BETA + '/' in line and 'ResumedActivity' in line
               for line in shell('dumpsys', 'activity', 'activities').splitlines()):
        raise RuntimeError('Opera is not foreground')


def run(serial, version=VERSION):
    def adb(*args):
        return subprocess.run(['adb', '-s', serial, *args], text=True, check=True,
                              timeout=45, stdout=subprocess.PIPE).stdout.strip()

    def shell(*args):
        return adb('shell', *args)

    check_installed(shell, version)
    with ThreadingHTTPServer(('127.0.0.1', 0), Page) as server:
        marker = secrets.token_hex(16)
        server.challenge = secrets.token_hex(16), marker, False, threading.Event()
        port = adb('reverse', '--no-rebind', 'tcp:0', f'tcp:{server.server_port}')
        if not re.fullmatch('[0-9]{1,5}', port):
            raise RuntimeError('adb did not return an allocated port')
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            for attempt in ('startup', 'restart'):
                shell('am', 'force-stop', BETA)
                shell('am', 'start', '-W', '-a', 'android.intent.action.MAIN',
                      '-c', 'android.intent.category.LAUNCHER', '-p', BETA)
                time.sleep(8)
                pid = shell('pidof', BETA)
                foreground(shell, pid)
                token, rendered = secrets.token_hex(16), threading.Event()
                server.challenge = token, marker, attempt == 'startup', rendered
                shell('am', 'start', '-W', '-a', 'android.intent.action.VIEW',
                      '-d', f'http://127.0.0.1:{port}/{token}', '-p', BETA)
                if not rendered.wait(45):
                    raise RuntimeError(f'{attempt} failed to confirm a visible page with the stored marker')
                time.sleep(2)
                foreground(shell, pid)
                print(f'PASS {attempt} with visible page and expected storage marker')
        finally:
            server.shutdown()
            adb('reverse', '--remove', 'tcp:' + port)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('serial', help='Dedicated test device with completed onboarding')
    parser.add_argument('--version', choices=VERSION_CODES, default=VERSION)
    args = parser.parse_args()
    run(args.serial, args.version)
