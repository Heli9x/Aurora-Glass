window.FileyCapabilities = (function(){
    const uiCapabilities = [];
    let serverCapabilities = [];

    function normalizeList(value){
        return Array.isArray(value) ? value : [];
    }

    function normalizeTypes(descriptor){
        if (Array.isArray(descriptor.mediaTypes)) return descriptor.mediaTypes;
        if (Array.isArray(descriptor.media_types)) return descriptor.media_types;
        return [];
    }

    function normalizeOperations(descriptor){
        if (Array.isArray(descriptor.operations)) return descriptor.operations;
        return [];
    }

    function register(descriptor){
        if (!descriptor || !descriptor.id){
            throw new Error('Capability requires an id');
        }
        const index = uiCapabilities.findIndex(item => item.id === descriptor.id);
        if (index >= 0) uiCapabilities.splice(index, 1);
        uiCapabilities.push(descriptor);
        return descriptor;
    }

    async function load(){
        if (typeof apiFetch !== 'function') return serverCapabilities;
        const response = await apiFetch(`${API_BASE}/discovery`);
        if (!response.ok) return serverCapabilities;
        const payload = await response.json();
        serverCapabilities = normalizeList(payload.capabilities);
        return serverCapabilities;
    }

    function all(){
        return uiCapabilities.slice();
    }

    function server(){
        return serverCapabilities.slice();
    }

    function get(id){
        return uiCapabilities.find(item => item.id === id)
            || serverCapabilities.find(item => item.id === id)
            || null;
    }

    function supports(mediaType, operation){
        return uiCapabilities.some(item => {
            return normalizeTypes(item).includes(mediaType)
                && (!operation || normalizeOperations(item).includes(operation));
        });
    }

    function resolve(mediaType, operation){
        const matches = uiCapabilities.filter(item => {
            return normalizeTypes(item).includes(mediaType)
                && (!operation || normalizeOperations(item).includes(operation));
        });
        if (matches.length !== 1){
            throw new Error(`No unique capability for ${mediaType || 'unknown media'}`);
        }
        return matches[0];
    }

    function open(file, operation = 'viewer.open'){
        const mediaType = file && (file.type || file.media_type);
        const capability = resolve(mediaType, operation);
        if (typeof capability.open !== 'function'){
            throw new Error(`Capability ${capability.id} cannot open files`);
        }
        return capability.open(file);
    }

    function openGeneric(file){
        if (typeof MediaPlayer !== 'function'){
            return Promise.reject(new Error('Media viewer unavailable'));
        }
        return new MediaPlayer().open(file);
    }

    register({
        id: 'filey.photo.ui',
        version: '1.0',
        mediaTypes: ['photos'],
        operations: ['viewer.open'],
        available: true,
        open: openGeneric,
    });
    register({
        id: 'filey.movie.ui',
        version: '1.0',
        mediaTypes: ['movies'],
        operations: ['viewer.open'],
        available: true,
        open: openGeneric,
    });

    if (typeof document !== 'undefined'){
        const start = () => { load().catch(() => {}); };
        if (document.readyState === 'loading'){
            document.addEventListener('DOMContentLoaded', start, { once: true });
        } else {
            start();
        }
    }

    return { load, all, server, get, register, supports, resolve, open };
})();
