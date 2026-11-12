# Filey Update — v3.2.2

Builds on v3.2.1. The combined release remains the default; optional UI-only
and backend-only releases are also available.

## Highlights

- The Info page has responsive guide cards that open in floating dialogs. Its updated guides cover
  the music player, track editing, synced lyrics, transcript downloads, the
  media dock, storage, and account roles.
- Download a track's available lyrics from the music player as JSON, LRC, or
  plain text.
- Lyrics import preserves LRC metadata, offsets, and timing; malformed rows are
  rejected consistently. Fullscreen editing, embedded lyric timestamps and
  music-duration handling have also been corrected.
- Separate UI and API-backend packages allow deployments on different hosts.
  The combined package is still supported.
- For local testing, `./start.sh -ui` runs a read-only mock UI without the
  backend, `-s` starts separate UI and API processes, and `-aio` runs the
  combined app. See `INSTALL.md` for details.

## Installation and updates

- Fresh combined and backend installs prompt for the first administrator only
  when the selected storage has no enabled administrator; existing accounts are
  preserved. Passwords are prompted and confirmed without echo.
- The UI installer prompts for its API URL; the backend installer prompts for
  the exact HTTPS UI origin. They write these settings automatically.
- The combined updater checks the recorded storage for an administrator and
  offers setup if needed. If the storage path was not recorded, it warns that
  the check was skipped.
- The split backend service is registered but not started automatically. Set up
  HTTPS hosting and a reverse proxy separately, and do not run the combined
  and split backends against the same storage at the same time.

See `INSTALL.md` for the combined deployment and `README-SPLIT.md` in either
split archive for installation, cutover, and rollback instructions.
