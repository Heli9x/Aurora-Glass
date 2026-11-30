from flask import jsonify, request

from backend import auth
from backend.api.context import capability, runtime
from backend.api.helpers import categories_for_config, categories_payload
from backend.api.registry import routes
from backend.core import config as app_config


@routes.get('/api/categories')
@auth.require('files.read')
def categories_get():
    return jsonify(categories_payload())


@routes.post('/api/categories')
@auth.require('library.manage')
def categories_post():
    current = runtime()
    payload = request.get_json(silent=True) or {}
    ok, reason, created = current.storage.validate_category(
        payload, current.pointers.category_ids()
    )
    if not ok:
        return jsonify({'error': reason}), 400
    updated = categories_for_config()
    updated[created['id']] = created['spec']
    current.storage.save_config(categories=updated)
    current.pointers.set_categories(updated)
    return jsonify(categories_payload()), 201


@routes.delete('/api/categories/<category_id>')
@auth.require('library.manage')
def categories_delete(category_id):
    current = runtime()
    if category_id in app_config.BUILTIN_CATEGORY_IDS:
        return jsonify({'error': 'built-in categories cannot be removed'}), 400
    if category_id not in current.media.categories:
        return jsonify({'error': 'category not found'}), 404
    count = sum(
        1 for record in current.pointers.list()
        if record['type'] == category_id
    )
    if count and request.args.get('force') != 'true':
        return jsonify({'error': 'category is not empty', 'count': count,
                        'needs_confirmation': True}), 409
    updated = categories_for_config()
    updated.pop(category_id, None)
    current.storage.save_config(categories=updated)
    current.pointers.set_categories(updated)
    return jsonify(categories_payload())


@routes.post('/api/library/scan')
@auth.require('library.manage')
def library_scan():
    current = runtime()
    category_id = (request.args.get('category') or '').strip()
    if not category_id:
        payload = request.get_json(silent=True) or {}
        category_id = str(payload.get('category') or '').strip()
    if category_id not in current.media.categories:
        return jsonify({'error': 'category not found'}), 404
    added = current.pointers.scan(category_id)
    if category_id == 'music':
        capability('filey.audio').sync_all()
    return jsonify({'success': True, 'category': category_id, 'added': added})


@routes.post('/api/categories/<category_id>/scan')
@auth.require('library.manage')
def categories_scan(category_id):
    current = runtime()
    if category_id not in current.media.categories:
        return jsonify({'error': 'category not found'}), 404
    added = current.pointers.scan(category_id)
    if category_id == 'music':
        capability('filey.audio').sync_all()
    return jsonify({'success': True, 'added': added})


@routes.get('/api/library/audio/facets')
@auth.require('files.read')
def audio_facets():
    current = runtime()
    if not current.audio_state['synced']:
        current.audio_state['synced'] = True
        capability('filey.audio').sync_all()
    return jsonify(current.pointers.audio_facets())


@routes.post('/api/library/audio/rescan')
@auth.require('library.manage')
def audio_rescan():
    force = request.args.get('force') == 'true'
    return jsonify({'success': True, 'scanned': capability('filey.audio').sync_all(force=force)})
