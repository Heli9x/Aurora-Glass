# Split deployment: Filey UI and API backend

The combined `filey-release.zip` remains the reference deployment. The split
releases are additive:

- `filey-ui-release.zip` contains `frontend/index.html`, `frontend/static/`, and
  `frontend/aurora/`, packaged at the UI root as `index.html`, `static/`, and
  `aurora/`, with separate static install/update scripts. Serve the installed
  directory with any HTTPS static web server.
- `filey-backend-release.zip` contains `server.py`, the `backend/` package,
  Python requirements, and separate API-backend install/update scripts. Its
  service runs with `FILEY_API_ONLY=1` and does not serve the UI.

## Build and install

From `Filey-01/`, build the packages independently:

```bash
./deploy/ui/build_release.sh
./deploy/backend/build_release.sh
```

The output files are under `release/`. Unpack each archive separately. Install
the UI with `sudo ./install.sh` (default `/var/www/filey-ui`) and the backend
with `sudo ./install.sh` (default `/opt/filey-backend`, port `9101`).
The UI installer prompts for the backend API URL, including `/api` (default
`/api` when a reverse proxy serves it at the UI origin). The backend installer
prompts for the exact HTTPS origin hosting the UI and writes the CORS settings.
If the selected storage has no enabled administrator, it also prompts for an
administrator username and a password twice without echoing the password.
Existing accounts are preserved; an invalid account database stops installation.
The UI installer requires Python 3 for URL validation and does not configure a
web server; point an HTTPS static host at
the installed UI directory, and configure an HTTPS reverse proxy for the API.
To update, run `sudo ./update.sh` from the matching
release archive. The UI updater preserves the existing runtime API URL. The
backend updater restarts the backend only if it was already active.

The installer accepts `FILEY_API_BASE` as the UI prompt's default and
`FILEY_CORS_ORIGINS` as the backend prompt's default. The API URL must be
`/api` or an HTTPS URL ending in `/api`; the origin must be an HTTPS origin
without a path. Run the installers interactively to enter credentials.

## Cross-origin authentication

The backend installer configures the UI origin and secure cross-origin sessions.
Use the exact UI origin (scheme and host, with a non-default port if used);
wildcard origins are rejected in API-only mode. Serve both UI and API over
HTTPS. The backend sets credentialed CORS responses and `SameSite=None;
Secure` session cookies. UI fetches and media requests include credentials, and
mutations continue to send the session CSRF token. Configure the reverse proxy
to forward the API paths and `X-Forwarded-*` headers only from a trusted proxy.

## Migration and rollback

1. Keep the existing combined `filey.service` and `/opt/filey` installation
   intact. Build and install the two split packages beside it.
2. Initially verify the new backend against a separate copy of the storage
   directory. Enter its UI origin during installation and complete the API/UI
   contract checks before directing users to it.
3. Do not run the combined and split backend against the same storage directory
   at the same time: both can mutate pointer files, user data and caches.
4. For cutover, stop `filey.service` and any running `filey-backend.service`,
   then take a storage backup. Re-run the backend installer with
   `sudo env FILEY_STORAGE_DIR=/path/to/storage ./install.sh` and enter the UI
   origin. Then run `systemctl enable --now filey-backend.service` and point
   the UI at that backend.
5. Verify sign-in, library browsing, uploads, edits, playback/HLS and lyrics.
   Keep the combined installation and storage backup until this verification
   succeeds. To roll back, stop `filey-backend.service`, restore the previous
   UI configuration, and start `filey.service`.

The split installer does not modify or stop the existing combined service and
does not enable or start the backend. Stop any other Filey process using the
same storage before installing against that storage.
After successful migration, the combined app can be retired as a separate,
explicit maintenance action.

## Aurora Hub

The static UI also ships the Aurora Hub shell under `aurora/`. Configure the
static host to rewrite `/`, `/hub`, and known `/services/<id>/...` paths to
`aurora/index.html`. The compatibility Filey UI remains reachable from the
installed root; Aurora owns all `/services/...` deep links and mounts subservice
modules directly, without iframes. Hub assets use `/aurora/static/...`, and a
subservice may reserve `/services/<id>/assets/...`. All API calls keep using the
configured `FILEY_API_BASE` value through the shared `apiFetch` wrapper.

For local development, `./start.sh -aurora` serves the Hub with mock data, and
`./start.sh -aurora-split` starts the Hub beside a real API-only backend. See
`dev/AURORA_HUB.md` for the subservice manifest and lifecycle contract.

## Contract checks

The Python suite exercises the API-only root response, absence of static file
serving, credentialed CORS, cross-origin session-cookie attributes, the shared
API responses, and Aurora preview/split routing. The frontend regression checks
can run with:

```bash
node --test tests/test_music_frontend.mjs tests/test_aurora_frontend.mjs
```
