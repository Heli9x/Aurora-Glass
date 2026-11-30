# Filey Agent Map

Read this first when working in `Filey-01`. It maps the architecture and points
to the file that owns each behavior. Paths below are relative to `Filey-01/`
unless noted.

The default app is a **single Flask + vanilla-JS application**. Separate static
UI and API-only releases are also available; see `dev/SPLIT_DEPLOYMENT.md`.

## 1. Thirty-second overview

- `server.py` is the entry point, Flask app factory, and composition root.
  `create_app()` constructs services and capability registry; module globals remain
  compatibility aliases. HTTP routes live in `backend/api/routes/`.
- `frontend/index.html` loads the UI and every CSS/JS file explicitly. There is no
  bundler, package manager, or build step for the frontend.
- `frontend/static/js/app.js` is the browser-side orchestrator. It owns page state,
  gallery/file rendering, uploads, settings, navigation, and auth boot.
- `frontend/static/js/config.runtime.js` supplies the API URL; `frontend/static/js/config.js`
  defines `API_BASE`, `authState`, `apiFetch()`, and session/CSRF behavior as
  classic global functions.
- `frontend/static/js/music/` is an ES-module subsystem for the full music player.
  `frontend/static/js/music/bridge.js` replaces the generic `MediaPlayer.open()` for
  music records.
- `backend/` contains the domain services. `server.py` calls them; domain
  services do not know about Flask routes.
- Media is indexed with a **UUID pointer JSON file**, not by storing paths in a
  database. The pointer resolves to the real file under a managed or linked
  library root.
- `dev/API.md` is the human API reference. `backend/auth/__init__.py`
  `ROUTE_PERMISSIONS` is the route-permission source of truth.
- `tests/` is the regression suite. Adding a protected route without updating
  `ROUTE_PERMISSIONS` fails `tests/test_auth.py`.

## 2. Runtime shape

```text
Browser
  frontend/index.html
    -> config.js          API_BASE, apiFetch, authState, isAdmin
    -> capabilities.js   UI capability registration and dispatch
    -> app.js             page state, navbar, gallery, upload, settings, auth boot
    -> music/bridge.js    installs FileyMusicPlayer and audio UI capability
         | fetch() with session cookie + X-CSRF-Token
         v
server.py (Flask)
  auth.before_request     session, CSRF, setup-required checks
  @auth.require(...)      endpoint permission enforcement
  backend/api/routes/*    HTTP request/response adapters
  capability dispatch     filey.audio/photo/movie/cleanup operations
         |
         +--> MediaLibrary     pointer index, uploads, scans, categories, search
         +--> AudioService     music tags, covers, lyrics, transcripts
         +--> PhotoService     WebP full images and thumbnails
         +--> HlsManager       ffmpeg conversion jobs, playlists, segments
         +--> CleanupService   missing records and stale caches
         |
         v
STORAGE_DIR on disk
  .filey-config.json, .filey-users.json, .filey-audit.log
  <category>/<uuid>.json          pointer records
  <category>/cache/<uuid>/        generated photo/HLS caches
  music/assets/<uuid>/            cover.* and lyrics.json
  storage/                        default managed upload location
```

The server constructs all services in `server.py:create_app()` at import time
(`app = create_app()`); `app.extensions['filey']` holds the active service
container:

| Global | Constructed from | Purpose |
|---|---|---|
| `STORAGE_DIR` | `resolve_storage_dir()` | Active storage root |
| `CONFIG`, `PLATFORM_NAME` | `backend/core/config.py` | Branding and active settings |
| `auth_store` | `auth.init_app()` | User store, sessions, CSRF, audit |
| `media` | `MediaLibrary` | File index and category registry |
| `media_service` | `backend.media.MediaService` | Hub skeleton over library/audio/photo/video/cache/cleanup |
| `photos` | `PhotoService` | WebP and thumbnail generation |
| `audio` | `AudioService` | Music metadata, cover, lyrics, transcript |
| `hls` | `HlsManager` | On-demand ffmpeg/HLS jobs and caches |
| `cleanup` | `CleanupService` | Index/cache cleanup |
| `runtime` | `backend.kernel.FileyRuntime` | Active app-scoped service container |
| `auth_policy`, `storage`, `pointers`, `cache`, `jobs` | `backend.kernel.adapters` | Service interfaces bound to current implementations |
| `capabilities` | `backend.capabilities.CapabilityRegistry` | Built-in capability manifests and dispatch |

Routes resolve services through `backend.api.context.runtime()`, so shared route
modules use the current Flask app rather than module globals. Tests set
`FILEY_STORAGE_DIR` and call `importlib.reload(server)` (`tests/test_auth.py:load_app`).
Keep startup free of side effects that cannot survive a reload.

## 3. Repository map

```text
Filey-01/
  server.py                  Flask app, service globals, routes, __main__
  frontend/
    index.html               UI shell and explicit CSS/JS load order
    static/                  Browser JS, CSS and vendored assets
  requirements.txt           Flask, flask-cors, Werkzeug, mutagen
  start.sh / stop.sh         Local/production process helpers
  deploy/combined/           Combined install, update and release scripts
  deploy/ui/                 Static UI install, update and release scripts
  deploy/backend/            API-only backend install, update and release scripts
  FEATURE_QA_ISSUES.md       Older QA issue log
  backend/
    api/registry.py          Shared Flask route registry
    api/context.py           Current-app runtime lookup for route modules
    api/routes/*             HTTP adapters: system, auth, users, settings, libraries, files, audio, hls
    capabilities/registry.py Built-in capability manifests and dispatch
    capabilities/builtins.py Audio/photo/movie/cleanup capability implementations
    kernel/services.py       FileyRuntime and service interfaces
    kernel/adapters.py       Thin adapters over current implementations
    core/config.py           Categories, config file, storage/HLS validation
    core/paths.py            OS-native media folder discovery
    library/media.py         MediaLibrary: pointer index and category logic
    library/search.py        Search term parsing/matching
    library/migrate.py       Legacy cache migration
    library/cleanup.py       Missing records and stale cache cleanup
    media/service.py         MediaService hub skeleton and orchestration facade
    auth/__init__.py         Users, sessions, CSRF, audit, permissions, CLI
    audio/service.py         AudioService and embedded metadata
    audio/lyrics.py          Lyrics row parsing and rendering
    photos/service.py        WebP full/thumbnail generation
    video/hls_project26.py   ffmpeg commands and HlsManager background jobs
  tests/
    test_auth.py             Auth, permissions, route coverage, split CORS behavior
    test_audio.py            Lyrics/parser, embedded tags, transcript, audio API
    test_app_factory.py      Factory-created app compatibility, route registration, HLS callbacks/shutdown, pointer shape
    test_capabilities.py     Capability registry, builtins, discovery payload
    test_media_service.py    Hub wiring, compatibility aliases and delegation order
    test_music_frontend.mjs  Browser parser, runtime API configuration, capability client
  dev/
    API.md                   API reference
    FRONTEND.md              Exhaustive UI feature-to-API reference
    INSTALL.md               Installation and runtime settings
    UPDATE_v3.2.1.md         Current audio/media-dock update notes
    UPDATE_v3.2.2.md         Bug fixes, transcript update, split deployment
    SPLIT_DEPLOYMENT.md      Separate UI/API install, update and migration
  release/                   Generated release zip and release docs
  backend-data/              Local fallback storage; do not treat as source
  .venv/                     Local virtualenv; do not edit
```

The sibling `../MusicPlayer-01/` is not part of the current Filey app. The
integrated player lives in `frontend/static/js/music/`.

## 4. Backend ownership map

### `server.py`

Owns:

- App creation, static serving, optional CORS/proxy setup.
- Storage discovery and construction of `auth_store`, `media`, `photos`,
  `audio`, `hls`, `cleanup`.
- Service container, capability registration and route registration.
- Compatibility aliases for helpers such as `categories_payload()`,
  `categories_for_config()`, `category_relayout_preview()` and
  `hls_settings_payload()`.
- Mutation audit hook: `audit_mutations()` after each successful mutating
  request.
- `shutdown_app()` for application-level service shutdown.
- `__main__` development/production server start (`FILEY_PORT`, `FILEY_HOST`).

Route groups, in source order:

| Area | Module | Notes |
|---|---|---|
| UI / health / discovery | `api/routes/system.py` | Public; discovery includes capability metadata |
| Auth | `api/routes/auth.py` | Login/logout/me/setup |
| Users | `api/routes/users.py` | `users.manage` |
| Settings | `api/routes/settings.py` | Admin settings; clients get trimmed read |
| Categories | `api/routes/libraries.py` | Create/delete/scan libraries |
| Audio indexing | `api/routes/libraries.py` | Facets and rescan |
| Stats/files/search | `api/routes/files.py` | Listing + metadata |
| Upload/maintenance | `api/routes/files.py` | Multipart upload; cleanup; cache migration |
| File content | `api/routes/files.py` | Range/static responses |
| File editing | `api/routes/files.py` | Rename, move category, delete |
| Music assets | `api/routes/audio.py` | Cover, lyrics, transcript |
| HLS | `api/routes/hls.py` | Conversion jobs and segments |

When adding/changing a route, also update:

1. `dev/API.md`.
2. `backend/auth/__init__.py` `ROUTE_PERMISSIONS` (unless public).
3. `tests/test_auth.py` route-coverage expectations, if the route matrix
   changes.
4. Any frontend caller and its error handling.

### `backend/api/`

- `registry.py` — `RouteRegistry`, shared `routes` decorators, endpoint-safe
  registration. `create_app()` registers the collected route map.
- `context.py` — `runtime()`, `capability()`; reads `current_app.extensions['filey']`.
- `helpers.py` — request-side helpers shared by route modules, including
  `known_file_id()` and payload builders.
- `routes/*` — Flask HTTP adapters grouped by area. Keep endpoint function names
  stable because `ROUTE_PERMISSIONS` and tests use them.

### `backend/kernel/`

- `services.py` — `FileyRuntime` plus `AuthPolicy`, `StorageService`,
  `PointerRepository`, `CacheService` and `HlsJobRuntime` interfaces.
- `adapters.py` — thin adapters over existing auth, config, media and HLS
  implementations. Do not rewrite domain modules to satisfy an interface.

### `backend/capabilities/`

- `registry.py` — capability manifests, registry lookup and discovery payloads.
  Manifests are descriptive data and never execute third-party code.
- `builtins.py` — in-process audio, photo, movie and cleanup capability classes.
  Existing routes dispatch capability operations while auth and response shape
  stay in the API layer.

### `backend/core/`

- `config.py` — built-in categories, custom category normalization, category
  modes (`managed`/`linked`), `.filey-config.json` load/save, storage discovery,
  HLS setting validation.
- `paths.py` — XDG/OS-native folders used as library suggestions
  (`Videos`, `Music`, `Pictures`).

Change these when category rules, config schema, or storage discovery change.

### `backend/library/`

- `media.py` is the core index. Key concepts:
  - Built-in categories: `movies`, `music`, `photos`, `other`.
  - Custom libraries are category ids in the same registry.
  - Pointer file: `<storage_root>/<category>/<uuid>.json`.
  - Pointer fields include `media_type`, `category`, `root`, `mode`, `path`,
    `name`, `file_name`, `time_added`, `tags`, `icon`, plus `audio`,
    `embedded`, `assets`, `duration`, `source_root` for music/linked records.
  - `source_path(record)` resolves `sourceRoot`, then category root, then
    `storage_root`, joined with the pointer's `path`.
  - `read_files()` builds the public record list and caches it; writes call
    `_invalidate()`.
  - `add_upload()` writes managed files; `add_reference()` indexes linked files
    without moving them; `scan()` indexes a linked root.
  - `relayout_category()` moves managed files or preserves linked sources when
    a category root changes.
  - `public_record()` strips internal fields (`pointerPath`, `path`, `exists`,
    `root`, `sourceRoot`) before JSON responses.
- `search.py` — dependency-free, whitespace-separated AND search over public
  record fields.
- `migrate.py` — one-time legacy cache relocation; keep idempotent.
- `cleanup.py` — removes missing records and orphaned photo/HLS caches.

### `backend/auth/`

`backend/auth/__init__.py` owns:

- Roles and permissions:
  - `client`: `files.read`.
  - `admin`: all permissions.
- `ROUTE_PERMISSIONS` — endpoint name to required permission. This is the
  single source of truth for protected routes.
- `PUBLIC_ENDPOINTS`, `CSRF_EXEMPT_ENDPOINTS`, `MUTATING_METHODS`.
- `JsonUserStore` — atomic `.filey-users.json`, password hashing, session secret,
  admin guards.
- `require(permission)` decorator and `current_user()`.
- Login rate limiting, CSRF validation, session cookie configuration.
- Audit log writer (`.filey-audit.log`).
- First-admin setup token and `python -m backend.auth create-admin` CLI.

`backend/auth/__main__.py` is only the CLI shim.

### `backend/audio/`

- `service.py` — `AudioService`:
  - `read_embedded()` reads tags/cover/lyrics via mutagen (optional).
  - `sync_embedded()` / `sync_all()` index file-embedded defaults.
  - User values live in pointer `audio`; embedded values in `embedded`;
    asset state lives in `assets`.
  - Assets: `<storage_root>/music/assets/<uuid>/cover.*` and `lyrics.json`.
  - `set_metadata()`, `set_cover()`, `remove_cover()`, `get_lyrics()`,
    `set_lyrics()`, `duration()`.
  - `transcript(file_id, fmt)` returns JSON/LRC/TXT payloads for downloads.
- `lyrics.py` — canonical row format `[text, speed, delay]`, tolerant JSON-ish
  parsing, plain-text timing estimation, LRC parsing, `to_lrc()`/`to_text()`.
  Keep this and `frontend/static/js/music/lyrics.js` behavior aligned.

### `backend/photos/`

`service.py` generates cached WebP images with ffmpeg at
`<storage_root>/photos/cache/<uuid>/{full,thumb}.webp` (per-category cache
directory in the general case). Thumbnails are `280px` wide by default.

### `backend/video/`

`hls_project26.py` is the largest backend module:

- Builds ffmpeg commands and audio-stream selection.
- `HlsManager` starts/controls background conversion threads, writes
  `stream.m3u8` + segments into `<category>/cache/<uuid>/`, resumes, pauses,
  cancels, sweeps idle caches, and enforces concurrency/memory limits.
- Runtime settings come from `.filey-config.json` `hls` block, then `FS_*`
  environment variables, then defaults.

Do not rewrite this casually; changes affect running background threads,
ffmpeg arguments, and cache cleanup.

## 5. Frontend ownership map

The exhaustive list of UI surfaces and their API access points is in
`dev/FRONTEND.md`. Use this section for ownership; use that file when adding or
auditing a user-visible behavior.

### Load order and globals

`frontend/index.html` loads classic scripts in this order (then modules):

`config.js` -> `notify.js` -> `modal.js` -> UI components ->
`capabilities.js` -> `app.js` -> `music/bridge.js` (ES module).

Classic scripts share global names (`Modal`, `notify`, `apiFetch`, `MediaPlayer`,
`MediaDock`, `ContextMenu`, etc.). Music modules import each other directly but
also use globals via `typeof` checks. There is no npm or bundler.

When adding a component:

1. Create `frontend/static/js/components/your_component.js` as a classic global class.
2. Add a `<script defer>` in `frontend/index.html` **before** `app.js` or whichever file
   uses it.
3. Add its CSS in `frontend/static/css/components/` and link it in `frontend/index.html`.
4. Instantiate it from `app.js` unless it is self-contained.

When adding a music module:

1. Create `frontend/static/js/music/your_module.js` as an ES module.
2. Import it from `player.js`, `bridge.js`, or another music module.
3. Use `API_BASE` and `apiFetch` for backend calls; use `notify` for user
   feedback.

### `frontend/aurora/`

Aurora Hub is a separate frontend shell served by the same virtual server as
the static UI. `frontend/aurora/index.html` loads `config.runtime.js`,
`config.js`, and the `aurora/static/js/hub.js` ES module. The Hub owns
navigation, `/services/<id>/...` deep links, auth display, capability filtering,
and subservice activation. Subservice modules live under
`frontend/aurora/static/js/subservices/` and render into Hub-owned DOM; do not
use iframes. See `dev/AURORA_HUB.md` before adding a subservice.

### `frontend/static/js/config.js`

Owns `API_BASE` (`/api`), `authState`, `isAdmin()`, `setAuthUser()`,
`clearAuthUser()`, and `apiFetch()`. `apiFetch` adds credentials and the
`X-CSRF-Token` header for mutating methods, and triggers `onUnauthorized` on
401 or a notification on 403.

`frontend/static/js/config.runtime.js` supplies the runtime API URL used by the static
UI release.

### `frontend/static/js/capabilities.js`

Owns `window.FileyCapabilities`: loads `/api/discovery`, stores descriptive server
capability metadata, registers built-in UI capabilities for photo and movie
viewers, and resolves/dispatches by media type and operation. It delegates to the
existing `MediaPlayer` global; it does not load third-party code.

### `frontend/static/js/app.js`

Owns the application shell and page lifecycle:

- `state` — files, pagination, page, sort/filter/query, prefs, categories, HLS.
- Global instances: `media`, `upload`, `settings`, `gallery`, `navbar`,
  `pagination`, `contextMenu`, dialogs, drawers, `loginView`.
- `checkAuth()` -> `startApp()` -> `loadSettings()` -> `renderPage()` ->
  `loadPage()`.
- Hash routing and category navigation (`categoryLinks`, `syncCategoryNavigation`).
- `/api/files` loading with cache keyed by page/filter/sort/query.
- Gallery rendering, file cards, music facets, page metadata, stats/info pages.
- Auth/login visibility, sign-out, unauthorized reset.
- Context menu actions: play/view, download, rename, delete.
- Upload/settings callbacks and migration offers.

If behavior is "the whole page did X", start here.

### `frontend/static/js/components/`

| File | Owns |
|---|---|
| `navbar.js` | Search, brand, links, account menu, admin visibility |
| `gallery.js` | Header, sort/filter/view controls, card grid, footer |
| `card.js` | File card markup, thumbnails, title highlighting, actions |
| `pagination.js` | Page controls |
| `upload.js` | Upload dialog, drag/drop, category/fields form |
| `settings.js` | Settings panels: name, storage, categories, users, HLS, prefs |
| `login.js` | Login/setup screen |
| `modal.js` | Backdrop/dialog lifecycle; appends backdrop to `document.body` |
| `confirm.js` | Confirmation dialog |
| `rename.js` | Rename dialog |
| `notify.js` | Toast notifications (`notify` global) |
| `context_menu.js` | Reusable positioned context menu |
| `library_drawer.js` | Library picker drawer |
| `action_drawer.js` | Quick-actions drawer |
| `guide.js` | Info/help sections and stats binding |
| `media.js` | Generic photo/video/audio viewer; native playback or HLS fallback |
| `media_dock.js` | Minimized media cards; `window.mediaDock` global |

### `frontend/static/js/music/`

| File | Owns |
|---|---|
| `bridge.js` | Installs `FileyMusicPlayer`; overrides `MediaPlayer.open()` for `type === 'music'` |
| `ui_capability.js` | Registers `filey.audio.ui` with `window.FileyCapabilities` |
| `player.js` | Music dialog layout, queue loading, fullscreen, transcript menu, dock registration, track changes |
| `editor.js` | Multi-step audio editor: tags, cover, lyrics, timing, upload/save |
| `lyrics.js` | LRC/plain/JSON parsing, timing estimation, canonical rows, `Lyrics` view/scroll/seek |
| `playlist.js` | Queue, current index, shuffle, repeat, next/previous |
| `playlist-view.js` | Playlist panel rows, duration display/probing, remove/clear |
| `controls.js` | Audio element wiring, play/pause, seek bar, time, errors |
| `duration.js` | Browser-side audio duration probe cache |
| `profile.js` | Cover/title/artist display and object URL cleanup |
| `theme.js` | Palette derivation from cover image, contrast checks, CSS variables |

Music flow:

1. `app.js` calls `media.open(file)`.
2. `bridge.js` intercepts music and calls `FileyMusicPlayer.open(file)`;
   `ui_capability.js` also registers `filey.audio.ui` for capability dispatch.
3. `player.open()` loads up to 500 music records from `/api/files`, builds tracks
   with `toTrack()`, and sets the `Playlist`.
4. `Playlist` emits a track change; `player` updates profile, theme, lyrics, and
   `Controls`.
5. `_loadTrackLyrics()` fetches `/api/files/<id>/lyrics`.
6. Direct audio playback uses `/api/files/<id>/stream`; videos fall back to HLS
   in `components/media.js`.
7. The transcript menu fetches `/lyrics/transcript?format=json|lrc|txt`.

### CSS

`frontend/static/css/main.css` holds shared layout and variables. Each component has its
own file under `frontend/static/css/components/`; music styles are in
`music_player.css`, `media_dock.css`, `media.css`, and `modal.css`.

Add new CSS to the matching component file and link it in `frontend/index.html`. There is
no CSS build/import pipeline.

## 6. Data and storage model

`STORAGE_DIR` resolution (`server.py:resolve_storage_dir`):

1. `FILEY_STORAGE_DIR` if it exists and is writable.
2. A writable candidate that already contains `.filey-config.json`, checked in
   this order: `app_config.default_storage_dir()` (`/run/media/<user>/FS-STORAGE`),
   `FILEY_STORAGE_DIR`, then `/run/media`, `/mnt/data`, `/mnt`, `/media`.
3. The first writable candidate in the same order.
4. `Filey-01/backend-data` as the development fallback.

Expected layout:

```text
<storage_root>/
  .filey-config.json       platform name, storage_dir, hls, categories
  .filey-users.json        accounts + session secret (mode 0600)
  .filey-audit.log         JSON-lines mutation audit
  .filey-setup-token       optional first-admin token
  <category>/
    <uuid>.json            pointer record
    cache/<uuid>/          generated photo/HLS cache
  music/
    assets/<uuid>/
      cover.jpg|png|webp|gif
      lyrics.json          canonical rows
  storage/                 default managed upload folder when category root is None
```

Categories:

- `managed`: Filey owns the library root and may move files on relayout.
- `linked`: Filey indexes files in place; source files are never moved.
- Built-ins default their root to the storage root unless configured.
- Changing a root requires a relayout preview/confirmation (`409` then
  `confirm_relayout: true`).

Do not edit `backend-data/`, generated caches, `.venv/`, or release artifacts as
part of normal code changes.

## 7. API, auth, and permissions

- Route source: `server.py`.
- Human reference: `dev/API.md`.
- Permission map: `backend/auth/__init__.py:ROUTE_PERMISSIONS`.
- Public endpoints: `PUBLIC_ENDPOINTS`.
- CSRF exemptions: `CSRF_EXEMPT_ENDPOINTS` (login/setup only).
- Mutating methods: `POST`, `PUT`, `PATCH`, `DELETE`; all require the
  `X-CSRF-Token` sent by `apiFetch`, except login/setup.
- Unauthenticated: `401`; missing permission: `403`; no admin/setup required:
  `503` on protected routes.
- Successful mutations are audit-logged by `audit_mutations()`.

Route names matter: `@auth.require(...)` reads `request.endpoint`; every
protected endpoint must have a matching `ROUTE_PERMISSIONS` entry or the
route-coverage test fails.

## 8. Configuration and environment

Primary runtime variables:

| Variable | Effect |
|---|---|
| `FILEY_STORAGE_DIR` | Storage root; also used by the admin CLI |
| `FILEY_PORT` | Server port, default `9100` |
| `FILEY_HOST` | Bind address, default `0.0.0.0` |
| `FILEY_TRUST_PROXY` | Trust `X-Forwarded-*` from a local proxy |
| `FILEY_CORS_ORIGINS` | Comma-separated allowed browser origins |
| `FILEY_SESSION_HOURS` | Session lifetime, default `12` |
| `FILEY_LOGIN_MAX_ATTEMPTS` | Failed login limit, default `5` |
| `FILEY_LOGIN_WINDOW_SECONDS` | Login lockout window, default `900` |
| `FILEY_COOKIE_SECURE` | Force Secure session cookies |
| `FILEY_SETUP_TOKEN` | One-time first-admin setup token |
| `FS_GPU`, `FS_VAAPI_DEVICE`, `FS_QSV_DEVICE` | HLS hardware acceleration |
| `FS_DEFAULT_AUDIO`, `FS_AUDIO_CHANNELS` | HLS audio selection/encoding |
| `FS_HLS_*`, `FS_X264_*` | HLS resource/conversion limits |

`.filey-config.json` stores platform name, storage dir, `hls` settings, and the
category registry. HLS settings in the file override environment defaults.
Storage-dir changes require a restart; most other settings do not.

## 9. Tests and verification

Run from `Filey-01/`:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python3 -m unittest discover -s tests -v
node --test tests/test_guide_frontend.mjs tests/test_music_frontend.mjs tests/test_aurora_frontend.mjs
node --check frontend/static/js/app.js
node --check frontend/static/js/capabilities.js
node --check frontend/static/js/music/player.js
node --check frontend/static/js/music/lyrics.js
node --check frontend/static/js/music/editor.js
node --check frontend/static/js/music/bridge.js
node --check frontend/static/js/music/ui_capability.js
node --check frontend/aurora/static/js/hub.js
node --check frontend/aurora/static/js/subservices/movie_lab.js
```

`./start.sh -aurora` and `./start.sh -aurora-split` exercise the Hub preview and
split routes.

If `.venv/` is absent, use the system `python3` after installing
`requirements.txt`.

Test ownership:

- `tests/test_auth.py` — user store, password hashing, roles/permissions, CSRF,
  cookies, rate limits, setup flow, CORS, route coverage, linked-file behavior,
  relayout confirmation, search/filter composition.
- `tests/test_audio.py` — lyrics validation/parsing/estimation, LRC offset,
  transcript formats, embedded tags/cover/lyrics, audio API, embedded defaults.
- `tests/test_app_factory.py` — factory-created app compatibility, route
  registration, HLS callback binding/shutdown, pointer/public-record shape.
- `tests/test_capabilities.py` — capability registry, builtins, discovery payload.
- `tests/test_installers.py` — install helpers and combined/UI/backend sandbox installs.
- `tests/test_start_modes.py` — combined, API-only, UI preview, Aurora preview/split and split launch modes.
- `tests/test_aurora_frontend.mjs` — Aurora manifests, deep-link parsing, capability filtering and Movie Lab rendering.

There is no lint/format configuration in the repo. Match surrounding style.
Tests use isolated temporary storage and reload `server`; do not point them at
real library data.

## 10. Build, install, and update

- `start.sh` runs `server.py` with the local `.venv`.
- `stop.sh` kills the server process whose cwd is this project and frees
  `FILEY_PORT`.
- `deploy/combined/install.sh` stages from a release package's `app/`, installs system
  dependencies, creates `.venv`, writes config/users env, and optionally
  registers `filey.service`.
- `deploy/combined/update.sh` backs up current app code, copies the new `app/`, upgrades
  dependencies, and restarts the service.
- `deploy/combined/build_release.sh` stages app files into `release/filey-release.zip` with
  `install.sh` and `update.sh`.
- The `deploy/ui/` and `deploy/backend/` directories build their own archives
  and install/update scripts.
- `dev/INSTALL.md` covers install, first admin, roles, sessions, and HLS
  settings.

Release zips are generated; do not hand-edit them. Rebuild with
`./deploy/combined/build_release.sh`, `./deploy/ui/build_release.sh`, or
`./deploy/backend/build_release.sh`.

## 11. Documentation index

| File | Use it for |
|---|---|
| `AGENTS.md` | This architecture/task map |
| `dev/ARCHITECTURE_SURVEY.md` | System-wide current-state survey and refactor constraints |
| `dev/Next_RESTRUCTURE.md` | Compatibility-preserving restructure target, migration plan and MediaService hub proposal/status |
| `dev/API.md` | Endpoints, request/response shapes, permissions |
| `dev/FRONTEND.md` | Every UI feature mapped to its API access point |
| `dev/INSTALL.md` | Install, first admin, env vars, HLS settings |
| `dev/UPDATE_v3.2.1.md` | Audio specialization, media dock, embedded defaults |
| `dev/UPDATE_v3.2.2.md` | Bug fixes, transcript update, split app releases |
| `dev/METADATA_CLEANING.md` | Planned upload-time metadata stripping behavior and implementation plan |
| `dev/SPLIT_DEPLOYMENT.md` | Split install/update, CORS, migration and rollback |
| `dev/AURORA_HUB.md` | Aurora frontend hub architecture, URL map and subservice contract |
| `FEATURE_QA_ISSUES.md` | Older QA findings and fixes |
| `release/INSTALL.md` | Release-package copy of install docs |

## 12. Where do I change X?

| Task | Start here | Then check |
|---|---|---|
| Add/modify an API route | `backend/api/routes/*` | `dev/API.md`, `ROUTE_PERMISSIONS`, route tests |
| Change permissions/roles | `backend/auth/__init__.py` | `tests/test_auth.py` |
| Add/change a capability | `backend/capabilities/registry.py`, `backend/capabilities/builtins.py` | `tests/test_capabilities.py`, route dispatch, `capabilities.js` |
| Add/change a kernel service | `backend/kernel/services.py`, `backend/kernel/adapters.py` | `server.py:create_app`, route modules |
| Plan/implement the MediaService hub | `dev/Next_RESTRUCTURE.md` §16 | `server.py:create_app`, `backend/media/service.py`, `backend/kernel/`, route adapters, hub tests |
| Login/session/CSRF behavior | `backend/auth/__init__.py`, `frontend/static/js/config.js` | `login.js`, settings users UI |
| Upload flow | `backend/api/routes/files.py`, `MediaLibrary.add_upload` | `components/upload.js`, audio `ingest_upload` |
| File index / pointers | `backend/library/media.py` | `backend/api/routes/files.py`, tests |
| Library categories/roots | `backend/core/config.py`, `MediaLibrary.set_categories` | `settings.js`, relayout preview, migration |
| Search/filter/sort | `backend/library/search.py`, `MediaLibrary.filter_records` | `app.js`, `gallery.js`, API docs |
| Photos/thumbnails | `backend/photos/service.py`, `/view`,`/thumbnail` | `components/media.js`, `card.js` |
| Video/HLS playback | `backend/video/hls_project26.py`, HLS routes | `components/media.js`, HLS settings UI |
| Music tags/covers | `backend/audio/service.py` | `music/editor.js`, `music/profile.js`, upload UI |
| Lyrics parsing/timing | `backend/audio/lyrics.py` | `music/lyrics.js`, `music/editor.js`, tests |
| Transcript downloads | `AudioService.transcript`, `lyrics.to_lrc` | `music/player.js`, `dev/API.md`, tests |
| Music playback/queue | `music/player.js`, `music/playlist.js` | `music/controls.js`, `playlist-view.js` |
| Fullscreen/media dock | `music/player.js`, `components/media_dock.js` | `modal.js`, CSS |
| Generic media viewer | `components/media.js` | `app.js:openMedia`, `media_dock.js` |
| Settings page | `components/settings.js` | `/api/settings`, `backend/core/config.py` |
| Users/admin UI | `components/settings.js` users section | `/api/users`, `backend/auth/__init__.py` |
| App shell/page routing | `frontend/static/js/app.js` | `frontend/index.html`, navbar/gallery |
| Add frontend component | `frontend/static/js/components/` + `frontend/index.html` | matching CSS + `app.js` + `dev/FRONTEND.md` |
| Add Aurora subservice | `frontend/aurora/static/js/subservices/` + `dev/AURORA_HUB.md` | manifests, `hub.js`, capability data, `tests/test_aurora_frontend.mjs` |
| Install/update deployment | `deploy/combined/`, `deploy/ui/`, `deploy/backend/` | `dev/INSTALL.md`, `dev/SPLIT_DEPLOYMENT.md` |

## 13. Current caveats

- Split deployment uses the same API/domain source packaged without static
  assets; set `FILEY_API_ONLY=1` and an explicit CORS origin allow-list.
- Aurora Hub is frontend-owned and keeps backend routing frozen; subservices use
  Filey API 1.1 and must not use iframes or dynamic third-party code.
- Do not run combined and API-only services against the same storage directory
  concurrently.
- The sibling `../MusicPlayer-01/` remains a separate prototype. The complete
  Filey UI release is built from `frontend/index.html` and `frontend/static/`, not that prototype.
- `release/filey-release.zip` is a generated artifact.
- `backend-data/` exists for local fallback storage; keep it out of source
  changes.
- The music subsystem is a bridge over the generic media viewer, not the primary
  `app.js` flow. When music behavior changes, check both `bridge.js` and
  `components/media.js`.
- `server.py` module globals are compatibility aliases; route code should use
  `backend.api.context.runtime()` instead.
- Capability manifests are built-in descriptive data only; dynamic third-party
  capability code is not supported.
- `MediaService` is currently a hub skeleton exposed through
  `runtime().media_service`; route adapters still call the existing aliases until
  lifecycle migration is explicitly completed.

## 14. Agent checklist

1. Find the owning layer in section 12 before editing.
2. Keep route and permission changes synchronized with `dev/API.md` and
   `ROUTE_PERMISSIONS`.
3. Keep backend and browser lyric parsers aligned.
4. Update `frontend/index.html` for new classic scripts/CSS; music ES modules are
   imported normally.
5. Add or update tests in `tests/` for behavior changes.
6. Run the full test suite and `node --check` for changed JS.
7. Do not edit `.venv/`, `backend-data/`, generated caches, or the release zip
   by hand.
