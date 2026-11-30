from .registry import CapabilityManifest


class AudioCapability:
    def __init__(self, runtime):
        self.runtime = runtime

    def sync_all(self, force=False):
        return self.runtime.audio.sync_all(force=force)

    def ingest_upload(self, record, form, files):
        return self.runtime.audio.ingest_upload(record, form, files)

    def set_metadata(self, file_id, payload):
        return self.runtime.audio.set_metadata(file_id, payload)

    def cover_path(self, file_id):
        return self.runtime.audio.cover_path(file_id)

    def set_cover(self, file_id, data):
        return self.runtime.audio.set_cover(file_id, data)

    def remove_cover(self, file_id):
        return self.runtime.audio.remove_cover(file_id)

    def get_lyrics(self, file_id):
        return self.runtime.audio.get_lyrics(file_id)

    def set_lyrics(self, file_id, source, fmt='auto', origin='user'):
        return self.runtime.audio.set_lyrics(file_id, source, fmt, origin)

    def transcript(self, file_id, fmt):
        return self.runtime.audio.transcript(file_id, fmt)

    def duration(self, file_id):
        return self.runtime.audio.duration(file_id)

    def remove_assets(self, file_id):
        self.runtime.audio.remove_assets(file_id)


class PhotoCapability:
    def __init__(self, runtime):
        self.runtime = runtime

    def ensure(self, record, thumbnail=False):
        return self.runtime.photos.ensure_webp(record, thumbnail=thumbnail)


class MovieCapability:
    def __init__(self, runtime):
        self.runtime = runtime

    def ensure(self, file_id, source, audio_only=False):
        return self.runtime.jobs.ensure(file_id, source, audio_only=audio_only)

    def status(self, file_id, source):
        return self.runtime.jobs.status(file_id, source)

    def control(self, action, file_id):
        operations = {
            'pause': self.runtime.jobs.pause,
            'resume': self.runtime.jobs.resume,
            'cancel': self.runtime.jobs.cancel,
        }
        if action not in operations:
            return None
        return operations[action](file_id)

    def cancel_all(self):
        return self.runtime.jobs.cancel_all()

    def clear_cache(self):
        self.runtime.jobs.clear()

    def remove(self, file_id):
        self.runtime.jobs.remove(file_id)

    def cache_dir(self, file_id):
        return self.runtime.jobs.cache_dir(file_id)

    def touch(self, file_id):
        self.runtime.jobs.touch(file_id)

    def wait_ready(self, cache_dir, timeout):
        return self.runtime.jobs.wait_ready(cache_dir, timeout)

    def placeholder(self):
        return self.runtime.jobs.placeholder()


class CleanupCapability:
    def __init__(self, runtime):
        self.runtime = runtime

    def run(self):
        return self.runtime.cleanup.clean()


def register_builtins(registry, runtime):
    registry.register(
        CapabilityManifest(
            id='filey.audio',
            version='1.0',
            media_types=('music',),
            mime_patterns=('audio/*',),
            operations=(
                'metadata.read',
                'metadata.update',
                'cover.read',
                'cover.update',
                'lyrics.read',
                'lyrics.update',
                'transcript.export',
                'asset.remove',
                'tags.sync',
            ),
            required_permissions=('files.read', 'files.edit', 'files.upload'),
            required_services=('storage', 'pointers', 'cache', 'audit'),
        ),
        AudioCapability(runtime),
    )
    registry.register(
        CapabilityManifest(
            id='filey.photo',
            version='1.0',
            media_types=('photos',),
            mime_patterns=('image/*',),
            operations=('derivative.read',),
            required_permissions=('files.read',),
            required_services=('storage', 'pointers', 'cache'),
        ),
        PhotoCapability(runtime),
    )
    registry.register(
        CapabilityManifest(
            id='filey.movie',
            version='1.0',
            media_types=('movies', 'music'),
            mime_patterns=('video/*',),
            operations=('hls.ensure', 'hls.status', 'hls.control', 'hls.stream'),
            required_permissions=('files.read', 'maintenance.run'),
            required_services=('storage', 'pointers', 'cache', 'jobs'),
        ),
        MovieCapability(runtime),
    )
    registry.register(
        CapabilityManifest(
            id='filey.cleanup',
            version='1.0',
            operations=('cleanup.run',),
            required_permissions=('maintenance.run',),
            required_services=('storage', 'pointers', 'cache'),
        ),
        CleanupCapability(runtime),
    )
