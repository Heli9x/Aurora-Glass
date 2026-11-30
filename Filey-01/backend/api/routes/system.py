from flask import jsonify, send_from_directory

from backend.api.context import runtime
from backend.api.registry import routes


API_VERSION = '1.1'


@routes.get('/')
def index():
    current = runtime()
    if current.api_only:
        return jsonify({'status': 'ok', 'service': 'Filey API'})
    index_path = current.frontend_dir / 'index.html'
    if index_path.exists():
        return send_from_directory(current.frontend_dir, 'index.html')
    return jsonify({'status': 'ok', 'service': 'Filey'}), 200


@routes.get('/api/health')
def health():
    current = runtime()
    return jsonify({
        'status': 'ok',
        'service': current.platform_name,
        'platform_name': current.platform_name,
        'api_version': API_VERSION,
    })


@routes.get('/api/discovery')
def discovery():
    current = runtime()
    return jsonify({
        'name': current.platform_name,
        'service': current.platform_name,
        'platform_name': current.platform_name,
        'api_version': API_VERSION,
        'root': '/',
        'files_path': '/api/files',
        'capabilities': current.capabilities.discovery(),
    })
