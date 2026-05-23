let libraryTracks = [];
let currentTrackIndex = 0;
let isPlaying = false;
const audio = document.getElementById('audioElement');

async function loadLibrary() {
    try {
        const res = await fetch('/api/library');
        libraryTracks = await res.json();
        renderLibrary();
    } catch(e) {
        document.getElementById('tracksBody').innerHTML = 
            '<tr><td colspan="5" style="text-align:center;padding:32px;color:#ef4444">Ошибка загрузки</td></tr>';
    }
}

function renderLibrary() {
    const tbody = document.getElementById('tracksBody');
    if (libraryTracks.length === 0) {
        tbody.innerHTML = '<tr><td colspan="5" style="text-align:center;padding:32px;color:var(--text-secondary)">Библиотека пуста</td></tr>';
        return;
    }
    
    tbody.innerHTML = libraryTracks.map((track, i) => `
        <tr class="track-row" data-id="${track.id}" onclick="playTrack(${track.id})">
            <td class="track-num">${i + 1}</td>
            <td class="track-title-cell">
                <span class="track-cover">${track.cover_emoji || '🎵'}</span>
                <div class="track-text">
                    <span class="track-name">${track.title}</span>
                    <span class="track-artist">${track.artist}</span>
                </div>
            </td>
            <td class="track-album">${track.uploader}</td>
            <td class="track-duration">${track.duration || '—:—'}</td>
            <td class="track-actions">
                <button onclick="removeFromLibrary(event, ${track.id})" 
                        style="background:none;border:none;color:#ef4444;cursor:pointer">🗑️</button>
            </td>
        </tr>
    `).join('');
}

async function playTrack(songId) {
    try {
        audio.src = `/api/play/${songId}`;
        await audio.play();
        isPlaying = true;
        document.getElementById('playPauseBtn').textContent = '⏸';
    } catch(e) { console.error(e); }
}

function togglePlay() {
    if (audio.paused) { audio.play(); isPlaying = true; document.getElementById('playPauseBtn').textContent = '⏸'; }
    else { audio.pause(); isPlaying = false; document.getElementById('playPauseBtn').textContent = '▶'; }
}

function nextTrack() {
    if (!libraryTracks.length) return;
    currentTrackIndex = (currentTrackIndex + 1) % libraryTracks.length;
    playTrack(libraryTracks[currentTrackIndex].id);
}

function prevTrack() {
    if (!libraryTracks.length) return;
    currentTrackIndex = (currentTrackIndex - 1 + libraryTracks.length) % libraryTracks.length;
    playTrack(libraryTracks[currentTrackIndex].id);
}

async function removeFromLibrary(e, songId) {
    e.stopPropagation();
    if (!confirm('Удалить из библиотеки?')) return;
    
    try {
        await fetch(`/api/remove-from-library/${songId}`, { method: 'DELETE' });
        await loadLibrary();
    } catch(e) { alert('Ошибка'); }
}

document.querySelector('.volume-bar').oninput = (e) => { audio.volume = e.target.value / 100; };
audio.volume = 0.75;

document.addEventListener('DOMContentLoaded', loadLibrary);