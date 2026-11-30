# Filey backend guide

This guide describes the backend's structure, local development and operating
model. For request and response schemas, see the [API reference](API.md).
For installation, HTTPS, and service management, see the
[installation guide](INSTALL.md) and [split deployment guide](SPLIT_DEPLOYMENT.md).

## Architecture

The backend is a Flask application in [`server.py`](../server.py). Its
`create_app()` factory resolves storage, constructs domain services, registers
built-in capabilities and route adapters. Importing the module calls the factory
once for compatibility; `app.extensions['filey']` holds the active service
container. Route handlers in `backend/api/routes/` validate requests and dispatch
to capabilities or domain services under [`backend/`](../backend/); the frontend
talks to those routes under `/api`.

```text
Browser / API client
       |
       | session cookie, CSRF header for authenticated mutations
       v
server.py: Flask app, auth hooks, composition root
       |
       +-- backend/api/routes: HTTP adapters and capability dispatch
       +-- kernel adapters: auth policy, storage, pointers, cache, jobs
       +-- auth: accounts, permissions, sessions, audit
       +-- library: index, search, scans, uploads, cleanup
       +-- audio: metadata, covers, lyrics
       +-- photos: generated image views and thumbnails
       +-- video: ffmpeg / HLS conversion and cache
       |
       v
Storage root: config, accounts, pointer records, media and caches
```

In combined mode, Flask also serves the UI. With `FILEY_API_ONLY=1`, static
serving is disabled and `/` returns JSON service status. API-only mode requires
an explicit `FILEY_CORS_ORIGINS` list without wildcards. The local `-s` launcher
uses an API-only process plus a separate UI server and a same-origin proxy;
see [local testing](#local-development).

### Source map

| Component | Responsibility |
|---|---|
| [`server.py`](../server.py) | Flask app, service initialization, capability registration, route registration and mutation audit hook |
| [`backend/api/`](../backend/api/) | Route registry, current-app runtime lookup, shared request helpers and HTTP adapters |
| [`backend/kernel/`](../backend/kernel/) | `FileyRuntime` interfaces and thin adapters over current services |
| [`backend/capabilities/`](../backend/capabilities/) | Built-in capability manifests, registry and audio/photo/movie/cleanup implementations |
| [`backend/auth/`](../backend/auth/) | User store, password hashing, session cookies, CSRF, permissions, rate limiting and account CLI |
| [`backend/core/config.py`](../backend/core/config.py) | Storage settings, categories, validation and HLS settings |
| [`backend/core/paths.py`](../backend/core/paths.py) | Native media-directory discovery |
| [`backend/library/media.py`](../backend/library/media.py) | Library index, managed and linked files, scans and uploads |
| [`backend/media/service.py`](../backend/media/service.py) | MediaService hub skeleton and compatibility orchestration facade |
| [`backend/library/search.py`](../backend/library/search.py) | Search matching |
| [`backend/library/migrate.py`](../backend/library/migrate.py), [`cleanup.py`](../backend/library/cleanup.py) | Cache migration and cleanup of missing records and stale caches |
| [`backend/audio/`](../backend/audio/) | Music tags, embedded metadata, cover art, lyrics parsing and transcripts |
| [`backend/photos/`](../backend/photos/) | Photo views and thumbnails |
| [`backend/video/hls_project26.py`](../backend/video/hls_project26.py) | ffmpeg/ffprobe integration, HLS jobs, resource limits and cache |

`MediaService` is now constructed as an additive hub over `MediaLibrary`, audio,
photo, video/HLS, cache and cleanup services while preserving runtime aliases
and the API contract. It is exposed as `app.extensions['filey']['media_service']`
and `runtime().media_service`; route adapters still use the existing aliases.
The ownership rules, migration phases and validation gates are recorded in
[`Next_RESTRUCTURE.md`](Next_RESTRUCTURE.md#16-mediaservice-hub-proposal).

## Local development

From `Filey-01/`, create a virtual environment and install the requirements:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Install `ffmpeg` and `ffprobe` separately for media probing, thumbnails and
transcoding. The release installer installs the system `ffmpeg` package.

Use an **existing writable directory** for test storage, separate from your
real media. The server may choose another writable location if
`FILEY_STORAGE_DIR` is absent, nonexistent, or not writable; do not assume an
invalid path will fail startup.

```bash
mkdir -p /tmp/filey-dev-storage
export FILEY_STORAGE_DIR=/tmp/filey-dev-storage
.venv/bin/python -m backend.auth create-admin admin
FILEY_HOST=127.0.0.1 ./start.sh -aio
```

The account command prompts for a password and confirmation; use the same
storage directory for both commands. The combined app listens on port `9100`
by default. Check the public health endpoint from another terminal:

```bash
curl --fail http://127.0.0.1:9100/api/health
```

Use `./start.sh -s` to run a local UI and a real API in separate processes.
Its UI and API automatically select available ports in `9200–9299` on
`127.0.0.1`; override within that range with `FILEY_UI_PORT` and
`FILEY_API_PORT`. The launcher prints the chosen ports. It uses real storage and
accounts. `./start.sh -ui` instead starts a loopback-only, read-only mock
preview: it does **not** exercise the backend. `./start.sh` without an option
is equivalent to `-aio`. Stop foreground processes with Ctrl-C.

The launcher and Flask's built-in server are intended for local use; use the
deployment instructions for HTTPS and service setup. Do not expose a
development preview to a network.

## Storage and persistence

`server.py` resolves the storage root when `create_app()` runs. A writable existing
`FILEY_STORAGE_DIR` takes priority. Otherwise it searches configured and
writable candidate directories, then falls back to `backend-data/` under the
application directory. The precise search is in `resolve_storage_dir()`;
verify the active storage location rather than relying on a missing or
unwritable environment path.

The storage root includes:

```text
<storage>/
  .filey-config.json         platform name, library and HLS settings
  .filey-users.json          password hashes and session-signing secret
  .filey-audit.log           JSON-line audit records
  storage/                   default managed media location
  <category>/<uuid>.json     indexed file pointer records
  <category>/cache/          generated caches
  music/assets/<uuid>/       stored cover and lyrics assets
```

Built-in libraries are `movies`, `music`, `photos`, and `other`; users can add
custom categories. In **managed** mode Filey manages files in the chosen root.
In **linked** mode it indexes existing files in place; deleting a linked record
offers a choice about deleting the source. The pointer index and caches stay in
Filey's storage root. Linked and custom managed source directories can be
outside that root.

Back up the storage root **and every external media root**. Preserve
`.filey-users.json` securely: it contains password hashes and the session
signing secret. Restoring a different secret invalidates existing sessions.
Stop Filey before taking a consistent backup or restoring data. Do not run
multiple Filey processes against the same storage simultaneously: the
file-based stores and in-process locks are not a cross-process coordination
mechanism.

The installer checks an existing account database before first-admin setup and
refuses an invalid one. The underlying `JsonUserStore`, however, can initialize
an empty store if it cannot load its file. If account data appears damaged or
unreadable, stop the service and preserve a copy before investigating or
restoring a backup; don't rely on startup to repair it.

## Authentication and request handling

- The account store uses Werkzeug password hashes. Roles are `admin` and
  `client`; permission names and the endpoint mapping are defined in
  `ROUTE_PERMISSIONS` in [`backend/auth/__init__.py`](../backend/auth/__init__.py).
- Login sets a signed, HTTP-only session cookie and returns a CSRF token.
  Authenticated `POST`, `PUT`, `PATCH`, and `DELETE` requests require the
  `X-CSRF-Token` header except for login and initial setup.
- Protected routes use `@auth.require(...)`: they return `503` if there is no
  enabled admin, `401` without an authenticated user, and `403` for missing
  permissions. Login attempts are rate limited in memory per username/IP.
- Same-origin sessions use `SameSite=Lax`; cross-origin mode uses
  `SameSite=None` and normally requires secure cookies over HTTPS. CORS is not
  authentication: the server still checks sessions, CSRF and permissions.
- Successful authenticated mutations and selected authentication events are
  written to the audit log. Audit writes are best effort; the current
  implementation suppresses filesystem write errors, so the log is not a
  guaranteed record of every event.

The installers prompt for a first administrator if needed. The CLI shown above
is also available for manual development setup. The optional setup API uses
`FILEY_SETUP_TOKEN` or a storage-root `.filey-setup-token`, and is only usable
before an enabled administrator exists. See [API authentication](API.md#authentication)
for the client contract.

## Configuration

These settings are read from the process environment unless stated otherwise:

| Variable | Default | Purpose |
|---|---|---|
| `FILEY_STORAGE_DIR` | Auto-detected | Preferred existing writable storage root |
| `FILEY_HOST` / `FILEY_PORT` | `0.0.0.0` / `9100` | Built-in server bind address and port |
| `FILEY_API_ONLY` | Off | Disable static UI serving; require explicit CORS origins |
| `FILEY_CORS_ORIGINS` | Empty | Comma-separated allowed browser origins |
| `FILEY_CROSS_ORIGIN` | Off | Enable cross-origin cookie behavior |
| `FILEY_COOKIE_SECURE` | Auto | Override the cookie `Secure` flag |
| `FILEY_TRUST_PROXY` | Off | Trust forwarded host, protocol and client address from one proxy hop |
| `FILEY_SESSION_HOURS` | `12` | Permanent session lifetime |
| `FILEY_LOGIN_MAX_ATTEMPTS` / `FILEY_LOGIN_WINDOW_SECONDS` | `5` / `900` | In-memory login rate-limit threshold and window |
| `FILEY_SETUP_TOKEN` | Unset | Optional first-admin setup API token |

For HLS, `FS_GPU`, `FS_VAAPI_DEVICE`, `FS_QSV_DEVICE`,
`FS_DEFAULT_AUDIO`, `FS_AUDIO_CHANNELS`, `FS_HLS_IDLE_TIMEOUT`,
`FS_HLS_CACHE_MAX_AGE_DAYS`, and `FS_HLS_CACHE_MAX_GB` control runtime
behavior. Resource settings `FS_HLS_CONCURRENCY`, `FS_HLS_RLIMIT_MB`,
`FS_X264_THREADS`, `FS_X264_LOOKAHEAD`, and `FS_X264_PRESET` can be overridden
by the `hls` block in `.filey-config.json` through Settings. That block takes
precedence over the environment and is read when a conversion starts.

For a separately hosted browser UI, configure the exact UI origin, HTTPS and
a trusted reverse proxy as described in the
[split deployment guide](SPLIT_DEPLOYMENT.md#cross-origin-authentication).
Only enable proxy trust when direct backend access is restricted to that proxy.

## Media processing

Music metadata, covers and lyrics can come from embedded tags or user input;
user edits take precedence. Lyrics use `[text, speed, delay]` rows internally,
with import/export formats documented in the [audio API](API.md#audio-music-records).
Photos use generated WebP views/thumbnails. HLS conversion uses `ffmpeg`, with
VAAPI, QSV and CPU fallback when GPU support is enabled. Conversion output is
cached; maintenance endpoints can cancel jobs or clear caches.

## Testing and making changes

```bash
.venv/bin/python -m unittest tests.test_auth tests.test_audio tests.test_app_factory
.venv/bin/python -m unittest tests.test_installers tests.test_start_modes
node --test tests/test_guide_frontend.mjs tests/test_music_frontend.mjs
```

Backend tests use temporary storage and either call `create_app()` directly or
reload `server.py` after setting environment variables. For a new or changed
route:

1. Add request validation and the appropriate `@auth.require(...)` permission,
   or explicitly classify a public endpoint.
2. Update `ROUTE_PERMISSIONS` or `PUBLIC_ENDPOINTS` in the auth module, and
   cover the route, permissions and relevant failure paths in tests.
3. Update [API.md](API.md) for request/response and permission changes.
4. Run the focused tests; add audio, HLS or storage coverage as appropriate.

The local preview server is a mock, not a substitute for backend API tests.
