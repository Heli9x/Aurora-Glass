import shutil
from pathlib import Path

from flask import jsonify, request

from backend import auth
from backend.api.context import runtime
from backend.api.helpers import (
    categories_for_config,
    categories_payload,
    category_relayout_preview,
    hls_settings_payload,
)
from backend.api.registry import routes


@routes.get('/api/settings')
@auth.require('files.read')
def settings_get():
    current = runtime()
    user = auth.current_user()
    if user and user.get('role') == 'client':
        categories = current.pointers.categories_view()
        for category in categories:
            category.pop('root', None)
        return jsonify({
            'platform_name': current.platform_name,
            'categories': categories,
            'native_roots': {},
        })
    payload = {
        'platform_name': current.platform_name,
        'storage_dir': str(current.storage_dir),
        'candidates': current.storage.discover_roots(),
        'hls': hls_settings_payload(),
    }
    payload.update(categories_payload())
    return jsonify(payload)


@routes.post('/api/settings')
@auth.require('settings.manage')
def settings_post():
    current = runtime()
    payload = request.get_json(silent=True) or {}
    categories_value = payload.get('categories') if 'categories' in payload else None
    normalized_categories = None
    relayout = []
    if categories_value is not None:
        ok, reason, normalized_categories = current.storage.normalize_categories(
            categories_value, current.media.categories
        )
        if not ok:
            return jsonify({'error': reason}), 400
        relayout = category_relayout_preview(normalized_categories)
        if relayout and payload.get('confirm_relayout') is not True:
            return jsonify({
                'error': 'Changing library roots requires confirmation',
                'needs_confirmation': True,
                'relayout': relayout,
            }), 409
    name = str(payload.get('name') or '').strip() if 'name' in payload else None
    if name is not None and (not name or len(name) > 40):
        return jsonify({'error': 'Platform name must be 1-40 characters'}), 400
    new_dir = str(payload.get('storage_dir') or '').strip() if 'storage_dir' in payload else None
    if new_dir is not None:
        ok, reason = current.storage.validate_storage_dir(new_dir)
        if not ok:
            return jsonify({'error': reason}), 400
    hls_value = payload.get('hls') if 'hls' in payload else None
    if hls_value is not None:
        if not isinstance(hls_value, dict):
            return jsonify({'error': 'hls settings must be an object'}), 400
        ok, reason = current.storage.validate_hls_settings(hls_value)
        if not ok:
            return jsonify({'error': reason}), 400
    if relayout:
        try:
            for item in relayout:
                current.pointers.relayout(item['id'], normalized_categories[item['id']])
        except (OSError, shutil.Error) as error:
            return jsonify({'error': f'Could not move library files: {error}'}), 500
    if hls_value is not None:
        current.storage.save_config(hls=hls_value)
    target = current.storage_dir
    if new_dir is not None:
        target = Path(new_dir).expanduser()
    if name is None:
        name = current.storage.load_config_at(target).get('platform_name') or current.platform_name
    current.storage.save_config_at(target, platform_name=name, storage_dir=str(target))
    if name != current.platform_name:
        current.set_platform_name(name)
    if normalized_categories is not None:
        normalized = categories_for_config(normalized_categories)
        current.storage.save_config(categories=normalized)
        current.pointers.set_categories(normalized)
    requires_restart = new_dir is not None and Path(new_dir).expanduser() != current.storage_dir
    response = {
        'applied': True,
        'platform_name': name,
        'storage_dir': str(target),
        'requires_restart': requires_restart,
    }
    if hls_value is not None:
        response['hls'] = hls_settings_payload()
    if categories_value is not None:
        response.update(categories_payload())
    return jsonify(response)
