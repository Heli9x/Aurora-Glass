import { Lyrics } from './lyrics.js';
import { Theme } from './theme.js';
import { Profile } from './profile.js';
import { Playlist } from './playlist.js';
import { Controls } from './controls.js';
import { PlaylistView } from './playlist-view.js';
import { demoTracks } from './demo-tracks.js';

const audio = document.getElementById('player');
const wrapper = document.querySelector('.music-player-wrapper');
const lyricsRoot = document.getElementById('lyrics');

if (audio && wrapper) {
    let controls = null;
    let playlist = null;

    const lyrics = new Lyrics({
        onSeek: (time) => controls?.seek(time)
    });
    if (lyricsRoot) lyrics.mount(lyricsRoot);
    lyrics.attach(audio);

    const theme = new Theme({ root: wrapper });
    const profile = new Profile({ root: document.querySelector('.profile') });
    const playlistView = new PlaylistView({
        onSelect: (index) => {
            if (!playlist) return;
            if (index === playlist.currentIndex) controls?.play();
            else playlist.select(index);
        },
        onRemove: (index) => playlist?.remove(index),
        onClear: () => playlist?.clear()
    });

    playlist = new Playlist({
        repeat: 'off',
        onTrackChange: (track, index, { reason }) => {
            if (!track) {
                controls?.stop();
                profile.clear();
                theme.reset();
                lyrics.load({ lines: [] });
                playlistView.setActive(-1);
                return;
            }

            profile.setTrack(track);
            theme.applyTrack(track);
            lyrics.load(track.lyrics ?? { lines: [] });
            playlistView.setActive(index);
            controls?.load(track, { autoplay: reason !== 'init' });
        },
        onQueueChange: (state) => playlistView.render(state),
        onRepeatChange: (mode) => controls?.setRepeat(mode)
    });

    controls = new Controls({
        audio,
        playlist,
        onError: (error) => {
            console.error('Playback error', error);
        }
    });

    controls.init();
    playlistView.init();
    playlist.setTracks(demoTracks, { shuffle: true });
    playlist.setRepeat('off');
}
