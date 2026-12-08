<div align="center">

# 🌱 Growbie

**Selesaikan deadline, rawat peliharaanmu, dan biarkan ia tumbuh bersamamu.**

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-5.2-092E20?logo=django&logoColor=white)
![Status](https://img.shields.io/badge/status-dalam%20pengembangan-orange)

</div>

---

## 📖 Tentang Proyek

**Growbie** adalah aplikasi web berbasis Python (Django) yang mengubah daftar deadline menjadi sebuah game kecil. Setiap deadline dipecah menjadi *quest* yang lebih ringan dikerjakan. Menyelesaikan quest memberi XP, dan XP itu dipakai untuk memberi makan peliharaan virtual sampai berevolusi.

Aplikasi ini dibuat sebagai proyek kelompok untuk mata kuliah **Dasar-Dasar Pemrograman 1**, dengan Python sebagai bahasa utama.

## ✨ Fitur

- **Onboarding** — beri nama peliharaan, lalu isi nama dan foto profilmu.
- **Home** — kartu deadline berwarna sesuai sisa waktu, dengan progres quest dan hadiah XP.
- **Tambah deadline** — isi nama, tanggal, jam, dan materi. Quest dibuat otomatis oleh AI.
- **Quest cadangan** — kalau AI tidak tersedia, aplikasi memakai quest dasar sehingga deadline tetap bisa dibuat.
- **Detail dan daftar deadline** — lihat quest, centang yang sudah selesai, dan pisahkan deadline aktif dari yang selesai.
- **Peliharaan** — beri makan dengan XP lewat tombol, tap pada pet, atau tombol spasi. Peliharaan berevolusi bertahap dan membuka badge *Commitment*.
- **Profil** — lihat data pemain.

### Warna kartu deadline

| Sisa waktu | Warna |
|---|---|
| Kurang dari 24 jam (atau sudah lewat) | 🔴 Merah |
| 24 jam sampai kurang dari 72 jam | 🟡 Kuning |
| 72 jam atau lebih | 🟢 Hijau |

## 🛠️ Teknologi

| Bagian | Yang dipakai |
|---|---|
| Bahasa | Python |
| Framework | Django 5.2 |
| Database | SQLite (lokal) |
| Tampilan | HTML, CSS, sedikit JavaScript |
| Gambar | Pillow |
| AI | Library `openai` yang diarahkan ke OpenRouter |
| Konfigurasi | `python-dotenv` |

## 📸 Tampilan

<!-- Taruh screenshot di folder docs/ lalu tampilkan seperti ini:
![Home](docs/home.png)
-->

*Screenshot akan ditambahkan.*

## 🚀 Cara Menjalankan

### 1. Kebutuhan

- Python 3.10 atau lebih baru
- Git

### 2. Clone dan siapkan environment

```bash
git clone https://github.com/Nyanab/Growbie.git
cd Growbie

python -m venv env
```

Aktifkan environment:

```bash
# Windows (PowerShell)
env\Scripts\activate

# macOS / Linux
source env/bin/activate
```

### 3. Pasang dependensi

```bash
pip install -r requirements.txt
```

### 4. Atur konfigurasi

Salin `.env.example` menjadi `.env`, lalu isi nilainya:

```env
OPENROUTER_API_KEY=
AI_MODEL=nvidia/nemotron-3-ultra-550b-a55b:free
```

> 🔑 API key bersifat opsional. Tanpa key, aplikasi tetap jalan dan memakai quest dasar.
> Jangan pernah meng-commit file `.env`.

### 5. Siapkan database

```bash
python manage.py migrate
python manage.py createsuperuser
```

`createsuperuser` hanya diperlukan kalau kamu ingin membuka halaman admin.

### 6. Jalankan

```bash
python manage.py runserver
```

Buka **http://127.0.0.1:8000/**. Pada kunjungan pertama kamu akan diarahkan ke halaman selamat datang.

### Mencoba tanpa menyelesaikan deadline

Karena XP belum didapat otomatis dari semua alur, kamu bisa menambahnya lewat admin:

1. Buka **http://127.0.0.1:8000/admin/**
2. Masuk ke **Profiles**, lalu ubah **Xp balance**
3. Buka halaman **Pet** dan mulai memberi makan

## 🗂️ Struktur Proyek

```
Growbie/
├── manage.py
├── requirements.txt
├── .env.example            # contoh konfigurasi (tanpa rahasia)
├── Growbie/                # konfigurasi proyek
│   ├── settings.py
│   └── urls.py
└── quest/                  # aplikasi utama
    ├── models.py           # Profile, Deadline, Quest
    ├── views.py            # logika tiap halaman
    ├── urls.py             # daftar alamat halaman
    ├── forms.py            # validasi form
    ├── services.py         # pembuat quest AI dan logika peliharaan
    ├── admin.py
    ├── migrations/
    ├── templates/quest/    # halaman HTML
    └── static/quest/       # css, js, gambar
```

## 🧭 Alur Halaman

```
/welcome/  →  /welcome/you/  →  /  (Home)
 nama pet      nama + foto        ├─ /deadline/new/    tambah deadline
                                  ├─ /deadlines/       semua deadline
                                  ├─ /deadline/<id>/   detail dan quest
                                  ├─ /pet/             peliharaan
                                  └─ /profile/         profil
```

## 🗺️ Rencana Pengembangan

- [x] Onboarding (nama pet, nama dan foto pemain)
- [x] Halaman Home dan kartu deadline
- [x] Tambah deadline dengan quest dari AI
- [x] Halaman peliharaan dan sistem makan
- [x] XP otomatis saat quest selesai
- [x] Streak harian
- [ ] Foto bukti pengerjaan
- [ ] Login dan data terpisah untuk tiap pemain
- [ ] Deploy

## 🔒 Catatan Keamanan

- `.env`, `db.sqlite3`, dan folder `media/` tidak ikut ke GitHub (lihat `.gitignore`).
- Layanan AI gratis di OpenRouter dapat mencatat isi permintaan. Jangan menulis data pribadi di judul atau materi deadline.
- `SECRET_KEY` bawaan hanya untuk pengembangan lokal. Ganti sebelum aplikasi dipasang di server publik.

## 👥 Tim

| Nama | Username Github |
|---| -- |
| Keisha Nabila Anindya | Nyanab |
| Laura Gaby Liviana Sinaga | lauuragab |
| Maria Angelina Pasaribu | mar8-yo |
| Muhammad Nazmi Hamizan | nazmiqt |

## 📄 Lisensi

Dibuat untuk keperluan tugas akhir mata kuliah Dasar-Dasar Pemrograman 1.
