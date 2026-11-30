import http.client
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

from backend.auth import JsonUserStore
import dev_server


ROOT = Path(__file__).resolve().parents[1]


def available_port(exclude=()):
    for port in range(9200, 9300):
        if port in exclude:
            continue
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind(('127.0.0.1', port))
                return port
            except OSError:
                continue
    raise RuntimeError('No free development ports for tests')


def ephemeral_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def request(port, method, path, body=None, headers=None):
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=3)
    try:
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        return response.status, dict(response.getheaders()), response.read()
    finally:
        connection.close()


class StartModeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ui_port = available_port()
        self.api_port = available_port({self.ui_port})
        self.env = {**os.environ, 'FILEY_STORAGE_DIR': self.tmp.name,
                    'FILEY_UI_PORT': str(self.ui_port), 'FILEY_API_PORT': str(self.api_port)}
        for key in ('FILEY_SETUP_TOKEN', 'FILEY_CROSS_ORIGIN', 'FILEY_COOKIE_SECURE',
                    'FILEY_TRUST_PROXY', 'FILEY_API_ONLY'):
            self.env.pop(key, None)

    def start_mode(self, mode, port=None):
        process = subprocess.Popen([str(ROOT / 'start.sh'), mode], cwd=ROOT, env=self.env,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        self.addCleanup(self.stop_process, process)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if process.poll() is not None:
                self.fail(f'{mode} exited early: {process.stderr.read().decode()}')
            try:
                if request(port or self.ui_port, 'GET', '/')[0] == 200:
                    return process
            except OSError:
                time.sleep(.1)
        self.fail(f'{mode} did not become ready')

    @staticmethod
    def stop_process(process):
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        process.stderr.close()

    def test_ui_preview_is_mocked_read_only_and_confined(self):
        self.start_mode('-ui')
        status, _, data = request(self.ui_port, 'GET', '/static/js/config.runtime.js')
        self.assertEqual(status, 200)
        self.assertIn(b'UI preview - mock data', data)
        self.assertEqual(request(self.ui_port, 'GET', '/api/auth/me')[0], 401)
        status, _, _ = request(self.ui_port, 'POST', '/api/auth/login',
                               json.dumps({'username': 'demo', 'password': 'demo'}),
                               {'Content-Type': 'application/json'})
        self.assertEqual(status, 200)
        status, _, data = request(self.ui_port, 'GET', '/api/files?type=music')
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(data)['files'][0]['name'], 'Sample track')
        self.assertEqual(request(self.ui_port, 'GET', '/api/files/preview-photos/thumbnail')[0], 200)
        self.assertEqual(request(self.ui_port, 'POST', '/api/upload', b'')[0], 501)
        self.assertEqual(request(self.ui_port, 'GET', '/static/%2e%2e/dev_server.py')[0], 404)
        self.assertEqual(list(Path(self.tmp.name).iterdir()), [])

    def test_aurora_preview_serves_hub_and_service_deep_links(self):
        self.start_mode('-aurora')
        status, _, data = request(self.ui_port, 'GET', '/')
        self.assertEqual(status, 200)
        self.assertIn(b'Aurora Hub', data)
        self.assertNotIn(b'<iframe', data)
        status, _, data = request(self.ui_port, 'GET', '/services/movie-lab/open/preview-movie')
        self.assertEqual(status, 200)
        self.assertIn(b'Aurora Hub', data)
        status, _, data = request(self.ui_port, 'GET', '/aurora/static/js/hub.js')
        self.assertEqual(status, 200)
        self.assertIn(b'SERVICE_MANIFESTS', data)
        status, _, data = request(self.ui_port, 'GET', '/services/movie-lab/assets/movie-lab.css')
        self.assertEqual(status, 200)
        self.assertIn(b'movie-row.is-active', data)
        status, _, data = request(self.ui_port, 'GET', '/api/discovery')
        self.assertEqual(status, 200)
        capabilities = json.loads(data)['capabilities']
        self.assertIn('filey.movie', [item['id'] for item in capabilities])
        status, _, data = request(
            self.ui_port, 'POST', '/api/auth/login',
            json.dumps({'username': 'demo', 'password': 'demo'}),
            {'Content-Type': 'application/json'},
        )
        self.assertEqual(status, 200)
        status, _, data = request(self.ui_port, 'GET', '/api/files?type=movies')
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(data)['files'][0]['name'], 'Sample movie')
        self.assertEqual(request(self.ui_port, 'GET', '/services/%2e%2e/dev_server.py')[0], 404)

    def test_aurora_split_proxies_api_and_keeps_deep_links(self):
        JsonUserStore(self.tmp.name).create('test', 'password1', role='admin')
        self.start_mode('-aurora-split')
        self.assertEqual(request(self.ui_port, 'GET', '/services/photo-lab/')[0], 200)
        status, headers, body = request(
            self.ui_port, 'POST', '/api/auth/login',
            json.dumps({'username': 'test', 'password': 'password1'}),
            {'Content-Type': 'application/json'},
        )
        self.assertEqual(status, 200, body)
        cookie = headers['Set-Cookie'].split(';')[0]
        self.assertEqual(request(self.ui_port, 'GET', '/api/files', headers={'Cookie': cookie})[0], 200)

    def test_split_proxies_authentication_and_stops_backend(self):
        JsonUserStore(self.tmp.name).create('test', 'password1', role='admin')
        process = self.start_mode('-s')
        self.assertEqual(request(self.ui_port, 'GET', '/api/auth/me')[0], 401)
        status, headers, body = request(
            self.ui_port, 'POST', '/api/auth/login',
            json.dumps({'username': 'test', 'password': 'password1'}),
            {'Content-Type': 'application/json'},
        )
        self.assertEqual(status, 200, body)
        self.assertEqual(json.loads(body)['user']['username'], 'test')
        cookie = headers['Set-Cookie'].split(';')[0]
        self.assertEqual(request(self.ui_port, 'GET', '/api/files', headers={'Cookie': cookie})[0], 200)
        self.assertEqual(request(self.api_port, 'GET', '/')[0], 200)
        self.assertEqual(request(self.api_port, 'GET', '/static/js/config.js')[0], 404)
        process.terminate()
        process.wait(timeout=5)
        with self.assertRaises(OSError):
            request(self.api_port, 'GET', '/')

    def test_combined_mode_and_invalid_options(self):
        port = ephemeral_port()
        self.env['FILEY_PORT'] = str(port)
        self.env['FILEY_HOST'] = '127.0.0.1'
        self.start_mode('-aio', port)
        self.assertIn(b'Filey', request(port, 'GET', '/')[2])
        result = subprocess.run([str(ROOT / 'start.sh'), '-invalid'], capture_output=True)
        self.assertEqual(result.returncode, 2)

    def test_split_rejects_occupied_api_port(self):
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(('127.0.0.1', self.api_port))
            sock.listen()
            result = subprocess.run([str(ROOT / 'start.sh'), '-s'], env=self.env,
                                    capture_output=True, timeout=5)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f'127.0.0.1:{self.api_port} is already in use (FILEY_API_PORT)'.encode(),
                      result.stderr)

    def test_preview_reports_occupied_ui_port(self):
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(('127.0.0.1', self.ui_port))
            sock.listen()
            result = subprocess.run([str(ROOT / 'start.sh'), '-ui'], env=self.env,
                                    capture_output=True, timeout=5)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f'127.0.0.1:{self.ui_port} is already in use (FILEY_UI_PORT)'.encode(),
                      result.stderr)

    def test_auto_selects_available_ports(self):
        self.env.pop('FILEY_API_PORT')
        self.env.pop('FILEY_UI_PORT')
        with socket.socket() as occupied, tempfile.TemporaryFile() as output:
            occupied.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            occupied.bind(('127.0.0.1', self.ui_port))
            occupied.listen()
            process = subprocess.Popen([str(ROOT / 'start.sh'), '-s'], cwd=ROOT, env=self.env,
                                       stdout=output, stderr=subprocess.PIPE)
            self.addCleanup(self.stop_process, process)
            deadline = time.monotonic() + 15
            line = ''
            while time.monotonic() < deadline:
                output.seek(0)
                lines = output.read().decode().splitlines()
                line = next((item for item in lines if item.startswith('Split mode:')), '')
                if line:
                    break
                if process.poll() is not None:
                    self.fail(f'split server exited: {process.stderr.read().decode()}')
                time.sleep(.1)
            self.assertTrue(line, 'split server did not announce ports')
            ui, api = [int(value.split(':')[-1]) for value in line.split(', ')]
            self.assertIn(ui, range(9200, 9300))
            self.assertIn(api, range(9200, 9300))
            self.assertNotEqual(ui, api)
            self.assertNotIn(self.ui_port, (ui, api))
            self.assertEqual(request(ui, 'GET', '/')[0], 200)
            self.assertEqual(request(api, 'GET', '/')[0], 200)

    def test_invalid_development_port_is_rejected(self):
        self.env['FILEY_UI_PORT'] = '9101'
        result = subprocess.run([str(ROOT / 'start.sh'), '-ui'], env=self.env,
                                capture_output=True, timeout=5)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b'FILEY_UI_PORT must be a port number between 9200 and 9299',
                      result.stderr)

    def test_auto_selection_reserves_explicit_api_port(self):
        with patch.object(dev_server, 'DEV_PORTS', [self.api_port, self.ui_port]):
            server, port = dev_server.create_ui_server(None, self.api_port)
            self.addCleanup(server.server_close)
            self.assertEqual(port, self.ui_port)

    def test_exhausted_port_range_reports_failure(self):
        with socket.socket() as occupied:
            occupied.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            occupied.bind(('127.0.0.1', self.ui_port))
            occupied.listen()
            with patch.object(dev_server, 'DEV_PORTS', [self.ui_port]):
                with self.assertRaisesRegex(RuntimeError, 'No available UI port'):
                    dev_server.create_ui_server(None, None)
                with self.assertRaisesRegex(RuntimeError, 'No available API port'):
                    dev_server.choose_api_port(None, self.api_port)

    def test_stop_script_stops_preview_in_isolated_project(self):
        project = Path(self.tmp.name) / 'project'
        project.mkdir()
        for name in ('start.sh', 'stop.sh', 'dev_server.py'):
            shutil.copy(ROOT / name, project / name)
        (project / 'frontend').symlink_to(ROOT / 'frontend', target_is_directory=True)
        process = subprocess.Popen([str(project / 'start.sh'), '-ui'], cwd=project, env=self.env,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        self.addCleanup(self.stop_process, process)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            try:
                request(self.ui_port, 'GET', '/')
                break
            except OSError:
                time.sleep(.1)
        else:
            self.fail('UI preview did not start')
        result = subprocess.run([str(project / 'stop.sh')], cwd=project, env=self.env,
                                capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        process.wait(timeout=5)
        with self.assertRaises(OSError):
            request(self.ui_port, 'GET', '/')


if __name__ == '__main__':
    unittest.main()
