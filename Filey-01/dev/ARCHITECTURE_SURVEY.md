# Filey Architecture Survey

This document describes the code currently present in `Filey-01/`. It is
written for maintainers or agents considering significant architectural
changes. For exact endpoint schemas, use [API.md](API.md); for frontend
feature ownership, use [FRONTEND.md](FRONTEND.md); for installation and
runtime settings, use [INSTALL.md](INSTALL.md) and
[SPLIT_DEPLOYMENT.md](SPLIT_DEPLOYMENT.md).

## 1. System summary

Filey is a single-server media library application. The default deployment is
a Flask process that also serves a vanilla JavaScript browser application.
The same Flask code can run as an API-only service for a separately hosted
static UI.

The application is intentionally small in dependencies and infrastructure:

- Python/Flask for HTTP, sessions, authorization and media-domain operations.
- Vanilla JavaScript, HTML and CSS for the browser UI.
- JSON files for configuration, accounts, media pointers and audio assets.
- The local filesystem for media, thumbnails, photo views and HLS output.
- `ffmpeg` and `ffprobe` for media inspection and transcoding.
- Werkzeug password hashing and Flask signed cookies for authentication.

There is no database, ORM, message broker, worker process, container runtime,
frontend package manager or frontend build step in the core application.
There are no service interfaces or dependency-injection containers outside
the module globals constructed by `server.py`.

## 2. Runtime topology

```text
Browser / static UI client
  | HTTP with credentials
  v
Flask app (server.py)
  | before-request auth hook
  | route decorators and permission checks
  | domain service calls
  v
+-----------------------------+
| Auth | Library | Audio      |
| Photo | HLS | Cleanup      |
+-----------------------------+
  |
  v
Storage root and linked/managed media roots
```

### Combined deployment

In normal mode, `Flask(static_folder=None if API-only else FRONTEND_DIR)` serves
`frontend/index.html` and `frontend/static/` from the repository. `/` serves the application,
and `/api/...` routes expose domain operations.

### API-only deployment

When `FILEY_API_ONLY=1`, `/` returns JSON and static UI serving is disabled.
API-only startup requires an explicit `FILEY_CORS_ORIGINS` allow-list; wildcard
origins are rejected. The browser UI runs elsewhere and uses the configured API
base. Session cookies and CSRF continue to apply.

### Local split testing

`start.sh -s` starts an API process and a separate loopback static/UI process.
It does not create a mock browser implementation. `start.sh -ui` is a mock
preview only and does not exercise the real backend.

## 3. Main source boundaries

### `server.py`: composition root

`server.py` is the entry point and dependency-injection root. It owns application
construction, storage discovery, service construction, capability registration,
route registration and mutation auditing. `create_app()` stores the active
services and interfaces in `app.extensions['filey']`; module globals remain
compatibility aliases for reload-based tests and deployment helpers.

Its active service container includes:

| Object | Domain |
|---|---|
| `auth_store` | Accounts and session signing state |
| `media` | Categories, pointer index, uploads and file operations |
| `photos` | Photo WebP and thumbnail generation |
| `audio` | Music metadata, covers, lyrics and transcripts |
| `hls` | HLS conversion jobs and caches |
| `cleanup` | Missing index entries and stale cache cleanup |
| `runtime` | Current app-scoped `FileyRuntime` |
| `auth_policy`, `storage`, `pointers`, `cache`, `jobs` | Kernel interfaces bound to current implementations |
| `capabilities` | Built-in capability registry and dispatch |

HTTP route adapters now live in `backend/api/routes/`, with shared endpoint names
and response shapes. They resolve active services through
`backend.api.context.runtime()` instead of module globals. Capability manifests
describe built-in audio, photo, movie and cleanup dispatch without exposing
implementation paths or loading third-party code.

At import time `server.py` calls `create_app()` once. Storage selection,
configuration loading, service construction and cache migration occur inside
that factory before a request is handled. Tests can call `create_app()` directly
or reload `server` after setting `FILEY_STORAGE_DIR`, so architectural changes
must keep process startup isolated and reloadable.

### `backend/core`

- `config.py` owns built-in categories, custom category normalization,
  `.filey-config.json`, storage discovery defaults and HLS setting ranges.
- `paths.py` discovers native OS media directories for category suggestions.

Configuration is process-local after startup. Category changes call
`MediaLibrary.set_categories()` and may trigger a relayout preview and
confirmation when a managed root changes.

### `backend/library`

`media.py` is the primary media domain implementation.

- `MediaLibrary` holds the category registry and a short-lived in-memory
  record cache.
- The identity of a record is a UUID.
- The pointer record is
  `<storage_root>/<category>/<uuid>.json`.
- Managed media belongs under a category-owned storage root or the default
  `storage/uploads/` directory.
- Linked media remains at its source location and is represented by a source
  root plus a relative path.
- Search and filtering are implemented in memory over public record data.
- Pagination is local and currently uses the full index result.

Pointer mutation invalidates `_scanned`, forcing later reads to rebuild public
records. There is no database transaction boundary between pointer files,
external media, generated assets and caches. A successful operation can therefore
leave a partially updated state if a later filesystem step fails.

`search.py`, `migrate.py` and `cleanup.py` are supporting modules. Cleanup
removes missing media pointers and stale caches; migration moves legacy caches
without changing index identity.

### `backend/auth`

The auth module owns:

- The account store interface and JSON implementation.
- Werkzeug password hashing.
- Two roles: `admin` and `client`.
- Permission checks and a route-to-permission map.
- Login/logout sessions and CSRF validation.
- A dynamic session-signing interface backed by the account-store secret.
- In-memory login rate limiting.
- First-admin setup and account audit logging.

`ROUTE_PERMISSIONS` is the route authorization source of truth. Protected
handlers use `@auth.require(permission)`, and tests verify that route names,
decorators and permissions remain consistent.

The account store, audit log and pointer data are process-visible but not
cross-process transactional. Multiple Filey processes must not operate on the
same storage root concurrently.

### `backend/audio`

`AudioService` combines three metadata layers:

1. Embedded tags read from the media file.
2. User overrides stored in the pointer record.
3. Stored cover and lyrics assets under
   `music/assets/<uuid>/`.

The effective public value gives user overrides precedence over embedded
metadata. Lyrics use a canonical row model of `[text, speed, delay]`; LRC,
plain text and JSON imports are normalized into that model.

The transcript endpoint can export JSON, LRC or text. Browser parsing and
backend parsing must remain compatible if the lyrics format changes.

### `backend/photos`

`PhotoService` creates WebP full views and thumbnails. The cache location is
category-specific and pointer-UUID-specific:

```text
<storage>/<category>/cache/<uuid>/{full,thumb}.webp
```

Generated files are derived data. They may be removed and recreated.

### `backend/video`

`hls_project26.py` is the highest-concurrency subsystem. `HlsManager` controls
background conversion threads, ffmpeg and ffprobe commands, pause/resume,
cancel, cache cleanup, resource limits and HLS playlist generation.

It maintains runtime state in memory and derives persistent caches on disk.
Conversion workers are not portable jobs; they are threads in the Flask
process. Restarting the process requires cache and marker recovery.

## 4. Persistence model

The storage root is the system of record for configuration and application
identity, but actual media may live elsewhere.

```text
<storage_root>/
  .filey-config.json
  .filey-users.json
  .filey-audit.log
  storage/uploads/
  <category>/<uuid>.json
  <category>/cache/<uuid>/
  music/assets/<uuid>/
```

### Configuration

`.filey-config.json` stores the platform name, category registry, storage
settings and HLS overrides. Environment variables supply process-level
defaults and deployment-specific behavior.

Changing `FILEY_STORAGE_DIR` is a storage migration/restart concern, not a
runtime setting change. The process chooses a storage root at import time.

### Pointer records

A pointer record contains enough information to resolve a media source and
effective metadata. Important fields include category/type, root, mode,
relative path, source root, filename, tags, embedded metadata, user overrides,
assets and duration.

Pointer JSON files are the index. Reading them is effectively a full index
scan. A large library can make startup, listing, filtering and search more
expensive than a database-backed design.

### External media roots

There are two categories of source location:

- **Managed:** Filey can create, move or delete source files in a chosen root.
- **Linked:** Filey indexes existing files in place and does not move them.

Managed relayouts can move files. Linked relayouts preserve source locations
and update source-root/path information. Deleting a linked record is separate
from deleting its source file.

Backups must include both the storage root and all external managed/linked
roots. The account secret in `.filey-users.json` is also a security-sensitive
session-signing key.

## 5. Request and authentication flow

The browser obtains a session through `/api/auth/login` or first-admin setup.
The session is an HTTP-only signed cookie. Mutating methods require an
`X-CSRF-Token` header, except login/setup endpoints.

Before request handling:

1. Flask resolves the session and current user.
2. Setup state can return `503` when no enabled administrator exists.
3. CSRF is checked for mutating methods.
4. Route decorators enforce permissions.

CSRF and CORS are distinct controls: CORS limits browser origin behavior,
while server-side session and CSRF checks enforce identity and request
validity.

Rate limiting is maintained in memory per username/IP. It is not distributed
and resets with process restart.

Successful mutations receive an audit entry after the response. Audit writes
are best effort and should not be treated as an immutable security log.

## 6. Frontend architecture

The browser is a no-build application.

- `frontend/index.html` explicitly declares all vendor, CSS and classic-script assets.
- `frontend/static/js/config.js` defines API base behavior, auth state and `apiFetch()`.
- `frontend/static/js/app.js` owns application state, navigation, galleries, uploads,
  settings and auth boot.
- `frontend/static/js/components/*.js` are classic-scope component classes/globals.
- `frontend/static/js/music/*.js` are ES modules for the specialized music player.
- `frontend/static/js/music/bridge.js` intercepts generic media opening for music records.
- HLS.js and Remix Icon are vendored rather than package-managed.

There is no component framework, virtual DOM, state store or module bundler.
Cross-component communication is primarily through globals and mutable
application objects. Ordering in `frontend/index.html` is a runtime dependency.

The main orchestration flow is:

```text
app.js auth boot
  -> load settings/categories
  -> load /api/files
  -> gallery/card rendering
  -> generic MediaPlayer or FileyMusicPlayer
```

Music uses the generic API for queue and metadata, direct `/stream` for
playback, and `/lyrics`, `/cover` and `/lyrics/transcript` for specialized
features. HLS is the fallback for videos and is controlled by `hls_project26.py`.

## 7. Deployment and process model

The repository supports three launch shapes:

- Combined Flask plus static UI.
- API-only Flask plus external static UI.
- Local UI/API split for development testing.

The deployment scripts build separate combined, UI and backend release
packages. Combined and split deployments must not point at the same storage
root concurrently.

The WSGI server is a process host for:

- HTTP request handling.
- HLS background conversion threads.
- Cache sweeper/cleanup threads.
- In-memory login rate-limit state.
- In-memory media caches.

A major refactor must explicitly decide whether these concerns remain
in-process or move to durable jobs and shared infrastructure.

## 8. Test and verification model

Python tests use isolated temporary storage and reload `server.py` to cover
module-global service construction and auth state.

Primary suites cover:

- Roles, permissions, login, CSRF, setup, cookies and route coverage.
- Audio parsing, embedded metadata, lyrics and transcripts.
- Linked files, category relayout and search/filter behavior.
- Installer and launch-mode behavior.
- Frontend music and guide/runtime behavior using Node.

Route changes require synchronized updates across:

1. `server.py`.
2. `ROUTE_PERMISSIONS` or public endpoint sets.
3. `tests/test_auth.py`.
4. `dev/API.md`.
5. Browser callers and error handling.

The local UI mock is useful for layout preview, but it is not a substitute
for auth and API integration tests.

## 9. Architectural constraints and invariants

Any significant change should preserve or explicitly migrate these invariants:

1. **Pointer identity is UUID-based.**
   Public file IDs and pointer filenames must continue to represent the same
   record across a refactor.

2. **Pointer JSON is the media index.**
   Source paths cannot be derived reliably from a database-free assumption;
   source-root/category/root/path resolution is current behavior.

3. **Managed and linked files differ.**
   Managed relayout may move data. Linked relayout and deletion must preserve
   source ownership semantics.

4. **User metadata overrides embedded metadata.**
   Covers and lyrics also have explicit source state, which must remain
   distinguishable from derived or embedded values.

5. **Auth must remain route-derived.**
   A protected route must have an endpoint permission entry, and public routes
   must remain explicitly classified.

6. **Mutations invalidate the media cache.**
   Replacing `MediaLibrary` with a repository/database layer requires the same
   consistency guarantees at the public API boundary.

7. **The storage root can contain external references.**
   A refactor must not assume every source file is beneath the storage root.

8. **Generated caches are disposable.**
   Photo and HLS caches must never become the only copy of source media or
   business identity.

9. **HLS state is resumable disk state plus live process state.**
   Cache recovery and thread lifecycle cannot be replaced independently.

10. **Frontend script order is an API.**
    Classic globals depend on load order; ES modules should not be introduced
    outside the existing bridge pattern without a bundling/module migration.

## 10. Known coupling and modernization risks

The largest architectural risks are:

- **Compatibility globals in `server.py`:** composition, auth and cache migration
  are explicit, but module aliases remain for reload-based tests and installers.
- **Full pointer-file scans:** listing and search scale with filesystem and
  JSON-record count.
- **Import-time startup:** importing `server` still creates the default app once,
  so startup must stay side-effect-safe.
- **File-based coordination:** concurrent process safety is absent and backup
  consistency requires stopping or otherwise coordinating writers.
- **Local thread jobs:** HLS conversion, cancellation and recovery depend on
  process lifetime and in-memory state.
- **Best-effort audit:** audit failure does not block a successful mutation,
  so the log cannot prove a complete history.
- **Broad API compatibility:** current clients and split releases depend on
  route names, public record fields and response shapes.
- **No formal migration framework:** configuration and pointer formats evolve
  through tolerant readers and startup migration helpers.

## 11. Recommended decomposition for future work

A significant refactor should proceed incrementally rather than replacing every
layer at once:

1. Extract application factories and move import-time globals behind explicit
   initialization. **Completed in Phase 1.**
2. Split `server.py` route modules or blueprints while preserving endpoint names.
   **Completed in Phase 2.**
3. Introduce repository/service interfaces around pointer reads and writes.
   **Completed in Phase 3/6 with thin adapters.**
4. Add a schema and migration mechanism for pointer/configuration JSON.
5. Separate jobs from domain operations for HLS and cleanup.
   **Job lifecycle interface completed in Phase 7; HLS remains in-process.**
6. Define explicit source-of-truth and consistency boundaries for managed,
   linked and external media.
7. Preserve the REST contract before changing browser state or components.
8. Add integration coverage around shutdown/restart, partial writes and backup
   restoration.
9. Only then evaluate a database, queue, object storage or distributed worker
   architecture.

The next decomposition is a `MediaService` hub: `MediaLibrary` keeps
pointer/index and file-management duties, while audio, image, video/HLS, cache
and cleanup engines become hub-managed subservices. The additive hub skeleton is
now constructed in `server.py:create_app()` and exposed through
`runtime().media_service`; route adapters still use existing aliases. The
ownership rules, compatibility invariants and remaining phase gates are
documented in
[`Next_RESTRUCTURE.md`](Next_RESTRUCTURE.md#16-mediaservice-hub-proposal).

The safest migration preserves UUID identity, pointer compatibility and route
names until data and HTTP clients can be migrated independently. A
ground-up rewrite without compatibility periods would break the existing
pointer index, external roots, HLS caches and browser module contracts.
