-- Skema database RUKUNIN / Smart RT untuk MySQL / MariaDB (XAMPP). Idempoten: aman dijalankan berulang.
-- Aplikasi membuat database (default: rukunin) dan menjalankan berkas ini otomatis saat pertama kali dijalankan.
-- Bisa juga diimpor manual lewat phpMyAdmin: buat database `rukunin` (utf8mb4_general_ci) -> tab Import -> pilih berkas ini.
-- Relasi memakai FOREIGN KEY eksplisit (MySQL mengabaikan "REFERENCES" yang ditulis langsung pada kolom).

CREATE TABLE IF NOT EXISTS users(
  id INT NOT NULL AUTO_INCREMENT,
  username VARCHAR(50) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  nama VARCHAR(100) NOT NULL,
  role VARCHAR(20) NOT NULL,
  aktif TINYINT(1) NOT NULL DEFAULT 1,
  last_login DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  foto VARCHAR(64) NULL,
  ttd_gambar VARCHAR(64) NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_users_username (username),
  CONSTRAINT ck_users_role CHECK (role IN ('admin','ketua','sekretaris','bendahara','humas','warga'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS warga(
  id INT NOT NULL AUTO_INCREMENT,
  user_id INT NULL,
  nik VARCHAR(16) NULL,
  kk VARCHAR(16) NULL,
  nama VARCHAR(100) NOT NULL,
  jk VARCHAR(1) NULL,
  tempat_lahir VARCHAR(60) NULL,
  tgl_lahir DATE NULL,
  alamat VARCHAR(150) NULL,
  telepon VARCHAR(20) NULL,
  pekerjaan VARCHAR(60) NULL,
  status_tinggal VARCHAR(20) NOT NULL DEFAULT 'Tetap',
  aktif TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_warga_user (user_id),
  UNIQUE KEY uq_warga_nik (nik),
  CONSTRAINT fk_warga_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS settings(
  nama VARCHAR(50) NOT NULL,
  nilai TEXT NULL,
  PRIMARY KEY (nama)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS surat(
  id INT NOT NULL AUTO_INCREMENT,
  warga_id INT NOT NULL,
  jenis VARCHAR(60) NOT NULL,
  keperluan VARCHAR(200) NOT NULL,
  keterangan VARCHAR(500) NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'diajukan',
  nomor VARCHAR(50) NULL,
  draf TEXT NULL,
  catatan VARCHAR(500) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  ttd_token VARCHAR(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NULL,
  ttd_nama VARCHAR(100) NULL,
  ttd_pada DATETIME NULL,
  ttd_gambar VARCHAR(64) NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_surat_nomor (nomor),
  UNIQUE KEY uq_surat_ttd_token (ttd_token),
  CONSTRAINT fk_surat_warga FOREIGN KEY (warga_id) REFERENCES warga(id),
  CONSTRAINT ck_surat_status CHECK (status IN ('diajukan','menunggu_ketua','disetujui','selesai','ditolak'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS surat_log(
  id INT NOT NULL AUTO_INCREMENT,
  surat_id INT NOT NULL,
  status VARCHAR(20) NOT NULL,
  oleh INT NULL,
  catatan VARCHAR(500) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  CONSTRAINT fk_surat_log_surat FOREIGN KEY (surat_id) REFERENCES surat(id) ON DELETE CASCADE,
  CONSTRAINT fk_surat_log_oleh FOREIGN KEY (oleh) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS laporan(
  id INT NOT NULL AUTO_INCREMENT,
  user_id INT NOT NULL,
  judul VARCHAR(120) NOT NULL,
  kategori VARCHAR(30) NOT NULL,
  deskripsi TEXT NOT NULL,
  lokasi VARCHAR(150) NOT NULL,
  lat DOUBLE NULL,
  lng DOUBLE NULL,
  foto VARCHAR(64) NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'baru',
  pj_id INT NULL,
  catatan VARCHAR(500) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  CONSTRAINT fk_laporan_user FOREIGN KEY (user_id) REFERENCES users(id),
  CONSTRAINT fk_laporan_pj FOREIGN KEY (pj_id) REFERENCES users(id),
  CONSTRAINT ck_laporan_status CHECK (status IN ('baru','diproses','selesai','ditolak'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS tagihan(
  id INT NOT NULL AUTO_INCREMENT,
  warga_id INT NOT NULL,
  periode VARCHAR(7) NOT NULL,
  jenis VARCHAR(60) NOT NULL,
  nominal INT NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'belum_bayar',
  bukti VARCHAR(64) NULL,
  metode VARCHAR(40) NULL,
  tgl_bayar DATE NULL,
  verified_by INT NULL,
  catatan VARCHAR(255) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_tagihan_warga_periode_jenis (warga_id, periode, jenis),
  CONSTRAINT fk_tagihan_warga FOREIGN KEY (warga_id) REFERENCES warga(id),
  CONSTRAINT fk_tagihan_verifier FOREIGN KEY (verified_by) REFERENCES users(id),
  CONSTRAINT ck_tagihan_nominal CHECK (nominal > 0),
  CONSTRAINT ck_tagihan_status CHECK (status IN ('belum_bayar','menunggu_verifikasi','lunas','ditolak'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS transaksi(
  id INT NOT NULL AUTO_INCREMENT,
  tipe VARCHAR(12) NOT NULL,
  kategori VARCHAR(40) NOT NULL,
  nominal BIGINT NOT NULL,
  keterangan VARCHAR(255) NULL,
  tanggal DATE NOT NULL,
  tagihan_id INT NULL,
  created_by INT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_transaksi_tagihan (tagihan_id),
  CONSTRAINT fk_transaksi_tagihan FOREIGN KEY (tagihan_id) REFERENCES tagihan(id),
  CONSTRAINT fk_transaksi_user FOREIGN KEY (created_by) REFERENCES users(id),
  CONSTRAINT ck_transaksi_nominal CHECK (nominal > 0),
  CONSTRAINT ck_transaksi_tipe CHECK (tipe IN ('pemasukan','pengeluaran'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS ronda(
  id INT NOT NULL AUTO_INCREMENT,
  tanggal DATE NOT NULL,
  warga_id INT NOT NULL,
  pos VARCHAR(60) NOT NULL,
  PRIMARY KEY (id),
  CONSTRAINT fk_ronda_warga FOREIGN KEY (warga_id) REFERENCES warga(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS pengumuman(
  id INT NOT NULL AUTO_INCREMENT,
  judul VARCHAR(120) NOT NULL,
  isi TEXT NOT NULL,
  penting TINYINT(1) NOT NULL DEFAULT 0,
  author_id INT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  CONSTRAINT fk_pengumuman_author FOREIGN KEY (author_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS aspirasi(
  id INT NOT NULL AUTO_INCREMENT,
  user_id INT NOT NULL,
  judul VARCHAR(120) NOT NULL,
  isi TEXT NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'baru',
  tanggapan TEXT NULL,
  responded_by INT NULL,
  responded_at DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  CONSTRAINT fk_aspirasi_user FOREIGN KEY (user_id) REFERENCES users(id),
  CONSTRAINT fk_aspirasi_responder FOREIGN KEY (responded_by) REFERENCES users(id),
  CONSTRAINT ck_aspirasi_status CHECK (status IN ('baru','ditanggapi'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS voting(
  id INT NOT NULL AUTO_INCREMENT,
  judul VARCHAR(120) NOT NULL,
  deskripsi VARCHAR(500) NULL,
  berakhir DATE NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'aktif',
  created_by INT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  CONSTRAINT fk_voting_user FOREIGN KEY (created_by) REFERENCES users(id),
  CONSTRAINT ck_voting_status CHECK (status IN ('aktif','ditutup'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS voting_opsi(
  id INT NOT NULL AUTO_INCREMENT,
  voting_id INT NOT NULL,
  teks VARCHAR(100) NOT NULL,
  PRIMARY KEY (id),
  CONSTRAINT fk_voting_opsi_voting FOREIGN KEY (voting_id) REFERENCES voting(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS voting_suara(
  id INT NOT NULL AUTO_INCREMENT,
  voting_id INT NOT NULL,
  opsi_id INT NOT NULL,
  user_id INT NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_voting_suara_user (voting_id, user_id),          -- 1 akun = 1 suara
  CONSTRAINT fk_voting_suara_voting FOREIGN KEY (voting_id) REFERENCES voting(id) ON DELETE CASCADE,
  CONSTRAINT fk_voting_suara_opsi FOREIGN KEY (opsi_id) REFERENCES voting_opsi(id) ON DELETE CASCADE,
  CONSTRAINT fk_voting_suara_user FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS kegiatan(
  id INT NOT NULL AUTO_INCREMENT,
  nama VARCHAR(100) NOT NULL,
  jenis VARCHAR(30) NOT NULL,
  tanggal DATE NOT NULL,
  lokasi VARCHAR(120) NOT NULL,
  token VARCHAR(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL,
  aktif TINYINT(1) NOT NULL DEFAULT 1,
  created_by INT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_kegiatan_token (token),
  CONSTRAINT fk_kegiatan_user FOREIGN KEY (created_by) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS presensi(
  id INT NOT NULL AUTO_INCREMENT,
  kegiatan_id INT NOT NULL,
  user_id INT NOT NULL,
  waktu DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_presensi_kegiatan_user (kegiatan_id, user_id),
  CONSTRAINT fk_presensi_kegiatan FOREIGN KEY (kegiatan_id) REFERENCES kegiatan(id) ON DELETE CASCADE,
  CONSTRAINT fk_presensi_user FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS notifikasi(
  id INT NOT NULL AUTO_INCREMENT,
  user_id INT NOT NULL,
  judul VARCHAR(255) NOT NULL,
  pesan TEXT NULL,
  link VARCHAR(255) NULL,
  dibaca TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_notif (user_id, dibaca),
  CONSTRAINT fk_notifikasi_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE IF NOT EXISTS activity_log(
  id INT NOT NULL AUTO_INCREMENT,
  user_id INT NULL,
  aksi VARCHAR(60) NOT NULL,
  detail VARCHAR(300) NULL,
  ip VARCHAR(45) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- Dynamic Voice Emergency Alert System
CREATE TABLE IF NOT EXISTS alarm_darurat(
  id INT NOT NULL AUTO_INCREMENT,
  jenis VARCHAR(60) NOT NULL DEFAULT 'Darurat',
  pesan VARCHAR(500) NULL,
  rekaman_file VARCHAR(64) NULL,                                 -- nama file rekaman warga (sementara)
  status VARCHAR(10) NOT NULL DEFAULT 'aktif',
  diaktifkan_oleh INT NULL,
  diaktifkan_pada DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  dihentikan_oleh INT NULL,
  dihentikan_pada DATETIME NULL,
  PRIMARY KEY (id),
  KEY idx_alarm_status (status),
  CONSTRAINT fk_alarm_pengaktif FOREIGN KEY (diaktifkan_oleh) REFERENCES users(id),
  CONSTRAINT fk_alarm_penghenti FOREIGN KEY (dihentikan_oleh) REFERENCES users(id),
  CONSTRAINT ck_alarm_status CHECK (status IN ('aktif','selesai'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- Pendaftaran akun warga mandiri: data diri + dokumen masuk ke Ketua RT untuk diverifikasi.
-- Akun dibuat nonaktif (users.aktif=0) sampai Ketua RT menyetujui; data warga baru dibuat saat disetujui.
CREATE TABLE IF NOT EXISTS pendaftaran(
  id INT NOT NULL AUTO_INCREMENT,
  user_id INT NULL,
  username VARCHAR(50) NOT NULL,
  nik VARCHAR(16) NOT NULL,
  kk VARCHAR(16) NULL,
  nama VARCHAR(100) NOT NULL,
  jk VARCHAR(1) NOT NULL,
  tempat_lahir VARCHAR(60) NULL,
  tgl_lahir DATE NULL,
  alamat VARCHAR(150) NOT NULL,
  telepon VARCHAR(20) NULL,
  pekerjaan VARCHAR(60) NULL,
  status_tinggal VARCHAR(20) NOT NULL DEFAULT 'Tetap',
  foto_ktp VARCHAR(64) NOT NULL,
  foto_kk VARCHAR(64) NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'menunggu',
  catatan VARCHAR(300) NULL,
  diproses_oleh INT NULL,
  diproses_pada DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_pendaftaran_status (status),
  CONSTRAINT fk_pendaftaran_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
  CONSTRAINT fk_pendaftaran_pemroses FOREIGN KEY (diproses_oleh) REFERENCES users(id),
  CONSTRAINT ck_pendaftaran_status CHECK (status IN ('menunggu','disetujui','ditolak'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
