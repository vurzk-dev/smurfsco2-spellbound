import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
import zlib

E2E_ENABLED = os.environ.get('E2E_CHROME', '0') == '1'
CHROME_BIN = os.environ.get('CHROME_BIN') or shutil.which('google-chrome-dev')


def _png_has_non_black_pixels(png_bytes):
    """Return True if an 8-bit PNG screenshot contains non-black pixel data."""
    if not png_bytes.startswith(b'\x89PNG\r\n\x1a\n'):
        return False
    pos = 8
    idat = bytearray()
    while pos + 8 <= len(png_bytes):
        length, chunk_type = struct.unpack('>I4s', png_bytes[pos:pos + 8])
        data_start = pos + 8
        data_end = data_start + length
        if chunk_type == b'IDAT':
            idat.extend(png_bytes[data_start:data_end])
        elif chunk_type == b'IEND':
            break
        pos = data_end + 4
    if not idat:
        return False
    raw = zlib.decompress(bytes(idat))
    return any(b > 20 for b in raw[:200000])


@unittest.skipUnless(E2E_ENABLED, 'Set E2E_CHROME=1 to run Chrome Dev E2E tests')
class ChromeDevE2ETests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not CHROME_BIN:
            raise unittest.SkipTest('google-chrome-dev binary not found in PATH or CHROME_BIN')
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise unittest.SkipTest(f'playwright not installed: {exc}')

        cls._sync_playwright = staticmethod(sync_playwright)
        cls.use_running = os.environ.get('E2E_USE_RUNNING_SERVER', '0') == '1'
        cls._tmpdir = None
        cls._proc = None

        if cls.use_running:
            cls.base_url = os.environ.get('E2E_BASE_URL', 'http://127.0.0.1:8080').rstrip('/')
        else:
            port_env = os.environ.get('E2E_PORT', '').strip()
            if port_env:
                port = int(port_env)
            else:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                    s.bind(('127.0.0.1', 0))
                    port = s.getsockname()[1]
            cls.base_url = f'http://127.0.0.1:{port}'
            cls._tmpdir = tempfile.TemporaryDirectory()
            env = os.environ.copy()
            env.update({
                'HOST': '127.0.0.1',
                'PORT': str(port),
                'SMURFS_DATA_DIR': cls._tmpdir.name,
            })
            cls._proc = subprocess.Popen(
                [sys.executable, 'app.py'],
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            cls._wait_for_server(cls.base_url)

    @classmethod
    def tearDownClass(cls):
        if cls._proc is not None:
            cls._proc.terminate()
            try:
                cls._proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                cls._proc.kill()
                cls._proc.wait(timeout=5)
        if cls._tmpdir is not None:
            cls._tmpdir.cleanup()

    @staticmethod
    def _wait_for_server(base_url, timeout=15.0):
        deadline = time.time() + timeout
        last_err = None
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(f'{base_url}/', timeout=2) as resp:
                    if resp.status == 200:
                        return
            except (urllib.error.URLError, OSError) as exc:
                last_err = exc
            time.sleep(0.25)
        raise RuntimeError(f'Server did not start at {base_url} within {timeout}s: {last_err}')

    def test_login_ruffle_amf_and_save_persistence(self):
        headless = os.environ.get('E2E_HEADLESS', '1') != '0'
        screenshot_path = os.environ.get('E2E_SCREENSHOT_PATH', '').strip()
        user_name = 'e2e_chrome_user'
        page_errors = []
        console_errors = []
        responses = []

        with self._sync_playwright() as p:
            browser = p.chromium.launch(
                executable_path=CHROME_BIN,
                headless=headless,
                args=[
                    '--no-sandbox',
                    '--enable-webgl',
                    '--ignore-gpu-blocklist',
                    '--use-gl=angle',
                    '--use-angle=swiftshader',
                    '--enable-unsafe-swiftshader',
                ],
            )
            context = browser.new_context(viewport={'width': 1280, 'height': 800})
            page = context.new_page()

            page.on('pageerror', lambda err: page_errors.append(str(err)))
            page.on(
                'console',
                lambda msg: console_errors.append(f'[{msg.type}] {msg.text}')
                if msg.type == 'error'
                else None,
            )
            page.on('response', lambda resp: responses.append((resp.url, resp.status)))

            page.goto(f'{self.base_url}/', wait_until='domcontentloaded')
            self.assertIn('Smurfs', page.title())

            page.fill('#user', user_name)
            with page.expect_response(lambda r: '/api/login' in r.url and r.request.method == 'POST') as login_resp_info:
                page.click('button')
            self.assertEqual(login_resp_info.value.status, 200)

            page.wait_for_url(f'**/game?user={user_name}', timeout=10000)
            ruffle = page.locator('ruffle-player')
            ruffle.wait_for(state='visible', timeout=20000)
            box = ruffle.bounding_box()
            self.assertIsNotNone(box)
            self.assertGreater(box['width'], 100)
            self.assertGreater(box['height'], 100)

            deadline = time.time() + 30.0
            while time.time() < deadline:
                urls_200 = [u for u, s in responses if s == 200]
                has_swf = any('/assets/Smurfs2.swf' in u for u in urls_200)
                has_l10n = any('/common/L10n/' in u for u in urls_200)
                has_get_amf = any('/common/getAmf.php' in u for u in urls_200)
                has_gateway = any('/common/gateway.php' in u for u in urls_200)
                if has_swf and has_l10n and has_get_amf and has_gateway:
                    break
                page.wait_for_timeout(500)

            page.wait_for_timeout(4000)

            # Dismiss Ruffle's software-rendering warning banner if shown in headless mode
            page.evaluate("""() => {
                const rp = document.querySelector('ruffle-player');
                if (!rp || !rp.shadowRoot) return;
                const btns = rp.shadowRoot.querySelectorAll('button, [role="button"], #close-modal');
                for (const b of btns) {
                    const txt = (b.textContent || '').trim();
                    if (txt === '×' || txt.toLowerCase().includes('close') || b.id.includes('close')) {
                        b.click();
                    }
                }
            }""")
            page.wait_for_timeout(1000)

            png_bytes = page.screenshot()
            if screenshot_path:
                with open(screenshot_path, 'wb') as f:
                    f.write(png_bytes)

            browser.close()

        urls_200 = [u for u, s in responses if s == 200]
        server_500s = [(u, s) for u, s in responses if s >= 500]
        not_found_404s = [(u, s) for u, s in responses if s == 404]

        self.assertEqual(page_errors, [], f'Unexpected JS pageerrors: {page_errors}')
        self.assertEqual(server_500s, [], f'Unexpected 5xx responses: {server_500s}')
        self.assertEqual(not_found_404s, [], f'Unexpected 404 responses: {not_found_404s}')
        self.assertTrue(any('/assets/Smurfs2.swf' in u for u in urls_200), 'Smurfs2.swf did not return 200')
        self.assertTrue(any('/common/L10n/' in u for u in urls_200), 'L10n .mo did not return 200')
        self.assertTrue(any('/common/getAmf.php' in u for u in urls_200), 'getAmf.php did not return 200')
        self.assertTrue(any('/common/gateway.php' in u for u in urls_200), 'gateway.php did not return 200')
        self.assertTrue(_png_has_non_black_pixels(png_bytes), 'Game screenshot appears completely black')

        if not self.use_running and self._tmpdir is not None:
            save_file = os.path.join(self._tmpdir.name, 'saves', f'{user_name}.json')
            self.assertTrue(os.path.isfile(save_file), f'Save file missing: {save_file}')
            with open(save_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            self.assertIn('profile', data)
            self.assertIn('map', data)

    def test_invalid_login_shows_alert_and_existing_save_loads_village(self):
        headless = os.environ.get('E2E_HEADLESS', '1') != '0'
        user_name = 'e2e_existing'
        alerts = []
        page_errors = []
        responses = []

        if not self.use_running and self._tmpdir is not None:
            import game_data
            saves_dir = os.path.join(self._tmpdir.name, 'saves')
            os.makedirs(saves_dir, exist_ok=True)
            profile = game_data.mk_game_profile(user_name)
            profile['avatar'] = game_data.T(
                'Smurf.Vo.User.Avatar',
                _id=user_name,
                metaId='Avatar_Smurf_Original',
                type='Avatar',
                x=50,
                y=50,
            )
            payload = {'profile': profile, 'map': game_data.mk_user_map(user_name)}
            with open(os.path.join(saves_dir, f'{user_name}.json'), 'w', encoding='utf-8') as f:
                json.dump(payload, f)

        with self._sync_playwright() as p:
            browser = p.chromium.launch(
                executable_path=CHROME_BIN,
                headless=headless,
                args=[
                    '--no-sandbox',
                    '--enable-webgl',
                    '--ignore-gpu-blocklist',
                    '--use-gl=angle',
                    '--use-angle=swiftshader',
                    '--enable-unsafe-swiftshader',
                ],
            )
            context = browser.new_context(viewport={'width': 1280, 'height': 800})
            page = context.new_page()
            page.on('pageerror', lambda err: page_errors.append(str(err)))
            page.on('response', lambda resp: responses.append((resp.url, resp.status)))
            page.on('dialog', lambda d: (alerts.append(d.message), d.accept()))

            page.goto(f'{self.base_url}/', wait_until='domcontentloaded')
            page.fill('#user', 'a')
            page.click('button')
            page.wait_for_timeout(300)
            self.assertTrue(alerts, 'Expected validation alert for 1-char username')
            self.assertEqual(page.url.rstrip('/'), self.base_url)

            page.fill('#user', user_name)
            with page.expect_response(lambda r: '/api/login' in r.url and r.request.method == 'POST') as login_resp_info:
                page.click('button')
            self.assertEqual(login_resp_info.value.status, 200)

            page.wait_for_url(f'**/game?user={user_name}', timeout=10000)
            ruffle = page.locator('ruffle-player')
            ruffle.wait_for(state='visible', timeout=20000)

            deadline = time.time() + 30.0
            while time.time() < deadline:
                urls_200 = [u for u, s in responses if s == 200]
                if (
                    any('/assets/Smurfs2.swf' in u for u in urls_200)
                    and any('/common/getAmf.php' in u for u in urls_200)
                    and any('/common/gateway.php' in u for u in urls_200)
                ):
                    break
                page.wait_for_timeout(500)

            page.wait_for_timeout(3000)
            page.evaluate("""() => {
                const rp = document.querySelector('ruffle-player');
                if (!rp || !rp.shadowRoot) return;
                const btns = rp.shadowRoot.querySelectorAll('button, [role="button"], #close-modal');
                for (const b of btns) {
                    const txt = (b.textContent || '').trim();
                    if (txt === '×' || txt.toLowerCase().includes('close') || b.id.includes('close')) {
                        b.click();
                    }
                }
            }""")
            page.wait_for_timeout(500)
            png_bytes = page.screenshot()
            existing_shot = os.environ.get('E2E_EXISTING_SCREENSHOT_PATH', '').strip()
            if existing_shot:
                with open(existing_shot, 'wb') as f:
                    f.write(png_bytes)
            browser.close()

        self.assertEqual(page_errors, [], f'Unexpected JS pageerrors: {page_errors}')
        self.assertEqual([(u, s) for u, s in responses if s >= 400], [])
        self.assertTrue(_png_has_non_black_pixels(png_bytes))


if __name__ == '__main__':
    unittest.main()
