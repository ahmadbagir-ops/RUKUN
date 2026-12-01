"""Uji khusus lapisan MySQL: tipe data, relasi/constraint, upsert pengaturan, dashboard semua peran, pesan galat koneksi.
Jalankan:  python -m pytest -q tests/test_mysql.py   (MySQL XAMPP harus sedang berjalan)"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))
import dbuji  # noqa: E402
from test_smoke import app, login, post  # noqa: E402,F401

from smartrt import core  # noqa: E402


def test_semua_tabel_dan_relasi_terbentuk(app):
    con = dbuji.buka(app)
    tabel = {r[0] for r in con.execute("SHOW TABLES").fetchall()}
    assert len(tabel) == 20 and {"users", "warga", "surat", "tagihan", "transaksi", "voting_suara"} <= tabel
    fk = con.execute("SELECT COUNT(*) FROM information_schema.table_constraints "
                     "WHERE constraint_schema=? AND constraint_type='FOREIGN KEY'", (app.config["DB_NAME"],)).fetchone()[0]
    assert fk == 27                                   # relasi benar-benar dibuat (bukan 'REFERENCES' yang diabaikan MySQL)
    engine = {r[0] for r in con.execute("SELECT engine FROM information_schema.tables WHERE table_schema=?",
                                        (app.config["DB_NAME"],)).fetchall()}
    assert engine == {"InnoDB"}


def test_init_db_idempoten(app):
    n = dbuji.buka(app).execute("SELECT COUNT(*) FROM users").fetchone()[0]
    with app.app_context():
        core.init_db()                                # dijalankan lagi: tabel tidak dibuat ulang, seed tidak diulang
    assert dbuji.buka(app).execute("SELECT COUNT(*) FROM users").fetchone()[0] == n == 7


def test_tipe_data_dan_akses_baris(app):
    con = dbuji.buka(app)
    r = con.execute("SELECT id, username, created_at, aktif FROM users WHERE username=?", ("ketua",)).fetchone()
    assert r["username"] == r[1] == "ketua" and r.keys() == ["id", "username", "created_at", "aktif"]
    assert dict(r)["id"] == r[0]
    assert isinstance(r["created_at"], str) and len(r["created_at"]) == 19          # 'YYYY-MM-DD HH:MM:SS'
    w = con.execute("SELECT tgl_lahir FROM warga WHERE nama='Budi Santoso'").fetchone()[0]
    assert isinstance(w, str) and len(w) == 10                                       # 'YYYY-MM-DD'
    total = con.execute("SELECT SUM(nominal) FROM transaksi").fetchone()[0]
    assert type(total) is int and total == 1500000 + 35000 + 250000                  # DECIMAL -> int
    assert r == tuple(r)                                                             # Row dapat dibandingkan dengan tuple
    with pytest.raises(KeyError):
        r["tidak_ada"]


def test_penanda_tanda_tanya_dan_persen_harafiah(app):
    con = dbuji.buka(app)
    # '?' di dalam tanda kutip bukan parameter; '%' harafiah tidak merusak format PyMySQL
    assert con.execute("SELECT '?' AS a, '100%' AS b, ? AS c", ("x",)).fetchone() == ("?", "100%", "x")
    assert con.execute("SELECT COUNT(*) FROM users WHERE nama LIKE '%an%' AND role=?", ("warga",)).fetchone()[0] >= 1
    assert con.execute("SELECT COUNT(*) FROM users WHERE nama LIKE ?", ("%an%",)).fetchone()[0] >= 1


def test_constraint_database_ditegakkan(app):
    con = dbuji.buka(app)
    with pytest.raises(core.IntegrityError):                       # UNIQUE username
        con.execute("INSERT INTO users(username,password_hash,nama,role) VALUES('admin','x','x','admin')")
    with pytest.raises(core.IntegrityError):                       # FOREIGN KEY: warga tidak ada
        con.execute("INSERT INTO surat(warga_id,jenis,keperluan) VALUES(9999,'a','b')")
    with pytest.raises(core.DBError):                              # CHECK: peran tidak dikenal
        con.execute("INSERT INTO users(username,password_hash,nama,role) VALUES('zz','x','x','presiden')")
    with pytest.raises(core.DBError):                              # CHECK: nominal harus > 0
        con.execute("INSERT INTO transaksi(tipe,kategori,nominal,tanggal) VALUES('pemasukan','x',0,'2026-01-01')")
    with pytest.raises(core.DataError):                            # mode STRICT: data kepanjangan ditolak, bukan dipotong
        con.execute("INSERT INTO users(username,password_hash,nama,role) VALUES(?,'x','x','warga')", ("u" * 80,))


def test_pengaturan_upsert(app):
    a = login(app, "admin")
    data = {"nama_rt": "RT 09", "kelurahan": "Kel A", "kecamatan": "Kec B", "kota": "Kota C",
            "alamat_sekretariat": "Jl. X", "info_pembayaran": "BCA 123", "nama_ttd": "", "iuran_bulanan": "40000"}
    assert post(a, "/admin/pengaturan", data).status_code == 302
    data.update(nama_rt="RT 10", iuran_bulanan="45000")
    assert post(a, "/admin/pengaturan", data).status_code == 302            # kedua kali: UPDATE lewat ON DUPLICATE KEY
    con = dbuji.buka(app)
    got = {r["nama"]: r["nilai"] for r in con.execute("SELECT nama, nilai FROM settings").fetchall()}
    assert got["nama_rt"] == "RT 10" and got["iuran_bulanan"] == "45000" and got["kota"] == "Kota C"
    assert con.execute("SELECT COUNT(*) FROM settings WHERE nama='nama_rt'").fetchone()[0] == 1
    assert b"RT 10" in a.get("/admin/pengaturan").data


@pytest.mark.parametrize("user", ["admin", "ketua", "sekretaris", "bendahara", "humas", "warga"])
def test_dashboard_dan_api_semua_peran(app, user):
    from test_smoke import PW
    PW.setdefault("humas", "Rkn-Hms!9Vd1")
    c = login(app, user)
    assert c.get("/").status_code == 200
    r = c.get("/api/stats")
    assert r.status_code == 200 and r.get_json()["cards"]
    assert c.get("/api/notifikasi").status_code == 200
    assert c.get("/pengumuman").status_code == 200


def test_kas_dan_laporan_keuangan(app):
    b = login(app, "bendahara")
    assert b.get("/keuangan/").status_code == 200
    assert b.get("/keuangan/?bulan=2020-01&tipe=pemasukan").status_code == 200
    csv = b.get("/keuangan/export.csv")
    assert csv.status_code == 200 and b"Saldo Awal" in csv.data and b"2026-" in csv.data      # tanggal berupa teks ISO
    assert b.get("/tagihan").status_code == 200


def test_kegagalan_koneksi_memberi_pesan_jelas():
    salah = {"DB_HOST": "127.0.0.1", "DB_PORT": 3399, "DB_USER": "root", "DB_PASSWORD": "", "DB_NAME": "x"}
    with pytest.raises(RuntimeError) as e:
        core.connect(salah)
    assert "XAMPP" in str(e.value) and "Start" in str(e.value)
