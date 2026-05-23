import requests
import base64
import time

class SpotifyRecommender:
    def __init__(self, client_id, client_secret):
        self.client_id = client_id
        self.client_secret = client_secret
        self.token = None
        self.token_expires = 0

    def _get_token(self):
        """Получает токен"""
        if self.token and time.time() < self.token_expires:
            return self.token

        auth_url = "https://accounts.spotify.com/api/token"
        auth_string = f"{self.client_id}:{self.client_secret}"
        auth_bytes = auth_string.encode("utf-8")
        auth_base64 = str(base64.b64encode(auth_bytes), "utf-8")
        
        headers = {
            "Authorization": f"Basic {auth_base64}",
            "Content-Type": "application/x-www-form-urlencoded"
        }
        data = {"grant_type": "client_credentials"}

        try:
            response = requests.post(auth_url, headers=headers, data=data, timeout=10)
            response.raise_for_status()
            result = response.json()
            
            self.token = result["access_token"]
            self.token_expires = time.time() + result["expires_in"] - 60
            
            print("✅ Токен Spotify обновлен")
            return self.token
        except Exception as e:
            print(f"❌ Ошибка токена: {e}")
            return None

    def get_recommendations(self, seed_name, seed_artist, limit=8):
        """Возвращает рекомендации ТОЛЬКО из Spotify"""
        print(f"🔍 Spotify: {seed_artist} - {seed_name}")
        
        token = self._get_token()
        if not token:
            return []

        headers = {"Authorization": f"Bearer {token}"}
        all_tracks = []

        # 1. Пробуем по треку
        try:
            search_url = f"https://api.spotify.com/v1/search?q=track:{seed_name} artist:{seed_artist}&type=track&limit=1"
            resp = requests.get(search_url, headers=headers, timeout=10)
            
            if resp.status_code == 200 and resp.json()["tracks"]["items"]:
                seed_id = resp.json()["tracks"]["items"][0]["id"]
                print(f"✅ Найден трек: {seed_id}")
                
                rec_url = f"https://api.spotify.com/v1/recommendations?seed_tracks={seed_id}&limit={limit}"
                rec_resp = requests.get(rec_url, headers=headers, timeout=10)
                
                if rec_resp.status_code == 200:
                    tracks = rec_resp.json()["tracks"]
                    all_tracks.extend(tracks)
                    print(f"📊 По треку: {len(tracks)}")
        except Exception as e:
            print(f"⚠️ Ошибка по треку: {e}")

        # 2. Если мало — пробуем по артисту
        if len(all_tracks) < limit:
            try:
                search_url = f"https://api.spotify.com/v1/search?q=artist:{seed_artist}&type=track&limit=5"
                resp = requests.get(search_url, headers=headers, timeout=10)
                
                if resp.status_code == 200 and resp.json()["tracks"]["items"]:
                    items = resp.json()["tracks"]["items"]
                    seed_id = items[0]["id"]
                    
                    rec_url = f"https://api.spotify.com/v1/recommendations?seed_tracks={seed_id}&limit={limit}"
                    rec_resp = requests.get(rec_url, headers=headers, timeout=10)
                    
                    if rec_resp.status_code == 200:
                        tracks = rec_resp.json()["tracks"]
                        all_tracks.extend(tracks)
                        print(f"📊 По артисту: {len(tracks)}")
            except Exception as e:
                print(f"⚠️ Ошибка по артисту: {e}")

        # 3. Если всё ещё мало — популярные треки
        if len(all_tracks) < limit:
            try:
                queries = [
                    "year:2024 popularity:>80",
                    "genre:pop year:2024",
                    "genre:electronic year:2024"
                ]
                
                for q in queries:
                    if len(all_tracks) >= limit:
                        break
                        
                    url = f"https://api.spotify.com/v1/search?q={q}&type=track&limit={limit}"
                    resp = requests.get(url, headers=headers, timeout=10)
                    
                    if resp.status_code == 200:
                        tracks = resp.json()["tracks"]["items"]
                        all_tracks.extend(tracks)
                        print(f"📊 Популярное '{q}': {len(tracks)}")
            except Exception as e:
                print(f"⚠️ Ошибка популярного: {e}")

        # Убираем дубликаты и обрезаем до limit
        seen_ids = set()
        unique_tracks = []
        for t in all_tracks:
            if t["id"] not in seen_ids:
                seen_ids.add(t["id"])
                unique_tracks.append(t)
        
        result = unique_tracks[:limit]
        print(f"✅ Spotify вернул {len(result)} рекомендаций")
        
        return self._format_tracks(result) if result else []

    def _format_tracks(self, tracks):
        """Форматирует треки"""
        formatted = []
        for t in tracks:
            img = t["album"]["images"][0]["url"] if t["album"]["images"] else ""
            has_preview = bool(t.get("preview_url"))
            
            formatted.append({
                "id": t["id"],
                "title": t["name"],
                "artist": t["artists"][0]["name"],
                "album": t["album"]["name"],
                "cover": img,
                "preview_url": t.get("preview_url"),
                "spotify_url": t["external_urls"]["spotify"],
                "is_spotify": True,
                "has_preview": has_preview
            })
        return formatted