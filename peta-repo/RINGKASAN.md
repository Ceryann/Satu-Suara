# Peta Repo

Dibuat otomatis dari commit `8a00528` (17 file utama, 4 file tes, 18 relasi). Untuk detail implementasi, baca file dan rentang baris yang disebut di sini.

## Cuplikan README
# SatuSuara

**SatuSuara** menyiarkan audio dari PC Windows ke beberapa HP atau laptop lain di jaringan Wi-Fi/LAN yang sama secara **tersinkron**, termasuk memutar ulang di speaker PC host sendiri pada jadwal waktu yang sama. Penerima cukup membuka browser (Chrome/Edge/Safari) tanpa perlu memasang aplikasi tambahan.

## Fitur Utama

- **Sinkronisasi presisi**: sinkronisasi jam berbasis ping/pong + koreksi drift halus (*playbackRate* di klien, 1-frame slip di speaker host) dan tombol **Tes Bunyi**.
- **PC ikut bersuara (tersinkron)**: dengan VB-Cable terpasang, SatuSuara **otomatis mengalihkan** output default Windows ke `CABLE Input` saat dijalankan, memutar audio ke speaker fisik secara tersinkron, lalu **otomatis mengembalikannya** ke speaker asli saat SatuSuara ditutup.
- **Hemat bandwidth (~47%)**: siaran default memakai kompresi **BFP-8** (*Block Floating-Point 8-bit*, ~816 kbps per perangkat, tanpa latensi tambahan) atau opsi `--codec pcm` untuk PCM 16-bit mentah (~1,54 Mbps).
- **Resampling Lanczos-4**: resampler *windowed-sinc* 8-tap streaming untuk menjaga kejernihan audio saat sample rate perangkat bukan 48 kHz.
- **Dashboard Host (`http://localhost:8841/host`)**: kode ga

## File inti (paling banyak dipakai)
- server/audio.py: dipakai 3 file utama (+2 tes)
- server/sync.py: dipakai 3 file utama
- server/player.py: dipakai 2 file utama (+1 tes)
- server/session.py: dipakai 1 file utama (+1 tes)
- server/win_audio.py: dipakai 1 file utama (+1 tes)
- server/ws.py: dipakai 1 file utama (+1 tes)
- server/main.py: dipakai 1 file utama

## Entrypoint CLI (`__main__`)
- run.py

## Siklus ketergantungan
- Tidak ada siklus impor antarfile utama.

## Daftar file utama (baris)
- .github/workflows/build.yml (78)
- .github/workflows/ringkasan.yml (431)
- .gitignore (9)
- README.md (81)
- pytest.ini (3)
- requirements.txt (6)
- run.py (5) — Titik masuk SatuSuara. Jalankan: python run.py (opsi: --port 8841 --ip 192.168.1.10)
- server/__init__.py (0)
- server/audio.py (411) — Audio PC -> chunk 40 ms (M3): WASAPI loopback, nada uji, dan penyiar chunk.
- server/main.py (482) — SatuSuara: server, token, kode gabung, QR, jam server, Tes Bunyi, siaran audio PC.
- server/player.py (488) — Pemutar speaker host (M4): memutar audio pada play_at yang sama dengan penerima (WASAPI).
- server/session.py (33) — Token dan kode gabung per sesi (S-02). Berganti setiap server dijalankan.
- server/sync.py (39) — Jam server dan Tes Bunyi (M1).
- server/win_audio.py (366) — Utilitas Core Audio Windows (tanpa dependensi eksternal): baca/ganti perangkat output default & cek volume.
- server/ws.py (300) — WebSocket penerima: hello/welcome, ping/pong, Tes Bunyi, audio (M3).
- web/client.html (1152)
- web/host.html (381)

## Relasi antarfile utama
- run.py -> server/main.py
- server/audio.py -> server/sync.py
- server/main.py -> server/audio.py, server/player.py, server/session.py, server/sync.py, server/win_audio.py, server/ws.py
- server/player.py -> server/audio.py
- server/win_audio.py -> server/player.py
- server/ws.py -> server/audio.py, server/sync.py

## server/audio.py
> Audio PC -> chunk 40 ms (M3): WASAPI loopback, nada uji, dan penyiar chunk.
- L24-40 to_stereo_f32(raw: bytes, channels: int) -> np.ndarray  # PCM int16 interleaved (n kanal) -> float32 stereo (frame, 2).
- L43-44 to_pcm16(x: np.ndarray) -> bytes
- L47-70 encode_bfp8(pcm: bytes) -> bytes  # Kompresi Block Floating-Point 8-bit (NICAM-style) untuk PCM s16le stereo.
- L73-85 decode_bfp8(payload: bytes) -> np.ndarray  # Dekode payload BFP-8 ke float32 stereo (frame, 2) dalam rentang [-1, 1].
- L94-103 volume_to_gain(volume: float, muted: bool=False, max_volume: float=100.0) -> float  # Skala 0..100 -> gain kuadrat (lebih sesuai pendengaran daripada linear).
- L106-112 apply_gain(pcm: bytes, gain: float) -> bytes
- L115-157 class SincResampler  # Resampler Lanczos-4 (8-tap windowed sinc) streaming yang menjaga fase antarblok.
- L121-125 SincResampler.__init__(self, in_rate: int, out_rate: int) -> None
- L127-130 SincResampler.reset(self) -> None
- L132-157 SincResampler.process(self, x: np.ndarray) -> np.ndarray
- L163-197 class Pipeline  # Menerima blok PCM dari perangkat, menghasilkan chunk 40 ms 48 kHz stereo bercap waktu…
- L166-171 Pipeline.__init__(self, in_rate: int, in_channels: int, on_chunk) -> None
- L173-178 Pipeline._clear(self) -> None
- L180-197 Pipeline.feed(self, raw: bytes, t_end_ms: float) -> None
- L201-263 class LoopbackSource  # WASAPI loopback pada output default Windows (mode Sumber saja, S-04).
- L204-208 LoopbackSource.__init__(self, on_chunk) -> None
- L210-239 LoopbackSource.start(self) -> None
- L242-252 LoopbackSource._find_loopback(p, pyaudio)
- L254-263 LoopbackSource.stop(self) -> None
- L266-300 class ToneSource  # Beep 1 kHz tiap detik untuk uji sinkron tanpa memutar apa pun di PC (--tone).
- L269-273 ToneSource.__init__(self, on_chunk) -> None
- L275-277 ToneSource.start(self) -> None
- L279-280 ToneSource.stop(self) -> None
- L282-289 ToneSource._render(self, n: int) -> bytes
- L291-300 ToneSource._run(self) -> None
- L304-411 class AudioEngine  # Memberi seq dan play_at pada tiap chunk lalu menyiarkannya ke semua penerima (S-05, S-06…
- L307-325 AudioEngine.__init__(self, manager, source_cls, delay_ms: int=500, host_player=None, codec: str='bfp8') -> None
- L327-338 AudioEngine.start(self, loop) -> None
- L340-349 AudioEngine.set_delay(self, delay_ms) -> int  # Ubah delay target untuk SEMUA perangkat (termasuk speaker PC). Berlaku mulai chunk berikutnya.
- L351-355 AudioEngine.set_master(self, volume=None, muted=None) -> None
- L357-362 AudioEngine.status(self) -> dict
- L364-369 AudioEngine.describe(self) -> str
- L371-375 AudioEngine.stop(self) -> None
- L377-378 AudioEngine._from_thread(self, capture_ms: float, pcm: bytes) -> None
- L380-398 AudioEngine._broadcast(self, capture_ms: float, pcm: bytes) -> None
- L400-411 AudioEngine.watch(self) -> None  # Loopback tidak mengirim data saat PC hening; beri tahu pengguna sekali.
- panggil: LoopbackSource.start -> server/sync.py:now_ms
- panggil: ToneSource._run -> server/sync.py:now_ms

## server/sync.py
> Jam server dan Tes Bunyi (M1).
- L6-9 now_ms() -> float
- L12-39 class ClickTest  # Menjadwalkan deret klik serempak. Tiap klik dikirim ~lead_ms sebelum waktu putar,
- L16-18 ClickTest.__init__(self, manager) -> None
- L21-22 ClickTest.running(self) -> bool
- L24-28 ClickTest.start(self, count: int=10, interval_ms: int=1000, lead_ms: int=800) -> bool
- L30-39 ClickTest._run(self, count: int, interval_ms: int, lead_ms: int) -> None

## server/player.py
> Pemutar speaker host (M4): memutar audio pada play_at yang sama dengan penerima (WASAPI).
- L32-35 host_gain(volume: float, muted: bool=False) -> float  # Skala slider speaker PC (0..HOST_MAX_VOLUME) -> gain.
- L39-41 config_path() -> Path
- L44-48 load_config() -> dict
- L51-57 save_config(cfg: dict) -> None
- L61-63 is_virtual(name: str) -> bool
- L66-74 list_wasapi_outputs(p, pyaudio)
- L77-96 pick_speaker(outs, hint=None, saved=None)  # Pilih speaker fisik (bukan perangkat virtual) untuk diputar oleh host.
- L99-118 print_devices() -> None
- L122-126 class HostPlan(host_play: bool, default_virtual: bool, speaker_name: str | None, lines: list)
- L129-200 plan_host(use_loopback: bool, force_host_play: bool, speaker_hint: str | None, host_as_client: bool=False, auto_switched: bool=False) -> HostPlan  # Tentukan mode: 'PC ikut bersuara' (output default = virtual) atau 'Sumber saja'.
- L204-488 class HostPlayer  # Antrean linimasa audio yang dikonsumsi callback WASAPI sesuai jam server.
- L212-251 HostPlayer.__init__(self, speaker_name: str, offset_ms: float=0.0, gain: float=1.0, buffer_ms: float=HOST_BUFFER_MS) -> None
- L254-279 HostPlayer.start(self) -> None
- L281-290 HostPlayer.stop(self) -> None
- L292-297 HostPlayer.set_volume(self, volume=None, muted=None) -> None
- L299-303 HostPlayer.set_offset(self, ms: float) -> None  # Ubah offset saat berjalan. Selaraskan ulang presisi agar langkah di bawah TOL_MS pun berlaku.
- L306-338 HostPlayer.push(self, play_at_ms: float, pcm: bytes) -> None
- L341-356 HostPlayer._take(self, n: int)
- L358-361 HostPlayer._estimate_off(self) -> float  # Persentil ke-10 dari riwayat: lateness callback hanya menambah, jadi nilai rendah paling jujur.
- L363-389 HostPlayer._limit(self, data)  # Limiter dengan attack/release. Puncak di atas LIMIT_CEIL ditekan lewat gain yang turun cepat
- L391-407 HostPlayer.stats(self) -> dict
- L409-488 HostPlayer._callback(self, in_data, frame_count, time_info, status)
- panggil: HostPlayer.push -> server/audio.py:to_stereo_f32
- panggil: HostPlayer.start -> server/audio.py:SincResampler
- panggil: host_gain -> server/audio.py:volume_to_gain

## server/main.py
> SatuSuara: server, token, kode gabung, QR, jam server, Tes Bunyi, siaran audio PC.
- L30-42 get_lan_ip() -> str  # IP LAN yang dipakai rute keluar. UDP connect tidak mengirim paket apa pun.
- L45-59 explain_audio_error(e: BaseException) -> list[str]  # Galat mentah PortAudio/WASAPI membingungkan; terjemahkan ke penyebab dan langkah yang bisa…
- L62-74 port_error(port: int) -> str | None  # Pesan bila port tidak bisa dipakai, None bila bebas. Pemeriksaan sebelum banner agar QR tidak…
- L77-83 pause_if_frozen() -> None  # Dari .exe yang diklik dua kali, jendela langsung hilang saat galat. Tahan agar pesannya…
- L86-87 is_local(request: Request) -> bool
- L90-91 read_page(name: str) -> HTMLResponse
- L94-99 read_icon(name: str, media_type: str) -> Response  # Ikon dari folder web. Tidak ada berkasnya: 404 biasa, bukan galat server.
- L102-113 mode_label(engine: AudioEngine | None) -> str
- L116-333 create_app(session: Session, manager: ClientManager, click_test: ClickTest, engine: AudioEngine | None, ip: str, port: int) -> FastAPI
- L336-366 print_banner(ip: str, port: int, session: Session, plan: HostPlan | None=None, auto_ip: bool=False) -> None
- L369-377 pick_source(args)
- L380-395 main() -> None
- L398-482 run_main() -> None
- panggil: create_app -> server/player.py:load_config
- panggil: create_app -> server/player.py:save_config
- panggil: create_app -> server/ws.py:make_ws_router
- panggil: create_app -> server/ws.py:reap_loop
- panggil: run_main -> server/audio.py:AudioEngine
- panggil: run_main -> server/player.py:HostPlayer
- panggil: run_main -> server/player.py:load_config
- panggil: run_main -> server/player.py:plan_host
- panggil: run_main -> server/player.py:print_devices
- panggil: run_main -> server/session.py:Session
- panggil: run_main -> server/sync.py:ClickTest
- panggil: run_main -> server/win_audio.py:AutoAudioSwitch
- panggil: run_main -> server/ws.py:ClientManager

## server/session.py
> Token dan kode gabung per sesi (S-02). Berganti setiap server dijalankan.
- L10-33 class Session
- L11-14 Session.__init__(self) -> None
- L16-19 Session.valid_token(self, token: str | None) -> bool
- L21-33 Session.try_code(self, ip: str, code: str)  # Hasil: ("ok", token) | ("bad", sisa_percobaan) | ("locked", detik_tunggu).

## server/win_audio.py
> Utilitas Core Audio Windows (tanpa dependensi eksternal): baca/ganti perangkat output default & cek volume.
- L14-19 class RenderDevice(id: str, name: str, is_default: bool, volume_pct: int | None, muted: bool | None)
- L247-262 pick_virtual_device(devices: list[RenderDevice]) -> RenderDevice | None  # Pilih perangkat output virtual terbaik (utamakan 'CABLE Input' stereo, hindari '16ch').
- L265-366 class AutoAudioSwitch  # Otomatis mengalihkan output default Windows ke VB-Cable saat mulai, dan mengembalikannya…
- L268-274 AutoAudioSwitch.__init__(self) -> None
- L276-323 AutoAudioSwitch.activate(self) -> list[str]  # Jika output default bukan virtual dan VB-Cable tersedia, alihkan otomatis.
- L325-334 AutoAudioSwitch._check_physical_volume(self, devices: list[RenderDevice]) -> None
- L336-352 AutoAudioSwitch._register_console_handler(self) -> None  # Tangkap penutupan jendela konsol (tombol X / logoff) di Windows agar speaker asli selalu…
- L354-366 AutoAudioSwitch.restore(self) -> bool  # Kembalikan output default Windows ke speaker asli (idempoten).
- panggil: AutoAudioSwitch._check_physical_volume -> server/player.py:is_virtual
- panggil: AutoAudioSwitch._check_physical_volume -> server/player.py:load_config
- panggil: AutoAudioSwitch.activate -> server/player.py:is_virtual
- panggil: AutoAudioSwitch.activate -> server/player.py:load_config
- panggil: AutoAudioSwitch.activate -> server/player.py:save_config
- panggil: pick_virtual_device -> server/player.py:is_virtual

## server/ws.py
> WebSocket penerima: hello/welcome, ping/pong, Tes Bunyi, audio (M3).
- L24-26 detect_kind(ua: str) -> str
- L37-52 clean_status(msg: dict) -> dict  # Laporan dari klien tidak dipercaya: hanya kunci dikenal, angka dibatasi, teks dari daftar…
- L56-92 class Client(id: int, name: str, kind: str, ip: str, ws: WebSocket, connected_at: float…)
- L78-80 Client.send_json(self, msg: dict) -> None  # Pesan kontrol (prioritas 0): mendahului audio agar pong tidak tertunda.
- L82-84 Client.close(self, code: int=KICK_CODE, reason: str='diputus_host') -> None  # Minta penulis tunggal menutup socket (prioritas 0: mendahului audio yang masih antre).
- L86-92 Client.send_audio(self, data: bytes) -> bool
- L95-195 class ClientManager
- L96-104 ClientManager.__init__(self) -> None
- L106-114 ClientManager.set_flags(self, nodrift=None, nowake=None) -> dict
- L116-137 ClientManager.add(self, ws, ua: str, ip: str, device_id: str | None, name: str | None) -> Client
- L139-140 ClientManager.remove(self, client_id: int) -> None
- L142-143 ClientManager.count(self) -> int
- L145-155 ClientManager.set_control(self, client_id: int, volume=None, muted=None) -> bool
- L157-159 ClientManager.broadcast_json(self, msg: dict) -> None
- L161-163 ClientManager.broadcast_audio(self, data: bytes) -> None
- L165-172 ClientManager.kick(self, client_id: int) -> bool  # Putuskan satu klien. Langsung dikeluarkan dari daftar sehingga audio berhenti dikirim.
- L174-176 ClientManager.kick_all(self) -> int
- L178-185 ClientManager.reap(self, dead_s: float | None=None) -> list[Client]  # Keluarkan klien yang sudah lama tak mengirim kabar (koneksi setengah putus). Penutupan soket…
- L187-195 ClientManager.snapshot(self) -> list[dict]
- L198-207 drop_client(client: Client, code: int, reason: str) -> None  # Tutup soket klien yang dianggap mati. Penulis tunggal bisa macet di send_bytes ke rekan yang…
- L210-216 reap_loop(manager: ClientManager) -> None
- L219-233 run_sender(client: Client) -> None  # Satu-satunya penulis ke socket klien: pesan kontrol lebih dulu, lalu audio.
- L236-300 make_ws_router(session, manager: ClientManager, click_test) -> APIRouter
- panggil: make_ws_router -> server/sync.py:now_ms

## Ringkasan tes
- tests/test_audio.py (199 baris, 8 tes) -> server/audio.py
- tests/test_player.py (75 baris, 4 tes) -> server/audio.py, server/player.py
- tests/test_session_and_win_audio.py (74 baris, 3 tes) -> server/session.py, server/win_audio.py
- tests/test_ws.py (45 baris, 3 tes) -> server/ws.py
