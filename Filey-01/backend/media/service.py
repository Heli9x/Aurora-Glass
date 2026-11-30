class MediaService:
    def __init__(self, library, audio, photos, video, cache, cleanup):
        self._library = library
        self._audio = audio
        self._photos = photos
        self._video = video
        self._cache = cache
        self._cleanup = cleanup

    @property
    def library(self):
        return self._library

    @property
    def audio(self):
        return self._audio

    @property
    def photos(self):
        return self._photos

    @property
    def video(self):
        return self._video

    @property
    def cache(self):
        return self._cache

    @property
    def cleanup(self):
        return self._cleanup

    def ingest_upload(self, uploaded, form=None, files=None, **values):
        record = self._library.add_upload(uploaded, **values)
        warnings = []
        if record and record.get('type') == 'music':
            record, warnings = self._audio.ingest_upload(record, form or {}, files or {})
        return record, warnings

    def scan(self, category_id, limit=5000, sync_audio=True):
        added = self._library.scan(category_id, limit=limit)
        scanned = 0
        if sync_audio and category_id == 'music':
            scanned = self._audio.sync_all()
        return {'added': added, 'scanned': scanned}

    def update(self, file_id, payload):
        record = self._library.update(file_id, payload)
        if record and record.get('type') == 'music':
            record = self._audio.set_metadata(file_id, payload) or record
        return record

    def delete(self, file_id, delete_source=None):
        result = self._library.delete(file_id, delete_source=delete_source)
        if result in (None, 'confirm'):
            return result
        self._call_hook(self._video, 'remove', file_id)
        self._call_hook(self._audio, 'remove_assets', file_id)
        return result

    def relayout_category(self, category_id, spec):
        return self._library.relayout_category(category_id, spec)

    def set_categories(self, categories):
        return self._library.set_categories(categories)

    def public_record(self, record):
        return self._library.public_record(record)

    def resolve_source(self, record):
        return self._library.source_path(record)

    def clean(self):
        return self._cleanup.clean()

    def health(self):
        result = {'status': 'ok'}
        services = (
            ('library', self._library),
            ('audio', self._audio),
            ('photos', self._photos),
            ('video', self._video),
            ('cache', self._cache),
            ('cleanup', self._cleanup),
        )
        for name, service in services:
            health = self._call_hook(service, 'health')
            if health is not None:
                result[name] = health
        return result

    def shutdown(self):
        for service in (self._audio, self._photos, self._cache, self._cleanup, self._video):
            self._call_hook(service, 'shutdown')

    @staticmethod
    def _call_hook(service, name, *args, **kwargs):
        hook = getattr(service, name, None)
        if callable(hook):
            return hook(*args, **kwargs)
        return None
