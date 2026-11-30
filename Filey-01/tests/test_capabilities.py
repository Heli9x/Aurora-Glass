import tempfile
import unittest

import server
from backend.capabilities.builtins import AudioCapability, register_builtins
from backend.capabilities.registry import CapabilityError, CapabilityManifest, CapabilityRegistry


class CapabilityRegistryTests(unittest.TestCase):
    def test_manifest_public_shape(self):
        manifest = CapabilityManifest(
            id='test.capability',
            version='1.0',
            media_types=('music',),
            mime_patterns=('audio/*',),
            operations=('metadata.read',),
            required_permissions=('files.read',),
            required_services=('storage',),
        )
        self.assertEqual(manifest.public(), {
            'id': 'test.capability',
            'version': '1.0',
            'media_types': ['music'],
            'mime_patterns': ['audio/*'],
            'operations': ['metadata.read'],
            'required_permissions': ['files.read'],
            'available': True,
        })

    def test_registration_and_resolution(self):
        registry = CapabilityRegistry()
        manifest = CapabilityManifest('test.capability', '1.0', ('music',), (), ('metadata.read',))
        implementation = object()
        registry.register(manifest, implementation)
        self.assertIs(registry.require('test.capability'), implementation)
        self.assertEqual([item.id for item in registry.for_media_type('music')], ['test.capability'])
        self.assertEqual([item.id for item in registry.for_operation('metadata.read')], ['test.capability'])
        with self.assertRaises(CapabilityError):
            registry.register(manifest, implementation)
        with self.assertRaises(CapabilityError):
            registry.require('missing.capability')

    def test_ambiguous_media_type_resolution_is_rejected(self):
        registry = CapabilityRegistry()
        registry.register(CapabilityManifest('one', '1.0', ('music',)))
        registry.register(CapabilityManifest('two', '1.0', ('music',)))
        with self.assertRaises(CapabilityError):
            registry.resolve_media_type('music')


class BuiltinCapabilityTests(unittest.TestCase):
    def test_audio_capability_delegates_to_runtime_audio(self):
        class StubAudio:
            def set_metadata(self, file_id, payload):
                return ('file-id', payload)
        runtime = type('Runtime', (), {'audio': StubAudio()})()
        capability = AudioCapability(runtime)
        self.assertEqual(capability.set_metadata('file-id', {'title': 'Song'}),
                         ('file-id', {'title': 'Song'}))

    def test_builtin_registry_has_audio_photo_movie_and_cleanup(self):
        registry = CapabilityRegistry()
        register_builtins(registry, object())
        self.assertEqual(
            [manifest.id for manifest in registry.all()],
            ['filey.audio', 'filey.cleanup', 'filey.movie', 'filey.photo'],
        )
        self.assertEqual(len(registry.for_media_type('music')), 2)
        self.assertEqual(registry.for_media_type('photos')[0].id, 'filey.photo')

    def test_discovery_exposes_registry_payload(self):
        with tempfile.TemporaryDirectory(prefix='filey-capabilities-') as tmp:
            flask_app = server.create_app(storage_dir=tmp)
            flask_app.extensions['filey']['hls'].shutdown()
            response = flask_app.test_client().get('/api/discovery')
            self.assertEqual(response.status_code, 200)
            payload = response.get_json()
            self.assertEqual(payload['api_version'], '1.1')
            ids = [item['id'] for item in payload['capabilities']]
            self.assertEqual(
                ids,
                ['filey.audio', 'filey.cleanup', 'filey.movie', 'filey.photo'],
            )


if __name__ == '__main__':
    unittest.main()
