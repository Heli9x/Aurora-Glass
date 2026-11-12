import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { runInContext, createContext } from 'node:vm';
import test from 'node:test';

const source = await readFile(new URL('../static/js/music/lyrics.js', import.meta.url), 'utf8');
const lyrics = await import(`data:text/javascript;base64,${Buffer.from(source).toString('base64')}`);

test('LRC offset and per-line timing survive editor conversion', () => {
    const source = '[ti:Song]\n[ar:Artist]\n[al:Album]\n[offset:+500]\n[00:10.00]hello\n[00:20.00]there';
    const parsed = lyrics.normalizeSource(source);
    assert.equal(parsed.offset, 0.5);
    assert.deepEqual([parsed.title, parsed.artist, parsed.album], ['Song', 'Artist', 'Album']);
    assert.equal(parsed.lines[0].start, 10);
    assert.equal(parsed.lines[0].charDuration, 0.4);
    assert.equal(parsed.lines[1].charDuration, 0.08);

    assert.deepEqual(lyrics.toLyricaRows(source), [
        ['hello', 0.4, 9.5],
        ['there', 0.08, 19.5]
    ]);
});

test('malformed Lyrica rows are rejected rather than silently dropped', () => {
    assert.throws(
        () => lyrics.normalizeSource('[["a",0.6,1],["b",1]]'),
        /Line 2 must have text, speed and delay/
    );
});

test('static UI uses its runtime API URL, credentials and CSRF header', async () => {
    const configSource = await readFile(new URL('../static/js/config.js', import.meta.url), 'utf8');
    let request;
    const context = createContext({
        window: { FILEY_API_BASE: 'https://api.example.test/api/' },
        Headers,
        fetch: async (...args) => {
            request = args;
            return { status: 200 };
        }
    });
    runInContext(configSource, context);
    assert.equal(runInContext('API_BASE', context), 'https://api.example.test/api');
    runInContext("setAuthUser({ role: 'admin' }, 'csrf-token')", context);
    await runInContext("apiFetch(`${API_BASE}/files`, { method: 'PUT' })", context);
    assert.equal(request[0], 'https://api.example.test/api/files');
    assert.equal(request[1].credentials, 'include');
    assert.equal(request[1].headers.get('X-CSRF-Token'), 'csrf-token');
});
