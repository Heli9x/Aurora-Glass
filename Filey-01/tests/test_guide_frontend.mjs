import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { createContext, runInContext } from 'node:vm';
import test from 'node:test';

class Element {
    constructor(tagName){
        this.tagName = tagName;
        this.children = [];
        this.dataset = {};
        this.attributes = {};
        this.textContent = '';
        this.listeners = {};
    }

    append(...children){ this.children.push(...children); }
    appendChild(child){ this.append(child); }
    prepend(child){ this.children.unshift(child); }
    setAttribute(name, value){ this.attributes[name] = value; }
    addEventListener(name, callback){ this.listeners[name] = callback; }
    showModal(){ this.open = true; }
    close(){ this.open = false; }
}

test('guide cards open dialogs with live stats and close controls', async () => {
    const source = await readFile(new URL('../frontend/static/js/components/guide.js', import.meta.url), 'utf8');
    const context = createContext({ document: { createElement: (tag) => new Element(tag) } });
    runInContext(source, context);
    const guide = runInContext('new Guide()', context);
    const target = new Element('main');
    guide.render([{
        icon: 'ri-hard-drive-3-line',
        title: 'Storage',
        description: 'See storage details.',
        body: [
            { icon: 'ri-film-line', title: 'Files', stat: 'total' },
            { icon: 'ri-drive-line', title: 'Free space', text: 'Example' }
        ]
    }], target);
    const [card] = guide.element.children;
    const [summary, dialog] = card.children;
    const [close, header, body] = dialog.children;
    assert.equal(target.children[0], guide.element);
    assert.equal(summary.tagName, 'button');
    assert.equal(summary.attributes['aria-haspopup'], 'dialog');
    assert.equal(dialog.tagName, 'dialog');
    assert.equal(dialog.attributes['aria-labelledby'], header.children[1].children[0].id);
    assert.equal(summary.children[1].children[0].textContent, 'Storage');
    assert.equal(summary.children[2].textContent, 'See storage details.');
    assert.equal(summary.children[1].children[1].attributes['aria-hidden'], 'true');
    assert.equal(body.children.length, 2);
    const value = body.children[0].children[1].children[1];
    assert.equal(value.textContent, '…');
    guide.applyStats({ total: 42 });
    assert.equal(value.textContent, '42');
    summary.listeners.click();
    assert.equal(dialog.open, true);
    guide.applyStats({ total: 43 });
    assert.equal(value.textContent, '43');
    close.listeners.click();
    assert.equal(dialog.open, false);
});

test('info guide covers music, account setup, and custom library statistics', async () => {
    const source = await readFile(new URL('../frontend/static/js/app.js', import.meta.url), 'utf8');
    const start = source.indexOf('function buildGuideSections(){');
    const end = source.indexOf('\nfunction flattenStats(', start);
    assert.ok(start >= 0 && end > start, 'guide builder must be present');
    const context = createContext({
        PLATFORM_NAME: 'Filey',
        state: { categories: [{ id: 'models', label: 'Models', builtin: false }], storageDir: '/media' }
    });
    runInContext(source.slice(start, end), context);
    const sections = runInContext('buildGuideSections()', context);
    assert.ok(sections.every((section) => section.description && section.body.length));
    const music = sections.find((section) => section.title === 'Music and lyrics');
    assert.ok(music.body.some((row) => row.title === 'Download transcript' && /JSON, LRC, or plain text/.test(row.text)));
    const accounts = sections.find((section) => section.title === 'Accounts and roles');
    assert.ok(accounts.body.some((row) => /installer prompts/.test(row.text)));
    const storage = sections.find((section) => section.title === 'Storage');
    assert.ok(storage.body.some((row) => row.stat === 'count.models'));
    const about = sections.find((section) => section.title === 'About');
    assert.ok(about.body.some((row) => row.title === 'API version' && row.text === '1.1'));
});
