import { FileyMusicPlayer } from './player.js';

let player = null;

function getPlayer(){
    if (!player) player = new FileyMusicPlayer();
    return player;
}

function open(file){
    return getPlayer().open(file);
}

export const fileyAudioUiCapability = {
    id: 'filey.audio.ui',
    version: '1.0',
    mediaTypes: ['music'],
    operations: ['viewer.open', 'player.open'],
    available: true,
    open,
};

if (window.FileyCapabilities && typeof window.FileyCapabilities.register === 'function'){
    window.FileyCapabilities.register(fileyAudioUiCapability);
}
