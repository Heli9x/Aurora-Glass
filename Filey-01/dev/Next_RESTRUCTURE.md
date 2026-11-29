# Filey Restructure Plan

This document defines the target structure and migration plan for evolving the
current `Filey-01` application. It is an incremental architectural evolution,
not a recommendation to rewrite or replace the implementation in one phase.

Use [ARCHITECTURE_SURVEY.md](ARCHITECTURE_SURVEY.md) for the current-state
description. Use [API.md](API.md) for the existing HTTP contract and
[FRONTEND.md](FRONTEND.md) for current UI/API ownership.

## 1. Guiding principles

The restructure should preserve these properties:

1. **UUID pointer identity remains stable.**
   Pointer files at `<storage>/<category>/<uuid>.json` remain valid and
   compatible with existing installations.

2. **Existing HTTP routes remain compatible.**
   Route names, public response fields and route permissions must not change
   merely because the internal composition changes.

3. **Managed and linked media remain distinct.**
   Managed files may be moved or deleted by Filey. Linked files remain owned
   by their external source location; relayout and deletion require separate
   behavior.

4. **Configuration and data remain recoverable on disk.**
   JSON configuration, pointer records and generated caches must remain
   inspectable and restorable without a database.

5. **Generated caches remain disposable.**
   Photos and HLS output are derived resources. They must not become the only
   copy of media or the source of identity.

6. **Auth and CSRF behavior remain enforced centrally.**
   Route authorization is not delegated to optional engine code.

7. **Combined and split deployments remain supported.**
   The same domain implementation must support Flask-hosted UI and API-only
   static UI modes.

8. **Progress is incremental.**
   Every phase must be reviewable, testable and releasable without a full
   data migration or frontend rewrite.

## 2. Target conceptual structure

The target separates long-lived kernel concerns from replaceable media
capabilities. It does not imply separate processes or containers.

```text
Aurora UI runtime
  -> capability discovery
  -> navigation and component lifecycle
  -> Filey HTTP API client

API adapters / Flask routes
  -> request validation
  -> session and CSRF handling
  -> route authorization
  -> capability dispatch
  -> response compatibility

Filey kernel
  -> application lifecycle
  -> configuration
  -> authentication policy
  -> storage services
  -> cache services
  -> logging and audit
  -> capability registry

Media infrastructure
  -> category and library registry
  -> UUID pointer repository
  -> managed and linked source resolution
  -> library scanning
  -> upload and relayout operations

Built-in media capabilities
  -> audio metadata and assets
  -> photo derivatives
  -> movie/HLS processing
  -> cleanup
```

"Aurora" is the browser UI runtime, not a separate implementation in the
current repository. In the first stages it is primarily the existing
`frontend/static/js/app.js` shell plus specialized components. It can later own
capability discovery and dynamic UI loading without requiring a new backend
process.

## 3. Kernel service boundaries

The kernel should be explicit code structure, not a public plugin system at the
start.

### Application kernel

Own:

- Flask application creation or app-factory initialization.
- Environment and storage-root resolution.
- Configuration loading.
- Service construction and shutdown.
- Capability registration.
- Kernel health and lifecycle.

The module-level objects in `server.py` should become explicit dependencies
passed to routes and services. This does not require Flask-free domain modules.

### Auth service

Own:

- Account storage and password verification.
- Sessions and CSRF.
- Roles and permissions.
- Setup policy.
- Login rate limiting.
- Audit writing.

Keep `ROUTE_PERMISSIONS` and route decorators during migration. Introduce
capability permissions as an additional policy input only after existing route
permissions can be satisfied unchanged.

Every protected route must still produce `401`, `403` or `503` consistently.

### Storage service

Own:

- Storage-root resolution.
- Configuration access.
- Managed source directories.
- Pointer directory access.
- External source resolution.

It must not assume that every media file is beneath the storage root.

### Cache service

Own:

- Cache directory allocation.
- Cache invalidation.
- Cleanup policy.
- Disk-size and age enforcement.
- Derived resource lifecycle.

A cache service is infrastructure, not a policy engine for image or HLS output.
It should receive keys and cache roots from media capabilities and not know
about pointer business data.

### API adapter

Own:

- Flask route registration.
- HTTP status and response compatibility.
- Request validation.
- Session/CSRF integration.
- Capability dispatch.
- Public API version and discovery.

The API adapter is an HTTP boundary, not the place for library indexing,
metadata merging or transcoding policy.

### Media infrastructure

Own:

- Category and library registry.
- UUID pointer repository.
- Public-record assembly.
- Upload, scan and relayout operations.
- Search, filtering and pagination.
- Managed and linked source semantics.

Specialized processing remains behind capability interfaces. Media
infrastructure should resolve and protect the source file before dispatching
it to a capability.

## 4. Media capabilities

A media capability is a bounded implementation of a media-specific operation.
It is not initially a separately deployable process or third-party plugin.

The first built-in capabilities map from the current modules:

| Capability | Current implementation |
|---|---|
| Audio metadata and assets | `backend/audio/` |
| Photo derivatives | `backend/photos/` |
| Movie/HLS processing | `backend/video/` |
| Library cleanup | `backend/library/cleanup.py` |

Each capability should expose:

- A stable capability ID.
- Semantic capability version.
- Supported media types and MIME patterns.
- Supported operations.
- Required kernel services.
- Required permissions.
- Health and shutdown behavior.

Example conceptual manifest:

```text
id: filey.audio
version: 1.x
media_types: [music]
mime_patterns: [audio/*]
operations:
  - metadata.read
  - metadata.update
  - cover.read
  - cover.update
  - lyrics.read
  - lyrics.update
  - transcript.export
required_permissions:
  - files.read
  - files.edit
required_services:
  - storage
  - pointer_repository
  - audit
```

Manifests are descriptive registration data. They must not execute arbitrary
code or grant filesystem/network access.

## 5. Registry and discovery

The kernel should maintain an in-process capability registry. Registration
may happen from the application composition root or a startup manifest.

The registry should answer:

- Which capabilities support a media type or operation.
- Whether one or multiple capabilities match.
- Which required permissions apply.
- Which API contract version is implemented.
- Whether a capability is healthy and available.
- What fallback behavior is permitted.

Discovery is initially read-only and internal. Do not expose arbitrary plugin
code or implementation paths through public API discovery.

Example association:

```text
movies category -> filey.movie
music category -> filey.audio
photos category -> filey.photo
```

The association must remain separate from category identity. A category can
be relisted or renamed without treating the category ID as a capability ID.

Multiple capabilities may support the same media type. Ambiguous associations
must return an explicit configuration error rather than choosing silently.

## 6. UI evolution

The browser application should evolve in layers:

1. Preserve `frontend/static/js/app.js` as the application shell.
2. Keep existing classic-scope components behind their current global names.
3. Preserve the existing music bridge and specialized player behavior.
4. Add capability discovery to the API adapter.
5. Move navigation and component registration behind explicit interfaces.
6. Split built-in media UIs into loadable UI capability modules.
7. Add third-party UI support only after security and lifecycle rules exist.

The existing `frontend/index.html` script order remains compatible until module loading
and bundling are intentionally introduced. The first UI migration should not
change script loading merely to satisfy the target architecture.

The UI should depend on capability IDs and API contracts, not on Python module
names or server implementation paths.

## 7. HLS lifecycle boundary

HLS is not only a cache. `HlsManager` is a process-local background job runtime
with:

- Conversion threads.
- Active `ffmpeg` processes.
- Concurrency slots.
- Pause, resume and cancel state.
- Cache markers and source timestamps.
- Sweeper and cleaner threads.
- Restart recovery state.

Extraction must preserve or explicitly replace these behaviors. A cache service
must not absorb conversion process management.

HLS extraction should introduce a job/lifecycle interface with:

- Start and status.
- Pause and resume.
- Cancel.
- Source change detection.
- Playlist readiness.
- Cache retention.
- Shutdown and process cleanup.
- Concurrency and resource limits.

The initial implementation may remain in-process. Move HLS to external workers
only after durable job state and process restart behavior exist.

## 8. Pointer and filesystem compatibility

The pointer repository should remain the compatibility boundary for media
identity.

Required behavior:

- Preserve bare UUID IDs and pointer filenames.
- Preserve pointer/config JSON fields accepted by current readers.
- Add new fields only with tolerant readers.
- Invalidate public in-memory media caches after pointer mutation.
- Keep source resolution deterministic for managed and linked records.
- Preserve public `public_record()` field shapes.
- Record partial-operation state or compensation before operations that mutate
  external files or generated assets.

The first repository interface should be thin:

```text
read_pointer(id)
write_pointer(id, data)
find(id)
list()
resolve_source(record)
invalidate()
```

Do not replace JSON pointers with a database until migration, backup,
rollback and external-root compatibility are demonstrated.

## 9. Auth compatibility

Authorization should evolve in this order:

1. Preserve the existing role and permission model.
2. Extract policy evaluation behind a kernel auth interface.
3. Keep route decorators and `ROUTE_PERMISSIONS` synchronized.
4. Map existing route permissions to capability permissions.
5. Add capability-specific permission checks for dynamic operations.
6. Keep setup-required, unauthenticated and forbidden behavior stable.
7. Add capability discovery only after auth policy is explicit.

Auth must never be a permission callback supplied by optional engine code.
Capability manifests may declare required permissions, but the kernel resolves
and enforces them.

## 10. API compatibility

Existing `/api/...` routes are stable until a deliberate deprecation cycle.
Internal extraction must not depend on route-name changes.

For capability operations, add namespaced capability IDs and contract versions
before introducing plugin-specific public URLs. Discovery should expose:

- Stable capability ID.
- Contract version.
- Supported operations.
- Required permissions.
- API availability state.

Do not expose:

- Python module names.
- Filesystem paths.
- Internal cache locations.
- Arbitrary manifest implementation fields.

Major capability contract changes require:

1. A versioned contract or operation name.
2. Characterization tests for existing behavior.
3. A compatibility period.
4. Explicit fallback or removal behavior.

## 11. Third-party engine policy

Third-party engine support is a separate product milestone. Do not schedule it
as part of the first extraction.

Before dynamic third-party code is loaded, define:

- Package and signature verification.
- Trust and allow-list policy.
- Permission declarations and enforcement.
- Sandboxing or process isolation.
- Filesystem and network access rules.
- Resource limits.
- Health and crash handling.
- Upgrade, rollback and uninstall behavior.
- Secret access.
- Audit behavior.
- Revocation and recovery from broken engines.

The first milestone should support only built-in capabilities registered by
trusted application code.

## 12. Incremental migration roadmap

**First implementation milestone completed:** the browser shell and assets
are organized under `frontend/`, while public `/static/...` URLs remain
unchanged. Combined deployment serves `frontend/`; split deployment packages
and serves only the UI files.

### Phase 0: Characterization

Before extraction:

- Capture auth and permission behavior.
- Capture public-record and pointer behavior.
- Capture linked and managed relayout behavior.
- Capture HLS status, pause, resume and cancel behavior.
- Capture split-deployment and CORS behavior.
- Snapshot route coverage and response shapes.

### Phase 1: Application initialization

**Completed:** `server.py:create_app()` constructs auth, storage, library,
photo, audio, HLS and cleanup services explicitly and stores them in
`app.extensions['filey']`. Route decorators now collect route functions so each
factory-created app can register the same route map with unchanged endpoint
names. Module globals remain compatibility aliases, and HLS cache callbacks are
bound to the factory-local library. HLS background threads expose `shutdown()`.

Remaining Phase 1 work:

- Move factory-created services out of mutable module globals once route modules
  no longer depend on those aliases.
- Add explicit application-level shutdown beyond HLS thread cleanup.

### Phase 2: Route extraction

- Move route functions into blueprints or route modules.
- Preserve every endpoint function name used by auth tests.
- Preserve `ROUTE_PERMISSIONS`.
- Keep existing URLs and public response fields unchanged.
- Add route-module tests before moving each route group.

### Phase 3: Kernel service interfaces

- Add explicit interfaces for auth, storage, cache and pointer access.
- Use thin adapters over current implementations.
- Pass services through route constructors or application extensions.
- Avoid framework-independent rewrites before behavior is captured.

### Phase 4: Capability registry

- Register audio, photo and movie capabilities in the composition root.
- Associate capabilities with media types and operations.
- Expose internal discovery only.
- Do not change public routes yet.

### Phase 5: API dispatch

- Extract request validation and response helpers.
- Dispatch capability operations behind existing route URLs.
- Preserve route authorization and public response fields.
- Add capability contract tests.

### Phase 6: Media repository boundary

- Introduce the pointer repository interface.
- Keep JSON as the current implementation.
- Centralize source resolution and cache invalidation.
- Add partial-failure and relayout tests.

### Phase 7: Cache and HLS extraction

- Separate cache allocation from HLS job orchestration.
- Define HLS lifecycle and shutdown contracts.
- Preserve process-local threads initially.
- Characterize restart recovery and cancellation.

### Phase 8: Audio UI capability pilot

- Keep the existing generic player and music bridge.
- Register an audio UI capability with the browser shell.
- Introduce capability navigation and manifest loading.
- Preserve direct `/stream`, `/cover`, `/lyrics` and transcript behavior.
- Leave third-party UI loading disabled.

### Phase 9: Remaining media UIs

- Integrate photo and movie/HLS UI behavior as capabilities.
- Preserve generic media-player behavior.
- Remove only old bridges that have complete replacements and tests.

### Phase 10: Third-party support

Implement plugin support only after:

- Trust and package verification.
- Permission enforcement.
- Isolation or sandboxing.
- Lifecycle and health handling.
- Upgrade, rollback and uninstall behavior.
- Contract-compatibility tests.

## 13. Validation gates

Do not advance to the next phase without:

- Route matrix tests passing.
- Auth, setup, CSRF and session tests passing.
- Linked and managed media tests passing.
- Pointer and public-record compatibility tests passing.
- Cache cleanup and HLS status tests passing.
- Split UI/API tests passing.
- Existing installer and start-mode tests passing.
- Node frontend syntax and behavior tests passing.

After every backend extraction phase, run at least:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python3 -m unittest discover -s tests -v
node --test tests/test_guide_frontend.mjs tests/test_music_frontend.mjs
node --check frontend/static/js/app.js
node --check frontend/static/js/music/player.js
node --check frontend/static/js/music/lyrics.js
node --check frontend/static/js/music/editor.js
node --check frontend/static/js/music/bridge.js
```

## 14. Non-goals

This restructure does not initially require:

- A SQL database.
- A distributed task queue.
- Kubernetes or containers.
- Microservices.
- A JavaScript framework or bundler.
- Object storage.
- A remote identity provider.
- Dynamic third-party plugin execution.
- Replacing the pointer JSON index.

These may become appropriate later, but they should follow measured
limitations rather than establish a new architecture before current behavior
has been extracted and verified.

## 15. Target state

The revised target is a modular monolith:

- Flask remains the initial process and HTTP platform.
- Domain services remain in-process.
- JSON pointers remain the media index.
- The filesystem remains the source and cache substrate.
- Kernel services own configuration, auth, storage and lifecycle.
- Media capabilities own metadata, derivative generation and specialized
  processing.
- The browser shell owns UI orchestration and consumes capability contracts.
- API routes remain the public compatibility boundary.
- Third-party engines are a future extension requiring isolation and trust.

This structure improves separability without discarding the working storage,
auth, deployment and media behavior already present in Filey.
