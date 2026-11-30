import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import server
from backend import auth


FILE_ID = '11111111-2222-3333-4444-555555555555'


def make_app(test_case, storage_dir, **kwargs):
    flask_app = server.create_app(storage_dir=storage_dir, **kwargs)
    services = flask_app.extensions['filey']
    test_case.addCleanup(services['hls'].shutdown)
    return flask_app, services


class AppFactoryTests(unittest.TestCase):
    def test_factory_registers_compatible_routes_and_services(self):
        with tempfile.TemporaryDirectory(prefix='filey-factory-') as tmp:
            flask_app, services = make_app(self,tmp)

            self.assertEqual(services['storage_dir'], str(tmp))
            self.assertEqual(services['media'].storage_root, Path(tmp))
            self.assertEqual(flask_app.static_folder, str(server.FRONTEND_DIR))

            rules = {
                (rule.rule, tuple(sorted(rule.methods - {'HEAD', 'OPTIONS'})))
                for rule in flask_app.url_map.iter_rules()
            }
            self.assertIn(('/', ('GET',)), rules)
            self.assertIn(('/api/health', ('GET',)), rules)
            self.assertIn(('/api/users', ('GET',)), rules)
            self.assertIn(('/api/users', ('POST',)), rules)
            self.assertIn(('/api/stats', ('GET',)), rules)
            self.assertIn(('/api/stats', ('POST',)), rules)

            for endpoint in auth.ROUTE_PERMISSIONS:
                self.assertIn(endpoint, flask_app.view_functions)
            self.assertEqual(
                flask_app.view_functions['users_get'].required_permission,
                'users.manage',
            )

    def test_factory_honors_explicit_config_and_api_only_environment(self):
        with tempfile.TemporaryDirectory(prefix='filey-factory-api-') as tmp:
            env = {
                'FILEY_API_ONLY': '1',
                'FILEY_CORS_ORIGINS': 'https://ui.example.test',
            }
            with patch.dict(os.environ, env):
                flask_app, services = make_app(self,
                    tmp, config={'platform_name': 'Factory Test'}, env=env
                )
                response = flask_app.test_client().get('/')

            self.assertIsNone(flask_app.static_folder)
            self.assertTrue(services['api_only'])
            self.assertEqual(services['platform_name'], 'Factory Test')
            self.assertEqual(response.get_json(), {'status': 'ok', 'service': 'Filey API'})

    def test_hls_cache_callbacks_follow_each_factory_instance(self):
        with tempfile.TemporaryDirectory(prefix='filey-factory-a-') as first, \
                tempfile.TemporaryDirectory(prefix='filey-factory-b-') as second:
            _, first_services = make_app(self,first)
            _, second_services = make_app(self,second)

            first_cache = Path(first_services['hls']._locate(FILE_ID))
            second_cache = Path(second_services['hls']._locate(FILE_ID))

            self.assertIn(Path(first), first_cache.parents)
            self.assertIn(Path(second), second_cache.parents)
            self.assertNotEqual(first_cache, second_cache)

    def test_shared_routes_use_each_app_runtime(self):
        with tempfile.TemporaryDirectory(prefix='filey-factory-runtime-a-') as first, \
                tempfile.TemporaryDirectory(prefix='filey-factory-runtime-b-') as second:
            first_app, _ = make_app(self, first, config={'platform_name': 'First'})
            second_app, _ = make_app(self, second, config={'platform_name': 'Second'})

            first_response = first_app.test_client().get('/api/health')
            second_response = second_app.test_client().get('/api/health')

            self.assertEqual(first_response.get_json()['service'], 'First')
            self.assertEqual(second_response.get_json()['service'], 'Second')

    def test_hls_background_threads_stop_on_shutdown(self):
        with tempfile.TemporaryDirectory(prefix='filey-factory-shutdown-') as tmp:
            flask_app, services = make_app(self,tmp)
            threads = list(services['hls']._threads)
            self.assertTrue(any(thread.is_alive() for thread in threads))

            services['hls'].shutdown()

            for thread in threads:
                self.assertFalse(thread.is_alive())
            del flask_app

    def test_application_shutdown_stops_runtime_jobs(self):
        with tempfile.TemporaryDirectory(prefix='filey-shutdown-app-') as tmp:
            flask_app, services = make_app(self,tmp)
            threads = list(services['hls']._threads)
            self.assertTrue(any(thread.is_alive() for thread in threads))

            server.shutdown_app(flask_app)

            for thread in threads:
                self.assertFalse(thread.is_alive())


class PointerCompatibilityTests(unittest.TestCase):
    def test_pointer_identity_and_public_record_shape_are_stable(self):
        with tempfile.TemporaryDirectory(prefix='filey-pointer-') as tmp:
            _, services = make_app(self,tmp)
            media = services['media']
            source_dir = Path(tmp) / 'storage'
            source_dir.mkdir(exist_ok=True)
            source = source_dir / 'sample.txt'
            source.write_text('sample', encoding='utf-8')

            pointer_dir = Path(tmp) / 'other'
            pointer_dir.mkdir(exist_ok=True)
            pointer = {
                'media_type': 'other',
                'category': 'other',
                'root': 'other',
                'mode': 'managed',
                'path': 'storage/sample.txt',
                'file_name': 'sample.txt',
                'icon': 'file',
                'time_added': '2026-01-01T00:00:00Z',
            }
            (pointer_dir / f'{FILE_ID}.json').write_text(
                json.dumps(pointer), encoding='utf-8'
            )

            record = media.find(FILE_ID)
            self.assertIsNotNone(record)
            public = media.public_record(record)
            for internal in ('pointerPath', 'path', 'exists', 'root', 'sourceRoot'):
                self.assertNotIn(internal, public)
            self.assertEqual(public['id'], FILE_ID)
            self.assertEqual(public['type'], 'other')
            self.assertEqual(media.source_path(record), source)

            pointer_data = media.pointer_data(FILE_ID)
            for key, value in pointer.items():
                self.assertEqual(pointer_data[key], value)
