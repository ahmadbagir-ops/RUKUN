import os
import secrets
from datetime import timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INSTANCE = os.path.join(ROOT, "instance")
os.makedirs(INSTANCE, exist_ok=True)


def _secret_key():
    """SECRET_KEY dari env, atau dibuat sekali dan disimpan di instance/secret.key."""
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    path = os.path.join(INSTANCE, "secret.key")
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_hex(32))
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    with open(path) as f:
        return f.read().strip()


class Config:
    SECRET_KEY = _secret_key()
    # Database MySQL / MariaDB. Nilai bawaan = pengaturan XAMPP (user root, tanpa kata sandi, port 3306).
    # Ubah lewat variabel lingkungan bila perlu, mis. DB_PASSWORD=rahasia
    DB_HOST = os.environ.get("DB_HOST", "127.0.0.1")
    DB_PORT = int(os.environ.get("DB_PORT", "3306"))
    DB_USER = os.environ.get("DB_USER", "root")
    DB_PASSWORD = os.environ.get("DB_PASSWORD", "")
    DB_NAME = os.environ.get("DB_NAME", "rukunin")                 # dibuat otomatis bila belum ada
    UPLOAD_FOLDER = os.path.join(INSTANCE, "uploads")
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024           # batas satu permintaan 10 MB (pendaftaran: KTP + KK, maks. 4 MB per berkas)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("COOKIE_SECURE") == "1"   # set 1 bila memakai HTTPS
    PERMANENT_SESSION_LIFETIME = timedelta(hours=4)
    PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "")          # mis. http://192.168.1.10:5000
    ALLOW_REGISTRATION = os.environ.get("ALLOW_REGISTRATION", "1") == "1"   # 0 = tutup halaman /daftar
    # Koordinat untuk kartu cuaca di panel kanan (bisa juga diisi lewat Pengaturan: kunci "lat" dan "lng")
    WEATHER_LAT = float(os.environ.get("WEATHER_LAT", "-6.2088"))
    WEATHER_LNG = float(os.environ.get("WEATHER_LNG", "106.8456"))

    # Alarm yang berbunyi otomatis di HP lewat aplikasi ntfy (lihat smartrt/ntfy_push.py dan README bagian "Alarm berbunyi di HP")
    NTFY_MODE = os.environ.get("NTFY_MODE", "on")                      # on | off
    NTFY_SERVER = os.environ.get("NTFY_SERVER", "https://ntfy.sh")
    NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "")                      # kosong = dibuat acak otomatis dan disimpan di instance/ntfy_topic.txt
    NTFY_TOPIC_FILE = os.path.join(INSTANCE, "ntfy_topic.txt")
    NTFY_ASYNC = True                                                  # kirim di thread terpisah (False hanya untuk uji)
