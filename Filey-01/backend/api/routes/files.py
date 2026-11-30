import shutil

from flask import jsonify, request, send_file

from backend import auth
from backend.api.context import capability, runtime
from backend.api.registry import routes
from backend.library.media import AUDIO_FILTERS
from backend.library.migrate import migrate_caches, preview_caches


@routes.post('/api/stats')
@routes.get('/api/stats')
@auth.require('files.read')
def stats():
    current = runtime()
    counts = {}
    for record in current.pointers.list():
        counts[record['type']] = counts.get(record['type'], 0) + 1

    def dir_bytes(root):
        total = 0
        file_count = 0
        if root.is_dir():
            for item in root.rglob('*'):
                if item.is_file():
                    total += item.stat().st_size
                    file_count += 1
        return total, file_count

    hls_bytes = 0
    hls_files = 0
    photo_bytes = 0
    for category_id in current.pointers.category_ids():
        hls_root = current.cache.category_dir(category_id)
        category_bytes, category_files = dir_bytes(hls_root)
        if category_id == 'photos':
            photo_bytes += category_bytes
        else:
            hls_bytes += category_bytes
            hls_files += category_files
    try:
        usage = shutil.disk_usage(current.media.storage_root)
        free, used, total = usage.free, usage.used, usage.total
    except OSError:
        free = used = total = 0
    return jsonify({
        'total': len(current.pointers.list()),
        'counts': counts,
        'hls_cache': {'bytes': hls_bytes, 'files': hls_files},
        'photo_cache': {'bytes': photo_bytes},
        'storage': {'free': free, 'used': used, 'total': total},
    })


@routes.get('/api/files')
@auth.require('files.read')
def list_files():
    current = runtime()
    try:
        page = max(1, int(request.args.get('page', 1)))
    except (TypeError, ValueError):
        page = 1
    try:
        per_page = min(100, max(1, int(request.args.get('per_page', 24))))
    except (TypeError, ValueError):
        per_page = 24
    sort = request.args.get('sort', 'default')
    media_type = request.args.get('type') or None
    query = request.args.get('q', '').strip()
    if media_type in (None, 'music') and not current.audio_state['synced']:
        current.audio_state['synced'] = True
        capability('filey.audio').sync_all()
    if query:
        records = current.pointers.sort_records(current.pointers.search(query, media_type), sort)
    else:
        records = current.pointers.read_sorted(media_type, sort)
    tag_filters = {key: request.args.get(key) for key in AUDIO_FILTERS if request.args.get(key)}
    if tag_filters:
        records = current.pointers.filter_records(records, tag_filters)
    records = [current.pointers.public_record(item) for item in records]
    files, total = current.pointers.paginate(records, page, per_page)
    return jsonify({'files': files, 'total': total, 'page': page,
                    'per_page': per_page, 'query': query})


@routes.get('/api/search')
@auth.require('files.read')
def search_files():
    current = runtime()
    query = request.args.get('q', '').strip()
    media_type = request.args.get('type') or None
    try:
        limit = min(100, max(1, int(request.args.get('limit', 20))))
    except (TypeError, ValueError):
        limit = 20
    records = current.pointers.sort_records(current.pointers.search(query, media_type), 'default')
    return jsonify({
        'query': query,
        'total': len(records),
        'results': [current.pointers.public_record(item) for item in records[:limit]],
    })


@routes.post('/api/library/migrate')
@auth.require('settings.manage')
def library_migrate():
    current = runtime()
    if request.args.get('dry_run') == 'true':
        return jsonify({'dry_run': True, 'moves': preview_caches(current.media)})
    moved = migrate_caches(current.media)
    current.pointers.invalidate()
    return jsonify({'success': True, 'moved': moved})


@routes.post('/api/upload')
@auth.require('files.upload')
def upload_file():
    current = runtime()
    try:
        record = current.pointers.add_upload(
            request.files.get('file'),
            display_name=request.form.get('name', ''),
            file_type=request.form.get('category', ''),
            icon=request.form.get('icon', ''),
        )
    except ValueError as error:
        return jsonify({'error': str(error)}), 400
    warnings = []
    if record['type'] == 'music':
        record, warnings = capability('filey.audio').ingest_upload(
            record, request.form, request.files
        )
    payload = {'file': current.pointers.public_record(record)}
    if warnings:
        payload['warnings'] = warnings
    return jsonify(payload), 201


@routes.post('/api/clean')
@auth.require('maintenance.run')
def clean_files():
    return jsonify(capability('filey.cleanup').run())


@routes.get('/api/files/<file_id>/view')
@auth.require('files.read')
def view_file(file_id):
    current = runtime()
    record = current.pointers.find(file_id)
    if not record or record['type'] != 'photos':
        return jsonify({'error': 'file not found'}), 404
    try:
        preview_path = capability('filey.photo').ensure(
            record, thumbnail=request.args.get('thumbnail') == 'true'
        )
    except (FileNotFoundError, RuntimeError):
        return jsonify({'error': 'photo preview unavailable'}), 404
    return send_file(preview_path, mimetype='image/webp', conditional=True)


@routes.get('/api/files/<file_id>/thumbnail')
@auth.require('files.read')
def thumbnail_file(file_id):
    current = runtime()
    record = current.pointers.find(file_id)
    if not record or record['type'] not in {'photos', 'movies'}:
        return jsonify({'error': 'thumbnail unavailable'}), 404
    try:
        thumbnail_path = capability('filey.photo').ensure(record, thumbnail=True)
    except (FileNotFoundError, RuntimeError):
        return jsonify({'error': 'thumbnail unavailable'}), 404
    return send_file(thumbnail_path, mimetype='image/webp', conditional=True, max_age=3600)


@routes.get('/api/files/<file_id>/stream')
@auth.require('files.read')
def stream_file(file_id):
    current = runtime()
    record = current.pointers.find(file_id)
    if not record or record['type'] not in {'movies', 'music'}:
        return jsonify({'error': 'streamable file not found'}), 404
    stored_path = current.pointers.resolve_source(record)
    if not stored_path.is_file():
        return jsonify({'error': 'file not found'}), 404
    return send_file(stored_path, mimetype=record.get('mimeType'), conditional=True, max_age=3600)


@routes.get('/api/files/<file_id>/preview')
@auth.require('files.read')
def preview_file(file_id):
    current = runtime()
    record = current.pointers.find(file_id)
    if not record:
        return jsonify({'error': 'file not found'}), 404
    return view_file(file_id) if record['type'] == 'photos' else stream_file(file_id)


@routes.get('/api/files/<file_id>/download')
@auth.require('files.read')
def download_file(file_id):
    current = runtime()
    record = current.pointers.find(file_id)
    if not record:
        return jsonify({'error': 'file not found'}), 404
    stored_path = current.pointers.resolve_source(record)
    if not stored_path.is_file():
        return jsonify({'error': 'file not found'}), 404
    return send_file(stored_path, as_attachment=True, download_name=record['originalName'], mimetype=record.get('mimeType'))


@routes.patch('/api/files/<file_id>')
@auth.require('files.edit')
def update_file(file_id):
    current = runtime()
    payload = request.get_json(silent=True) or {}
    record = current.pointers.update(file_id, payload)
    if record and record['type'] == 'music':
        record = capability('filey.audio').set_metadata(file_id, payload) or record
    if not record:
        return jsonify({'error': 'file not found'}), 404
    return jsonify({'file': current.pointers.public_record(record)})


@routes.delete('/api/files/<file_id>')
@auth.require('files.delete')
def delete_file(file_id):
    current = runtime()
    delete_source = None
    if 'delete_source' in request.args:
        delete_source = request.args.get('delete_source') != 'false'
    result = current.pointers.delete(file_id, delete_source=delete_source)
    if result is None:
        return jsonify({'error': 'file not found'}), 404
    if result == 'confirm':
        return jsonify({'error': 'This file is linked from a shared folder.',
                        'needs_confirmation': True}), 409
    capability('filey.movie').remove(file_id)
    capability('filey.audio').remove_assets(file_id)
    return jsonify({'success': True, 'removed': result == 'removed'})
