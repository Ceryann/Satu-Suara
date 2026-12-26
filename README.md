# SatuSuara

**SatuSuara** menyiarkan audio dari PC Windows ke beberapa HP atau laptop lain di jaringan Wi-Fi/LAN yang sama secara **tersinkron**, termasuk memutar ulang di speaker PC host sendiri pada jadwal waktu yang sama. Penerima cukup membuka browser (Chrome/Edge/Safari) tanpa perlu memasang aplikasi tambahan.

## Fitur Utama

- **Sinkronisasi presisi**: sinkronisasi jam berbasis ping/pong + koreksi drift halus (*playbackRate* di klien, 1-frame slip di speaker host) dan tombol **Tes Bunyi**.
- **PC ikut bersuara (tersinkron)**: dengan VB-Cable terpasang, SatuSuara **otomatis mengalihkan** output default Windows ke `CABLE Input` saat dijalankan, memutar audio ke speaker fisik secara tersinkron, lalu **otomatis mengembalikannya** ke speaker asli saat SatuSuara ditutup.
- **Hemat bandwidth (~47%)**: siaran default memakai kompresi **BFP-8** (*Block Floating-Point 8-bit*, ~816 kbps per perangkat, tanpa latensi tambahan) atau opsi `--codec pcm` untuk PCM 16-bit mentah (~1,54 Mbps).
- **Resampling Lanczos-4**: resampler *windowed-sinc* 8-tap streaming untuk menjaga kejernihan audio saat sample rate perangkat bukan 48 kHz.
- **Dashboard Host (`http://localhost:8841/host`)**: kode gabung 4 digit, QR code, pengaturan volume utama, boost volume speaker PC hingga 300% dengan limiter *attack/release*, pengaturan delay target (200–2000 ms), offset speaker PC, dan pemantauan status tiap klien.
- **Kontrol Penerima di Browser**: volume lokal, equalizer 3-band (Bass/Mid/Treble) dengan preset, offset waktu per perangkat, pemeter LED, dan penjaga layar tetap menyala (*Wake Lock* / *NoSleep*).

## Instalasi & Menjalankan

### 1. Menggunakan Python (Windows)

```bash
pip install -r requirements.txt
python run.py
```

### 2. Menggunakan `SatuSuara.exe`

Build `.exe` otomatis tersedia dari GitHub Actions (`.github/workflows/build.yml`). Cukup jalankan `SatuSuara.exe` dua kali di PC Windows.

### 3. Agar PC Ikut Bersuara Tersinkron (VB-Cable)

1. Unduh dan pasang **VB-CABLE** dari [vb-audio.com/Cable](https://vb-audio.com/Cable) (jalankan installer sebagai Administrator, lalu restart PC).
2. Jalankan SatuSuara seperti biasa — output default Windows akan otomatis dialihkan ke `CABLE Input (VB-Audio Virtual Cable)` selama SatuSuara aktif dan otomatis kembali ke speaker asli saat ditutup.
3. Pastikan volume fisik speaker di Windows Sound sudah cukup tinggi (mis. 100%) karena slider volume di taskbar Windows mengontrol perangkat yang sedang aktif.

## Cara Menyambungkan Perangkat

- **HP**: scan QR code di jendela konsol atau dashboard host, lalu tap **Gabung**.
- **Laptop lain**: buka alamat pendek (`<IP-PC>:8841`) di Chrome/Edge, lalu masukkan **kode gabung 4 digit**.
- **Dashboard Host**: buka `http://localhost:8841/host` di PC host (hanya dapat diakses dari localhost).

## Opsi Baris Perintah (CLI)

| Opsi | Keterangan |
| --- | --- |
| `--port 8841` | Port HTTP/WebSocket server (default: `8841`). |
| `--ip 192.168.x.x` | Paksa alamat IP LAN tertentu jika deteksi otomatis keliru (mis. ada VPN). |
| `--codec bfp8\|pcm` | Format audio ke klien: `bfp8` (default, hemat ~47% bandwidth) atau `pcm` (16-bit mentah). |
| `--delay 500` | Delay target semua perangkat dalam ms (`200`–`2000`, default tersimpan dari dashboard / `500`). |
| `--speaker "nama"` | Pilih speaker fisik tertentu untuk pemutar PC host (sebagian nama). |
| `--host-offset 0` | Offset waktu speaker PC dalam ms (positif = lebih lambat). |
| `--host-buffer 20` | Ukuran buffer callback WASAPI speaker PC dalam ms (naikkan mis. `40` jika berkresek). |
| `--no-auto-switch` | Nonaktifkan pengalihan otomatis output default Windows ke VB-Cable. |
| `--no-host-play` | PC host tidak memutar sendiri; gunakan browser di PC host sebagai klien biasa. |
| `--tone` | Siarkan nada uji 1 kHz tiap detik alih-alih audio PC (bisa digabung `--host-play`). |
| `--no-audio` | Jalankan server tanpa capture audio (hanya Tes Bunyi). |
| `--list-devices` | Tampilkan semua perangkat output WASAPI lalu keluar. |

## Menjalankan Unit Test

```bash
pip install pytest
pytest -v
```

## Struktur Proyek

```text
Satu-Suara/
├── run.py                  # Titik masuk CLI
├── requirements.txt        # Dependensi Python
├── server/
│   ├── main.py             # FastAPI, endpoint host, banner QR, CLI
│   ├── audio.py            # Capture loopback, resampler Lanczos-4, BFP-8, AudioEngine
│   ├── player.py           # HostPlayer (WASAPI playback, slip drift, limiter)
│   ├── win_audio.py        # Utilitas Core Audio Windows (auto-switch & cek volume)
│   ├── ws.py               # WebSocket penerima, antrean prioritas, pembersih koneksi
│   ├── sync.py             # Jam server presisi & Tes Bunyi
│   └── session.py          # Token sesi & pembatasan percobaan kode gabung
├── web/
│   ├── client.html         # Aplikasi web penerima (HP / laptop)
│   └── host.html           # Dashboard host (localhost)
└── tests/                  # Unit test pytest
```
