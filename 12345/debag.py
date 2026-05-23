import os
import sqlite3

print("🔍 === ДИАГНОСТИКА ===\n")

# 1. Проверка папки с музыкой
music_folder = os.path.join('static', 'music')
print(f"📁 Папка с музыкой: {music_folder}")
print(f"   Существует: {os.path.exists(music_folder)}")

if os.path.exists(music_folder):
    files = os.listdir(music_folder)
    print(f"   Файлов в папке: {len(files)}")
    for f in files:
        full_path = os.path.join(music_folder, f)
        size = os.path.getsize(full_path)
        print(f"   ✓ {f} ({size:,} байт)")
else:
    print(f"   ❌ Папка не существует!")
    os.makedirs(music_folder)
    print(f"   ✓ Папка создана")

# 2. Проверка базы данных
print("\n🗄️  База данных:")
if os.path.exists('database.db'):
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    
    # Проверяем таблицу songs
    c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='songs'")
    if not c.fetchone():
        print("   ❌ Таблица 'songs' не существует!")
    else:
        print("   ✓ Таблица 'songs' существует")
        
        # Проверяем колонки
        c.execute("PRAGMA table_info(songs)")
        columns = [col[1] for col in c.fetchall()]
        print(f"   Колонки: {', '.join(columns)}")
        
        # Проверяем треки
        c.execute("SELECT id, title, artist, filename FROM songs")
        songs = c.fetchall()
        print(f"\n   Найдено треков: {len(songs)}")
        
        for song in songs:
            song_id, title, artist, filename = song
            file_path = os.path.join(music_folder, filename)
            exists = os.path.exists(file_path)
            status = "✓" if exists else "❌"
            print(f"   {status} [{song_id}] {title} - {artist}")
            print(f"      Файл: {filename}")
            if not exists:
                print(f"      Путь: {file_path}")
                print(f"      💡 Совет: Положите файл в static/music/")
    
    conn.close()
else:
    print("   ❌ database.db не найден!")

print("\n=== КОНЕЦ ДИАГНОСТИКИ ===")