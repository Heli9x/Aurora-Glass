export const SERVICE_MANIFESTS = [
    {
        id: 'movie-lab',
        version: '0.1.0',
        label: 'Movie Lab',
        icon: 'ri-film-line',
        description: 'Browse movies, inspect metadata, and open a playback slice.',
        mediaTypes: ['movies'],
        mimePatterns: ['video/*'],
        operations: ['viewer.open', 'hls.status'],
        requiredCapabilities: ['filey.movie'],
        requiredPermissions: ['files.read'],
        routes: ['/', '/open/:id'],
        assets: [],
        module: '/aurora/static/js/subservices/movie_lab.js',
        slot: 'service-root'
    },
    {
        id: 'music-studio',
        version: '0.1.0',
        label: 'Music Studio',
        icon: 'ri-music-2-line',
        description: 'Reserved slot for the existing music subsystem.',
        mediaTypes: ['music'],
        mimePatterns: ['audio/*'],
        operations: ['viewer.open'],
        requiredCapabilities: ['filey.audio'],
        requiredPermissions: ['files.read'],
        routes: ['/'],
        assets: [],
        module: '/aurora/static/js/subservices/music_studio.js',
        slot: 'service-root'
    },
    {
        id: 'photo-lab',
        version: '0.1.0',
        label: 'Photo Lab',
        icon: 'ri-image-2-line',
        description: 'Reserved slot for photo derivatives and browsing.',
        mediaTypes: ['photos'],
        mimePatterns: ['image/*'],
        operations: ['viewer.open'],
        requiredCapabilities: ['filey.photo'],
        requiredPermissions: ['files.read'],
        routes: ['/'],
        assets: [],
        module: '/aurora/static/js/subservices/photo_lab.js',
        slot: 'service-root'
    }
];

function escapeHtml(value){
    return String(value == null ? '' : value).replace(/[&<>"']/g, (char) => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    })[char]);
}

function capabilityIds(capabilities){
    if (!Array.isArray(capabilities)) return [];
    return capabilities.map((item) => typeof item === 'string' ? item : item && item.id).filter(Boolean);
}

function hasPermission(manifest, user){
    if (!manifest.requiredPermissions || !manifest.requiredPermissions.length) return true;
    if (!user) return false;
    if (user.role === 'admin') return true;
    const granted = Array.isArray(user.permissions) ? user.permissions : [];
    return manifest.requiredPermissions.every((permission) => granted.includes(permission));
}

export function serviceIdFromPath(pathname, manifests = SERVICE_MANIFESTS){
    const parts = String(pathname || '').split('/').filter(Boolean);
    if (parts[0] !== 'services') return null;
    return manifests.some((item) => item.id === parts[1]) ? parts[1] : null;
}

export function serviceRelativePath(pathname){
    const parts = String(pathname || '').split('/').filter(Boolean);
    if (parts[0] !== 'services') return '/';
    return '/' + parts.slice(2).join('/');
}

export function availableServices(manifests = SERVICE_MANIFESTS, capabilities = [], user = null){
    const ids = capabilityIds(capabilities);
    return manifests.map((manifest) => {
        const reasons = [];
        if (!(manifest.requiredCapabilities || []).every((id) => ids.includes(id))){
            reasons.push('Missing server capability');
        }
        if (!hasPermission(manifest, user)){
            reasons.push('Missing permission');
        }
        return { ...manifest, enabled: reasons.length === 0, reasons };
    });
}

export class AuroraHub {
    constructor(options = {}){
        this.root = options.root || document.getElementById('aurora-root');
        this.services = options.services || SERVICE_MANIFESTS;
        this.capabilities = [];
        this.user = null;
        this.available = [];
        this.active = null;
        this.onNavigate = () => { this.navigate().catch((error) => this.showError(error)); };
    }

    async start(){
        this.renderBoot();
        const [discovery, auth] = await Promise.allSettled([this.loadDiscovery(), this.loadAuth()]);
        this.capabilities = discovery.status === 'fulfilled' ? discovery.value : [];
        this.user = auth.status === 'fulfilled' ? auth.value : null;
        this.renderShell();
        document.addEventListener('click', (event) => this.handleClick(event));
        window.addEventListener('popstate', this.onNavigate);
        if (!this.user){
            this.renderLogin();
            return;
        }
        await this.navigate();
    }

    async loadDiscovery(){
        const response = await apiFetch(`${API_BASE}/discovery`, { skipAuthHandling: true });
        if (!response.ok) throw new Error('Discovery is unavailable');
        const payload = await response.json();
        return payload.capabilities || [];
    }

    async loadAuth(){
        const response = await apiFetch(`${API_BASE}/auth/me`, { skipAuthHandling: true });
        if (response.status === 401) return null;
        if (!response.ok) throw new Error('Account check failed');
        const payload = await response.json();
        setAuthUser(payload.user, payload.csrf_token);
        return payload.user || null;
    }

    renderBoot(){
        this.root.innerHTML = '<section class="aurora-page"><p class="aurora-lede">Loading Aurora Hub...</p></section>';
    }

    renderShell(){
        this.available = availableServices(this.services, this.capabilities, this.user);
        const links = this.available.map((service) => (
            `<button class="aurora-link" data-aurora-route="/services/${escapeHtml(service.id)}/">${escapeHtml(service.label)}</button>`
        )).join('');
        this.root.innerHTML = `
            <header class="aurora-topbar">
                <div class="aurora-brand"><i class="ri-aurora-line"></i> Aurora Hub</div>
                <nav class="aurora-nav">
                    <button class="aurora-link" data-aurora-route="/">Home</button>
                    ${links}
                    <button class="aurora-link" data-aurora-signout="true">Sign out</button>
                </nav>
            </header>
            <section class="aurora-page" data-aurora-content></section>
        `;
        this.content = this.root.querySelector('[data-aurora-content]');
    }

    renderDashboard(){
        const cards = this.available.map((service) => `
            <button class="aurora-card" data-aurora-route="/services/${escapeHtml(service.id)}/" ${service.enabled ? '' : 'disabled'}>
                <i class="${escapeHtml(service.icon)}" aria-hidden="true"></i>
                <strong>${escapeHtml(service.label)}</strong>
                <span>${escapeHtml(service.description)}</span>
                ${service.enabled ? '' : `<span class="aurora-error">${escapeHtml(service.reasons.join('; '))}</span>`}
            </button>
        `).join('');
        this.content.innerHTML = `
            <p class="aurora-eyebrow">Frontend-owned workspace</p>
            <h1>One hub. Focused services.</h1>
            <p class="aurora-lede">Open a subservice to work with a media type. Every service uses the Filey API 1.1 contract and stays on this origin.</p>
            <div class="aurora-grid">${cards}</div>
            <p class="aurora-status">Backend routing is unchanged. Aurora owns navigation, deep links, and service activation.</p>
        `;
    }

    renderLogin(){
        this.content.innerHTML = `
            <p class="aurora-eyebrow">Local preview</p>
            <h1>Sign in to Aurora</h1>
            <p class="aurora-lede">Use any non-empty username and password in preview mode.</p>
            <form class="aurora-login">
                <label>Username<input name="username" autocomplete="username" required></label>
                <label>Password<input name="password" type="password" autocomplete="current-password" required></label>
                <button class="aurora-button" type="submit">Sign in</button>
                <p class="aurora-error" data-aurora-login-error hidden></p>
            </form>
        `;
        const form = this.content.querySelector('form');
        const error = this.content.querySelector('[data-aurora-login-error]');
        form.addEventListener('submit', async (event) => {
            event.preventDefault();
            error.hidden = true;
            const payload = Object.fromEntries(new FormData(form));
            try {
                const response = await apiFetch(`${API_BASE}/auth/login`, {
                    method: 'POST',
                    skipAuthHandling: true,
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(payload)
                });
                const data = await response.json().catch(() => ({}));
                if (!response.ok) throw new Error(data.error || 'Sign-in failed');
                setAuthUser(data.user, data.csrf_token);
                this.user = data.user;
                this.renderShell();
                await this.navigate();
            } catch (failure) {
                error.textContent = failure.message;
                error.hidden = false;
            }
        });
    }

    async navigate(){
        await this.deactivate();
        const id = serviceIdFromPath(window.location.pathname, this.services);
        if (!id){
            this.renderDashboard();
            return;
        }
        const service = this.available.find((item) => item.id === id);
        if (!service){
            this.showError(new Error(`Unknown subservice: ${id}`));
            return;
        }
        if (!service.enabled){
            this.content.innerHTML = `<p class="aurora-error">${escapeHtml(service.reasons.join('; '))}</p>`;
            return;
        }
        await this.activateService(service);
    }

    async activateService(service){
        this.content.innerHTML = `
            <p class="aurora-eyebrow">${escapeHtml(service.version)}</p>
            <h1>${escapeHtml(service.label)}</h1>
            <p class="aurora-lede">${escapeHtml(service.description)}</p>
            <div data-service-root></div>
        `;
        const root = this.content.querySelector('[data-service-root]');
        try {
            const module = await import(service.module);
            const context = {
                apiFetch,
                API_BASE,
                authState,
                capabilities: this.capabilities,
                path: serviceRelativePath(window.location.pathname),
                root,
                manifest: service,
                navigate: (path) => this.go(path)
            };
            this.active = module.createSubservice(context);
            await this.active.activate();
        } catch (error) {
            root.innerHTML = `<p class="aurora-error">${escapeHtml(error.message || 'Subservice failed to load')}</p>`;
        }
    }

    async deactivate(){
        if (!this.active) return;
        const current = this.active;
        this.active = null;
        if (typeof current.deactivate === 'function') await current.deactivate();
    }

    go(path){
        window.history.pushState({}, '', path);
        this.onNavigate();
    }

    open(file, operation = 'viewer.open'){
        const service = this.available.find((item) => item.enabled
            && (item.mediaTypes || []).includes(file && (file.type || file.media_type))
            && (item.operations || []).includes(operation));
        if (!service) return false;
        this.go(`/services/${service.id}/open/${encodeURIComponent(file.id)}`);
        return true;
    }

    handleClick(event){
        const signout = event.target.closest('[data-aurora-signout]');
        if (signout){
            apiFetch(`${API_BASE}/auth/logout`, { method: 'POST', skipAuthHandling: true }).catch(() => {});
            clearAuthUser();
            this.user = null;
            this.renderShell();
            this.renderLogin();
            return;
        }
        const route = event.target.closest('[data-aurora-route]');
        if (!route) return;
        event.preventDefault();
        this.go(route.dataset.auroraRoute);
    }

    showError(error){
        if (!this.content) return;
        const message = escapeHtml(error && error.message ? error.message : error);
        this.content.innerHTML = `<p class="aurora-error">${message}</p>`;
    }
}

if (typeof window !== 'undefined' && typeof document !== 'undefined'){
    window.AuroraHub = new AuroraHub();
    window.AuroraHub.start().catch((error) => window.AuroraHub.showError(error));
}
