#!/usr/bin/env python3
"""Local-only UI preview and split-development server."""

import http.client
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import signal
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit


ROOT = Path(__file__).resolve().parent
USER = {'id': 'preview', 'username': 'Preview admin', 'role': 'admin'}
CATEGORIES = [
    {'id': key, 'label': label, 'icon': icon, 'mode': 'managed', 'root': None,
     'extensions': [], 'builtin': True, 'count': 1}
    for key, label, icon in [
        ('movies', 'Movies', 'ri-movie-2-line'),
        ('music', 'Music', 'ri-music-2-line'),
        ('photos', 'Photos', 'ri-image-2-line'),
        ('other', 'Other', 'ri-file-3-line'),
    ]
]
FILES = [
    {'id': f'preview-{key}', 'name': name, 'originalName': name,
     'type': key, 'icon': icon, 'ext': extension, 'sizeBytes': 1024,
     'timeAdded': '2026-01-01 12:00:00', 'tags': [], 'size': '1 KB',
     'action': 'View' if key == 'photos' else 'Play' if key in ('movies', 'music') else 'Open',
     **extra}
    for key, name, icon, extension, extra in [
        ('movies', 'Sample movie', 'ri-movie-2-line', '.mp4', {}),
        ('music', 'Sample track', 'ri-music-2-line', '.mp3',
         {'artist': 'Preview artist', 'album': 'Preview album', 'genre': 'Demo',
          'theme': '', 'year': 2026, 'duration': 120, 'hasLyrics': False, 'hasCover': False}),
        ('photos', 'Sample photo', 'ri-image-2-line', '.jpg', {}),
        ('other', 'Sample document', 'ri-file-3-line', '.pdf', {}),
    ]
]


def port_from_env(name, default):
    value = os.environ.get(name, str(default))
    try:
        port = int(value)
    except ValueError as error:
        raise ValueError(f'{name} must be a port number (1-65535)') from error
    if not 1 <= port <= 65535:
        raise ValueError(f'{name} must be a port number (1-65535)')
    return port


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def json_response(self, value, status=200):
        data = json.dumps(value).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(data)

    def static_allowed(self, path):
        if path in ('/', '/index.html'):
            return True
        if not path.startswith('/static/'):
            return False
        return Path(self.translate_path(path)).resolve().is_relative_to((ROOT / 'static').resolve())

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/static/js/config.runtime.js':
            data = b"window.FILEY_API_BASE = '/api';\n"
            if self.server.api_port is None:
                data += (
                    b"window.addEventListener('DOMContentLoaded', () => {"
                    b"const notice = document.createElement('div');"
                    b"notice.textContent = 'UI preview - mock data; sign in with any username and password';"
                    b"notice.setAttribute('role', 'status');"
                    b"notice.style.cssText = 'position:fixed;top:0;left:0;right:0;z-index:100;"
                    b"padding:6px;text-align:center;background:#ffdd75;color:#111;font:14px sans-serif';"
                    b"document.body.appendChild(notice);"
                    b"});\n"
                )
            self.send_response(200)
            self.send_header('Content-Type', 'application/javascript')
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(data)
        elif path == '/api' or path.startswith('/api/'):
            self.api()
        elif self.static_allowed(path):
            super().do_GET()
        else:
            self.send_error(404)

    def do_HEAD(self):
        if self.static_allowed(urlsplit(self.path).path):
            super().do_HEAD()
        else:
            self.send_error(404)

    def do_POST(self):
        self.dispatch_mutation()

    def do_PUT(self):
        self.dispatch_mutation()

    def do_PATCH(self):
        self.dispatch_mutation()

    def do_DELETE(self):
        self.dispatch_mutation()

    def dispatch_mutation(self):
        path = urlsplit(self.path).path
        if path == '/api' or path.startswith('/api/'):
            self.api()
        else:
            self.send_error(404)

    def api(self):
        if self.server.api_port is None:
            self.mock_api()
        else:
            self.proxy_api()

    def proxy_api(self):
        connection = http.client.HTTPConnection('127.0.0.1', self.server.api_port, timeout=30)
        response_started = False
        try:
            length = int(self.headers.get('Content-Length', '0'))
            headers = {key: value for key, value in self.headers.items()
                       if key.lower() not in ('host', 'connection', 'content-length')}
            headers['Content-Length'] = str(length)
            connection.putrequest(self.command, self.path)
            for key, value in headers.items():
                connection.putheader(key, value)
            connection.endheaders()
            remaining = length
            while remaining:
                chunk = self.rfile.read(min(65536, remaining))
                if not chunk:
                    raise ConnectionError('Incomplete request body')
                connection.send(chunk)
                remaining -= len(chunk)
            response = connection.getresponse()
            self.send_response(response.status, response.reason)
            response_started = True
            for key, value in response.getheaders():
                if key.lower() not in ('connection', 'transfer-encoding', 'server', 'date'):
                    self.send_header(key, value)
            self.end_headers()
            while True:
                chunk = response.read(65536)
                if not chunk:
                    break
                self.wfile.write(chunk)
        except (OSError, http.client.HTTPException, ValueError) as error:
            print(f'API proxy failed: {error}', file=sys.stderr, flush=True)
            if not response_started:
                self.json_response({'error': 'Local API backend is unavailable'}, 502)
            else:
                self.close_connection = True
        finally:
            connection.close()

    def mock_api(self):
        path = urlsplit(self.path).path
        query = parse_qs(urlsplit(self.path).query)
        if self.command == 'POST' and path == '/api/auth/login':
            length = int(self.headers.get('Content-Length', '0'))
            try:
                credentials = json.loads(self.rfile.read(length))
            except (ValueError, UnicodeDecodeError):
                self.json_response({'error': 'Invalid login request'}, 400)
                return
            if not isinstance(credentials, dict) or not credentials.get('username') or not credentials.get('password'):
                self.json_response({'error': 'Enter any username and password'}, 401)
                return
            self.server.signed_in = True
            self.json_response({'user': USER, 'csrf_token': 'preview'})
            return
        if self.command == 'POST' and path == '/api/auth/logout':
            self.server.signed_in = False
            self.json_response({'success': True})
            return
        if path == '/api/auth/me' and not self.server.signed_in:
            self.json_response({'error': 'Sign in for UI preview', 'setup_required': False}, 401)
            return
        if not self.server.signed_in:
            self.json_response({'error': 'Sign in for UI preview'}, 401)
            return
        if self.command != 'GET':
            self.json_response({'error': 'This operation is unavailable in UI-only preview mode.'}, 501)
            return
        if path == '/api/auth/me':
            self.json_response({'user': USER, 'csrf_token': 'preview'})
        elif path == '/api/settings':
            self.json_response({'platform_name': 'Filey UI Preview', 'storage_dir': 'Preview data only',
                                'candidates': [], 'categories': CATEGORIES, 'native_roots': {}})
        elif path == '/api/categories':
            self.json_response({'categories': CATEGORIES, 'native_roots': {}})
        elif path == '/api/files':
            files = [item for item in FILES
                     if (not query.get('type') or item['type'] == query['type'][0])
                     and (not query.get('q') or query['q'][0].lower() in
                          ' '.join(str(item.get(key, '')) for key in
                                   ('name', 'originalName', 'type', 'ext', 'artist', 'album', 'genre', 'theme', 'year')).lower())
                     and all(not query.get(key) or str(item.get(key, '')).lower() == query[key][0].lower()
                             for key in ('artist', 'album', 'genre', 'theme', 'year'))]
            sort = query.get('sort', ['default'])[0]
            if sort in ('name_asc', 'name_desc'):
                files.sort(key=lambda item: item['name'].lower(), reverse=sort == 'name_desc')
            elif sort == 'type':
                files.sort(key=lambda item: item['type'])
            try:
                page = max(1, int(query.get('page', ['1'])[0]))
                per_page = min(100, max(1, int(query.get('per_page', ['24'])[0])))
            except ValueError:
                self.json_response({'error': 'Invalid pagination'}, 400)
                return
            self.json_response({'files': files[(page - 1) * per_page:page * per_page],
                                'total': len(files), 'page': page, 'per_page': per_page})
        elif path == '/api/stats':
            self.json_response({'total': len(FILES), 'counts': {c['id']: c['count'] for c in CATEGORIES},
                                'hls_cache': {'bytes': 0}, 'photo_cache': {'bytes': 0},
                                'storage': {'free': 0, 'used': 0, 'total': 0}})
        elif path == '/api/library/audio/facets':
            track = next(item for item in FILES if item['type'] == 'music')
            self.json_response({key: [{'value': str(track[key]), 'count': 1}] if track.get(key) else []
                                for key in ('artist', 'album', 'genre', 'theme', 'year')})
        elif path == '/api/users':
            self.json_response({'users': [USER]})
        elif path == '/api/files/preview-photos/thumbnail':
            data = (b'<svg xmlns="http://www.w3.org/2000/svg" width="640" height="400" '
                    b'viewBox="0 0 640 400"><rect width="640" height="400" fill="#394b55"/>'
                    b'<circle cx="460" cy="100" r="48" fill="#e7c581"/>'
                    b'<path d="M0 400L210 160l130 150 70-80 230 170z" fill="#718d83"/>'
                    b'</svg>')
            self.send_response(200)
            self.send_header('Content-Type', 'image/svg+xml')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            self.json_response({'error': 'This resource is unavailable in UI-only preview mode.'}, 501)


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ('ui', 'split'):
        print('Usage: dev_server.py ui|split', file=sys.stderr)
        return 2
    mode = sys.argv[1]
    try:
        ui_port = port_from_env('FILEY_UI_PORT', 9200)
        api_port = port_from_env('FILEY_API_PORT', 9101) if mode == 'split' else None
        if api_port == ui_port:
            raise ValueError('FILEY_UI_PORT and FILEY_API_PORT must be different')
        server = ThreadingHTTPServer(('127.0.0.1', ui_port), Handler)
    except (OSError, ValueError) as error:
        print(f'Cannot start local preview: {error}', file=sys.stderr)
        return 1
    server.api_port = api_port
    server.signed_in = False
    child = None
    try:
        if mode == 'split':
            with socket.socket() as probe:
                probe.bind(('127.0.0.1', api_port))
            env = os.environ.copy()
            env.update(FILEY_HOST='127.0.0.1', FILEY_PORT=str(api_port), FILEY_API_ONLY='1',
                       FILEY_CORS_ORIGINS=f'http://127.0.0.1:{ui_port}',
                       FILEY_CROSS_ORIGIN='0', FILEY_COOKIE_SECURE='0', FILEY_TRUST_PROXY='0')
            child = subprocess.Popen([sys.executable, str(ROOT / 'server.py')], env=env)
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                if child.poll() is not None:
                    raise RuntimeError(f'API process exited with status {child.returncode}')
                try:
                    with socket.create_connection(('127.0.0.1', api_port), timeout=.2):
                        break
                except OSError:
                    time.sleep(.1)
            else:
                raise RuntimeError('API process did not become ready')
            print(f'Split mode: UI http://127.0.0.1:{ui_port}, API 127.0.0.1:{api_port}', flush=True)
        else:
            print(f'UI-only preview: http://127.0.0.1:{ui_port}', flush=True)
            print('Mock data only; sign in with any non-empty username and password. Changes and media playback are unavailable.', flush=True)
        signal.signal(signal.SIGTERM, stop)
        server.timeout = .5
        while True:
            server.handle_request()
            if child is not None and child.poll() is not None:
                raise RuntimeError(f'API process exited with status {child.returncode}')
    except (RuntimeError, OSError) as error:
        print(f'Cannot start local preview: {error}', file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        if child is not None and child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
    return 0


def stop(_signum, _frame):
    raise KeyboardInterrupt


if __name__ == '__main__':
    raise SystemExit(main())
