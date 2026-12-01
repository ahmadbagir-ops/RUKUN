"""Bantuan uji untuk MySQL: setiap uji memakai database sendiri (rukunin_uji_<acak>) yang dihapus setelah semua uji selesai.

Syarat: MySQL (XAMPP) sedang berjalan. Ubah akses lewat DB_HOST / DB_PORT / DB_USER / DB_PASSWORD bila perlu.
"""
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from smartrt import core  # noqa: E402
from smartrt.config import Config  # noqa: E402

_DIBUAT = []


def config():
    """Pengaturan app untuk satu uji: database baru yang kosong."""
    nama = "rukunin_uji_" + uuid.uuid4().hex[:12]
    _DIBUAT.append(nama)
    return {"DB_NAME": nama}


def buka(app):
    """Koneksi langsung ke database uji (autocommit, selalu membaca data terbaru) untuk memeriksa isi tabel."""
    return core.connect(app.config, autocommit=True)


def hapus_semua():
    if not _DIBUAT:
        return
    cfg = {"DB_HOST": Config.DB_HOST, "DB_PORT": Config.DB_PORT, "DB_USER": Config.DB_USER,
           "DB_PASSWORD": Config.DB_PASSWORD, "DB_NAME": ""}
    server = core.connect(cfg, database=False, autocommit=True)
    for nama in _DIBUAT:
        server.execute(f"DROP DATABASE IF EXISTS `{nama}`")
    server.close()
    _DIBUAT.clear()
