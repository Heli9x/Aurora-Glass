from pathlib import Path

from backend import auth
from backend.core import config as app_config
from backend.video.hls_project26 import placeholder_manifest


class AuthPolicyAdapter:
    def __init__(self, store, storage_dir):
        self.store = store
        self.storage_dir = Path(storage_dir)

    def has_admin(self):
        return self.store.has_admin()

    def current_user(self):
        return auth.current_user()

    def audit(self, event, actor=None, **details):
        auth.audit(self.storage_dir, event, actor, **details)


class StorageServiceAdapter:
    def __init__(self, root, preferred=''):
        self.root = Path(root)
        self.preferred = preferred

    def load_config(self):
        return app_config.load_config(self.root)

    def save_config(self, **values):
        app_config.save_config(self.root, **values)

    def load_config_at(self, path):
        return app_config.load_config(path)

    def save_config_at(self, path, **values):
        app_config.save_config(path, **values)

    def effective_categories(self):
        return app_config.effective_categories(self.load_config())

    def normalize_categories(self, raw, existing=None):
        if existing is None:
            existing = self.effective_categories()
        return app_config.normalize_categories_payload(raw, existing)

    def validate_category(self, payload, existing_ids=()):
        return app_config.validate_category(payload, existing_ids)

    def validate_storage_dir(self, path):
        return app_config.validate_storage_dir(path)

    def validate_hls_settings(self, value):
        return app_config.validate_hls_settings(value)

    def discover_roots(self):
        extra = [self.preferred] if self.preferred else None
        return list(app_config.discover_storage_roots(extra=extra))


class PointerRepositoryAdapter:
    def __init__(self, media):
        self.media = media

    def find(self, file_id):
        return self.media.find(file_id)

    def list(self):
        return self.media.read_files()

    def read_pointer(self, file_id):
        return self.media.pointer_data(file_id)

    def write_pointer(self, file_id, data):
        def mutate(pointer):
            pointer.clear()
            pointer.update(data)
        return self.media.edit_pointer(file_id, mutate)

    def resolve_source(self, record):
        return self.media.source_path(record)

    def public_record(self, record):
        return self.media.public_record(record)

    def invalidate(self):
        self.media._invalidate()

    def add_upload(self, uploaded, **values):
        return self.media.add_upload(
            uploaded,
            display_name=values.get('display_name', ''),
            file_type=values.get('file_type', ''),
            icon=values.get('icon', ''),
        )

    def scan(self, category_id):
        return self.media.scan(category_id)

    def relayout(self, category_id, spec):
        self.media.relayout_category(category_id, spec)

    def set_categories(self, categories):
        self.media.set_categories(categories)

    def update(self, file_id, payload):
        return self.media.update(file_id, payload)

    def delete(self, file_id, delete_source=None):
        return self.media.delete(file_id, delete_source=delete_source)

    def categories_view(self):
        return self.media.categories_view()

    def category_ids(self):
        return self.media.category_ids()

    def read_sorted(self, media_type=None, sort='default'):
        return self.media.read_sorted(media_type, sort)

    def search(self, query, media_type=None):
        return self.media.search(query, media_type)

    def sort_records(self, records, sort='default'):
        return self.media.sort_records(records, sort)

    def filter_records(self, records, filters):
        return self.media.filter_records(records, filters)

    def paginate(self, records, page=1, per_page=24):
        return self.media.paginate(records, page, per_page)

    def audio_facets(self):
        return self.media.audio_facets()


class CacheServiceAdapter:
    def __init__(self, media, hls):
        self.media = media
        self.hls = hls

    def category_dir(self, category_id):
        return self.media.category_cache_dir(category_id)

    def hls_dir(self, file_id):
        return Path(self.hls._cache_dir(file_id))

    def photo_dir(self, record):
        return self.media.cache_dir(record)

    def invalidate(self, file_id):
        self.hls.remove(file_id)


class HlsJobRuntimeAdapter:
    def __init__(self, hls):
        self.hls = hls

    def ensure(self, file_id, source, audio_only=False):
        return self.hls.ensure_hls(file_id, source, audio_only=audio_only)

    def status(self, file_id, source):
        return self.hls.status(file_id, source)

    def pause(self, file_id):
        return self.hls.pause(file_id)

    def resume(self, file_id):
        return self.hls.resume(file_id)

    def cancel(self, file_id):
        return self.hls.cancel(file_id)

    def cancel_all(self):
        with self.hls.locks_guard:
            keys = list(self.hls.active_procs)
        for key in keys:
            if ':' in key:
                file_id, lang = key.split(':', 1)
                self.hls.cancel(file_id, lang)
            else:
                self.hls.cancel(key)
        return len(keys)

    def remove(self, file_id):
        self.hls.remove(file_id)

    def touch(self, file_id):
        self.hls.touch(file_id)

    def cache_dir(self, file_id):
        return Path(self.hls._cache_dir(file_id))

    def wait_ready(self, cache_dir, timeout):
        return self.hls.wait_for_playlist_ready(str(cache_dir), timeout=timeout)

    def clear(self):
        self.hls.clear_cache()

    def shutdown(self):
        self.hls.shutdown()

    def placeholder(self):
        return placeholder_manifest()
