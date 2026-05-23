import os
import sqlite3

print("🔍 Проверка файлов...")

# Проверка папки
music_folder = os.path.join('static', 'music')
print(f"\n📁 Папка с музыкой: {music_folder}")
print(f"✅ Существует: {os.path.exists(music_folder)}")

if os.path.exists(music_folder):
    files = os.listdir(music_folder)
    print(f"📄 Файлов в папке: {len(files)}")
    for f in files:
        size = os.path.getsize(os.path.join(music_folder, f))
        print(f"   - {f} ({size} байт)")

# Проверка БД
print("\n🗄️ База данных:")
if os.path.exists('database.db'):
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("SELECT id, title, artist, filename FROM songs")
    songs = c.fetchall()
    print(f"✅ Треков в БД: {len(songs)}")
    for song in songs:
        file_path = os.path.join(music_folder, song[3])
        exists = os.path.exists(file_path)
        print(f"   - {song[1]} - {song[2]}")
        print(f"     Файл: {song[3]} | Существует: {exists}")
    conn.close()
else:
    print("❌ database.db не найден")