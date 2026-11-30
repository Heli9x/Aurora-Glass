import os
import time

from flask import jsonify, request, send_file, send_from_directory

from backend import auth
from backend.api.context import capability, runtime
from backend.api.helpers import known_file_id
from backend.api.registry import routes


@routes.post('/api/files/<file_id>/hls')
@auth.require('files.read')
def start_hls(file_id):
    current = runtime()
    record = current.pointers.find(file_id)
    if not record:
        return jsonify({'error': 'file not found'}), 404
    playlist, status = capability('filey.movie').ensure(
        file_id, str(current.pointers.resolve_source(record)),
        audio_only=record['type'] == 'music'
    )
    return jsonify({'status': status, 'playlist': f'/api/hls/{file_id}/stream.m3u8'}), 202


@routes.get('/api/files/<file_id>/hls/status')
@auth.require('files.read')
def hls_status(file_id):
    current = runtime()
    record = current.pointers.find(file_id)
    if not record:
        return jsonify({'status': 'missing'}), 404
    return jsonify({
        'status': capability('filey.movie').status(
            file_id, str(current.pointers.resolve_source(record))
        )
    })


@routes.post('/api/files/<file_id>/hls/<action>')
@auth.require('maintenance.run')
def hls_control(file_id, action):
    status = capability('filey.movie').control(action, file_id)
    if status is None:
        return jsonify({'error': 'unknown HLS action'}), 404
    return jsonify({'status': status})


@routes.post('/api/hls/cancel')
@auth.require('maintenance.run')
def cancel_all_hls():
    stopped = capability('filey.movie').cancel_all()
    return jsonify({'success': True, 'stopped': stopped})


@routes.post('/api/hls/clear')
@auth.require('maintenance.run')
def clear_hls_cache():
    capability('filey.movie').clear_cache()
    return jsonify({'success': True, 'cleared': True})


@routes.get('/api/hls/<file_id>/stream.m3u8')
@auth.require('files.read')
def hls_stream(file_id):
    current = runtime()
    record = current.pointers.find(file_id)
    if not record or record['type'] not in {'movies', 'music'}:
        return jsonify({'error': 'streamable file not found'}), 404
    movie = capability('filey.movie')
    playlist, status = movie.ensure(
        file_id, str(current.pointers.resolve_source(record)),
        audio_only=record['type'] == 'music'
    )
    if status == 'missing':
        return jsonify({'error': 'source file missing'}), 404
    if not os.path.isfile(playlist):
        cache_dir = movie.cache_dir(file_id)
        if movie.wait_ready(cache_dir, timeout=3.0):
            playlist = os.path.join(cache_dir, 'stream.m3u8')
        else:
            return movie.placeholder()
    movie.touch(file_id)
    return send_file(playlist, mimetype='application/vnd.apple.mpegurl', max_age=0)


@routes.get('/api/hls_status/<file_id>')
@auth.require('files.read')
def hls_status_compat(file_id):
    return hls_status(file_id)


@routes.post('/api/hls/<file_id>/<action>')
@auth.require('maintenance.run')
def hls_action_compat(file_id, action):
    status = capability('filey.movie').control(action, file_id)
    if status is None:
        return jsonify({'error': 'unknown HLS action'}), 404
    return jsonify({'status': status})


def _serve_segment(file_id, segment):
    if not known_file_id(file_id):
        return jsonify({'error': 'file not found'}), 404
    movie = capability('filey.movie')
    cache_dir = movie.cache_dir(file_id)
    segment_path = os.path.join(cache_dir, segment)
    if not os.path.exists(segment_path):
        deadline = time.monotonic() + 3.0
        while not os.path.exists(segment_path) and time.monotonic() < deadline:
            time.sleep(0.2)
    if not os.path.exists(segment_path):
        return jsonify({'error': 'segment not ready yet'}), 404
    movie.touch(file_id)
    return send_from_directory(cache_dir, segment, mimetype='video/mp4')


@routes.get('/api/hls/<file_id>/<path:segment>')
@auth.require('files.read')
def hls_segment_compat(file_id, segment):
    return _serve_segment(file_id, segment)


@routes.get('/api/files/<file_id>/hls/stream.m3u8')
@auth.require('files.read')
def hls_playlist(file_id):
    return hls_stream(file_id)


@routes.get('/api/files/<file_id>/hls/<path:segment>')
@auth.require('files.read')
def hls_segment(file_id, segment):
    return _serve_segment(file_id, segment)
