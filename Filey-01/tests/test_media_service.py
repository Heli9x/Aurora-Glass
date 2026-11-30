import tempfile
import unittest

import server
from backend.api.context import media_service as current_media_service
from backend.media import MediaService


class _Service:
    def __init__(self, name, calls):
        self.name = name
        self.calls = calls

    def record(self, method, *args, **kwargs):
        self.calls.append((self.name, method))
        return kwargs


class _Library(_Service):
    def add_upload(self, uploaded, **values):
        self.record('add_upload')
        return {'id': 'music-1', 'type': 'music'}

    def scan(self, category_id, limit=5000):
        self.record('scan')
        return 3

    def update(self, file_id, payload):
        self.record('update')
        return {'id': file_id, 'type': 'music'}

    def delete(self, file_id, delete_source=None):
        self.record('delete')
        return 'deleted'

    def relayout_category(self, category_id, spec):
        return self.record('relayout_category')

    def set_categories(self, categories):
        return self.record('set_categories')

    def public_record(self, record):
        return {'id': record['id'], 'public': True}

    def source_path(self, record):
        return f"/sources/{record['id']}"


class _Audio(_Service):
    def ingest_upload(self, record, form, files):
        self.record('ingest_upload')
        record = dict(record)
        record['ingested'] = True
        return record, ['warning']

    def sync_all(self):
        self.record('sync_all')
        return 2

    def set_metadata(self, file_id, payload):
        self.record('set_metadata')
        return {'id': file_id, 'type': 'music', 'metadata': True}

    def remove_assets(self, file_id):
        return self.record('remove_assets')

    def shutdown(self):
        return self.record('shutdown')


class _Video(_Service):
    def remove(self, file_id):
        return self.record('remove')

    def health(self):
        self.record('health')
        return {'status': 'ready'}

    def shutdown(self):
        return self.record('shutdown')


class _Cleanup(_Service):
    def clean(self):
        return {'success': True}

    def health(self):
        self.record('health')
        return {'status': 'clean'}

    def shutdown(self):
        return self.record('shutdown')


class MediaServiceTests(unittest.TestCase):
    def test_factory_exposes_hub_without_replacing_aliases(self):
        with tempfile.TemporaryDirectory(prefix='filey-hub-') as tmp:
            flask_app = server.create_app(storage_dir=tmp)
            services = flask_app.extensions['filey']
            self.addCleanup(services['hls'].shutdown)

            hub = services['media_service']

            self.assertIs(hub, services['runtime'].media_service)
            self.assertIs(hub.library, services['media'])
            self.assertIs(hub.audio, services['audio'])
            self.assertIs(hub.photos, services['photos'])
            self.assertIs(hub.video, services['jobs'])
            self.assertIs(hub.cache, services['cache'])
            self.assertIs(hub.cleanup, services['cleanup'])

            with flask_app.app_context():
                self.assertIs(current_media_service(), hub)

    def test_ingest_upload_coordinates_library_then_audio(self):
        calls = []
        hub = self.hub(calls)

        record, warnings = hub.ingest_upload(
            'upload', form={}, files={}, display_name='Track'
        )

        self.assertTrue(record['ingested'])
        self.assertEqual(warnings, ['warning'])
        self.assertEqual(
            calls,
            [('library', 'add_upload'), ('audio', 'ingest_upload')],
        )

    def test_lifecycle_operations_preserve_current_order(self):
        calls = []
        hub = self.hub(calls)

        scan = hub.scan('music')
        updated = hub.update('music-1', {'title': 'New'})
        result = hub.delete('music-1')

        self.assertEqual(scan, {'added': 3, 'scanned': 2})
        self.assertTrue(updated['metadata'])
        self.assertEqual(result, 'deleted')
        self.assertEqual(
            calls,
            [
                ('library', 'scan'),
                ('audio', 'sync_all'),
                ('library', 'update'),
                ('audio', 'set_metadata'),
                ('library', 'delete'),
                ('video', 'remove'),
                ('audio', 'remove_assets'),
            ],
        )

    def test_read_delegates_and_optional_hooks_are_used(self):
        calls = []
        hub = self.hub(calls)
        record = {'id': 'music-1'}

        self.assertEqual(
            hub.public_record(record),
            {'id': 'music-1', 'public': True},
        )
        self.assertEqual(hub.resolve_source(record), '/sources/music-1')
        self.assertEqual(hub.clean(), {'success': True})
        self.assertEqual(
            hub.health(),
            {
                'status': 'ok',
                'video': {'status': 'ready'},
                'cleanup': {'status': 'clean'},
            },
        )
        hub.shutdown()

        self.assertEqual(
            calls,
            [
                ('video', 'health'),
                ('cleanup', 'health'),
                ('audio', 'shutdown'),
                ('cleanup', 'shutdown'),
                ('video', 'shutdown'),
            ],
        )

    @staticmethod
    def hub(calls):
        library = _Library('library', calls)
        audio = _Audio('audio', calls)
        photos = _Service('photos', calls)
        video = _Video('video', calls)
        cache = _Service('cache', calls)
        cleanup = _Cleanup('cleanup', calls)
        return MediaService(library, audio, photos, video, cache, cleanup)


if __name__ == '__main__':
    unittest.main()
