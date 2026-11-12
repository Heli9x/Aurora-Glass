const MUSIC_BASE = new URL('../../../../../../Music/', import.meta.url);

const audio = (file) => new URL(file, MUSIC_BASE).href;
const cover = (file) => new URL(`../assets/covers/${file}`, import.meta.url).href;

export const demoTracks = [
    {
        id: 'convinience',
        title: 'Convinience',
        artist: 'Cyber',
        album: 'Evening',
        genre: 'Electronic',
        duration: 113.844825,
        themeColor: '#4a6577',
        cover: cover('convinience.png'),
        audio: audio('Convinience.mp3')
    },
    {
        id: 'corteza',
        title: 'Corteza',
        artist: 'Cyber',
        album: '',
        genre: 'Electronic',
        duration: 159.503675,
        themeColor: '#4a6577',
        cover: null,
        audio: audio('Corteza.mp3')
    },
    {
        id: 'histeria',
        title: 'Histeria',
        artist: 'Cyber',
        album: '',
        genre: 'Hip-Hop',
        duration: 93.5706,
        themeColor: '#6b4a77',
        cover: null,
        audio: audio('Histeria 2.mp3')
    },
    {
        id: 'nowhere',
        title: 'Nowhere',
        artist: 'Cyber',
        album: 'Evening',
        genre: 'Electronic',
        duration: 159.297878,
        themeColor: '#4a6577',
        cover: cover('nowhere.png'),
        audio: audio('Nowhere (Corteza) - Cyber.mp3')
    },
    {
        id: 'lien',
        title: 'Lien',
        artist: 'Cyber',
        album: '',
        genre: 'Synthwave',
        duration: 146.67755,
        themeColor: '#775a4a',
        cover: null,
        audio: audio('Lien_2(1).mp3')
    }
];

export default demoTracks;
