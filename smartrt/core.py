"""Inti aplikasi: database (MySQL), keamanan (RBAC, CSRF, sesi), validasi input, notifikasi."""
import hmac
import os
import re
import secrets
import time
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import lru_cache, wraps
from urllib.parse import urlparse

import pymysql
from flask import abort, current_app, g, redirect, request, session, url_for
from pymysql.constants import FIELD_TYPE
from pymysql.converters import conversions, through

ROLES = {"admin": "Admin Sistem", "ketua": "Ketua RT", "sekretaris": "Sekretaris",
         "bendahara": "Bendahara", "humas": "Humas", "warga": "Warga"}
STAFF = ("ketua", "sekretaris", "bendahara")
PJ_ROLES = STAFF + ("humas",)            # peran yang boleh ditunjuk sebagai penanggung jawab laporan
ALL = tuple(ROLES)

STATUS = {  # kind -> status -> (label, warna badge)
    "surat": {"diajukan": ("Diajukan", "blue"), "menunggu_ketua": ("Menunggu Ketua RT", "amber"),
              "disetujui": ("Disetujui", "green"), "selesai": ("Selesai", "emerald"),
              "ditolak": ("Ditolak", "red")},
    "laporan": {"baru": ("Baru", "blue"), "diproses": ("Diproses", "amber"),
                "selesai": ("Selesai", "emerald"), "ditolak": ("Ditolak", "red")},
    "tagihan": {"belum_bayar": ("Belum Bayar", "red"), "menunggu_verifikasi": ("Menunggu Verifikasi", "blue"),
                "lunas": ("Lunas", "emerald"), "ditolak": ("Bukti Ditolak", "amber")},
    "aspirasi": {"baru": ("Baru", "blue"), "ditanggapi": ("Ditanggapi", "emerald")},
}
BLN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


class Invalid(Exception):
    """Kesalahan validasi input; pesannya ditampilkan ke pengguna."""


# ---------------------------------------------------------------- database (MySQL / MariaDB XAMPP)
# Kesalahan database yang perlu ditangani di route/aplikasi (dipakai di views dan app factory).
DBError = pymysql.MySQLError
IntegrityError = pymysql.IntegrityError          # data kembar (UNIQUE) atau relasi (FOREIGN KEY) tidak valid
DataError = pymysql.DataError                    # data melebihi panjang/rentang kolom

# Mode SQL sesi: STRICT agar data yang kepanjangan/salah ditolak (bukan dipotong diam-diam seperti bawaan XAMPP).
_SQL_MODE = "STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION"
CHARSET, COLLATION = "utf8mb4", "utf8mb4_general_ci"


def _desimal(s):
    """SUM()/AVG() di MySQL bertipe DECIMAL; ubah ke int (bila bulat) atau float agar hitungan Python tetap sederhana."""
    d = Decimal(s)
    return int(d) if d == d.to_integral_value() else float(d)


def _konverter():
    """Tanggal/waktu dikembalikan sebagai teks 'YYYY-MM-DD' / 'YYYY-MM-DD HH:MM:SS' (bukan objek date/datetime),
    sehingga template dan perbandingan tanggal di seluruh aplikasi bekerja sama seperti sebelumnya."""
    conv = dict(conversions)
    for t in (FIELD_TYPE.DATE, FIELD_TYPE.NEWDATE, FIELD_TYPE.DATETIME, FIELD_TYPE.TIMESTAMP, FIELD_TYPE.TIME):
        conv[t] = through
    conv[FIELD_TYPE.DECIMAL] = conv[FIELD_TYPE.NEWDECIMAL] = _desimal
    return conv


_KONV = _konverter()


class Row(tuple):
    """Baris hasil query: dapat dibaca lewat nama kolom (r["nama"]) maupun nomor urut (r[0]), seperti sqlite3.Row."""

    def __new__(cls, kolom, nilai):
        self = super().__new__(cls, nilai)
        self._kolom = kolom
        return self

    def __getitem__(self, k):
        if isinstance(k, str):
            try:
                return tuple.__getitem__(self, self._kolom.index(k))
            except ValueError:
                raise KeyError(k) from None
        return tuple.__getitem__(self, k)

    def keys(self):
        return list(self._kolom)


class Cursor:
    """Pembungkus kursor PyMySQL yang mengembalikan Row."""

    def __init__(self, cur):
        self._cur = cur
        self._kolom = [d[0] for d in cur.description] if cur.description else []

    lastrowid = property(lambda self: self._cur.lastrowid)
    rowcount = property(lambda self: self._cur.rowcount)

    def fetchone(self):
        r = self._cur.fetchone()
        return None if r is None else Row(self._kolom, r)

    def fetchall(self):
        return [Row(self._kolom, r) for r in self._cur.fetchall()]

    def __iter__(self):
        return iter(self.fetchall())

    def close(self):
        self._cur.close()


@lru_cache(maxsize=512)
def _terjemah(sql):
    """Kode aplikasi memakai penanda '?'; PyMySQL memakai '%s' (dan '%' harafiah harus ditulis '%%')."""
    out, kutip = [], None
    for ch in sql:
        if kutip:
            out.append("%%" if ch == "%" else ch)
            if ch == kutip:
                kutip = None
        elif ch in ("'", '"', "`"):
            kutip = ch
            out.append(ch)
        elif ch == "?":
            out.append("%s")
        elif ch == "%":
            out.append("%%")
        else:
            out.append(ch)
    return "".join(out)


class Koneksi:
    """Koneksi MySQL dengan antarmuka ringkas: execute(sql, args) -> Cursor, commit(), rollback(), close()."""

    def __init__(self, con):
        self._con = con

    def execute(self, sql, args=()):
        cur = self._con.cursor()
        try:
            cur.execute(_terjemah(sql), tuple(args))
        except Exception:
            cur.close()
            raise
        return Cursor(cur)

    def commit(self):
        self._con.commit()

    def rollback(self):
        self._con.rollback()

    def close(self):
        self._con.close()


def connect(cfg, database=True, autocommit=False):
    """Buka koneksi ke MySQL sesuai pengaturan (DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME)."""
    try:
        con = pymysql.connect(
            host=cfg["DB_HOST"], port=int(cfg["DB_PORT"]), user=cfg["DB_USER"], password=cfg["DB_PASSWORD"],
            database=cfg["DB_NAME"] if database else None, charset=CHARSET, conv=_KONV, autocommit=autocommit,
            connect_timeout=10, init_command=f"SET SESSION sql_mode='{_SQL_MODE}'")
    except pymysql.err.OperationalError as e:
        if e.args and e.args[0] in (2002, 2003, 2006, 2013):       # server MySQL belum berjalan / tidak terjangkau
            raise RuntimeError(
                f"Tidak dapat terhubung ke MySQL di {cfg['DB_HOST']}:{cfg['DB_PORT']}. "
                "Buka XAMPP Control Panel lalu klik Start pada MySQL, kemudian jalankan ulang aplikasi.") from e
        if e.args and e.args[0] == 1045:
            raise RuntimeError(
                f"MySQL menolak pengguna '{cfg['DB_USER']}'. Periksa DB_USER / DB_PASSWORD "
                "(bawaan XAMPP: user root dengan kata sandi kosong).") from e
        raise
    return Koneksi(con)


def db():
    if "db" not in g:
        g.db = connect(current_app.config)
    return g.db


def close_db(_=None):
    d = g.pop("db", None)
    if d is not None:
        d.close()


def q(sql, args=(), one=False):
    cur = db().execute(sql, args)
    rows = cur.fetchall()
    cur.close()
    return (rows[0] if rows else None) if one else rows


def scalar(sql, args=()):
    cur = db().execute(sql, args)
    r = cur.fetchone()
    cur.close()
    return r[0] if r else None


def ex(sql, args=(), commit=True):
    cur = db().execute(sql, args)
    if commit:
        db().commit()
    return cur.lastrowid


def _pecah_sql(teks):
    """Pecah berkas .sql menjadi pernyataan satu per satu (komentar '--' dibuang)."""
    bersih = "\n".join(re.sub(r"--.*$", "", baris) for baris in teks.splitlines())
    return [s.strip() for s in bersih.split(";") if s.strip()]


def init_db():
    """Buat database (bila belum ada), tabel (idempoten), dan isi data awal (bila masih kosong)."""
    from .database.seed import seed
    cfg = current_app.config
    nama = cfg["DB_NAME"]
    if not re.fullmatch(r"[A-Za-z0-9_]{1,64}", nama):
        raise RuntimeError("DB_NAME hanya boleh berisi huruf, angka, dan garis bawah.")
    server = connect(cfg, database=False)
    server.execute(f"CREATE DATABASE IF NOT EXISTS `{nama}` CHARACTER SET {CHARSET} COLLATE {COLLATION}")
    server.close()

    con = connect(cfg)
    with open(os.path.join(current_app.root_path, "database", "schema.sql"), encoding="utf-8") as f:
        for stmt in _pecah_sql(f.read()):
            con.execute(stmt)
    seed(con)
    con.commit()
    con.close()


# ---------------------------------------------------------------- sesi & RBAC
def current_user():
    if "user" not in g:
        uid = session.get("uid")
        g.user = q("SELECT * FROM users WHERE id=? AND aktif=1", (uid,), one=True) if uid else None
    return g.user


def roles_required(*roles):
    """Wajib login; bila `roles` diisi, peran pengguna harus termasuk di dalamnya."""
    def deco(f):
        @wraps(f)
        def wrapper(*a, **k):
            u = current_user()
            if not u:
                nxt = request.full_path.rstrip("?") if request.method == "GET" else None
                return redirect(url_for("main.login", next=nxt))
            if roles and u["role"] not in roles:
                abort(403)
            return f(*a, **k)
        return wrapper
    return deco


def login_required(f):
    return roles_required()(f)


def safe_next(url, default="/"):
    if url and url.startswith("/") and not url.startswith("//") and "\\" not in url:
        return url
    return default


def safe_back(default="/"):
    ref = request.referrer
    if ref:
        p = urlparse(ref)
        if p.netloc == request.host:
            return p.path + ("?" + p.query if p.query else "")
    return default


# ---------------------------------------------------------------- CSRF
def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


CSRF_BEBAS = set()   # nama route yang dikecualikan dari CSRF (saat ini tidak ada)


def csrf_protect():
    if request.endpoint in CSRF_BEBAS:
        return
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token") or ""
        real = session.get("csrf") or ""
        if not real or not hmac.compare_digest(sent, real):
            abort(400, "Token keamanan (CSRF) tidak valid atau kedaluwarsa. Muat ulang halaman lalu coba lagi.")


# ---------------------------------------------------------------- pembatasan login
_FAILS = {}


def login_locked(key):
    c = _FAILS.get(key)
    if c and time.time() - c[1] > 300:
        _FAILS.pop(key, None)
        return False
    return bool(c and c[0] >= 5)


def login_fail(key):
    c = _FAILS.get(key)
    if not c or time.time() - c[1] > 300:
        _FAILS[key] = [1, time.time()]
    else:
        c[0] += 1


def login_reset(key):
    _FAILS.pop(key, None)


_HITS = {}


def rate_limited(key, limit, window=3600, record=True):
    """True bila `key` sudah mencapai `limit` kejadian dalam `window` detik; bila belum, kejadian ini dicatat
    (kecuali record=False, yang hanya memeriksa)."""
    now = time.time()
    hits = [t for t in _HITS.get(key, []) if now - t < window]
    if len(hits) >= limit:
        _HITS[key] = hits
        return True
    if record:
        hits.append(now)
    _HITS[key] = hits
    return False


# ---------------------------------------------------------------- validasi input
def text(name, label, max=200, required=True, pattern=None):
    v = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", (request.form.get(name) or "").strip())
    if not v:
        if required:
            raise Invalid(f"{label} wajib diisi.")
        return None
    if len(v) > max:
        raise Invalid(f"{label} maksimal {max} karakter.")
    if pattern and not re.fullmatch(pattern, v):
        raise Invalid(f"Format {label} tidak valid.")
    return v


def choice(name, label, options, required=True):
    v = request.form.get(name) or ""
    if not v and not required:
        return None
    if v not in options:
        raise Invalid(f"Pilihan {label} tidak valid.")
    return v


def num(name, label, lo=0, hi=10 ** 10, required=True):
    raw = (request.form.get(name) or "").strip()
    if not raw and not required:
        return None
    if not re.fullmatch(r"\d{1,12}", raw) or not lo <= int(raw) <= hi:
        raise Invalid(f"{label} harus berupa angka bulat antara {lo} dan {hi}.")
    return int(raw)


def flt(name, label, lo, hi):
    raw = (request.form.get(name) or "").strip()
    if not raw:
        return None
    try:
        v = float(raw)
    except ValueError:
        raise Invalid(f"{label} tidak valid.")
    if not lo <= v <= hi:
        raise Invalid(f"{label} di luar rentang.")
    return v


def datestr(name, label, required=True):
    raw = (request.form.get(name) or "").strip()
    if not raw and not required:
        return None
    try:
        return datetime.strptime(raw, "%Y-%m-%d").date().isoformat()
    except ValueError:
        raise Invalid(f"Tanggal {label} tidak valid.")


def hash_pw(pw):
    """PBKDF2-SHA256: tersedia di semua build Python (scrypt bawaan Werkzeug tidak selalu ada)."""
    from werkzeug.security import generate_password_hash
    return generate_password_hash(pw, method="pbkdf2:sha256:600000")


def validate_password(pw):
    if len(pw) < 8 or len(pw) > 128 or not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
        raise Invalid("Kata sandi minimal 8 karakter dan harus memuat huruf serta angka.")


def save_image(field, required=False, label="Berkas gambar", max_mb=None):
    """Simpan gambar unggahan setelah memeriksa isi berkas (bukan sekadar ekstensi)."""
    f = request.files.get(field)
    if not f or not f.filename:
        if required:
            raise Invalid(f"{label} wajib diunggah.")
        return None
    head = f.stream.read(12)
    if max_mb:
        f.stream.seek(0, os.SEEK_END)
        if f.stream.tell() > max_mb * 1024 * 1024:
            raise Invalid(f"{label} terlalu besar (maksimal {max_mb} MB).")
    f.stream.seek(0)
    if head[:3] == b"\xff\xd8\xff":
        ext = "jpg"
    elif head[:8] == b"\x89PNG\r\n\x1a\n":
        ext = "png"
    elif head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        ext = "webp"
    else:
        raise Invalid(f"Format {label.lower()} harus JPG, PNG, atau WEBP.")
    name = f"{uuid.uuid4().hex}.{ext}"
    os.makedirs(current_app.config["UPLOAD_FOLDER"], exist_ok=True)
    f.save(os.path.join(current_app.config["UPLOAD_FOLDER"], name))
    return name


# ---------------------------------------------------------------- notifikasi, log, pengaturan
def notify(user_ids, judul, pesan="", link=None):
    ids = {i for i in user_ids if i}
    for i in ids:
        db().execute("INSERT INTO notifikasi(user_id,judul,pesan,link) VALUES(?,?,?,?)", (i, judul, pesan, link))
    db().commit()


def users_by_role(*roles):
    marks = ",".join("?" * len(roles))
    return [r["id"] for r in q(f"SELECT id FROM users WHERE aktif=1 AND role IN ({marks})", roles)]


def user_of_warga(warga_id):
    return scalar("SELECT user_id FROM warga WHERE id=?", (warga_id,))


def log(aksi, detail=""):
    ex("INSERT INTO activity_log(user_id,aksi,detail,ip) VALUES(?,?,?,?)",
       (session.get("uid"), aksi, (detail or "")[:300], request.remote_addr))


def get_settings():
    if "settings" not in g:
        g.settings = {r["nama"]: r["nilai"] for r in q("SELECT nama,nilai FROM settings")}
    return g.settings


def my_warga_id():
    u = current_user()
    return scalar("SELECT id FROM warga WHERE user_id=?", (u["id"],)) if u else None


def ensure_warga(uid, nama):
    if not scalar("SELECT 1 FROM warga WHERE user_id=?", (uid,)):
        ex("INSERT INTO warga(user_id,nama) VALUES(?,?)", (uid, nama))


def can_see_laporan(u, lap):
    return (u["role"] == "ketua" or lap["user_id"] == u["id"]
            or (u["role"] in PJ_ROLES and lap["pj_id"] == u["id"]))


# ---------------------------------------------------------------- format & statistik
def rupiah(n):
    return "Rp " + f"{int(n or 0):,}".replace(",", ".")


def tgl(s, jam=False):
    if not s:
        return "-"
    try:
        d = datetime.fromisoformat(str(s)[:19])
    except ValueError:
        return str(s)
    return f"{d.day} {BLN[d.month - 1]} {d.year}" + (d.strftime(" %H:%M") if jam else "")


def ago(s):
    """Waktu relatif: '5 menit yang lalu'."""
    try:
        d = datetime.fromisoformat(str(s)[:19])
    except ValueError:
        return str(s or "-")
    sec = (datetime.now() - d).total_seconds()
    if sec < 0 or sec < 60:
        return "baru saja"
    if sec < 3600:
        return f"{int(sec // 60)} menit yang lalu"
    if sec < 86400:
        return f"{int(sec // 3600)} jam yang lalu"
    if sec < 7 * 86400:
        return f"{int(sec // 86400)} hari yang lalu"
    return tgl(s)


def bulan_label(ym):
    y, m = ym.split("-")
    return f"{BLN[int(m) - 1]} {y}"


def last_months(n=6):
    d, out = date.today().replace(day=1), []
    for _ in range(n):
        out.append(d.strftime("%Y-%m"))
        d = (d - timedelta(days=1)).replace(day=1)
    return out[::-1]


def monthly(tipe):
    rows = {r["m"]: r["t"] for r in q(
        "SELECT substr(tanggal,1,7) m, SUM(nominal) t FROM transaksi WHERE tipe=? GROUP BY m", (tipe,))}
    return [(bulan_label(m), rows.get(m, 0)) for m in last_months()]


def saldo():
    return scalar("SELECT COALESCE(SUM(CASE tipe WHEN 'pemasukan' THEN nominal ELSE -nominal END),0) FROM transaksi")
