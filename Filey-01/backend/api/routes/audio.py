import io

from flask import jsonify, request, send_file

from backend import auth
from backend.api.context import capability, runtime
from backend.api.registry import routes
from backend.audio import lyrics as lyrics_lib
from backend.audio import service as audio_limits


@routes.get('/api/files/<file_id>/cover')
@auth.require('files.read')
def cover_file(file_id):
    current = runtime()
    path = capability('filey.audio').cover_path(file_id) if current.pointers.find(file_id) else None
    if not path:
        return jsonify({'error': 'cover not found'}), 404
    return send_file(path, conditional=True, max_age=3600)


@routes.put('/api/files/<file_id>/cover')
@auth.require('files.edit')
def set_cover(file_id):
    current = runtime()
    upload = request.files.get('cover')
    data = upload.read(audio_limits.MAX_COVER_BYTES + 1) if upload else request.get_data()
    try:
        record = capability('filey.audio').set_cover(file_id, data)
    except ValueError as error:
        return jsonify({'error': str(error)}), 400
    if not record:
        return jsonify({'error': 'music file not found'}), 404
    return jsonify({'file': current.pointers.public_record(record)})


@routes.delete('/api/files/<file_id>/cover')
@auth.require('files.edit')
def delete_cover(file_id):
    current = runtime()
    record = capability('filey.audio').remove_cover(file_id)
    if not record:
        return jsonify({'error': 'music file not found'}), 404
    return jsonify({'file': current.pointers.public_record(record)})


@routes.get('/api/files/<file_id>/lyrics')
@auth.require('files.read')
def get_lyrics(file_id):
    audio = capability('filey.audio')
    rows = audio.get_lyrics(file_id)
    if rows is None:
        return jsonify({'error': 'music file not found'}), 404
    return jsonify({'lyrics': rows, 'format': 'text-speed-delay', 'duration': audio.duration(file_id)})


@routes.get('/api/files/<file_id>/lyrics/transcript')
@auth.require('files.read')
def get_lyrics_transcript(file_id):
    try:
        transcript = capability('filey.audio').transcript(file_id, request.args.get('format', 'json'))
    except ValueError as error:
        return jsonify({'error': str(error)}), 400
    if not transcript:
        return jsonify({'error': 'music file not found'}), 404
    return send_file(
        io.BytesIO(transcript['content'].encode('utf-8')),
        mimetype=transcript['mimetype'],
        as_attachment=True,
        download_name=transcript['filename'],
    )


@routes.put('/api/files/<file_id>/lyrics')
@auth.require('files.edit')
def set_lyrics(file_id):
    current = runtime()
    payload = request.get_json(silent=True)
    if payload is None and request.files.get('lyrics_file'):
        payload = {'text': request.files['lyrics_file'].read(audio_limits.MAX_LYRICS_BYTES).decode('utf-8', 'replace')}
    if not isinstance(payload, dict):
        return jsonify({'error': 'send {"lyrics": [[text, speed, delay], ...]} or {"text": "..."}'}), 400
    source = payload['lyrics'] if 'lyrics' in payload else payload.get('text', '')
    try:
        rows = capability('filey.audio').set_lyrics(
            file_id, source, payload.get('format', 'auto'),
            'file' if 'text' in payload else 'user'
        )
    except lyrics_lib.LyricsError as error:
        return jsonify({'error': str(error)}), 400
    if rows is None:
        return jsonify({'error': 'music file not found'}), 404
    return jsonify({'lyrics': rows, 'file': current.pointers.public_record(current.pointers.find(file_id))})
