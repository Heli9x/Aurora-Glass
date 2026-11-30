# Aurora Hub architecture

Aurora Hub is a frontend-owned shell that runs under its own local virtual
server. It reuses the Filey API 1.1 contract but does not expose Filey's page
shell as the primary UI. Backend routes, endpoint names, permissions, pointer
shape, and response fields are frozen by this plan.

## Decisions

- The Hub and every subservice are served from the same Aurora server origin.
- Subservices are separate frontend modules, not iframes and not backend
  plugins. They are mounted into Hub-owned DOM slots.
- `/services/<id>/` and paths below it are client-side deep links. The server
  returns the Aurora shell for any known service id and leaves route handling
  to that subservice.
- `/services/<id>/assets/...` is reserved for subservice-owned static assets.
- `/aurora/static/...` is reserved for Hub-owned static assets.
- `/api/...` remains the Filey API. The Aurora server proxies it to a real
  backend in split mode and serves read-only mock data in preview mode.
- The existing Filey UI remains available as a compatibility fallback. Aurora
  does not require changes to Filey routes or response bodies.
- Capability and permission data come from `/api/discovery`. Missing required
  capabilities or permissions disable the affected subservice card.
- Only trusted, packaged frontend modules are loaded. Dynamic third-party code
  is not supported.

## URL map

| Path | Owner | Purpose |
|---|---|---|
| `/` | Hub | Hub dashboard |
| `/hub` | Hub | Hub dashboard alias |
| `/aurora/static/...` | Hub | Hub scripts and styles |
| `/services/movie-lab/...` | Movie Lab | Movie discovery and playback slice |
| `/services/music-studio/...` | Music Studio | Reserved capability slot |
| `/services/photo-lab/...` | Photo Lab | Reserved capability slot |
| `/services/<id>/assets/...` | Subservice | Subservice-owned static assets |
| `/api/...` | Filey API | Unchanged API 1.1 surface |

## Subservice contract

A packaged subservice exports a manifest and a factory:

```js
export const manifest = {
    id: 'movie-lab',
    version: '0.1.0',
    label: 'Movie Lab',
    mediaTypes: ['movies'],
    mimePatterns: ['video/*'],
    operations: ['viewer.open', 'hls.status'],
    requiredCapabilities: ['filey.movie'],
    requiredPermissions: ['files.read'],
    routes: ['/', '/open/:id'],
    assets: [],
    slot: 'service-root'
};

export function createSubservice(context){ /* ... */ }
```

The context contains:

- `apiFetch` and `API_BASE` from the shared runtime config.
- `authState`, `setAuthUser`, `clearAuthUser`, and `isAdmin`.
- `capabilities` from `/api/discovery`.
- `path`, the subservice-relative path after `/services/<id>`.
- `root`, the DOM element owned by the subservice while active.

Subservices may call only the Filey API through `apiFetch`. They must not read
pointer files, generate their own auth headers, or assume a backend hostname.
They receive user/auth state from the Hub and render into their own root.

## Lifecycle

1. Hub loads `/api/discovery` and `/api/auth/me`.
2. Hub computes available subservices from manifests, server capabilities,
   media types, and auth state.
3. On navigation, Hub calls `deactivate()` on the previous subservice.
4. Hub imports the next subservice module and calls `createSubservice(context)`.
5. Hub calls `activate(context)`; the subservice renders into `context.root`.
6. On `popstate` or explicit navigation, repeat from step 3.

Activation failures are shown in the Hub shell and do not replace the whole page.
A missing API, capability, or permission is a disabled state, not a hard error.

## Compatibility and backend changes

No backend changes are required for the first slice. `/api/files?type=movies`
supplies Movie Lab records, and existing HLS endpoints remain the playback
route. If a future subservice needs a new backend operation, update
`dev/API.md`, `ROUTE_PERMISSIONS`, and route tests before adding the route.

## Development and release

Use `./start.sh -aurora` for mock data and `./start.sh -aurora-split` for a
local Filey API backend. Static hosts must rewrite known `/services/<id>/...`
paths to `/aurora/index.html`. The UI release packages `frontend/aurora/` so
the Hub shell and subservice modules ship beside the compatibility UI.
