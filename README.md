# Sistem Pelaporan Maintenance Asrama SCWE

Aplikasi Flask untuk membuat laporan kerusakan fasilitas dan melihat riwayat penanganan maintenance. Data laporan, kategori, jenis kerusakan, akun, dan perubahan status disimpan di MySQL.

## Fitur utama

- Penghuni membuat laporan kerusakan (kategori, jenis kerusakan, lokasi, foto, catatan) dan memantau riwayat penanganannya.
- Admin mengelola laporan, kategori, dan jenis kerusakan.
- Riwayat maintenance admin dapat difilter berdasarkan semua data, hari ini, minggu ini, bulan ini, dan tahun ini, lalu diunduh sebagai CSV, Excel (XLSX), atau PDF.
- **Pendaftaran penghuni** dengan NIM, diverifikasi terhadap daftar penghuni resmi atau persetujuan admin.
- Admin menyetujui atau menolak pendaftaran, mengimpor daftar penghuni, dan mereset password.
- Penghuni dapat mengganti password sendiri.
- Lencana angka di dashboard admin menunjukkan jumlah akun yang menunggu persetujuan.

## Struktur folder

```text
.
├── app.py
├── requirements.txt
├── README.md
├── database/
│   ├── schema.sql              # Database, tabel, relasi, dan data contoh
│   ├── queries.sql             # Query laporan dan riwayat maintenance
│   ├── migration_users.sql     # Migrasi untuk database versi sebelumnya
│   └── migration_register.sql  # Migrasi pendaftaran: kolom nim/status dan tabel residents
├── static/
│   ├── css/style.css
│   └── js/app.js
├── templates/
│   ├── index.html
│   ├── login.html
│   ├── register.html             # Form pendaftaran penghuni
│   ├── change_password.html      # Ganti password (penghuni)
│   └── admin_registrations.html  # Persetujuan akun, impor penghuni, reset password
└── tests/
    └── test_app.py
```

## 1. Siapkan database MySQL

Pastikan MySQL Server aktif. Sebelum mengubah database yang sudah berisi data, buat cadangan dulu (phpMyAdmin: tab **Ekspor**).

- **Instalasi baru:** jalankan `database/schema.sql`, lalu `database/migration_register.sql`. Script pertama membuat database `scwe_maintenance`, tabel relasional, kategori/jenis kerusakan, laporan contoh, serta akun awal. Script kedua menambahkan fitur pendaftaran.
- **Database dari versi aplikasi sebelumnya:** jalankan `database/migration_users.sql` satu kali untuk menambahkan tabel akun dan relasi pemilik laporan tanpa menghapus laporan yang sudah tersimpan, lalu jalankan `database/migration_register.sql`.
- Untuk menambahkan kolom deskripsi/catatan pada database lama, jalankan `database/migration_description.sql` satu kali.
- **Database yang sudah memakai versi sebelum fitur pendaftaran:** cukup jalankan `database/migration_register.sql` satu kali. Migrasi ini tidak boleh diulang (akan muncul error "Duplicate column name"). Akun lama otomatis berstatus `active`.

Contoh dari Command Prompt Windows:

```bat
mysql -u root -p < database\schema.sql
mysql -u root -p < database\migration_register.sql
```

Query untuk melihat laporan dan riwayat pekerjaan tersedia di `database/queries.sql`. Contoh query riwayat maintenance selesai:

```sql
SELECT r.ticket_code, r.reporter, c.name AS category, d.name AS damage_type,
       r.building, r.floor, r.room, r.reported_at,
       MAX(u.created_at) AS completed_at
FROM reports AS r
JOIN categories AS c ON c.id = r.category_id
JOIN damage_types AS d ON d.id = r.damage_type_id
LEFT JOIN report_updates AS u
  ON u.report_id = r.id AND u.title = 'Selesai diperbaiki'
WHERE r.status = 'Selesai'
GROUP BY r.id, r.ticket_code, r.reporter, c.name, d.name,
         r.building, r.floor, r.room, r.reported_at
ORDER BY completed_at DESC;
```

## 2. Konfigurasi dan jalankan Flask

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

$env:MYSQL_HOST = "127.0.0.1"
$env:MYSQL_PORT = "3306"
$env:MYSQL_USER = "root"
$env:MYSQL_PASSWORD = "password-mysql-anda"
$env:MYSQL_DATABASE = "scwe_maintenance"
$env:FLASK_SECRET_KEY = "ganti-dengan-secret-random"
$env:FLASK_PORT = "5001"

python app.py
```

Buka `http://127.0.0.1:5001`. Port default aplikasi adalah `5001` karena port `5000` dapat dipakai layanan Windows. Port dapat diubah lewat variabel `FLASK_PORT`.

Akun awal tersimpan di tabel `users`:

| Role | Username | Password |
|---|---|---|
| Penghuni | `user` | `user123` |
| Admin / Petugas | `admin` | `admin123` |

Password disimpan dalam bentuk hash. Login memeriksa akun dan role dari MySQL; role tidak bisa diganti hanya dengan tombol di halaman.
Lokasi pada form laporan dibatasi ke **Gedung 1** atau **Gedung 2**, dengan lantai **1–10**.

## 3. Akun penghuni: pendaftaran, persetujuan, dan password

### Login

- **Penghuni** masuk dengan **NIM** dan password. NIM disimpan juga sebagai `username` di tabel `users`.
- **Admin** tetap masuk dengan username. Akun admin dibuat manual lewat database dan tidak bisa dibuat dari halaman pendaftaran.
- Akun hanya bisa login jika berstatus `active`. Akun `pending` melihat pesan menunggu persetujuan, akun `rejected` ditolak.

### Pendaftaran (`/register`)

Penghuni mengisi nama lengkap, NIM, dan password (minimal 8 karakter). Format NIM: angka saja, 6–20 digit (ubah `NIM_PATTERN` di `app.py` jika format NIM berbeda). Verifikasinya bersifat hybrid:

1. Jika NIM ada di tabel `residents` **dan** namanya cocok (huruf besar/kecil dan spasi berlebih diabaikan), akun langsung `active`.
2. Jika tidak ada atau nama tidak cocok, akun berstatus `pending` dan menunggu persetujuan admin.
3. Satu NIM hanya bisa memiliki satu akun `active`.
4. Akun `pending` atau `rejected` boleh didaftarkan ulang dengan NIM yang sama (data nama dan password ditimpa, status dihitung ulang).

Catatan: verifikasi ini hanya mencocokkan data dengan daftar resmi atau persetujuan manual admin. Sistem tidak dapat membuktikan bahwa pengisi benar-benar pemilik NIM tersebut.

### Halaman admin (`/admin/registrations`)

Dibuka lewat tombol **Akun & Persetujuan** di pojok kanan bawah dashboard admin. Lencana oranye pada tombol menunjukkan jumlah akun `pending` (diperbarui otomatis setiap 30 detik saat tab terlihat). Isinya:

- **Akun menunggu persetujuan:** tombol Setujui dan Tolak.
- **Impor daftar penghuni:** tempel baris berformat `NIM,Nama` (pemisah koma, titik koma, atau tab; maksimal 5000 baris per impor). NIM yang sudah ada diperbarui namanya. Baris yang tidak valid, termasuk baris judul kolom, dilewati.
- **Reset password penghuni:** masukkan NIM, sistem membuat password sementara 10 karakter yang tampil sekali. Sampaikan langsung ke penghuni.

Mengimpor daftar penghuni tidak mengaktifkan akun yang sudah `pending`; akun tersebut tetap perlu disetujui admin.

### Ekspor riwayat maintenance

Pada menu **Riwayat Maintenance**, admin dapat memilih periode dan mengunduh rekap yang sama sebagai CSV, Excel (XLSX), atau PDF. Periode dihitung berdasarkan tanggal pekerjaan ditandai selesai; data lama yang belum memiliki catatan penyelesaian menggunakan tanggal laporan.

### Ganti password (`/change-password`)

Penghuni membuka tombol **Ganti Password** di pojok kanan bawah dashboard, mengisi password lama lalu password baru dua kali. Password baru minimal 8 karakter dan harus berbeda dari yang lama. Password sementara dari admin tidak dipaksa diganti, tetapi sebaiknya segera diganti penghuni.

### Endpoint terkait

| Method | Path | Akses | Fungsi |
|---|---|---|---|
| GET/POST | `/register` | Publik | Form pendaftaran penghuni |
| GET/POST | `/change-password` | Login | Ganti password sendiri |
| GET | `/admin/registrations` | Admin | Halaman persetujuan akun |
| GET | `/api/registrations` | Admin | Daftar akun `pending` |
| PATCH | `/api/users/<id>/status` | Admin | Setujui (`active`) atau tolak (`rejected`) akun `pending` |
| POST | `/api/residents/import` | Admin | Impor daftar penghuni |
| POST | `/api/users/reset-password` | Admin | Reset password penghuni berdasarkan NIM |

## Penyimpanan data

- Laporan disimpan di tabel `reports`.
- Deskripsi atau catatan masalah pelapor disimpan pada kolom `reports.description`.
- Catatan tambahan admin disimpan sebagai entri baru pada `report_updates`.
- Riwayat perubahan status dicatat per entri di `report_updates`.
- Kategori dan pilihan kerusakan dikelola di `categories` dan `damage_types`.
- Akun dan role tersimpan di tabel `users` (kolom `nim` unik dan `status`: `active`, `pending`, atau `rejected`); laporan baru ditautkan ke akun pelapor.
- Daftar penghuni resmi untuk verifikasi NIM tersimpan di tabel `residents` (`nim`, `full_name`). Tabel ini boleh kosong di awal.
- Foreign key mencegah penghapusan kategori atau jenis kerusakan yang masih dipakai laporan.
- Query CRUD di Flask menggunakan parameter SQL untuk mencegah penyusunan query dari input pengguna.

## Catatan keamanan dan batasan

- Ganti password akun awal dan secret aplikasi sebelum dipakai di lingkungan produksi.
- Pendaftaran belum dibatasi jumlah percobaannya per alamat IP. Tambahkan pembatasan sebelum aplikasi dibuka ke internet.
- Form belum memakai perlindungan CSRF.
- Belum ada pemulihan password mandiri (lewat email). Penghuni yang lupa password meminta reset ke admin.
- Notifikasi (lencana angka) hanya muncul saat admin membuka aplikasi. Belum ada notifikasi push atau pesan eksternal.

Jalankan pengujian: `python -m unittest discover -s tests`. Pengujian bawaan belum mencakup fitur pendaftaran, persetujuan, dan reset password.