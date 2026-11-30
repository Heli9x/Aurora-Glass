import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';

async function loadModule(path){
    const source = await readFile(new URL(path, import.meta.url), 'utf8');
    return import(`data:text/javascript;base64,${Buffer.from(source).toString('base64')}`);
}

test('Aurora service manifests and deep links stay inside /services/<id>', async () => {
    const hub = await loadModule('../frontend/aurora/static/js/hub.js');
    assert.deepEqual(hub.SERVICE_MANIFESTS.map((item) => item.id),
        ['movie-lab', 'music-studio', 'photo-lab']);
    assert.equal(hub.serviceIdFromPath('/services/movie-lab/open/preview-movie'), 'movie-lab');
    assert.equal(hub.serviceRelativePath('/services/movie-lab/open/preview-movie'), '/open/preview-movie');
    assert.equal(hub.serviceIdFromPath('/api/files'), null);
    const available = hub.availableServices(hub.SERVICE_MANIFESTS, [{ id: 'filey.movie' }], { role: 'client', permissions: ['files.read'] });
    assert.equal(available.find((item) => item.id === 'movie-lab').enabled, true);
    assert.equal(available.find((item) => item.id === 'music-studio').enabled, false);
});

test('Aurora shell loads modules directly and contains no iframe', async () => {
    const source = await readFile(new URL('../frontend/aurora/index.html', import.meta.url), 'utf8');
    assert.match(source, /type="module" src="\/aurora\/static\/js\/hub\.js"/);
    assert.match(source, /id="aurora-root"/);
    assert.doesNotMatch(source, /<iframe/i);
});

test('Movie Lab renders a movie deep link without leaving the Hub shell', async () => {
    const movieLab = await loadModule('../frontend/aurora/static/js/subservices/movie_lab.js');
    const added = [];
    const root = {
        innerHTML: '',
        querySelectorAll: () => [],
        querySelector: () => ({ addEventListener: (name, callback) => added.push(name) })
    };
    const context = {
        root,
        path: '/open/preview-movie',
        API_BASE: '/api',
        apiFetch: async (path) => {
            assert.equal(path, '/api/files?type=movies&per_page=100');
            return { ok: true, json: async () => ({ files: [{ id: 'preview-movie', name: 'Sample movie', ext: '.mp4' }] }) };
        },
        navigate: () => {}
    };
    const service = movieLab.createSubservice(context);
    await service.activate();
    assert.match(root.innerHTML, /Sample movie/);
    assert.match(root.innerHTML, /\/api\/files\/preview-movie\/stream/);
    assert.deepEqual(added, ['click']);
    service.deactivate();
});
