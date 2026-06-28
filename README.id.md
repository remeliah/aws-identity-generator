# AWS Identity Center Generator

Registrasi akun AWS IAM Identity Center otomatis dengan multi-threading, dashboard TUI, rotasi proxy, dan Gmail OAuth.

**Platform:** Dikembangkan dan diuji pada Windows 11. Kompatibel lintas platform (Windows/Linux/macOS).

---

## Fitur

- **Multi-threaded** — Jalankan N browser sekaligus (flag `-t N`). Manajemen resource thread-safe mencegah konflik
- **Dashboard TUI live** — Monitor semua worker secara real-time. Menampilkan progress, ETA, dan resource sistem (CPU/memori)
- **Mode headless** — Jalankan tanpa jendela browser yang terlihat (`--headless`). Sempurna untuk server
- **Bypass deteksi bot** — Menyamarkan fingerprint browser dan mengetik seperti manusia (jeda acak antar keystroke) untuk menghindari deteksi AWS
- **Rotasi proxy** — Setiap akun mendapat proxy unik. Tidak ada penggunaan ulang. Claiming thread-safe
- **Gmail OAuth** — Mengelola refresh token untuk beberapa akun. Mendukung email varian-titik (inbox sama, akun AWS berbeda)
- **Logging lengkap** — Semua output subprocess disimpan ke log dengan timestamp termasuk command, timing, dan hasil
- **Monitoring flow** — Menampilkan step saat ini (email, nama, OTP, password, sukses) di TUI real-time

## Prasyarat

| Kebutuhan | Instalasi |
|---|---|
| Python 3.13+ | [python.org](https://python.org) |
| Playwright | `pip install -r requirements.txt && playwright install chromium` |

## Setup

### 1. Clone & install

```bash
git clone <your-repo-url>
cd <repo-directory>
pip install -r requirements.txt
playwright install chromium
```

### 2. Tambahkan proxy

Edit `data/proxy.txt` — satu proxy per baris:
```
username:password@host:port
```

### 3. Generate daftar email

**PENTING:** Gunakan username Gmail SAJA (bukan alamat email lengkap):

```bash
# Jika scripts/generate_email_list.py ada:
# BENAR - username saja
python scripts/generate_email_list.py usernamegmail -o data/email_list.txt

# SALAH - menyertakan @gmail.com (membuat @gmail.com@gmail.com ganda)
python scripts/generate_email_list.py usernamegmail@gmail.com -o data/email_list.txt
```

Script otomatis menambahkan `@gmail.com` ke setiap varian.

### 4. Setup Gmail OAuth

Script membutuhkan akses Gmail API untuk membaca email verifikasi. Berikut cara setupnya:

#### 4a. Buat kredensial Google Cloud

1. Kunjungi [Google Cloud Console](https://console.cloud.google.com/)
2. Buat project baru (nama bebas)
3. Ke **APIs & Services → Library** → cari "Gmail API" → **Enable**
4. Ke **APIs & Services → Credentials** → **Create Credentials** → **OAuth client ID**
5. Application type: **Desktop app** → Create
6. Download file JSON (`client_secret_*.json`)
7. Rename menjadi `client_secret.json` dan letakkan di direktori `data/`

#### 4b. Otorisasi akun Gmail Anda

Gunakan script setup untuk setiap akun Gmail:

```bash
# Akun utama
python scripts/setup_gmail_oauth.py usernamegmail@gmail.com

# Varian titik (inbox sama, akun AWS berbeda)
python scripts/setup_gmail_oauth.py user.name.gmail@gmail.com
python scripts/setup_gmail_oauth.py us.er.na.me.gmail@gmail.com
```

Script otomatis:
- Membuka browser untuk consent OAuth Google
- Memulai server lokal untuk menerima callback
- Menukar authorization code dengan refresh token
- Menyimpan token ke `data/gmail_tokens.json`

## Penggunaan

### Registrasi akun baru

```bash
# Single thread, browser terlihat
python3.13 entrypoint.py 10

# 5 thread, headless
python3.13 entrypoint.py 100 --headless -t 5

# Tanpa proxy (gunakan IP sendiri)
python3.13 entrypoint.py 10 --self
```

### Flag

| Flag | Deskripsi | Default |
|---|---|---|
| `N` | Target jumlah akun sukses | 5 |
| `--headless` | Jalankan via Xvfb (browser tidak terlihat) | off |
| `-t N` | Jumlah thread konkuren | 1 |
| `--log` | Tampilkan log subprocess lengkap | off |
| `--self` | Jalankan tanpa proxy (gunakan IP sendiri) | off |

## Cara Kerja

```mermaid
flowchart LR
    A[data/email_list.txt]
    B[data/proxy.txt]

    C["entrypoint.py<br/>Main Orchestrator<br/>TUI Dashboard<br/>Thread Pool<br/>Resource Management"]

    D["scripts/worker.py<br/>• Launch Browser<br/>• Navigate to Registration<br/>• Fill Email & Name<br/>• Retrieve OTP from Gmail<br/>• Set Password<br/>• Complete Registration"]

    E[data/accounts.json]

    A --> C
    B --> C
    C --> D
    D --> E
```

1. Setiap thread mengklaim email + proxy unik (thread-safe)
2. Spawn `scripts/worker.py` sebagai subprocess (Playwright tidak thread-safe)
3. Monitor output subprocess untuk update progress → TUI
4. Parse JSON `__RESULT__` dari stdout
5. Simpan data akun ke `data/accounts.json`

## File

| File | Tujuan |
|---|---|
| `entrypoint.py` | Entry point utama — memuat orchestrator app/main.py |
| `scripts/worker.py` | Entry point subprocess — spawn automasi browser |
| `scripts/generate_email_list.py` | Generate varian-titik Gmail (utility opsional) |
| `src/app/main.py` | Entry point aplikasi dengan parsing arg dan setup |
| `src/services/orchestrator.py` | Manajemen thread pool dan koordinasi worker |
| `src/services/account_service.py` | Orkestrasi subprocess dan parsing hasil |
| `src/modules/aws/signup.py` | Implementasi flow signup AWS Identity Center |
| `src/modules/gmail/` | Manajemen token OAuth Gmail multi-akun dan verifikasi |
| `src/repositories/` | Layer persistensi data (accounts, proxies, emails) |
| `src/ui/tui.py` | Dashboard UI terminal (ANSI escape codes, tanpa dependency) |

## Detail Flow

Automasi mengikuti urutan ini:

1. **Halaman start** (`view.awsapps.com/start/#/`) → redirect ke AWS signin
2. **Input email** → masukkan email → klik Continue
3. **Input nama** → masukkan nama → klik Continue
4. **Verifikasi email** → ambil kode 6-digit dari Gmail → masukkan kode → klik Continue
5. **Pembuatan password** → generate & masukkan password → klik Continue
6. **Halaman sukses** → akun dibuat

Setiap step dimonitor dan ditampilkan di TUI dengan update status real-time.

## Catatan

- Setiap instance browser mendapat 1 proxy unik — tidak ada penggunaan ulang
- Varian-titik Gmail bekerja sebagai akun AWS Identity terpisah
- Proses stuck dibunuh setelah 30 detik tanpa output
- Total timeout per akun: 300 detik
- Timeout element wait: 30 detik (cukup untuk proxy lambat)
- Kode verifikasi harus tiba dalam 120 detik
- Password auto-generate (8+ karakter, memenuhi requirement AWS)
- Semua output subprocess di-log ke direktori `logs/` dengan timestamp
- Konfigurasi stealth menyembunyikan sinyal automasi dari deteksi bot AWS

## Troubleshooting

### "No proxies available"
- Cek `data/proxy.txt` memiliki proxy valid (satu per baris)
- Format: `username:password@host:port`

### "Gmail API error"
- Verifikasi `data/client_secret.json` ada
- Cek `data/gmail_tokens.json` memiliki akun terotorisasi
- Re-otorisasi jika token kadaluarsa (lihat setup Gmail OAuth)

### "Stuck timeout"
- Proxy mungkin terlalu lambat atau diblokir
- Coba proxy berbeda atau gunakan mode `--self` untuk test tanpa proxy

### "Verification code timeout"
- Gmail mungkin lambat mengirim
- Cek inbox Gmail manual
- Verifikasi token OAuth Gmail valid

## Development

### Setup Development Environment

```bash
# Install semua dependency termasuk dev tools
pip install -r requirements.txt -r requirements-dev.txt
pre-commit install
```

### Code Quality

```bash
# Jalankan linter
ruff check .

# Format kode
ruff format .

# Auto-fix issue
ruff check . --fix

# Jalankan semua check (pre-commit)
pre-commit run --all-files
```

### Testing

```bash
# Jalankan test
pytest

# Jalankan test dengan coverage
pytest -v --cov=src --cov-report=term
```

### Pre-commit Hooks

Pre-commit hooks berjalan otomatis pada `git commit` dan mengecek:
- Trailing whitespace
- End of file fixing
- Syntax YAML/JSON
- Ruff linting dan formatting

Hooks memastikan kualitas kode sebelum commit mencapai CI.

### GitHub Actions

Workflow CI/CD berjalan otomatis pada push dan pull request:
- **Lint**: Check Ruff dan validasi pre-commit
- **Test**: pytest dengan laporan coverage
- **Release**: Membuat arsip release untuk tagged release

## Catatan Keamanan

- `data/accounts.json` berisi password plaintext — lindungi file ini
- `data/gmail_tokens.json` berisi OAuth refresh token — lindungi file ini
- `data/client_secret.json` berisi kredensial OAuth — jangan commit ke git
- Gunakan `.gitignore` untuk exclude file sensitif

## Kontribusi

Lihat [CONTRIBUTING.md](CONTRIBUTING.md) untuk panduan kontribusi.

## Lisensi

MIT — lihat [LICENSE](LICENSE) untuk detail.
