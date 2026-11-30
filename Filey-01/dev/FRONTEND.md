# Filey Frontend Feature Reference

Source snapshot: v3.3. This document is the exhaustive map of the browser UI:
every page, control, dialog, drawer, player, and background interaction, plus
the API access point behind it. Backend route details live in `dev/API.md`;
permissions are defined in `backend/auth/__init__.py:ROUTE_PERMISSIONS`.

## Conventions

- `frontend/index.html` is the compatibility document shell. It loads `frontend/static/js/config.runtime.js`,
  `config.js`, classic UI components, `capabilities.js`, `app.js`, and the ES-module music bridge.
  `frontend/aurora/index.html` is the separate Hub shell.
- `API_BASE` comes from `window.FILEY_API_BASE` or defaults to `/api`
  (`frontend/static/js/config.js:1`). `apiFetch()` sends session credentials and adds
  `X-CSRF-Token` to every non-GET/HEAD/OPTIONS request.
- `window.FileyCapabilities` (`frontend/static/js/capabilities.js`) loads
  `GET /api/discovery`, stores descriptive server capability metadata, and
  registers built-in UI capabilities for photo/movie viewers. The music module
  adds `filey.audio.ui`; no third-party code is loaded.
- A `401` triggers `authState.onUnauthorized`; a `403` shows the "Not allowed"
  toast. Login and the boot check opt out of that handling.
- Upload uses `XMLHttpRequest` with `withCredentials` and the CSRF header.
  Media images, audio, and video use `crossOrigin='use-credentials'`. HLS.js
  sets `withCredentials` in `xhrSetup`.
- Roles are `client` (`files.read`) and `admin` (all permissions). The UI hides
  administrator controls, but the server is the security boundary. A visible
  control can still receive `403`.
- API table permissions below describe the server requirement, not only whether
  the control is visible.

## Aurora Hub

`frontend/aurora/index.html` is a second, decoupled shell for the same API. It
ships beside the compatibility UI and is served locally by `dev_server.py
aurora` (mock data) or `dev_server.py aurora-split` (real API). The full manifest
and lifecycle contract lives in `dev/AURORA_HUB.md`.

- **Shell.** `aurora/static/js/hub.js` owns navigation, auth display, discovery
  filtering, `/services/<id>/...` deep links, and subservice activation. It
  loads subservice modules with dynamic `import()` and mounts them into
  Hub-owned DOM. It never uses iframes or third-party runtime code.
- **Runtime config.** The shell loads the same `config.runtime.js` and
  `config.js`, so `API_BASE`, credentials, sessions, and CSRF behavior match the
  compatibility UI.
- **Movie Lab.** `aurora/static/js/subservices/movie_lab.js` reads
  `GET /api/files?type=movies&per_page=100`, renders a movie list and detail
  pane, and streams through the unchanged `GET /api/files/<id>/stream` endpoint.
  Deep links use `/services/movie-lab/open/<id>`.
- **Reserved services.** `music-studio` and `photo-lab` advertise manifests and
  render placeholder slots. They use `filey.audio` and `filey.photo`
  capabilities without adding backend routes.
- **Packaging.** `deploy/ui/build_release.sh` copies `frontend/aurora/` to the
  UI release root. Static hosts should rewrite known `/services/<id>/...` paths
  to `aurora/index.html`.

## 1. Startup, authentication, and account lifecycle

Sources: `frontend/static/js/app.js:951-1030`, `frontend/static/js/components/login.js`,
`frontend/static/js/config.js`.

- **Boot/session check.** `checkAuth()` calls `GET /api/auth/me` with normal
  authenticated CORS/cookie behavior and `skipAuthHandling`. A successful
  response stores the user and CSRF token, hides the login view, and starts the
  app shell.
- **Login form.** Username/password form with browser autocomplete hints. It
  posts `POST /api/auth/login`. Invalid credentials show "Invalid username or
  password"; rate limiting (`429`) shows the retry delay; `503` or
  `setup_required` switches to the setup panel. The submit button shows
  "Signing in..." while pending.
- **First-admin setup panel.** Shown when the API reports setup is required. It
  does not call `/api/auth/setup`; it displays
  `python3 -m backend.auth create-admin <username>` and a **Retry** button that
  reruns the session check.
- **Sign out.** The navbar account chip has a sign-out button. It calls
  `POST /api/auth/logout`, then always clears local auth, closes the media dock,
  clears cached library state, hides the shell, and shows the login view even if
  the server request fails.
- **Expired or revoked session.** Any non-skipped `401` clears auth, closes all
  dock players, resets gallery/category/cache state, hides the app shell, and
  shows login. A `403` leaves the page in place and shows a toast.
- **Backend unavailable.** A failed boot check shows the login screen with
  "Filey backend is unavailable". A failed page load shows
  "`<platform name>` backend is unavailable" and rerenders the current page.
- **Platform branding.** `GET /api/settings` supplies `platform_name`; it updates
  `document.title`, the navbar brand, page metadata, and user-facing messages.
- **Account chip.** Shows the signed-in username and the sign-out control. It is
  removed for anonymous users.

| Access point | Permission | Used by |
|---|---|---|
| `GET /api/auth/me` | Public | Boot/session check, setup detection |
| `POST /api/auth/login` | Public | Login form |
| `POST /api/auth/logout` | Session | Sign out |
| `GET /api/settings` | `files.read` | Boot branding/configuration |

`POST /api/auth/setup` exists but is not called by this UI; first-admin creation
is a server CLI step.

## 2. App shell, routing, and navigation

Sources: `frontend/static/js/app.js:1-141, 308-355, 509-538, 1019-1028`,
`frontend/static/js/components/navbar.js`.

- **Routes.** Built-in hash routes are `#home`, `#movies`, `#music`, `#photos`,
  `#other`, `#info`, and `#settings`; custom library ids are added dynamically.
  Unknown hashes fall back to Home. `#settings` is admin-only and redirects
  clients to Home.
- **Hash navigation.** Changing the hash resets the page number and music filter,
  clears cached facets, keeps the current search term, and loads the new page.
  A full app start restores saved sort/page-size/view preferences.
- **Navbar logo and links.** Logo links to Home. Links are Home, Libraries
  (dialog), Info, and, for admins, Settings. The active link is highlighted; a
  library page highlights the Libraries group.
- **Administrator visibility.** The Actions button is hidden for clients, and
  the Settings link is removed after categories load. Server checks still apply.
- **Icon-only mode.** The navbar uses an icon-only layout; hover/focus exposes
  labels through the navbar info popover.
- **Search box.** Visible search field with a magnifying-glass focus target.
  Input is debounced by 200 ms and calls `GET /api/files` with `q`. `/` focuses
  search from outside form controls. `Escape` clears the query, emits an empty
  search, and blurs. On Home, search spans the whole library; on a category page
  the request combines `q` with that category's `type`.
- **Search feedback.** The gallery eyebrow changes to
  "N result(s) for \"query\"", the empty state changes to "No results for
  ...", and matching title fragments are wrapped in `<mark>`.
- **Actions drawer.** Admins open a modal action grid with **Upload**, **Clean
  library**, and **Stop all conversions**. Clean library sends
  `POST /api/clean` and removes missing-file records, stale photo caches, and the
  HLS cache. Stop all conversions sends `POST /api/hls/cancel` and cancels every
  running conversion, keeping partial caches for reuse.

| Access point | Permission | Used by |
|---|---|---|
| `GET /api/settings` | `files.read` | Branding, storage, HLS, categories bootstrap |
| `GET /api/categories` | `files.read` | Library drawer refresh (also returned by settings) |
| `GET /api/files` | `files.read` | Search and all browsing |

## 3. Library browsing, gallery, and file cards

Sources: `frontend/static/js/app.js:1-26, 290-470, 540-599`,
`frontend/static/js/components/gallery.js`, `frontend/static/js/components/card.js`,
`frontend/static/js/components/pagination.js`, `frontend/static/js/components/library_drawer.js`.

### Pages and headings

- Home shows all media types. Movies, Music, Photos, and Other show their
  category. Custom library pages use the library label and id.
- Built-in headings are Home/Personal library, Movies/Video library,
  Music/Audio library, and Photos/Image library. Each page has a matching empty
  state; custom libraries use "`<label>` library" and "No files in `<label>`
  yet...".
- Info and Settings replace the card grid with their own panels and hide the
  sort/filter/view controls and pagination.

### Library drawer

- Opens from **Libraries**, lists every built-in and custom library with icon
  and file count, marks the active library, and navigates through its hash link.
- A filter field appears only when there are more than eight libraries; matching
  is case-insensitive AND over label words. The empty message appears when
  nothing matches.
- Opening the drawer refreshes `GET /api/categories`; if the request fails, the
  previously loaded counts remain visible.

### Gallery controls

- **Sort:** Recent (`default`), Oldest, Name A-Z, Name Z-A, Largest, Smallest,
  Media type.
- **Music filter:** visible only on Music. Options come from
  `GET /api/library/audio/facets` grouped by Artist, Album, Genre, Theme, and
  Release year, with counts. Selecting one sends the corresponding
  `artist|album|genre|theme|year=<value>` query parameter. "All tracks" clears
  it.
- **View toggle:** switches between responsive grid and single-column list.
  The chosen view is persisted.
- **Pagination:** Prev / Next plus "current / total"; hidden when there is one
  page. Changing sort, filter, search, page size, or view resets to page 1 where
  applicable. Browsed pages are cached in memory. If a page is empty because the
  library shrank, the UI jumps to the last valid page and reloads.

### Cards and file actions

- Cards show a type icon, optional photo thumbnail, title, optional size tag,
  and the backend-provided primary action label (Play for music/movies, View for
  photos, Open for other).
- Search highlights matching title fragments.
- Cards are keyboard-focusable; Enter or Space triggers the primary action.
- **More** button and right-click open the context menu at the pointer, clamped
  to the viewport. Items are **Play/View/Open** and **Download**; admins also
  get **Rename** and **Delete**.
- Photo cards use `GET /api/files/{id}/thumbnail`. Music and video cards use
  their icon rather than a thumbnail.
- **Download** creates a direct link to `GET /api/files/{id}/download` and shows
  a "Download started" toast. For `other` files the primary action is also
  download.
- **Rename** opens a dialog with the current name, a 120-character limit, and a
  note that only the display title changes. It sends `PATCH /api/files/{id}`.
  Empty names are rejected; backend failure keeps the dialog open.
- **Delete** sends `DELETE /api/files/{id}`. A linked-file `409` opens a
  confirmation with **Remove from Filey** (keep source) and **Delete
  permanently** (delete source), then retries with
  `?delete_source=false|true`. Success removes the card, reloads, and shows a
  toast.

| Access point | Permission | Used by |
|---|---|---|
| `GET /api/files?page&per_page&sort&type&q&artist&album&genre&theme&year` | `files.read` | Browse, sort, search, music filters |
| `GET /api/library/audio/facets` | `files.read` | Music filter options |
| `GET /api/files/{id}/thumbnail` | `files.read` | Photo cards |
| `GET /api/files/{id}/view` | `files.read` | Photo viewer |
| `GET /api/files/{id}/stream` | `files.read` | Audio/video playback and duration probing |
| `GET /api/files/{id}/download` | `files.read` | Download / Open for `other` |
| `PATCH /api/files/{id}` | `files.edit` | Rename and music metadata |
| `DELETE /api/files/{id}?delete_source=` | `files.delete` | Delete, including linked-file confirmation |

## 4. Upload workflow

Sources: `frontend/static/js/components/upload.js`, `frontend/static/js/app.js:632-638`.

- Admin-only entry from **Actions → Upload**. The dialog is single-file only.
- Supports clicking the drop zone/file picker and dragging a file onto it.
- **Custom name** defaults to the original filename. **Category** defaults to
  "Detect automatically" and is inferred from the MIME type
  (`video/*` → Movies, `audio/*` → Music, `image/*` → Photos, otherwise Other).
  Users can instead choose any built-in or custom library.
- **Custom icon** offers five radio choices: generic file, play, music, image,
  folder.
- Upload shows a progress bar with filename and percentage, disables the submit
  button while pending, and handles `401` (session reset), `403` (toast), and
  connection/backend failures.
- On success the new record is added to the current list, the page reloads, a
  toast is shown, and a music upload immediately opens the audio editor in
  post-upload "Finish setting up your song" mode.

| Access point | Permission | Used by |
|---|---|---|
| `POST /api/upload` | `files.upload` | Upload form, multipart `file`, `name`, `category`, `icon` |

## 5. Generic media viewer and media dock

Sources: `frontend/static/js/components/media.js`,
`frontend/static/js/components/media_dock.js`, `frontend/static/js/components/modal.js`.

### Viewer behavior

- `other` files do not open a viewer; they start a download.
- **Photos** open an image from `GET /api/files/{id}/view` in a photo dialog.
  Photos cannot minimize to the dock.
- **Movies and audio** open a native `<video>`/`<audio>` element with browser
  controls. If the MIME type is one of MP4, WebM, MPEG audio, MP4 audio, OGG,
  WAV, or x-WAV and the browser reports support, playback uses
  `GET /api/files/{id}/stream`.
- If the format is unsupported or native playback errors, the viewer shows
  "Preparing full playback conversion...", requests
  `GET /api/hls/{id}/stream.m3u8`, and uses HLS.js. A "Live playback ready"
  toast appears when the manifest parses. If HLS is unavailable, an error toast
  is shown.
- Custom controls provide play/pause, mute/unmute, minimize to dock, and close.
  A failed autoplay prompts "Press Play to start playback".
- While an HLS conversion is active, admin play/pause also pauses or resumes the
  server-side job. Closing the viewer cancels the job for admins.
- Closing stops playback and removes the dock entry. Minimizing keeps playback
  alive and shows the dock entry.

### Media dock

- Bottom-right floating dock for minimized audio/video viewers. It has a
  launcher with an icon, playing pulse animation, and badge when more than one
  entry exists.
- Entries show artwork/icon, title, subtitle, play/pause, expand, and close.
  Playing one entry pauses the others. Expanding hides that entry from the dock
  while its viewer is open.
- The dock can collapse/expand; closing an entry runs its owner's shutdown.
  Sign-out and unauthorized resets close all dock entries.

| Access point | Permission | Used by |
|---|---|---|
| `GET /api/files/{id}/view` | `files.read` | Photo viewer |
| `GET /api/files/{id}/stream` | `files.read` | Native movie/audio playback |
| `GET /api/hls/{id}/stream.m3u8` | `files.read` | On-demand HLS playback |
| `GET /api/hls/{id}/{segment}` | `files.read` | Segment requests made by HLS.js |
| `POST /api/hls/{id}/pause` | `maintenance.run` | Admin pause of active conversion |
| `POST /api/hls/{id}/resume` | `maintenance.run` | Admin resume of active conversion |
| `POST /api/hls/{id}/cancel` | `maintenance.run` | Admin cancel on close |

## 6. Music player

Sources: `frontend/static/js/music/bridge.js`, `ui_capability.js`, `player.js`,
`controls.js`, `playlist.js`, `playlist-view.js`, `profile.js`, `theme.js`,
`duration.js`, `lyrics.js`, `editor.js`.

### Entry and queue

- `bridge.js` replaces the generic viewer for `type === 'music'` and imports
  `ui_capability.js`, which registers `filey.audio.ui` with
  `window.FileyCapabilities`. If the music player fails, it reports a toast and
  falls back to the generic media viewer.
- Opening a track loads the queue from `GET /api/files?type=music&per_page=100`
  pages 1-5, up to 500 tracks. Duplicates are removed, the clicked track is
  guaranteed to be present, and the queue selects it. If the queue cannot load,
  the clicked record is still playable.
- Track titles/artists are guessed from `Artist - Title` filenames when metadata
  is absent. Genre falls back to the file extension or "Music". Duration comes
  from the API record when available.

### Profile, cover, and theme

- The profile panel shows genre, title, artist, and a cover image from
  `GET /api/files/{id}/cover` when `hasCover` is true. Missing/broken covers fall
  back to a music icon.
- The player derives a palette from the dominant cover color, enforces readable
  contrast, and applies CSS variables for the accent and text colors. Without a
  cover or readable color, it uses the default gray theme.

### Playback controls

- Play/pause toggles the hidden audio element and updates its icon/labels.
- Previous restarts the current track if more than three seconds have played;
  otherwise it moves to the previous track.
- Next advances; automatic track end advances according to repeat mode.
- Repeat cycles **off → all → one**. Repeat one replays the same track on end;
  repeat all wraps the queue; off stops after the last track.
- Seek bar supports pointer click/drag and keyboard: Left/Down −5 s, Right/Up
  +5 s, PageDown −10 s, PageUp +10 s, Home 0, End duration. It exposes slider
  ARIA values and current/total time.
- Playback errors show "Unable to play this track".
- Fullscreen toggles a full-viewport player layout and requests native browser
  fullscreen when available; Esc/browser exit synchronizes the UI state.

### Playlist panel

- Opens from the playlist button, closes with its close button, Escape, or an
  outside pointer. The active row is marked with `aria-current`.
- Rows show cover, title, artist/genre, duration, and a remove button. Missing
  durations are probed from the audio metadata in the browser and cached.
- Selecting a row plays that track; selecting the current row resumes it.
  Remove deletes one row; Clear empties the queue; empty state is "Queue is
  empty".
- Rows are keyboard-focusable; Enter/Space selects.

### Lyrics

- Tracks with `hasLyrics` fetch canonical
  `[text, speed, delay]` rows from `GET /api/files/{id}/lyrics`.
- The view shows a scrollable lyric list, highlights the active line, animates
  progress through the line, auto-scrolls (respecting reduced motion), and
  seeks when a line is clicked. Empty tracks show "No lyrics available".
- Backend and browser parsers support the same plain text, LRC, JSON-ish, and
  canonical row formats.

### Transcript downloads

- The transcript button is enabled only when the current track has lyrics.
- Its menu offers **JSON**, **LRC**, and **Plain text**, each fetched from
  `GET /api/files/{id}/lyrics/transcript?format=...` as authenticated blobs. The
  menu closes on an outside click or Escape.
- The download filename is derived from the original filename/title and the
  selected extension; success shows "Transcript downloaded as ..." and failures
  show a toast.

### Fullscreen, minimize, and lifecycle

- **Fullscreen** fills the viewport and optionally uses native fullscreen.
- **Minimize** exits fullscreen, closes the playlist, hides the dialog, and
  leaves the player in the media dock with playback continuing.
- The dialog close button hides the player but does not stop audio; the dock
  entry remains. Closing the dock entry runs `shutdown()`, which stops audio,
  closes panels, exits fullscreen, and removes the dock entry.
- Playing/pausing updates the dock title, artist, cover, and play state. Opening
  any other player pauses this one.

### Audio editor

- Opened by the player edit button, or automatically after a music upload in
  setup mode. The edit button is visible to every role; saving requires
  `files.edit`, so clients receive `403` from the server.
- Five steps: **The song**, **Style**, **Cover**, **Lyrics**, **Review**.
  Back/Next move between steps; Skip is available only for Cover and Lyrics;
  Save is the final action.
- **The song:** title, artist, album, release year.
- **Style:** genre and theme.
- **Cover:** choose JPEG/PNG/WebP/GIF under 8 MB, preview it, or remove the
  current cover. The preview uses an object URL that is revoked on close.
- **Lyrics:** paste text or load `.lrc`, `.txt`, or `.json`; import converts LRC,
  plain text, JSON-ish rows, and canonical rows. LRC title/artist/album tags are
  imported into the corresponding fields when present. Each editable row has
  text, speed (seconds per character), and start time; rows can be added,
  removed, and sorted by start. **Auto-estimate timing** spreads lines over the
  probed/known song length. Row count and conversion status are shown.
- **Review:** summarizes artist, album, year, genre, theme, cover state, and
  lyric line count.
- Saving sends `PATCH /api/files/{id}` for all metadata fields, then
  `PUT /api/files/{id}/cover` for a new image or
  `DELETE /api/files/{id}/cover` when an existing cover was removed, and then
  `PUT /api/files/{id}/lyrics` when the lyrics step was loaded. The current
  track refreshes cover/theme/profile/lyrics/dock after saving.

| Access point | Permission | Used by |
|---|---|---|
| `GET /api/files?type=music&per_page=100&page=N` | `files.read` | Queue loading |
| `GET /api/files/{id}/stream` | `files.read` | Audio playback, duration probing |
| `GET /api/files/{id}/cover` | `files.read` | Profile, playlist rows, theme extraction, editor preview |
| `GET /api/files/{id}/lyrics` | `files.read` | Synced lyrics and editor load |
| `GET /api/files/{id}/lyrics/transcript?format=` | `files.read` | Transcript download |
| `PATCH /api/files/{id}` | `files.edit` | Editor metadata save |
| `PUT /api/files/{id}/cover` | `files.edit` | Editor cover upload |
| `DELETE /api/files/{id}/cover` | `files.edit` | Editor cover removal |
| `PUT /api/files/{id}/lyrics` | `files.edit` | Editor lyrics save |

## 7. Settings

Sources: `frontend/static/js/components/settings.js`, `frontend/static/js/app.js:142-288,
483-507, 601-703`.

The page is admin-only. Clients do not get the Settings link or page; direct
hash access is reset to Home. `GET /api/settings` is readable by clients but
returns a trimmed view without paths.

### Platform

- Editable platform name, maximum 40 characters. Saving updates the whole
  application brand, document title, and page metadata. Empty names are ignored.

### Storage

- Lists server-provided storage candidates with path, valid-layout and
  read-only/writable flags. One candidate can be selected, or a custom path can
  be entered.
- Saving storage also sends the current platform name. A restart-required result
  is reported clearly; the app then offers cache migration when the server's
  dry run reports HLS/photo cache moves.
- Changing storage is server-persisted; the current process keeps using the
  previous storage until restart.

### Libraries

- Lists built-in and custom libraries. Each row exposes display name,
  extensions, storage folder, Managed/Linked mode, and **Scan**. Custom rows also
  have **Remove**. Name and extension fields use free text; the folder field
  suggests OS-native roots.
- **Add library** accepts name, space/comma-separated extensions, optional
  folder, Remix Icon class with live preview, and Managed/Linked mode.
- Saving libraries sends the complete category configuration. If roots changed,
  a `409` returns a relayout preview; the UI confirms with file counts, bytes,
  and from/to paths, warning that managed files move and linked files stay in
  place. Confirming retries with `confirm_relayout: true`.
- Removing a custom library uses `DELETE /api/categories/{id}`. A `409` asks for
  confirmation to remove the library while leaving indexed files, then retries
  with `?force=true`.
- **Scan** indexes a category with
  `POST /api/library/scan?category=<id>` and reports the number of new files.

### Users

- Admin-only user list with add form (username, password, role), role changes,
  password reset (minimum 8 characters), enable/disable, and delete.
- The current account is marked "you"; its disable/delete controls are disabled.
  The server also protects the last enabled admin. Role changes revert visually
  if the update fails. Status messages report success or backend errors.

### Transcoding / HLS

- Editable max concurrent conversions, memory cap per conversion in MB
  (`0` disables), x264 CPU-fallback threads, x264 lookahead frames, and x264
  preset (default or server-provided presets).
- The server supplies current values, defaults, presets, and numeric ranges;
  the inputs receive those ranges. Saving applies to the next conversion without
  a restart.

### Browser defaults

- Local-only view (grid/list), items per page (12/24/48/96), and sort order.
  Changes apply immediately and are stored in `localStorage` under
  `filey.prefs`.

### Cache migration

- After a storage change, the UI runs
  `POST /api/library/migrate?dry_run=true`. If moves are reported, a confirmation
  offers **Not now** or **Migrate now**; the latter calls
  `POST /api/library/migrate`.

| Access point | Permission | Used by |
|---|---|---|
| `GET /api/settings` | `files.read` | Page bootstrap; full admin view |
| `POST /api/settings` | `settings.manage` | Name, storage, libraries, HLS |
| `GET /api/categories` | `files.read` | Drawer/settings refresh |
| `POST /api/categories` | `library.manage` | Add library |
| `DELETE /api/categories/{id}?force=` | `library.manage` | Remove library |
| `POST /api/library/scan?category=` | `library.manage` | Scan library |
| `POST /api/library/migrate?dry_run=true` | `settings.manage` | Migration preview |
| `POST /api/library/migrate` | `settings.manage` | Run migration |
| `GET /api/users` | `users.manage` | User list |
| `POST /api/users` | `users.manage` | Add user |
| `PATCH /api/users/{id}` | `users.manage` | Role, password, disabled state |
| `DELETE /api/users/{id}` | `users.manage` | Delete user |

## 8. Info guide and library statistics

Sources: `frontend/static/js/app.js:472-481, 741-909`,
`frontend/static/js/components/guide.js`.

- The Info page is available to every signed-in role. It replaces the gallery
  with a responsive grid of guide cards. Sort/filter/view controls and pagination
  are hidden.
- Ten guide cards: **Get started**, **Search**, **Play media**,
  **Music and lyrics**, **Manage files**, **Browse and sort**, **Library
  storage**, **Storage**, **Accounts and roles**, and **About**.
- Each card shows a short description and up to three related icons. Activating
  the card opens a native `<dialog>` with the full guide. Close with the button,
  Escape, or a click on the backdrop outside the dialog.
- **Storage** shows the configured library location, total files, built-in
  counts, custom-library counts, HLS cache bytes, and free space. Values are
  fetched when the page renders; cache sizes and free space are formatted as
  bytes.
- **About** shows the platform name, the API version string `1.1`, a static list
  of endpoint names (`/api/health`, `/api/discovery`, `/api/files`,
  `/api/settings`, `/api/stats`), and a link-like instruction to open Settings.
  The health/discovery endpoints are informational text here, not UI requests.
- Custom libraries receive a live count row in the Storage guide from the
  category registry.

| Access point | Permission | Used by |
|---|---|---|
| `GET /api/stats` | `files.read` | Live storage and count statistics |
| `GET /api/settings` | `files.read` | Platform name, storage location, categories |
| `GET /api/categories` | `files.read` | Library drawer; category counts also arrive via settings |

`POST /api/stats`, `/api/health`, and `/api/discovery` are not called by this
frontend.

## 9. Shared dialogs, drawers, menus, and notifications

Sources: `frontend/static/js/components/modal.js`, `confirm.js`, `rename.js`,
`context_menu.js`, `library_drawer.js`, `action_drawer.js`, `notify.js`.

- **Modal.** Builds a backdrop and `role="dialog" aria-modal="true"` panel.
  Closes via its X, backdrop click, or Escape. It can minimize without running
  its close callback. When a native-fullscreen music dialog is active, child
  modals are reparented into the fullscreen backdrop so they remain visible.
- **Confirmation dialog.** Renders a title, body, and option buttons with
  optional danger styling, resolves to the selected value, and resolves `null`
  when dismissed. Used for linked-file deletion, library relayout, and cache
  migration.
- **Rename dialog.** Separate form with focus/select on open, submit on Enter,
  cancel, Escape, and backdrop dismissal.
- **Context menu.** Positioned at the pointer, clamped to the viewport, closed by
  outside click/contextmenu/mouseleave/item click.
- **Library drawer.** Dialog with title, optional filter, responsive tile grid,
  counts, active state, and empty message.
- **Action drawer.** Dialog with focusable action tiles; closes before running
  the action. Admin actions are Upload, Clean library, and Stop all conversions.
- **Notifications.** Toasts stack in the bottom/right notification area, show an
  informational message by default, can be styled by type, auto-dismiss after
  2.2 seconds, and have a manual dismiss button.
- **Busy states.** Login, upload, and editor save change button text/disable
  controls while requests are pending. Settings sections show inline status
  messages.

## 10. Keyboard, focus, and accessibility behavior

- `/` focuses library search when focus is not in an input, textarea, or select.
- Escape clears search, closes dialogs, the playlist, the transcript menu, the
  rename dialog, and the library/action drawers.
- Cards support Enter/Space; playlist rows support Enter/Space.
- Seek bar supports arrow keys, Page Up/Page Down, Home, and End.
- Dialogs expose dialog semantics and labels; drawers/dialog actions receive
  initial focus where implemented. The library drawer focuses its filter (when
  shown) or first tile; the action drawer focuses its first tile.
- Progress slider exposes `aria-valuemin`, `aria-valuemax`, `aria-valuenow`, and
  `aria-valuetext`.
- Toast close buttons, dock launcher expanded state, playing state, playlist
  active state, and cover alt text are labeled.
- The lyrics auto-scroller and dock animation respect
  `prefers-reduced-motion`.
- Responsive layouts collapse the gallery to two columns on small screens,
  stack guide/info panels, reduce settings grids, and switch the media dock and
  player to compact layouts.

The shared `Modal` does not implement a focus trap; native `<dialog>` guide
panels use browser dialog behavior.

## 11. Local browser state

- **Auth state:** in memory (`authState.user`, CSRF token, setup flag); the
  session itself is an HTTP cookie.
- **Preferences:** `localStorage` key `filey.prefs` with `sort`, `perPage`, and
  `view`. `perPage` is clamped to 1-96 on load even though Settings offers
  12/24/48/96.
- **Page cache:** in-memory map keyed by page type, sort, filter, page size,
  page number, and query. Cleared on reload, sign-out, unauthorized reset, app
  start, and page-size changes.
- **Facet cache:** in-memory `facetsLoaded` flag; reset on hash navigation and
  reload.
- **Music queue:** in-memory only; not persisted across reloads.
- **Duration cache:** in-memory browser metadata probe cache; failed probes are
  removed so they can retry.
- **Theme color cache:** in-memory dominant-color cache keyed by cover URL.
- **Object URLs:** cover previews are revoked on editor close; transcript blobs
  are revoked after download.

## 12. Complete API access map

### Endpoints invoked by the UI

| Method | Path | Permission | UI feature |
|---|---|---|---|
| GET | `/api/auth/me` | Public | Session boot / setup detection |
| POST | `/api/auth/login` | Public | Login |
| POST | `/api/auth/logout` | Session | Sign out |
| GET | `/api/settings` | `files.read` | Branding, storage, HLS, categories, Info |
| POST | `/api/settings` | `settings.manage` | Name, storage, libraries, HLS |
| GET | `/api/users` | `users.manage` | Settings user list |
| POST | `/api/users` | `users.manage` | Add user |
| PATCH | `/api/users/{id}` | `users.manage` | Role, password, enable/disable |
| DELETE | `/api/users/{id}` | `users.manage` | Delete user |
| GET | `/api/categories` | `files.read` | Library drawer/settings refresh |
| POST | `/api/categories` | `library.manage` | Add library |
| DELETE | `/api/categories/{id}?force=` | `library.manage` | Remove library |
| POST | `/api/library/scan?category=` | `library.manage` | Scan library |
| GET | `/api/library/audio/facets` | `files.read` | Music filter |
| GET | `/api/stats` | `files.read` | Info storage statistics |
| GET | `/api/files` | `files.read` | Browse, search, queue, filters |
| POST | `/api/library/migrate?dry_run=true` | `settings.manage` | Cache migration preview |
| POST | `/api/library/migrate` | `settings.manage` | Run cache migration |
| POST | `/api/upload` | `files.upload` | Upload dialog |
| POST | `/api/clean` | `maintenance.run` | Clean library |
| GET | `/api/files/{id}/view` | `files.read` | Photo viewer |
| GET | `/api/files/{id}/thumbnail` | `files.read` | Photo cards |
| GET | `/api/files/{id}/stream` | `files.read` | Audio/video playback, duration probes |
| GET | `/api/files/{id}/download` | `files.read` | Download / Open for `other` |
| PATCH | `/api/files/{id}` | `files.edit` | Rename, audio editor metadata |
| DELETE | `/api/files/{id}?delete_source=` | `files.delete` | Delete linked or managed file |
| GET | `/api/files/{id}/cover` | `files.read` | Music artwork and theme |
| PUT | `/api/files/{id}/cover` | `files.edit` | Editor cover upload |
| DELETE | `/api/files/{id}/cover` | `files.edit` | Editor cover removal |
| GET | `/api/files/{id}/lyrics` | `files.read` | Synced lyrics / editor |
| GET | `/api/files/{id}/lyrics/transcript?format=` | `files.read` | Transcript download |
| PUT | `/api/files/{id}/lyrics` | `files.edit` | Editor lyrics save |
| POST | `/api/hls/cancel` | `maintenance.run` | Stop all conversions |
| POST | `/api/hls/clear` | `maintenance.run` | Clean library HLS cache |
| GET | `/api/hls/{id}/stream.m3u8` | `files.read` | Generic HLS playback |
| GET | `/api/hls/{id}/{segment}` | `files.read` | HLS.js segment fetch |
| POST | `/api/hls/{id}/pause` | `maintenance.run` | Admin pause conversion |
| POST | `/api/hls/{id}/resume` | `maintenance.run` | Admin resume conversion |
| POST | `/api/hls/{id}/cancel` | `maintenance.run` | Admin cancel conversion |

### Endpoints present but not invoked by the UI

| Method | Path | Reason |
|---|---|---|
| GET | `/` | Static-app shell is served separately in split mode; combined mode loads the document directly |
| GET | `/api/health` | Mentioned in Info text only |
| POST | `/api/auth/setup` | First admin is created by the server CLI; login panel shows the command |
| GET | `/api/search` | UI search uses `GET /api/files?q=` instead |
| POST | `/api/stats` | UI reads stats with GET |
| POST | `/api/library/audio/rescan` | No rescan control in the current UI |
| GET | `/api/files/{id}/preview` | Viewer chooses `view` or `stream` directly |
| POST | `/api/files/{id}/hls` | HLS conversion starts implicitly from the playlist GET |
| GET | `/api/files/{id}/hls/status` | No status polling in the current UI |
| POST | `/api/files/{id}/hls/{pause\|resume\|cancel}` | UI uses the compatibility `/api/hls/{id}/...` routes |
| GET | `/api/files/{id}/hls/stream.m3u8` | UI uses `/api/hls/{id}/stream.m3u8` |
| GET | `/api/files/{id}/hls/{segment}` | UI HLS.js uses `/api/hls/{id}/{segment}` |
| GET | `/api/hls_status/{id}` | Compatibility route; no UI polling |
| POST | `/api/categories/{id}/scan` | UI uses `/api/library/scan?category=` |

## 13. Current UI boundaries

These are deliberate or current limitations, not missing documentation:

- No open registration, email password reset, or self-service password change.
  Admins create accounts and reset passwords in Settings.
- Upload accepts one file per operation.
- `other` files open by downloading; there is no inline generic preview.
- Only photo cards use thumbnails; music/video cards use type icons.
- The music queue is not persisted; the `Playlist.shuffle()` method exists but
  no shuffle control is exposed in the UI.
- The music edit button is visible to all roles, while save operations require
  `files.edit`; clients receive `403`.
- The Info "About" panel shows a hard-coded API version `1.1` and endpoint list.
- The shared `Modal` has dialog labels but no focus trap.
- Music playback continues when the player dialog is closed; use the dock's
  close control to stop and remove it.
- The music player uses browser-native fullscreen when available and falls back
  to a viewport-filling CSS layout when it is refused.
