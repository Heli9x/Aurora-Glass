import secrets
from pathlib import Path

from flask import jsonify, request, session

from backend import auth
from backend.api.context import runtime
from backend.api.registry import routes


@routes.post('/api/auth/login')
def auth_login():
    current = runtime()
    store = auth.get_store()
    if not store.has_admin():
        return jsonify({'error': 'setup required', 'setup_required': True}), 503
    payload = request.get_json(silent=True) or {}
    username = str(payload.get('username') or '').strip()
    password = str(payload.get('password') or '')
    ip = request.remote_addr or ''
    key = (username.lower(), ip)
    limiter = current.app.extensions['filey_auth']['limiter']
    allowed, retry_after = limiter.check(key)
    if not allowed:
        auth.audit(current.storage_dir, 'login.locked', username, ip=ip,
                   retry_after=retry_after)
        response = jsonify({'error': 'too many attempts', 'retry_after': retry_after})
        response.status_code = 429
        response.headers['Retry-After'] = str(retry_after)
        return response
    user = store.verify_password(username, password)
    if not user:
        locked, retry_after = limiter.fail(key)
        auth.audit(current.storage_dir, 'login.failed', username, ip=ip)
        if locked:
            response = jsonify({'error': 'too many attempts', 'retry_after': retry_after})
            response.status_code = 429
            response.headers['Retry-After'] = str(retry_after)
            return response
        return jsonify({'error': 'Invalid username or password'}), 401
    limiter.reset(key)
    session.clear()
    session['user_id'] = user['id']
    session['csrf_token'] = secrets.token_urlsafe(32)
    session.permanent = True
    auth.audit(current.storage_dir, 'login.success', user['username'], ip=ip)
    return jsonify({'user': auth.public_user(user),
                    'csrf_token': session['csrf_token']})


@routes.post('/api/auth/logout')
def auth_logout():
    current = runtime()
    user = auth.current_user()
    session.clear()
    if user:
        auth.audit(current.storage_dir, 'logout', user['username'])
    return jsonify({'success': True})


@routes.get('/api/auth/me')
def auth_me():
    current = runtime()
    store = auth.get_store()
    user = auth.current_user()
    if not user:
        if session.get('user_id'):
            session.clear()
        return jsonify({
            'error': 'authentication required',
            'setup_required': not store.has_admin(),
        }), 401
    if not session.get('csrf_token'):
        session['csrf_token'] = secrets.token_urlsafe(32)
    return jsonify({
        'user': auth.public_user(user),
        'csrf_token': session['csrf_token'],
        'setup_required': False,
    })


@routes.post('/api/auth/setup')
def auth_setup():
    current = runtime()
    store = auth.get_store()
    if store.has_admin():
        return jsonify({'error': 'setup already complete'}), 409
    payload = request.get_json(silent=True) or {}
    token = str(payload.get('token') or '')
    if not auth.setup_token_valid(token):
        auth.audit(current.storage_dir, 'setup.failed', str(payload.get('username') or ''),
                   reason='invalid token')
        return jsonify({'error': 'invalid setup token'}), 403
    try:
        user = store.create(
            payload.get('username'), payload.get('password'), role='admin'
        )
    except auth.AuthError as error:
        return jsonify({'error': error.message}), error.status
    auth.audit(current.storage_dir, 'user.create', user['username'], role='admin',
               source='setup', target=user['username'])
    try:
        (current.storage_dir / auth.SETUP_TOKEN_FILENAME).unlink(missing_ok=True)
    except OSError:
        pass
    return jsonify({'user': user}), 201
