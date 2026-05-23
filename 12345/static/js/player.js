// ========== ТЕМЫ ==========
function toggleTheme() {
    const html = document.documentElement;
    const currentTheme = html.getAttribute('data-theme');
    const newTheme = currentTheme === 'light' ? 'dark' : 'light';
    
    html.setAttribute('data-theme', newTheme);
    localStorage.setItem('theme', newTheme);
    
    const icons = document.querySelectorAll('.theme-icon');
    icons.forEach(icon => {
        icon.textContent = newTheme === 'light' ? '☀️' : '🌙';
    });
}

function loadTheme() {
    const savedTheme = localStorage.getItem('theme') || 'dark';
    const html = document.documentElement;
    html.setAttribute('data-theme', savedTheme);
    
    const icons = document.querySelectorAll('.theme-icon');
    icons.forEach(icon => {
        icon.textContent = savedTheme === 'light' ? '☀️' : '🌙';
    });
}

// ========== ГЛОБАЛЬНЫЕ ПЕРЕМЕННЫЕ ==========
let allTracks = [];
let currentTrackIndex = 0;
let isPlaying = false;
let isLiked = false;

const audio = document.getElementById('audioElement');
const playBtn = document.getElementById('playPauseBtn');
const progressBar = document.getElementById('progressBar');
const currentTimeEl = document.getElementById('currentTime');
const totalTimeEl = document.getElementById('totalTime');
const playerCover = document.getElementById('playerCover');
const playerTrackName = document.getElementById('playerTrackName');
const playerTrackArtist = document.getElementById('playerTrackArtist');
const tracksBody = document.getElementById('tracksBody');
const searchInput = document.getElementById('searchInput');
const trackCountEl = document.getElementById('trackCount');

// ========== ЗАГРУЗКА ТРЕКОВ ==========
async function loadTracks() {
    try {
        const response = await fetch('/api/songs');
        if (!response.ok) throw new Error('Failed to load tracks');
        
        allTracks = await response.json();
        
        if (trackCountEl) {
            trackCountEl.textContent = allTracks.length;
        }
        
        renderTracks(allTracks);
        console.log(`✅ Загружено треков: ${allTracks.length}`);
    } catch (error) {
        console.error('❌ Ошибка загрузки треков:', error);
        if (tracksBody) {
            tracksBody.innerHTML = `
                <tr>
                    <td colspan="5" style="text-align:center;padding:32px;color:#ef4444">
                        ❌ Ошибка загрузки треков<br>
                        <small>${error.message}</small>
                    </td>
                </tr>
            `;
        }
    }
}

function renderTracks(tracks) {
    if (!tracksBody) return;
    
    if (tracks.length === 0) {
        tracksBody.innerHTML = `
            <tr>
                <td colspan="5" style="text-align:center;padding:32px;color:var(--text-muted)">
                    Треков пока нет<br>
                    <a href="/upload" style="color:var(--accent);text-decoration:none;margin-top:8px;display:inline-block">
                        ➕ Добавить первый трек
                    </a>
                </td>
            </tr>
        `;
        return;
    }
    
    tracksBody.innerHTML = tracks.map((track, index) => `
        <tr class="track-row ${track.id === allTracks[currentTrackIndex]?.id ? 'playing' : ''}" 
            data-id="${track.id}" 
            onclick="playTrackById(${track.id})">
            <td class="track-num">${index + 1}</td>
            <td class="track-title-cell">
                <span class="track-cover">${track.cover_emoji || '🎵'}</span>
                <div class="track-text">
                    <span class="track-name">${track.title}</span>
                    <span class="track-artist">${track.artist}</span>
                </div>
            </td>
            <td class="track-album">${track.album || '—'}</td>
            <td class="track-duration">${track.duration || '—:—'}</td>
            <td class="track-actions">
                <button onclick="deleteTrack(event, ${track.id})" 
                        style="background:none;border:none;color:#ef4444;cursor:pointer;font-size:16px;padding:4px"
                        title="Удалить">
                    🗑️
                </button>
            </td>
        </tr>
    `).join('');
}

// ========== ВОСПРОИЗВЕДЕНИЕ ==========
async function playTrackById(songId) {
    const track = allTracks.find(t => t.id === songId);
    if (!track) {
        console.error('❌ Трек не найден:', songId);
        return;
    }
    
    console.log('🎵 Воспроизведение:', track.title);
    
    currentTrackIndex = allTracks.findIndex(t => t.id === songId);
    
    if (playerTrackName) playerTrackName.textContent = track.title;
    if (playerTrackArtist) playerTrackArtist.textContent = track.artist;
    if (playerCover) playerCover.textContent = track.cover_emoji || '🎵';
    if (totalTimeEl) totalTimeEl.textContent = track.duration || '0:00';
    
    document.querySelectorAll('.track-row').forEach(row => row.classList.remove('playing'));
    const activeRow = document.querySelector(`.track-row[data-id="${songId}"]`);
    if (activeRow) activeRow.classList.add('playing');
    
    if (audio) {
        audio.src = `/api/play/${songId}`;
        audio.load();
        
        audio.onerror = (e) => {
            console.error('❌ Ошибка аудио:', e);
            alert('Ошибка загрузки аудиофайла');
        };
        
        try {
            await audio.play();
            isPlaying = true;
            if (playBtn) playBtn.textContent = '⏸';
            if (playerCover) playerCover.classList.add('spinning');
            startProgress();
        } catch (err) {
            console.error('❌ Ошибка воспроизведения:', err);
            alert('Не удалось воспроизвести трек.');
        }
    }
}

function togglePlay() {
    if (!audio || !allTracks.length) return;
    
    if (audio.paused) {
        audio.play();
        isPlaying = true;
        if (playBtn) playBtn.textContent = '⏸';
        if (playerCover) playerCover.classList.add('spinning');
    } else {
        audio.pause();
        isPlaying = false;
        if (playBtn) playBtn.textContent = '▶';
        if (playerCover) playerCover.classList.remove('spinning');
    }
}

function startProgress() {
    if (!audio) return;
    
    audio.ontimeupdate = () => {
        if (!progressBar || !currentTimeEl) return;
        if (!isPlaying) return;
        
        const pct = (audio.currentTime / (audio.duration || 180)) * 100;
        progressBar.value = pct;
        currentTimeEl.textContent = formatTime(audio.currentTime);
    };
    
    audio.onended = () => {
        nextTrack();
    };
}

function formatTime(seconds) {
    if (isNaN(seconds)) return '0:00';
    const min = Math.floor(seconds / 60);
    const sec = Math.floor(seconds % 60);
    return `${min}:${sec.toString().padStart(2, '0')}`;
}

if (progressBar) {
    progressBar.oninput = (e) => {
        const pct = e.target.value;
        if (audio && audio.duration) {
            audio.currentTime = (pct / 100) * audio.duration;
        }
    };
}

function nextTrack() {
    if (!allTracks.length) return;
    currentTrackIndex = (currentTrackIndex + 1) % allTracks.length;
    playTrackById(allTracks[currentTrackIndex].id);
}

function prevTrack() {
    if (!allTracks.length) return;
    currentTrackIndex = (currentTrackIndex - 1 + allTracks.length) % allTracks.length;
    playTrackById(allTracks[currentTrackIndex].id);
}

async function deleteTrack(event, songId) {
    event.stopPropagation();
    if (!confirm('Удалить этот трек?')) return;
    
    try {
        const response = await fetch(`/api/delete/${songId}`, {
            method: 'DELETE',
            credentials: 'same-origin'
        });
        
        if (response.ok) {
            await loadTracks();
        } else {
            const data = await response.json();
            alert('Не удалось удалить: ' + (data.error || 'Ошибка'));
        }
    } catch (error) {
        console.error('Ошибка удаления:', error);
        alert('Ошибка при удалении');
    }
}

if (searchInput) {
    searchInput.oninput = async (e) => {
        const query = e.target.value.trim();
        if (!query) {
            renderTracks(allTracks);
            return;
        }
        
        try {
            const response = await fetch(`/api/search?q=${encodeURIComponent(query)}`);
            const results = await response.json();
            renderTracks(results);
        } catch (error) {
            console.error('Ошибка поиска:', error);
        }
    };
}

function toggleLike() {
    isLiked = !isLiked;
    const likeBtn = document.getElementById('likeBtn');
    if (likeBtn) {
        likeBtn.textContent = isLiked ? '💜' : '🤍';
    }
}

function toggleShuffle(btn) {
    btn.classList.toggle('active');
    btn.style.color = btn.classList.contains('active') ? 'var(--green)' : '';
}

function toggleRepeat(btn) {
    btn.classList.toggle('active');
    btn.style.color = btn.classList.contains('active') ? 'var(--green)' : '';
}

function updateGreeting() {
    const el = document.getElementById('greetingText');
    if (!el) return;
    
    const hour = new Date().getHours();
    if (hour < 6) el.textContent = '🌙 Доброй ночи';
    else if (hour < 12) el.textContent = '☀️ Доброе утро';
    else if (hour < 18) el.textContent = '🌤 Добрый день';
    else el.textContent = '🌆 Добрый вечер';
}

// ========== ИНИЦИАЛИЗАЦИЯ ==========
document.addEventListener('DOMContentLoaded', () => {
    loadTheme();
    updateGreeting();
    loadTracks();
    
    const volumeBar = document.querySelector('.volume-bar');
    if (volumeBar && audio) {
        volumeBar.oninput = (e) => {
            audio.volume = e.target.value / 100;
        };
        audio.volume = 0.75;
    }
    
    console.log('✅ MusicFlow загружен');
});