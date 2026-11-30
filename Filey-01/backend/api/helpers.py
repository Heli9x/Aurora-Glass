import re
from pathlib import Path

from backend.core import config as app_config
from backend.core.paths import native_media_roots
from backend.video.hls_project26 import (
    HLS_CONCURRENCY,
    HLS_RLIMIT_MB,
    X264_THREADS,
    X264_LOOKAHEAD,
    X264_PRESET,
    effective_hls_settings,
)
from .context import runtime


UUID_PATTERN = re.compile(
    r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}'
)


def known_file_id(file_id):
    return (
        bool(UUID_PATTERN.fullmatch(file_id or ''))
        and runtime().pointers.find(file_id) is not None
    )


def categories_payload():
    current = runtime()
    return {
        'categories': current.pointers.categories_view(),
        'native_roots': native_media_roots(),
        'modes': list(app_config.CATEGORY_MODES),
        'reserved': sorted(app_config.RESERVED_CATEGORY_IDS),
    }


def categories_for_config(source=None):
    current = runtime()
    source = source or current.media.categories
    return {
        category_id: {
            key: value for key, value in spec.items() if key != 'root_path'
        }
        for category_id, spec in source.items()
    }


def category_relayout_preview(categories):
    current = runtime()
    preview = []
    storage_root = current.storage.root
    for category_id, spec in categories.items():
        existing = current.media.categories.get(category_id)
        if not existing:
            continue
        old_root = existing.get('root')
        new_root = spec.get('root')
        old_path = Path(old_root).expanduser() if old_root else None
        new_path = Path(new_root).expanduser() if new_root else None
        old_resolved = old_path.resolve(strict=False) if old_path else storage_root.resolve()
        new_resolved = new_path.resolve(strict=False) if new_path else storage_root.resolve()
        if old_resolved == new_resolved:
            continue
        records = [
            record for record in current.pointers.list()
            if record['type'] == category_id
        ]
        preview.append({
            'id': category_id,
            'label': spec.get('label', category_id),
            'mode': spec.get('mode', 'managed'),
            'from': str(old_path or storage_root),
            'to': str(new_path or storage_root),
            'files': len(records),
            'bytes': sum(record.get('sizeBytes', 0) for record in records),
        })
    return preview


def hls_settings_payload():
    current = runtime()
    return {
        'values': effective_hls_settings(current.storage.root),
        'defaults': {
            'concurrency': HLS_CONCURRENCY,
            'rlimit_mb': HLS_RLIMIT_MB,
            'x264_threads': X264_THREADS,
            'rc_lookahead': X264_LOOKAHEAD,
            'preset': X264_PRESET,
        },
        'limits': dict(app_config.HLS_RANGES),
        'presets': list(app_config.HLS_PRESETS),
    }
