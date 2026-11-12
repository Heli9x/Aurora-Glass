import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from werkzeug.security import check_password_hash


ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / 'deploy/common/install_helpers.sh'


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.storage = self.root / 'storage'
        self.storage.mkdir()
        self.app = self.root / 'app'
        (self.app / '.venv/bin').mkdir(parents=True)
        python = self.app / '.venv/bin/python3'
        python.write_text('#!/bin/sh\nexec "$FILEY_TEST_PYTHON" "$@"\n', encoding='utf-8')
        python.chmod(0o755)
        (self.app / 'backend').symlink_to(ROOT / 'backend', target_is_directory=True)
        bin_dir = self.root / 'bin'
        bin_dir.mkdir()
        sudo = bin_dir / 'sudo'
        sudo.write_text('#!/bin/sh\nshift 2\nexec "$@"\n', encoding='utf-8')
        sudo.chmod(0o755)
        self.env = {**os.environ, 'PATH': f'{bin_dir}:{os.environ["PATH"]}',
                    'FILEY_TEST_PYTHON': sys.executable}

    def setup_admin(self, input_text):
        return subprocess.run(
            ['bash', '-c', 'source "$1"; filey_setup_admin "$2" "$3" test-user',
             'bash', str(HELPER), str(self.app), str(self.storage)],
            input=input_text, text=True, capture_output=True, env=self.env,
        )

    def test_creates_first_admin_with_prompted_password(self):
        result = self.setup_admin('alice\nlong-password\nlong-password\n')
        self.assertEqual(result.returncode, 0, result.stderr)
        users_file = self.storage / '.filey-users.json'
        data = json.loads(users_file.read_text())
        user = next(iter(data['users'].values()))
        self.assertEqual((user['username'], user['role']), ('alice', 'admin'))
        self.assertTrue(check_password_hash(user['password_hash'], 'long-password'))
        self.assertNotIn('long-password', result.stdout + result.stderr)
        self.assertEqual(users_file.stat().st_mode & 0o777, 0o600)

    def test_preserves_existing_admin_and_rejects_corrupt_store(self):
        self.assertEqual(self.setup_admin('alice\nlong-password\nlong-password\n').returncode, 0)
        users_file = self.storage / '.filey-users.json'
        original = users_file.read_bytes()
        result = self.setup_admin('')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(users_file.read_bytes(), original)
        users_file.write_text('{broken', encoding='utf-8')
        result = self.setup_admin('bob\npassword1\npassword1\n')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(users_file.read_text(), '{broken')

    def test_disabled_admin_does_not_prevent_setup(self):
        users_file = self.storage / '.filey-users.json'
        users_file.write_text(json.dumps({
            'secret': 'secret', 'users': {
                'old': {'username': 'old', 'role': 'admin', 'disabled': True},
            },
        }), encoding='utf-8')
        result = self.setup_admin('new\nlong-password\nlong-password\n')
        self.assertEqual(result.returncode, 0, result.stderr)
        users = json.loads(users_file.read_text())['users']
        self.assertEqual({user['username'] for user in users.values()}, {'old', 'new'})

    def test_password_failure_is_not_reported_as_success(self):
        result = self.setup_admin('alice\nshort\nn\n')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Password must be at least 8 characters', result.stdout)
        self.assertEqual(json.loads((self.storage / '.filey-users.json').read_text())['users'], {})

    def validate_url(self, kind, value):
        return subprocess.run(
            ['bash', '-c', 'source "$1"; filey_validate_url "$2" "$3"',
             'bash', str(HELPER), value, kind], text=True, capture_output=True,
        )

    def test_urls_validate_and_normalize(self):
        for kind, value, expected in [
            ('origin', 'https://Example.COM:443/', 'https://example.com'),
            ('origin', 'https://[::1]:8443', 'https://[::1]:8443'),
            ('api', '/api', '/api'),
            ('api', 'https://API.example.com:443/api/', 'https://api.example.com/api'),
        ]:
            with self.subTest(value=value):
                result = self.validate_url(kind, value)
                self.assertEqual(result.returncode, 0)
                self.assertEqual(result.stdout.strip(), expected)
        for kind, value in [
            ('origin', '*'), ('origin', 'http://example.com'),
            ('origin', 'https://example.com/path'), ('origin', 'https://example.com?'),
            ('origin', 'https://example.com:'),
            ('origin', 'https://user@example.com'),
            ('origin', 'https://example.com\nFILEY_PORT=5'),
            ('api', 'https://example.com/api?x=1'),
            ('api', 'https://example.com/api/extra'),
            ('api', "https://example.com/api';alert(1)//"),
        ]:
            with self.subTest(value=value):
                self.assertNotEqual(self.validate_url(kind, value).returncode, 0)

    def test_ui_installer_writes_selected_url(self):
        package = self.root / 'package'
        (package / 'ui/static/js').mkdir(parents=True)
        shutil.copy(ROOT / 'deploy/ui/install.sh', package / 'install.sh')
        shutil.copy(HELPER, package / 'install_helpers.sh')
        (package / 'ui/static/js/config.runtime.js').write_text('old')
        destination = self.root / 'installed'
        result = subprocess.run(
            ['bash', str(package / 'install.sh')], input='https://API.example.com/api/\n',
            text=True, capture_output=True,
            env={**self.env, 'FILEY_UI_INSTALL_DIR': str(destination)},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((destination / 'static/js/config.runtime.js').read_text(),
                         "window.FILEY_API_BASE = 'https://api.example.com/api';\n")

    def prepare_system_installer(self, kind):
        package = self.root / 'package'
        app = package / 'app'
        app.mkdir(parents=True)
        (app / 'backend').symlink_to(ROOT / 'backend', target_is_directory=True)
        for name in ('server.py', 'requirements.txt', 'start.sh', 'stop.sh'):
            (app / name).write_text('', encoding='utf-8')
        shutil.copy(HELPER, package / 'install_helpers.sh')
        system = self.root / 'system'
        (system / 'systemd/system').mkdir(parents=True)
        source = (ROOT / f'deploy/{kind}/install.sh').read_text(encoding='utf-8')
        source = source.replace('/etc/systemd/system', str(system / 'systemd/system'))
        source = source.replace('/etc/filey-backend', str(system / 'filey-backend'))
        source = source.replace('/etc/filey/', str(system / 'filey') + '/')
        source = source.replace('mkdir -p /etc/filey\n', f'mkdir -p "{system / "filey"}"\n')
        source = source.replace('[[ $EUID -ne 0 ]]', 'false')
        installer = package / 'install.sh'
        installer.write_text(source, encoding='utf-8')
        bin_dir = self.root / 'bin'
        commands = {
            'apt-get': 'exit 0',
            'chown': 'exit 0',
            'id': 'if [ "$1" = -gn ]; then echo test-user; fi',
            'getent': 'exit 1',
            'systemctl': 'echo "$*" >> "$FILEY_TEST_SYSTEMCTL"',
            'python3': '''if [ "$1" = -m ] && [ "$2" = venv ]; then
    mkdir -p "$3/bin"
    printf '#!/bin/sh\\nexit 0\\n' > "$3/bin/pip"
    printf '#!/bin/sh\\nexec "$FILEY_TEST_PYTHON" "$@"\\n' > "$3/bin/python3"
    chmod +x "$3/bin/pip" "$3/bin/python3"
else
    exec "$FILEY_TEST_PYTHON" "$@"
fi''',
        }
        for name, body in commands.items():
            path = bin_dir / name
            path.write_text(f'#!/bin/sh\n{body}\n', encoding='utf-8')
            path.chmod(0o755)
        self.env['FILEY_TEST_SYSTEMCTL'] = str(self.root / 'systemctl.log')
        return installer, system

    def test_backend_installer_configures_origin_and_admin_without_starting(self):
        installer, system = self.prepare_system_installer('backend')
        install_dir = self.root / 'backend-install'
        env = {**self.env, 'FILEY_BACKEND_INSTALL_DIR': str(install_dir),
               'FILEY_BACKEND_SERVICE_USER': 'test-user', 'FILEY_STORAGE_DIR': str(self.storage)}
        result = subprocess.run(
            ['bash', str(installer)], input='*\nhttps://UI.example.com:443/\nalice\npassword1\npassword1\n',
            text=True, capture_output=True, env=env,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        config = (system / 'filey-backend/filey-backend.env').read_text()
        self.assertIn('FILEY_CORS_ORIGINS=https://ui.example.com\n', config)
        self.assertNotIn('FILEY_SETUP_TOKEN', config)
        self.assertTrue((self.storage / '.filey-users.json').exists())
        self.assertEqual((self.root / 'systemctl.log').read_text(), 'daemon-reload\n')

    def test_combined_installer_preserves_existing_storage_configuration(self):
        installer, system = self.prepare_system_installer('combined')
        config_file = self.storage / '.filey-config.json'
        config_file.write_text('{"platform_name": "Existing"}', encoding='utf-8')
        install_dir = self.root / 'combined-install'
        answers = '\n'.join([str(install_dir), 'test-user', str(self.storage),
                             'New', '9100', 'y', 'n', 'y',
                             'alice', 'password1', 'password1', ''])
        result = subprocess.run(['bash', str(installer)], input=answers,
                                text=True, capture_output=True, env=self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(config_file.read_text(), '{"platform_name": "Existing"}')
        config = (system / 'filey/filey.env').read_text()
        self.assertNotIn('FILEY_SETUP_TOKEN', config)
        self.assertTrue((self.storage / '.filey-users.json').exists())
        self.assertNotIn('restart', (self.root / 'systemctl.log').read_text())


if __name__ == '__main__':
    unittest.main()
