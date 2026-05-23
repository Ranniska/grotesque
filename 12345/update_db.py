import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'database.db')

conn = sqlite3.connect(DB_PATH)
c = conn.cursor()

# Добавляем новые колонки если их нет
try:
    c.execute("ALTER TABLE users ADD COLUMN background TEXT")
    print("✅ Добавлена колонка background")
except sqlite3.OperationalError:
    print("ℹ️  Колонка background уже существует")

try:
    c.execute("ALTER TABLE users ADD COLUMN favorite_track_id INTEGER")
    print("✅ Добавлена колонка favorite_track_id")
except sqlite3.OperationalError:
    print("ℹ️  Колонка favorite_track_id уже существует")

try:
    c.execute("ALTER TABLE users ADD COLUMN favorite_track_title TEXT")
    print("✅ Добавлена колонка favorite_track_title")
except sqlite3.OperationalError:
    print("ℹ️  Колонка favorite_track_title уже существует")

try:
    c.execute("ALTER TABLE users ADD COLUMN favorite_track_artist TEXT")
    print("✅ Добавлена колонка favorite_track_artist")
except sqlite3.OperationalError:
    print("ℹ️  Колонка favorite_track_artist уже существует")

try:
    c.execute("ALTER TABLE users ADD COLUMN favorite_track_cover TEXT")
    print("✅ Добавлена колонка favorite_track_cover")
except sqlite3.OperationalError:
    print("ℹ️  Колонка favorite_track_cover уже существует")
try:
    c.execute("ALTER TABLE users ADD COLUMN bg_scale INTEGER DEFAULT 100")
except: pass
try:
    c.execute("ALTER TABLE users ADD COLUMN bg_position_x INTEGER DEFAULT 0")
except: pass
try:
    c.execute("ALTER TABLE users ADD COLUMN bg_position_y INTEGER DEFAULT 0")
except: pass

conn.commit()
conn.close()

os.makedirs(os.path.join(BASE_DIR, 'static', 'backgrounds'), exist_ok=True)
print("\n✅ База данных обновлена!")