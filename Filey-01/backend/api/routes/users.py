from flask import jsonify, request

from backend import auth
from backend.api.registry import routes


@routes.get('/api/users')
@auth.require('users.manage')
def users_get():
    users = sorted(
        (auth.public_user(user) for user in auth.get_store().list()),
        key=lambda user: (user.get('username') or '').lower(),
    )
    return jsonify({'users': users})


@routes.post('/api/users')
@auth.require('users.manage')
def users_post():
    payload = request.get_json(silent=True) or {}
    try:
        user = auth.get_store().create(
            payload.get('username'), payload.get('password'),
            role=payload.get('role') or 'client',
            disabled=bool(payload.get('disabled')),
        )
    except auth.AuthError as error:
        return jsonify({'error': error.message}), error.status
    return jsonify({'user': user}), 201


@routes.patch('/api/users/<user_id>')
@auth.require('users.manage')
def users_patch(user_id):
    store = auth.get_store()
    target = store.get(user_id)
    if not target:
        return jsonify({'error': 'user not found'}), 404
    payload = request.get_json(silent=True) or {}
    current = auth.current_user()
    is_self = current and str(current.get('id')) == str(user_id)
    disable = 'disabled' in payload and bool(payload.get('disabled'))
    new_role = payload.get('role')
    demote = (new_role is not None and target.get('role') == 'admin'
              and new_role != 'admin')
    if target.get('role') == 'admin' and not target.get('disabled') and (disable or demote):
        if auth.enabled_admin_count(store) <= 1:
            return jsonify({'error': 'cannot remove the last enabled admin'}), 400
    if is_self and disable:
        return jsonify({'error': 'cannot disable your own account'}), 400
    fields = {}
    if 'role' in payload:
        fields['role'] = payload.get('role')
    if 'password' in payload and payload.get('password') is not None:
        fields['password'] = payload.get('password')
    if 'disabled' in payload:
        fields['disabled'] = bool(payload.get('disabled'))
    if not fields:
        return jsonify({'error': 'no supported fields to update'}), 400
    try:
        user = store.update(user_id, **fields)
    except auth.AuthError as error:
        return jsonify({'error': error.message}), error.status
    return jsonify({'user': user})


@routes.delete('/api/users/<user_id>')
@auth.require('users.manage')
def users_delete(user_id):
    store = auth.get_store()
    target = store.get(user_id)
    if not target:
        return jsonify({'error': 'user not found'}), 404
    current = auth.current_user()
    if current and str(current.get('id')) == str(user_id):
        return jsonify({'error': 'cannot delete your own account'}), 400
    if target.get('role') == 'admin' and not target.get('disabled'):
        if auth.enabled_admin_count(store) <= 1:
            return jsonify({'error': 'cannot delete the last enabled admin'}), 400
    store.delete(user_id)
    return jsonify({'success': True})
