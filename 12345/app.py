import os
import sqlite3
import time
import base64
import random
from flask import Flask, render_template, jsonify, send_file, request, redirect, url_for, flash, session
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from urllib.parse import urlencode
import requests

# ========== НАСТРОЙКИ ПРИЛОЖЕНИЯ ==========
app = Flask(__name__)
app.secret_key = 'grotesque-secret-key-change-in-prod'

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

MUSIC_FOLDER = os.path.join('static', 'music')
AVATAR_FOLDER = os.path.join('static', 'avatars')
os.makedirs(MUSIC_FOLDER, exist_ok=True)
os.makedirs(AVATAR_FOLDER, exist_ok=True)

ALLOWED_EXTENSIONS = {'mp3', 'wav', 'ogg'}
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024

# ========== НАСТРОЙКИ SPOTIFY ==========
SPOTIFY_CLIENT_ID = "c5ce66bba66546078a58c2ee8e5c756b"
SPOTIFY_CLIENT_SECRET = "93ce3117098340a1b19534a12d12d4ab"
SPOTIFY_REDIRECT_URI = "http://127.0.0.1:5000/spotify/callback"

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ========== БАЗА ДАННЫХ ==========
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_FOLDER = os.path.join(BASE_DIR, 'static')
MUSIC_FOLDER = os.path.join(STATIC_FOLDER, 'music')
AVATAR_FOLDER = os.path.join(STATIC_FOLDER, 'avatars')
BACKGROUND_FOLDER = os.path.join(STATIC_FOLDER, 'backgrounds')
DB_PATH = os.path.join(BASE_DIR, 'database.db')

os.makedirs(MUSIC_FOLDER, exist_ok=True)
os.makedirs(AVATAR_FOLDER, exist_ok=True)
os.makedirs(BACKGROUND_FOLDER, exist_ok=True)

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    def ensure_column(table, column, definition):
        cols = [row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()]
        if column not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
    
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  username TEXT UNIQUE NOT NULL,
                  email TEXT UNIQUE NOT NULL,
                  password_hash TEXT NOT NULL,
                  avatar TEXT,
                  background TEXT,
                  telegram TEXT,
                  tiktok TEXT,
                  favorite_track_id INTEGER,
                  favorite_track_title TEXT,
                  favorite_track_artist TEXT,
                  favorite_track_cover TEXT,
                  bg_scale INTEGER DEFAULT 100,
                  bg_position_x INTEGER DEFAULT 0,
                  bg_position_y INTEGER DEFAULT 0,
                  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    
    ensure_column('users', 'background', 'TEXT')
    ensure_column('users', 'favorite_track_id', 'INTEGER')
    ensure_column('users', 'favorite_track_title', 'TEXT')
    ensure_column('users', 'favorite_track_artist', 'TEXT')
    ensure_column('users', 'favorite_track_cover', 'TEXT')
    ensure_column('users', 'bg_scale', 'INTEGER DEFAULT 100')
    ensure_column('users', 'bg_position_x', 'INTEGER DEFAULT 0')
    ensure_column('users', 'bg_position_y', 'INTEGER DEFAULT 0')
    
    c.execute('''CREATE TABLE IF NOT EXISTS songs
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id INTEGER NOT NULL,
                  title TEXT NOT NULL,
                  artist TEXT NOT NULL,
                  album TEXT,
                  filename TEXT NOT NULL,
                  cover_emoji TEXT,
                  duration TEXT,
                  is_original INTEGER DEFAULT 1,
                  added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                  FOREIGN KEY (user_id) REFERENCES users(id))''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS follows
                 (follower_id INTEGER NOT NULL,
                  followed_id INTEGER NOT NULL,
                  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                  PRIMARY KEY (follower_id, followed_id),
                  FOREIGN KEY (follower_id) REFERENCES users(id),
                  FOREIGN KEY (followed_id) REFERENCES users(id))''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS library
                 (user_id INTEGER NOT NULL,
                  song_id INTEGER NOT NULL,
                  added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                  PRIMARY KEY (user_id, song_id),
                  FOREIGN KEY (user_id) REFERENCES users(id),
                  FOREIGN KEY (song_id) REFERENCES songs(id))''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS spotify_library
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id INTEGER NOT NULL,
                  spotify_id TEXT NOT NULL,
                  name TEXT NOT NULL,
                  artist TEXT NOT NULL,
                  cover TEXT,
                  type TEXT DEFAULT 'album',
                  added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                  FOREIGN KEY (user_id) REFERENCES users(id))''')
                  
    
    conn.commit()
    conn.close()
    print(f"✅ База данных создана: {DB_PATH}")

init_db()

# ========== МОДЕЛИ ==========
class User(UserMixin):
    def __init__(self, id, username, email):
        self.id = id
        self.username = username
        self.email = email

@login_manager.user_loader
def load_user(user_id):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id, username, email FROM users WHERE id=?", (user_id,))
    data = c.fetchone()
    conn.close()
    return User(data[0], data[1], data[2]) if data else None

def is_following(f_id, d_id):
    conn = get_db()
    res = conn.execute("SELECT 1 FROM follows WHERE follower_id=? AND followed_id=?", (f_id, d_id)).fetchone()
    conn.close()
    return bool(res)

def in_library(u_id, s_id):
    conn = get_db()
    res = conn.execute("SELECT 1 FROM library WHERE user_id=? AND song_id=?", (u_id, s_id)).fetchone()
    conn.close()
    return bool(res)

# ========== AUTH ==========
@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated: return redirect(url_for('index'))
    if request.method == 'POST':
        u, e, p, cp = request.form.get('username','').strip(), request.form.get('email','').strip(), request.form.get('password',''), request.form.get('confirm_password','')
        if not u or not e or not p: flash('Заполните все поля', 'error'); return render_template('register.html')
        if p != cp: flash('Пароли не совпадают', 'error'); return render_template('register.html')
        if len(p) < 6: flash('Минимум 6 символов', 'error'); return render_template('register.html')
        conn = get_db()
        if conn.execute("SELECT id FROM users WHERE username=? OR email=?", (u, e)).fetchone():
            conn.close(); flash('Пользователь существует', 'error'); return render_template('register.html')
        conn.execute("INSERT INTO users (username, email, password_hash) VALUES (?,?,?)", (u, e, generate_password_hash(p)))
        conn.commit()
        uid = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        conn.close()
        login_user(User(uid, u, e))
        flash('Добро пожаловать в grotesque', 'success')
        return redirect(url_for('index'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated: return redirect(url_for('index'))
    if request.method == 'POST':
        u, p = request.form.get('username','').strip(), request.form.get('password','')
        conn = get_db()
        row = conn.execute("SELECT id, username, email, password_hash FROM users WHERE username=?", (u,)).fetchone()
        conn.close()
        if row and check_password_hash(row['password_hash'], p):
            login_user(User(row['id'], row['username'], row['email']))
            flash('Вход выполнен', 'success')
            return redirect(request.args.get('next') or url_for('index'))
        flash('Неверные данные', 'error')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

# ========== MAIN ROUTES ==========
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/profile/<int:user_id>')
def profile(user_id):
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if not user: 
        conn.close()
        flash('Пользователь не найден', 'error')
        return redirect(url_for('index'))
    
    songs = [dict(r) for r in conn.execute(
        "SELECT * FROM songs WHERE user_id=? AND is_original=1 ORDER BY added_at DESC", 
        (user_id,)
    ).fetchall()]
    
    fc = conn.execute("SELECT COUNT(*) FROM follows WHERE followed_id=?", (user_id,)).fetchone()[0]
    fwc = conn.execute("SELECT COUNT(*) FROM follows WHERE follower_id=?", (user_id,)).fetchone()[0]
    
    conn.close()
    
    return render_template('profile.html', 
                          user=dict(user),  # Здесь теперь есть все поля включая background
                          songs=songs, 
                          followers_count=fc, 
                          following_count=fwc, 
                          is_following=is_following(current_user.id, user_id) if current_user.is_authenticated else False)
@app.route('/profile')
@login_required
def my_profile():
    return redirect(url_for('profile', user_id=current_user.id))

@app.route('/library')
@login_required
def library_page():
    return render_template('library.html')

@app.route('/recommendations')
@login_required
def recommendations_page():
    return render_template('recommendations.html')

# ========== API ==========
@app.route('/api/songs')
def api_songs():
    uid = request.args.get('user_id', type=int)
    conn = get_db()
    q = "SELECT s.*, u.username as uploader FROM songs s JOIN users u ON s.user_id=u.id WHERE s.is_original=1"
    params = ()
    if uid:
        q += " AND s.user_id=?"
        params = (uid,)
    q += " ORDER BY s.added_at DESC"
    res = [dict(r) for r in conn.execute(q, params).fetchall()]
    conn.close()
    return jsonify(res)

@app.route('/api/play/<int:song_id>')
def play_song(song_id):
    conn = get_db()
    song = conn.execute("SELECT * FROM songs WHERE id=?", (song_id,)).fetchone()
    conn.close()
    if not song: return jsonify({"error": "Not found"}), 404
    path = os.path.join(MUSIC_FOLDER, song['filename'])
    if os.path.exists(path):
        ext = os.path.splitext(path)[1].lower()
        mimetype = 'audio/mpeg'
        if ext == '.ogg':
            mimetype = 'audio/ogg'
        elif ext == '.wav':
            mimetype = 'audio/wav'
        return send_file(path, mimetype=mimetype, as_attachment=False, conditional=True)
    return jsonify({"error": "File missing"}), 404

@app.route('/api/search')
def search():
    q = request.args.get('q', '').lower()
    if not q: return jsonify([])
    conn = get_db()
    res = [dict(r) for r in conn.execute("""SELECT s.*, u.username as uploader FROM songs s JOIN users u ON s.user_id=u.id 
                  WHERE (LOWER(s.title) LIKE ? OR LOWER(s.artist) LIKE ?) AND s.is_original=1""", (f'%{q}%', f'%{q}%')).fetchall()]
    conn.close()
    return jsonify(res)

@app.route('/api/users')
def api_users():
    conn = get_db()
    res = [dict(r) for r in conn.execute("SELECT id, username FROM users ORDER BY username").fetchall()]
    conn.close()
    return jsonify(res)

@app.route('/api/search/users')
@login_required
def search_users():
    q = request.args.get('q', '').lower()
    if not q: return jsonify([])
    conn = get_db()
    users = [dict(r) for r in conn.execute(
        "SELECT id, username, avatar FROM users WHERE LOWER(username) LIKE ? AND id != ?",
        (f'%{q}%', current_user.id)
    ).fetchall()]
    conn.close()
    return jsonify(users)

@app.route('/api/albums')
def albums():
    data = [
        {"name": "Midnight Protocol", "artist": "System Override", "cover": "🌑", "tracks": 8},
        {"name": "Static Dreams", "artist": "Analog Ghost", "cover": "", "tracks": 6},
    ]
    return jsonify(data)

@app.route('/upload', methods=['GET', 'POST'])
@login_required
def upload():
    if request.method == 'POST':
        if 'file' not in request.files: return jsonify({"error": "Нет файла"}), 400
        f = request.files['file']
        title, artist, album, emoji = request.form.get('title','').strip(), request.form.get('artist','').strip(), request.form.get('album','').strip(), request.form.get('cover_emoji','🎵').strip()
        if f.filename == '': return jsonify({"error": "Файл не выбран"}), 400
        if not allowed_file(f.filename): return jsonify({"error": "Формат не поддерживается"}), 400
        if not title or not artist: return jsonify({"error": "Название и артист обязательны"}), 400
        fname = f"{current_user.id}_{os.urandom(4).hex()}_{secure_filename(f.filename)}"
        fpath = os.path.join(MUSIC_FOLDER, fname)
        f.save(fpath)
        size = os.path.getsize(fpath)
        dur = f"{size//(1024*1024)}:{(size//1024)%60:02d}"
        conn = get_db()
        conn.execute("INSERT INTO songs (user_id, title, artist, album, filename, cover_emoji, duration, is_original) VALUES (?,?,?,?,?,?,?,1)",
                     (current_user.id, title, artist, album, fname, emoji, dur))
        conn.commit()
        sid = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        conn.close()
        return jsonify({"success": True, "message": "Загружено", "song_id": sid}), 200
    return render_template('upload.html')

@app.route('/api/add-to-library/<int:song_id>', methods=['POST'])
@login_required
def add_lib(song_id):
    conn = get_db()
    s = conn.execute("SELECT user_id FROM songs WHERE id=?", (song_id,)).fetchone()
    if not s: conn.close(); return jsonify({"error": "Не найден"}), 404
    if s['user_id'] == current_user.id: conn.close(); return jsonify({"error": "Ваш трек"}), 400
    if in_library(current_user.id, song_id): conn.close(); return jsonify({"error": "Уже в библиотеке"}), 400
    conn.execute("INSERT INTO library (user_id, song_id) VALUES (?,?)", (current_user.id, song_id))
    conn.commit(); conn.close()
    return jsonify({"success": True})

@app.route('/api/follow/<int:user_id>', methods=['POST'])
@login_required
def follow(user_id):
    if user_id == current_user.id: return jsonify({"error": "Нельзя"}), 400
    conn = get_db()
    if is_following(current_user.id, user_id):
        conn.execute("DELETE FROM follows WHERE follower_id=? AND followed_id=?", (current_user.id, user_id))
        conn.commit(); conn.close(); return jsonify({"action": "unfollowed"})
    conn.execute("INSERT INTO follows (follower_id, followed_id) VALUES (?,?)", (current_user.id, user_id))
    conn.commit(); conn.close()
    return jsonify({"action": "followed"})

@app.route('/api/remove-from-library/<int:song_id>', methods=['DELETE'])
@login_required
def rem_lib(song_id):
    conn = get_db()
    conn.execute("DELETE FROM library WHERE user_id=? AND song_id=?", (current_user.id, song_id))
    conn.commit(); conn.close()
    return jsonify({"success": True})

@app.route('/api/delete/<int:song_id>', methods=['DELETE'])
@login_required
def delete_song(song_id):
    conn = get_db()
    s = conn.execute("SELECT filename, user_id FROM songs WHERE id=?", (song_id,)).fetchone()
    if not s: conn.close(); return jsonify({"error": "Не найден"}), 404
    if s['user_id'] != current_user.id: conn.close(); return jsonify({"error": "Нет прав"}), 403
    p = os.path.join(MUSIC_FOLDER, s['filename'])
    if os.path.exists(p): os.remove(p)
    conn.execute("DELETE FROM songs WHERE id=?", (song_id,))
    conn.commit(); conn.close()
    return jsonify({"success": True})

# ========== SPOTIFY INTEGRATION ==========
from ai_engine import SpotifyRecommender
recommender = SpotifyRecommender(SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET)

@app.route('/api/recommendations/full')
@login_required
def full_recommendations():
    conn = get_db()
    user_track = conn.execute("""
        SELECT title, artist FROM songs 
        WHERE is_original=1 AND user_id=? 
        ORDER BY RANDOM() LIMIT 1
    """, (current_user.id,)).fetchone()
    
    all_recs = []
    spotify_count = 0
    
    if user_track:
        print(f"🤖 [Spotify] Ищем похожие на: {user_track['artist']} - {user_track['title']}")
        try:
            recs = recommender.get_recommendations(user_track['title'], user_track['artist'], limit=6)
            if recs:
                all_recs.extend(recs)
                spotify_count = len(recs)
                print(f"✅ [Spotify] Получено {spotify_count} треков")
        except Exception as e:
            print(f"❌ [Spotify] Ошибка: {e}")
    
    needed = 8 - len(all_recs)
    if needed > 0:
        local_rows = conn.execute("""
            SELECT id, title, artist, album, cover_emoji, duration,
                   (SELECT username FROM users WHERE users.id = songs.user_id) as uploader_name
            FROM songs 
            WHERE is_original = 1 
            AND user_id != ?
            ORDER BY RANDOM() 
            LIMIT ?
        """, (current_user.id, needed)).fetchall()
        
        for r in local_rows:
            all_recs.append({
                'id': r['id'], 'title': r['title'], 'artist': r['artist'],
                'album': r['album'] or 'Unknown', 'cover_emoji': r['cover_emoji'] or '',
                'duration': r['duration'] or '3:30', 'is_spotify': False, 'uploader': r['uploader_name']
            })
        print(f"✅ [Локальные] Добавлено {len(local_rows)} треков")
    
    conn.close()
    random.shuffle(all_recs)
    print(f"🎯 Итого рекомендаций: {len(all_recs)} (Spotify: {spotify_count})")
    return jsonify(all_recs)

@app.route('/spotify/login')
@login_required
def spotify_login():
    # ВАЖНО: streaming должен быть в списке!
    scope = "streaming user-read-email user-read-private user-read-playback-state user-modify-playback-state user-library-read"
    params = {
        'response_type': 'code',
        'client_id': SPOTIFY_CLIENT_ID,
        'scope': scope,
        'redirect_uri': SPOTIFY_REDIRECT_URI,
    }
    auth_url = "https://accounts.spotify.com/authorize?" + urlencode(params)
    return redirect(auth_url)

@app.route('/spotify/callback')
@login_required
def spotify_callback():
    code = request.args.get('code')
    if not code:
        flash('Ошибка авторизации Spotify', 'error')
        return redirect(url_for('index'))
    
    auth_string = f"{SPOTIFY_CLIENT_ID}:{SPOTIFY_CLIENT_SECRET}"
    auth_bytes = auth_string.encode("utf-8")
    auth_base64 = str(base64.b64encode(auth_bytes), "utf-8")
    
    headers = {"Authorization": f"Basic {auth_base64}", "Content-Type": "application/x-www-form-urlencoded"}
    data = {"grant_type": "authorization_code", "code": code, "redirect_uri": SPOTIFY_REDIRECT_URI}
    
    response = requests.post("https://accounts.spotify.com/api/token", headers=headers, data=data)
    result = response.json()
    
    if 'access_token' in result:
        session['spotify_access_token'] = result['access_token']
        session['spotify_refresh_token'] = result.get('refresh_token', '')
        session['spotify_expires'] = time.time() + result['expires_in']
        flash('Spotify подключён!', 'success')
    else:
        flash('Ошибка подключения Spotify', 'error')
    
    return redirect(url_for('recommendations_page'))

@app.route('/spotify/disconnect')
@login_required
def spotify_disconnect():
    session.pop('spotify_access_token', None)
    session.pop('spotify_refresh_token', None)
    session.pop('spotify_expires', None)
    flash('Spotify отключён', 'info')
    return redirect(url_for('recommendations_page'))

# ========== SEARCH ALL (LOCAL + SPOTIFY) ==========
@app.route('/api/search/all')
@login_required
def search_all():
    q = request.args.get('q', '').strip()
    print(f"\n🔍 ========== ПОИСК: '{q}' ==========")
    
    if not q:
        return jsonify({'tracks': [], 'albums': [], 'spotify_connected': False})
    
    results = {'tracks': [], 'albums': [], 'spotify_connected': True}
    
    # 1. Поиск в локальной БД
    conn = get_db()
    local_tracks = conn.execute("""
        SELECT id, title, artist, album, cover_emoji, duration, 'local' as source
        FROM songs 
        WHERE is_original=1 AND (LOWER(title) LIKE ? OR LOWER(artist) LIKE ?)
    """, (f'%{q.lower()}%', f'%{q.lower()}%')).fetchall()
    
    print(f"📀 Локальных треков найдено: {len(local_tracks)}")
    for t in local_tracks:
        print(f"  - {t['artist']} - {t['title']}")
        results['tracks'].append(dict(t))
    
    # 2. Поиск в Spotify через Client Credentials
    try:
        auth_url = "https://accounts.spotify.com/api/token"
        auth_string = f"{SPOTIFY_CLIENT_ID}:{SPOTIFY_CLIENT_SECRET}"
        auth_bytes = auth_string.encode("utf-8")
        auth_base64 = str(base64.b64encode(auth_bytes), "utf-8")
        
        headers = {
            "Authorization": f"Basic {auth_base64}",
            "Content-Type": "application/x-www-form-urlencoded"
        }
        data = {"grant_type": "client_credentials"}
        
        print("🔑 Получаем Spotify Client Token...")
        token_resp = requests.post(auth_url, headers=headers, data=data, timeout=10)
        token_data = token_resp.json()
        
        if 'access_token' in token_data:
            search_token = token_data['access_token']
            print("✅ Client Token получен")
            
            search_headers = {"Authorization": f"Bearer {search_token}"}
            print(f"🌐 Ищем в Spotify: '{q}'")
            
            # ИСПРАВЛЕНО: убран limit, добавлен market
            resp = requests.get(
                "https://api.spotify.com/v1/search",
                headers=search_headers,
                params={
                    'q': q,
                    'type': 'track,album',
                    'market': 'US'
                },
                timeout=10
            )
            
            print(f"📡 Ответ Spotify: {resp.status_code}")
            
            if resp.status_code == 200:
                data = resp.json()
                
                # Треки из Spotify
                spotify_tracks_count = len(data['tracks']['items'])
                print(f"🎵 Треков из Spotify: {spotify_tracks_count}")
                
                for item in data['tracks']['items']:
                    results['tracks'].append({
                        'spotify_id': item['id'],
                        'title': item['name'],
                        'artist': item['artists'][0]['name'],
                        'cover': item['album']['images'][0]['url'] if item['album']['images'] else '',
                        'duration': f"{item['duration_ms']//60000}:{(item['duration_ms']//1000)%60:02d}",
                        'source': 'spotify',
                        'preview_url': item.get('preview_url', '')
                    })
                
                # Альбомы из Spotify
                spotify_albums_count = len(data['albums']['items'])
                print(f"💿 Альбомов из Spotify: {spotify_albums_count}")
                
                for item in data['albums']['items']:
                    results['albums'].append({
                        'spotify_id': item['id'],
                        'name': item['name'],
                        'artist': item['artists'][0]['name'],
                        'cover': item['images'][0]['url'] if item['images'] else '',
                        'total_tracks': item['total_tracks'],
                        'source': 'spotify',
                        'type': 'album'
                    })
                
                print(f"✅ ВСЕГО: {len(results['tracks'])} треков, {len(results['albums'])} альбомов")
                results['spotify_connected'] = True
            else:
                print(f"❌ Ошибка Spotify API: {resp.status_code}")
                print(f"   Ответ: {resp.text[:200]}")
                results['spotify_connected'] = False
        else:
            print(f"❌ Не удалось получить Client Token: {token_data}")
            results['spotify_connected'] = False
            
    except Exception as e:
        print(f"❌ Ошибка поиска в Spotify: {e}")
        import traceback
        traceback.print_exc()
        results['spotify_connected'] = False
    
    conn.close()
    print(f"📦 ИТОГОВЫЙ ОТВЕТ: {len(results['tracks'])} треков, {len(results['albums'])} альбомов\n")
    return jsonify(results)
# ========== LIBRARY MANAGEMENT ==========
@app.route('/api/library/save', methods=['POST'])
@login_required
def save_to_library():
    try:
        data = request.json
        source = data.get('source', 'local')  # ✅ Получаем source
        item_type = data.get('type', 'track')  # track или album
        
        conn = get_db()
        
        if item_type == 'album':
            # Сохранение альбома
            spotify_id = data.get('spotify_id')
            name = data.get('name') or data.get('title')
            artist = data.get('artist')
            cover = data.get('cover') or ''
            
            # Проверяем, есть ли уже в библиотеке
            existing = conn.execute(
                "SELECT 1 FROM spotify_library WHERE user_id=? AND spotify_id=?",
                (current_user.id, spotify_id)
            ).fetchone()
            
            if existing:
                conn.close()
                return jsonify({"error": "Уже в библиотеке"}), 400
            
            conn.execute("""
                INSERT INTO spotify_library (user_id, spotify_id, name, artist, cover, type)
                VALUES (?, ?, ?, ?, ?, 'album')
            """, (current_user.id, spotify_id, name, artist, cover))
            
        else:
            # Сохранение трека
            if source == 'spotify':
                # Spotify трек
                spotify_id = data.get('spotify_id')
                title = data.get('title') or data.get('name')
                artist = data.get('artist')
                cover = data.get('cover') or ''
                
                # Проверяем, есть ли уже
                existing = conn.execute(
                    "SELECT 1 FROM spotify_library WHERE user_id=? AND spotify_id=?",
                    (current_user.id, spotify_id)
                ).fetchone()
                
                if existing:
                    conn.close()
                    return jsonify({"error": "Уже в библиотеке"}), 400
                
                conn.execute("""
                    INSERT INTO spotify_library (user_id, spotify_id, name, artist, cover, type)
                    VALUES (?, ?, ?, ?, ?, 'track')
                """, (current_user.id, spotify_id, title, artist, cover))
                
            else:
                # Локальный трек
                song_id = data.get('id')
                existing = conn.execute(
                    "SELECT 1 FROM library WHERE user_id=? AND song_id=?",
                    (current_user.id, song_id)
                ).fetchone()
                
                if existing:
                    conn.close()
                    return jsonify({"error": "Уже в библиотеке"}), 400
                
                conn.execute(
                    "INSERT INTO library (user_id, song_id) VALUES (?,?)",
                    (current_user.id, song_id)
                )
        
        conn.commit()
        conn.close()
        return jsonify({"success": True})
        
    except Exception as e:
        print(f"❌ Save to library error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

@app.route('/api/library/remove', methods=['POST'])
@login_required
def remove_from_library():
    try:
        data = request.json
        source = data.get('source', 'local')
        item_type = data.get('type', 'track')
        spotify_id = data.get('spotify_id')
        track_id = data.get('id')
        
        conn = get_db()
        
        if source == 'spotify':
            # Удаляем из Spotify библиотеки
            conn.execute("""
                DELETE FROM spotify_library 
                WHERE user_id = ? AND spotify_id = ?
            """, (current_user.id, spotify_id))
        else:
            # Удаляем локальный трек
            conn.execute("""
                DELETE FROM library 
                WHERE user_id = ? AND song_id = ?
            """, (current_user.id, track_id))
        
        conn.commit()
        conn.close()
        
        return jsonify({"success": True})
        
    except Exception as e:
        print(f"❌ Remove error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

@app.route('/api/library')
@login_required
def get_library():
    conn = get_db()
    
    # Локальные треки
    local_tracks = conn.execute("""
        SELECT s.id, s.title, s.artist, s.cover_emoji as cover, 'local' as source
        FROM library l
        JOIN songs s ON l.song_id = s.id
        WHERE l.user_id = ?
    """, (current_user.id,)).fetchall()
    
    # Spotify элементы (треки и альбомы)
    spotify_items = conn.execute("""
        SELECT id, spotify_id, name as title, artist, cover, type
        FROM spotify_library
        WHERE user_id = ?
    """, (current_user.id,)).fetchall()
    
    conn.close()
    
    # Формируем ответ
    tracks = []
    albums = []
    
    # Добавляем локальные треки
    for t in local_tracks:
        tracks.append(dict(t))
    
    # Добавляем Spotify элементы
    for item in spotify_items:
        item_dict = dict(item)
        item_dict['source'] = 'spotify'  # ✅ Важно!
        
        if item_dict['type'] == 'track':
            tracks.append(item_dict)
        else:
            albums.append(item_dict)
    
    return jsonify({'tracks': tracks, 'albums': albums})

@app.route('/api/update-profile', methods=['POST'])
@login_required
def update_profile():
    try:
        username = request.form.get('username', '').strip()
        telegram = request.form.get('telegram', '').strip()
        tiktok = request.form.get('tiktok', '').strip()
        
        if not username:
            return jsonify({"error": "Имя не может быть пустым"}), 400

        conn = get_db()
        
        # Проверка уникальности
        existing = conn.execute("SELECT id FROM users WHERE username=? AND id != ?", 
                                (username, current_user.id)).fetchone()
        if existing:
            conn.close()
            return jsonify({"error": "Это имя уже занято"}), 400

        avatar_filename = None
        background_filename = None
        
        # Создаём папки если нужно
        os.makedirs(AVATAR_FOLDER, exist_ok=True)
        os.makedirs(BACKGROUND_FOLDER, exist_ok=True)
        
        # Обработка аватарки
        if 'avatar' in request.files:
            file = request.files['avatar']
            if file and file.filename and file.filename != '':
                ext = file.filename.rsplit('.', 1)[1].lower()
                if ext in {'jpg', 'png', 'jpeg', 'gif'}:
                    avatar_filename = f"{current_user.id}_{int(time.time())}.{ext}"
                    file.save(os.path.join(AVATAR_FOLDER, avatar_filename))

        # Обработка фона
        if 'background' in request.files:
            file = request.files['background']
            if file and file.filename and file.filename != '':
                ext = file.filename.rsplit('.', 1)[1].lower()
                if ext in {'jpg', 'png', 'jpeg', 'gif'}:
                    background_filename = f"{current_user.id}_bg_{int(time.time())}.{ext}"
                    file.save(os.path.join(BACKGROUND_FOLDER, background_filename))

        # Обновляем БД
        if avatar_filename and background_filename:
            conn.execute("""
                UPDATE users SET username=?, avatar=?, background=?, telegram=?, tiktok=? 
                WHERE id=?
            """, (username, avatar_filename, background_filename, telegram, tiktok, current_user.id))
        elif avatar_filename:
            conn.execute("""
                UPDATE users SET username=?, avatar=?, telegram=?, tiktok=? 
                WHERE id=?
            """, (username, avatar_filename, telegram, tiktok, current_user.id))
        elif background_filename:
            conn.execute("""
                UPDATE users SET username=?, background=?, telegram=?, tiktok=? 
                WHERE id=?
            """, (username, background_filename, telegram, tiktok, current_user.id))
        else:
            conn.execute("""
                UPDATE users SET username=?, telegram=?, tiktok=? 
                WHERE id=?
            """, (username, telegram, tiktok, current_user.id))
        
        conn.commit()
        conn.close()
        
        print(f"✅ Профиль {current_user.id} обновлён")
        return jsonify({"success": True, "message": "Профиль обновлён"})
        
    except Exception as e:
        print(f"❌ Ошибка обновления профиля: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Внутренняя ошибка: {str(e)}"}), 500
@app.route('/api/set-favorite-track', methods=['POST'])
@login_required
def set_favorite_track():
    try:
        data = request.json
        track_id = data.get('track_id')
        track_title = data.get('title')
        track_artist = data.get('artist')
        track_cover = data.get('cover')
        
        if not track_id or not track_title or not track_artist:
            return jsonify({"error": "Не все поля заполнены"}), 400
        
        conn = get_db()
        conn.execute("""
            UPDATE users SET 
                favorite_track_id=?, 
                favorite_track_title=?, 
                favorite_track_artist=?, 
                favorite_track_cover=?
            WHERE id=?
        """, (track_id, track_title, track_artist, track_cover, current_user.id))
        
        conn.commit()
        conn.close()
        
        return jsonify({"success": True})
    except Exception as e:
        print(f"❌ Ошибка установки любимого трека: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/remove-favorite-track', methods=['POST'])
@login_required
def remove_favorite_track():
    try:
        conn = get_db()
        conn.execute("""
            UPDATE users SET 
                favorite_track_id=NULL, 
                favorite_track_title=NULL, 
                favorite_track_artist=NULL, 
                favorite_track_cover=NULL
            WHERE id=?
        """, (current_user.id,))
        conn.commit()
        conn.close()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    
@app.route('/api/save-bg-position', methods=['POST'])
@login_required
def save_bg_position():
    try:
        data = request.json
        scale = data.get('scale', 100)
        position_x = data.get('position_x', 0)
        position_y = data.get('position_y', 0)
        
        conn = get_db()
        conn.execute("""
            UPDATE users SET bg_scale=?, bg_position_x=?, bg_position_y=?
            WHERE id=?
        """, (scale, position_x, position_y, current_user.id))
        conn.commit()
        conn.close()
        
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/remove-background', methods=['POST'])
@login_required
def remove_background():
    try:
        conn = get_db()
        conn.execute("""
            UPDATE users SET background=NULL, bg_scale=NULL, bg_position_x=NULL, bg_position_y=NULL
            WHERE id=?
        """, (current_user.id,))
        conn.commit()
        conn.close()
        
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    
# ========== ЗАПУСК ==========
if __name__ == '__main__':
    print("🚀 grotesque running on http://127.0.0.1:5000")
    app.run(debug=True, port=5000)