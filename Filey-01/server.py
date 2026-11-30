import os
from pathlib import Path

from flask import Flask, request
from flask_cors import CORS

from backend import auth
from backend.api import helpers
from backend.api.registry import routes as api_routes
from backend.api.routes import (
    audio as _audio_routes,
    auth as _auth_routes,
    files as _files_routes,
    hls as _hls_routes,
    libraries as _libraries_routes,
    settings as _settings_routes,
    system as _system_routes,
    users as _users_routes,
)
from backend.audio.service import AudioService
from backend.capabilities.builtins import register_builtins
from backend.capabilities.registry import CapabilityRegistry
from backend.core import config as app_config
from backend.kernel.adapters import (
    AuthPolicyAdapter,
    CacheServiceAdapter,
    HlsJobRuntimeAdapter,
    PointerRepositoryAdapter,
    StorageServiceAdapter,
)
from backend.kernel.services import FileyRuntime
from backend.library.cleanup import CleanupService
from backend.library.media import MediaLibrary
from backend.library.migrate import migrate_caches
from backend.media import MediaService
from backend.photos.service import PhotoService
from backend.video.hls_project26 import HlsManager


BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR / 'frontend'
API_ONLY = os.environ.get('FILEY_API_ONLY', '').strip().lower() in {'1', 'true', 'yes', 'on'}
fallback_storage = BASE_DIR / 'backend-data'

preferred_storage = os.environ.get('FILEY_STORAGE_DIR', '')

UUID_PATTERN = helpers.UUID_PATTERN
known_file_id = helpers.known_file_id
categories_payload = helpers.categories_payload
categories_for_config = helpers.categories_for_config
category_relayout_preview = helpers.category_relayout_preview
hls_settings_payload = helpers.hls_settings_payload


def resolve_storage_dir():
    if preferred_storage:
        preferred = Path(preferred_storage).expanduser()
        if preferred.is_dir() and os.access(preferred, os.W_OK):
            return preferred
    heads = [app_config.default_storage_dir()]
    if preferred_storage:
        heads.append(Path(preferred_storage).expanduser())
    for raw in [
        '/run/media',
        '/mnt/data',
        '/mnt',
        '/media',
    ]:
        heads.append(Path(raw))
    for head in heads:
        if (head.is_dir() and os.access(head, os.W_OK)
                and app_config.config_path(head).is_file()):
            return head
    for head in heads:
        if head.is_dir() and os.access(head, os.W_OK):
            return head
    return fallback_storage


STORAGE_DIR = resolve_storage_dir()
CONFIG = app_config.load_config(STORAGE_DIR)
PLATFORM_NAME = CONFIG.get('platform_name') or app_config.DEFAULT_NAME

ROUTES = api_routes.routes


def route(rule, **options):
    return api_routes.route(rule, **options)


def get(rule, **options):
    return api_routes.get(rule, **options)


def post(rule, **options):
    return api_routes.post(rule, **options)


def put(rule, **options):
    return api_routes.put(rule, **options)


def patch(rule, **options):
    return api_routes.patch(rule, **options)


def delete(rule, **options):
    return api_routes.delete(rule, **options)


def register_routes(flask_app):
    api_routes.register(flask_app)


def configure_cors(flask_app, api_only=False, env=None):
    env = os.environ if env is None else env
    origins = [
        origin.strip()
        for origin in env.get('FILEY_CORS_ORIGINS', '').split(',')
        if origin.strip()
    ]
    if api_only and (not origins or any('*' in origin for origin in origins)):
        raise RuntimeError(
            'FILEY_API_ONLY requires explicit origins in FILEY_CORS_ORIGINS'
        )
    if origins:
        CORS(flask_app, origins=origins, supports_credentials=True)


def create_app(storage_dir=None, config=None, env=None):
    global app, STORAGE_DIR, CONFIG, PLATFORM_NAME, API_ONLY, preferred_storage
    global auth_store, media, media_service, photos, audio, audio_state, hls, cleanup

    env = os.environ if env is None else env
    preferred_storage = str(storage_dir or env.get('FILEY_STORAGE_DIR', '') or '')
    STORAGE_DIR = resolve_storage_dir()
    CONFIG = config if config is not None else app_config.load_config(STORAGE_DIR)
    PLATFORM_NAME = CONFIG.get('platform_name') or app_config.DEFAULT_NAME
    API_ONLY = str(env.get('FILEY_API_ONLY', '')).strip().lower() in {'1', 'true', 'yes', 'on'}
    storage_root = Path(STORAGE_DIR)

    flask_app = Flask(
        __name__,
        static_folder=None if API_ONLY else str(FRONTEND_DIR),
        static_url_path='',
    )
    if str(env.get('FILEY_TRUST_PROXY', '')).strip().lower() in {'1', 'true', 'yes', 'on'}:
        from werkzeug.middleware.proxy_fix import ProxyFix
        flask_app.wsgi_app = ProxyFix(flask_app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    configure_cors(flask_app, api_only=API_ONLY, env=env)
    auth_store = auth.init_app(flask_app, storage_root)

    library = MediaLibrary(storage_root, categories=app_config.effective_categories(CONFIG))
    try:
        migrate_caches(library)
    except Exception as error:
        print(f'Filey cache migration skipped: {error}', flush=True)
    media = library
    photos = PhotoService(library)
    audio = AudioService(library)
    audio_state = {'synced': False}

    def hls_cache_dir(file_id):
        record = library.find(file_id)
        category = record['type'] if record else app_config.DEFAULT_CATEGORY
        return str(library.category_cache_dir(category) / file_id)

    def hls_cache_parents():
        return [str(library.category_cache_dir(category_id))
                for category_id in library.category_ids()
                if category_id != 'photos']

    hls = HlsManager(hls_cache_dir, config_root=str(library.storage_root),
                     cache_parents=hls_cache_parents)
    cleanup = CleanupService(library, photos, hls)

    auth_policy = AuthPolicyAdapter(auth_store, storage_root)
    storage_service = StorageServiceAdapter(storage_root, preferred_storage)
    pointer_repository = PointerRepositoryAdapter(library)
    cache_service = CacheServiceAdapter(library, hls)
    job_runtime = HlsJobRuntimeAdapter(hls)
    media_service = MediaService(
        library, audio, photos, job_runtime, cache_service, cleanup
    )
    runtime = FileyRuntime(
        app=flask_app,
        storage_dir=storage_root,
        config=CONFIG,
        platform_name=PLATFORM_NAME,
        preferred_storage=preferred_storage,
        api_only=API_ONLY,
        frontend_dir=FRONTEND_DIR,
        auth_store=auth_store,
        auth=auth_policy,
        storage=storage_service,
        media=library,
        media_service=media_service,
        pointers=pointer_repository,
        photos=photos,
        audio=audio,
        audio_state=audio_state,
        cache=cache_service,
        hls=hls,
        jobs=job_runtime,
        cleanup=cleanup,
        capabilities=None,
    )
    capabilities = CapabilityRegistry()
    register_builtins(capabilities, runtime)
    runtime.capabilities = capabilities

    flask_app.extensions['filey'] = {
        'app': flask_app,
        'storage_dir': str(storage_root),
        'config': CONFIG,
        'platform_name': PLATFORM_NAME,
        'preferred_storage': preferred_storage,
        'api_only': API_ONLY,
        'frontend_dir': str(FRONTEND_DIR),
        'auth': auth_store,
        'media': library,
        'media_service': media_service,
        'photos': photos,
        'audio': audio,
        'audio_state': audio_state,
        'hls': hls,
        'cleanup': cleanup,
        'runtime': runtime,
        'auth_policy': auth_policy,
        'storage': storage_service,
        'pointers': pointer_repository,
        'cache': cache_service,
        'jobs': job_runtime,
        'capabilities': capabilities,
    }

    @flask_app.after_request
    def audit_mutations(response):
        if (request.method in auth.MUTATING_METHODS
                and request.endpoint
                and request.endpoint not in auth.PUBLIC_ENDPOINTS
                and response.status_code < 400):
            user = auth_policy.current_user()
            if user:
                auth_policy.audit(request.endpoint, user.get('username'),
                                  method=request.method, path=request.path,
                                  status=response.status_code)
        return response

    register_routes(flask_app)
    app = flask_app

    if not auth_store.has_admin():
        print('Filey: no admin account exists yet. Create one with: '
              'python3 -m backend.auth create-admin <username>', flush=True)

    return flask_app


def shutdown_app(flask_app=None):
    flask_app = flask_app or globals().get('app')
    if flask_app is None:
        return
    services = flask_app.extensions.get('filey')
    if not services:
        return
    jobs = services.get('jobs')
    if jobs is not None:
        jobs.shutdown()
        return
    services['hls'].shutdown()


app = create_app()


if __name__ == '__main__':
    port = int(os.environ.get('FILEY_PORT', '9100'))
    host = os.environ.get('FILEY_HOST', '0.0.0.0')
    app.run(host=host, port=port, debug=False)
