export const manifest = {
    id: 'movie-lab',
    version: '0.1.0',
    label: 'Movie Lab',
    mediaTypes: ['movies'],
    operations: ['viewer.open', 'hls.status'],
    requiredCapabilities: ['filey.movie'],
    requiredPermissions: ['files.read'],
    routes: ['/', '/open/:id'],
    slot: 'service-root'
};

function escapeHtml(value){
    return String(value == null ? '' : value).replace(/[&<>"']/g, (char) => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    })[char]);
}

function selectedIdFromPath(path){
    const parts = String(path || '').split('/').filter(Boolean);
    return parts[0] === 'open' && parts[1] ? decodeURIComponent(parts[1]) : '';
}

export function createSubservice(context){
    let disposed = false;
    const root = context.root;

    async function activate(){
        root.innerHTML = '<p class="aurora-lede">Loading movies...</p>';
        const response = await context.apiFetch(`${context.API_BASE}/files?type=movies&per_page=100`, {
            skipAuthHandling: true
        });
        if (disposed) return;
        if (!response.ok){
            root.innerHTML = '<p class="aurora-error">Movie library is unavailable.</p>';
            return;
        }
        const payload = await response.json();
        const files = Array.isArray(payload.files) ? payload.files : [];
        const selectedId = selectedIdFromPath(context.path);
        const selected = files.find((item) => item.id === selectedId) || files[0];
        render(files, selected);
    }

    function render(files, selected){
        if (!files.length){
            root.innerHTML = '<p class="aurora-status">No movies are indexed yet.</p>';
            return;
        }
        const rows = files.map((file) => `
            <button class="movie-row ${file.id === selected.id ? 'is-active' : ''}" data-movie-id="${escapeHtml(file.id)}">
                <i class="ri-movie-2-line" aria-hidden="true"></i>
                <span><strong>${escapeHtml(file.name || file.originalName || file.id)}</strong><br><span>${escapeHtml(file.ext || 'video')}</span></span>
            </button>
        `).join('');
        root.innerHTML = `
            <div class="movie-layout">
                <div class="movie-list">${rows}</div>
                <article class="movie-detail">
                    <h2>${escapeHtml(selected.name || selected.originalName || selected.id)}</h2>
                    <p class="aurora-status">${escapeHtml(selected.size || '')} ${escapeHtml(selected.timeAdded || '')}</p>
                    <video controls preload="none" src="${escapeHtml(context.API_BASE)}/files/${encodeURIComponent(selected.id)}/stream"></video>
                    <p><button class="aurora-button" data-open-file="true">Open in Filey viewer</button></p>
                </article>
            </div>
        `;
        root.querySelectorAll('[data-movie-id]').forEach((button) => {
            button.addEventListener('click', () => {
                context.navigate(`/services/movie-lab/open/${encodeURIComponent(button.dataset.movieId)}`);
            });
        });
        root.querySelector('[data-open-file]').addEventListener('click', () => {
            if (typeof window !== 'undefined' && window.MediaPlayer){
                new window.MediaPlayer().open(selected);
            }
        });
    }

    return {
        activate,
        deactivate(){ disposed = true; }
    };
}
