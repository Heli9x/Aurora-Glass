# Filey Update — v3.2.2

Status: implemented
Follow-up: split API production hardening open
Builds on: v3.2.1 (audio specialization, media dock, embedded tags)

## v3.2.1 review findings

These issues were found while reviewing commit `76639ec`. They are documented
for follow-up work alongside the transcript-download implementation.

| # | Severity | Area | Issue | Location | Status |
|---|----------|------|-------|----------|--------|
| 1 | High | Lyrics | The editor's import path dropped LRC title/artist/album tags and `[offset:...]`. | `static/js/music/editor.js`, `static/js/music/lyrics.js` | Fixed |
| 2 | High | Lyrics | LRC imports lost per-line timing and used a default speed for every line. | `static/js/music/lyrics.js`, `static/js/music/editor.js` | Fixed |
| 3 | High | Full screen | The audio editor modal was outside the native fullscreen element. | `static/js/components/modal.js` | Fixed |
| 4 | Medium | Embedded lyrics | Rounded ID3 `SYLT` timestamps could produce invalid seconds such as `[00:60.00]`. | `backend/audio/service.py` | Fixed |
| 5 | Medium | Lyrics parsing | The browser parser could silently discard malformed Lyrica rows that the server rejects. | `backend/audio/lyrics.py`, `static/js/music/lyrics.js` | Fixed |
| 6 | Medium | Release | Nested Python bytecode was included in the release ZIP. | `deploy/combined/build_release.sh` | Fixed |
| 7 | Medium | API docs | `GET /api/files/{id}/lyrics` returns `duration`. | `dev/API.md` | Fixed |
| 8 | Low | Playlist | Music tracks without a known duration were probed in the browser even when the API had cached duration. | `backend/library/media.py`, `static/js/music/playlist-view.js` | Fixed |
| 9 | Low | Player | Tracks built by `toTrack()` always started with `duration: 0`. | `static/js/music/player.js` | Fixed |

## Update: downloadable music transcript

Implemented. A track's stored lyrics can be downloaded as machine-readable JSON
or as a standard timed text format.

- **API:** `GET /api/files/<id>/lyrics/transcript?format=json|lrc|txt`
  (`files.read`).
  - `json` (default) returns track metadata, duration and the canonical
    `[text, speed, delay]` rows.
  - `lrc` returns standard LRC text with `[ti:]`, `[ar:]`, `[al:]`,
    `[length:]` and `[mm:ss.xx]` line stamps.
  - `txt` returns plain lyric lines without timing.
- **Download response:** delivered as an attachment with a filename based on
  the track title and the selected extension.
- **Formats:** `format` is case-insensitive. Unknown formats return `400`.
  Unknown or non-music file IDs return `404`.
- **Permissions:** reading a transcript requires `files.read`, matching the
  existing lyrics endpoint. The route is registered in
  `backend/auth/__init__.py` so the route/permission audit test covers it.
- **UI:** the music player header has a transcript button. It is enabled only
  for tracks with lyrics and opens a small menu with JSON, LRC and plain-text
  options. Downloads use the authenticated API client and report failures via
  the existing notification system.
- **Docs:** `dev/API.md` includes the new endpoint and the `duration` field.

## Update: separate UI and backend applications

Implemented additively. The combined application remains the default standalone
deployment and is still packaged by `deploy/combined/build_release.sh`.

- `deploy/ui/build_release.sh` packages the existing complete static UI, its
  runtime-configurable API base, and separate UI install/update scripts.
- `deploy/backend/build_release.sh` packages `server.py` and the domain services
  without UI files. `FILEY_API_ONLY=1` disables Flask static serving and serves
  JSON status at `/`.
- The backend installer creates a separate `filey-backend.service` and leaves
  the combined `filey.service` untouched and stopped/active as it was.
- Cross-origin mode requires an explicit `FILEY_CORS_ORIGINS` allow-list,
  credentialed CORS, `SameSite=None; Secure` cookies, and credentialed UI
  requests with the existing CSRF token behavior.
- `dev/API.md` remains the shared API contract; contract tests cover backend
  mode, authentication, CORS, and API responses. See
  `dev/SPLIT_DEPLOYMENT.md` for install, cutover, and rollback steps.
- Do not run both services against the same storage directory concurrently.

## Update: installer configuration

- The combined and backend installers preserve existing enabled administrators
  and prompt for a username and password only when one is needed. The password
  is confirmed interactively and is not passed as a command argument or stored
  in an installer configuration file. An invalid existing account database
  stops setup instead of being replaced.
- The UI installer prompts for the API base (`/api` or an HTTPS URL ending in
  `/api`); the backend installer prompts for the UI's HTTPS origin and writes
  the CORS configuration. Neither requires editing an admin configuration file.
- The backend installer registers, but does not enable or start, its service.
  HTTPS hosting and reverse-proxy setup remain separate administrator tasks.
  Stop any Filey service using the same storage before installing or starting
  the split backend.
- The combined updater offers first-admin setup when its recorded storage has
  no enabled administrator. If the storage path is not recorded, it warns that
  the account check was skipped.
- Shared installer functions live in `deploy/common/install_helpers.sh` and are
  included alongside the scripts in each release archive.

## Update: Info guide cards

- The Info page uses a responsive grid of cards with short descriptions and
  contextual icons. Opening a card displays its guide in a floating modal
  without shifting the grid; keyboard interaction and live storage statistics
  remain available.
- The guide now explains the music player, track editor, synced lyrics and
  transcript downloads, alongside the media dock and current account setup.
  Management actions are identified as administrator-only.

## Update: frontend feature reference

- `dev/FRONTEND.md` now documents every browser UI surface: startup/auth,
  routing and navigation, browse/search/sort/filter/pagination, cards and file
  actions, upload, generic media viewer, media dock, the complete music player
  and editor, settings, Info/stats, dialogs/drawers/toasts, keyboard behavior,
  local state, and responsive behavior.
- Each feature is mapped to its API access point, required permission, request
  conventions, and source file. The reference also lists API routes that exist
  but are not invoked by the current UI.
- `AGENTS.md` links the new reference from its repository map, frontend
  ownership section, and documentation index.

## Follow-up issue: split API production readiness

A post-install review of the split deployment found no route, permission, CSRF
or authentication-contract changes are required. The API already supports
API-only mode, explicit-origin credentialed CORS, cross-origin session cookies
and credentialed media/HLS requests. The remaining issues are runtime and CORS
hardening before the split backend should be treated as production-ready.

| # | Severity | Area | Issue | Location | Status |
|---|----------|------|-------|----------|--------|
| 1 | High | Runtime | The split backend still runs Flask/Werkzeug's development server instead of a production WSGI server. | `server.py`, `deploy/backend/install.sh` | Planned |
| 2 | Medium | CORS | Cross-origin responses do not include `Vary: Origin` or expose media headers such as `Content-Length`, `Content-Range`, `Accept-Ranges` and `Content-Disposition`. | `server.py:configure_cors` | Planned |
| 3 | Medium | Cookies | The backend installer always sets `FILEY_CROSS_ORIGIN=1`, so same-origin reverse-proxy deployments use `SameSite=None` unnecessarily. | `deploy/backend/install.sh`, `backend/auth/__init__.py` | Planned |
| 4 | Low | Frontend | `Lyrics.loadFromURL()` uses a raw `fetch()` without credentials. The method is currently unused, but it would fail for authenticated cross-origin lyrics loading. | `static/js/music/lyrics.js` | Planned |
| 5 | Low | Tests | Split CORS tests cover health and a PUT preflight but not protected media, range responses, HLS playlists or segments. | `tests/test_auth.py` | Planned |

### Plan

1. **Run a production WSGI server.** Add Waitress (or Gunicorn as an
   alternative) to the backend dependency set and update the backend installer
   and systemd unit to start it. Use **one process with a bounded thread pool**;
   multiple worker processes would split in-memory HLS job state. Keep
   `server.py` available for local development.
2. **Complete the CORS contract.** Ensure cross-origin responses include
   `Vary: Origin` and expose the media response headers needed by browsers and
   HLS.js. Add authenticated allowed/disallowed-origin coverage for
   `/view`, `/thumbnail`, `/stream`, `/cover`, HLS playlists and HLS segments,
   including `Range` requests and `OPTIONS` preflights.
3. **Make cross-origin cookie mode explicit.** Preserve `SameSite=None; Secure`
   only when the UI and API have different origins. For a same-origin
   reverse-proxy deployment using `/api`, use `SameSite=Lax` and document how
   the installer selects the mode.
4. **Fix or remove the unused credentialed-fetch gap.** Route
   `Lyrics.loadFromURL()` through `apiFetch()` if the method is retained, or
   delete it if it has no caller.
5. **Verify and document.** Run the Python suite, `node --check` for changed
   scripts and the Node frontend tests; build the combined and split archives;
   then update `API.md`, `INSTALL.md` and `SPLIT_DEPLOYMENT.md` with the
   production runtime and cookie-mode behavior.

Acceptance criteria:

- The installed backend reports a production WSGI server, not Werkzeug's
  development server, and remains a single process.
- Allowed UI origins receive credentialed CORS responses for JSON, media and
  HLS requests; disallowed origins receive none.
- Same-origin split installs use `SameSite=Lax`; separate-origin installs use
  `SameSite=None; Secure`.
- The full regression suite and frontend checks pass.
- No API route, permission or CSRF contract changes are required.

## Build and verification

`./start.sh -aio` runs the combined app (and remains the default);
`./start.sh -ui` runs a loopback-only, read-only mock UI preview; and
`./start.sh -s` starts a loopback-only UI and real API as separate processes.
Local UI and API ports are selected automatically from 9200–9299; explicit
overrides must use that range. See `INSTALL.md` for limitations and shutdown
instructions.

Build the combined and split archives from the project directory:

```bash
./deploy/combined/build_release.sh
./deploy/ui/build_release.sh
./deploy/backend/build_release.sh
```

Run the focused regression checks:

```bash
.venv/bin/python -m unittest tests.test_start_modes tests.test_installers tests.test_audio tests.test_auth
node --test tests/test_guide_frontend.mjs tests/test_music_frontend.mjs
```

Installer tests use isolated temporary paths and mocked system commands; they
do not replace a real system-level installation check. See `INSTALL.md` and
`SPLIT_DEPLOYMENT.md` for deployment and migration instructions.
