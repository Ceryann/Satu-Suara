# Peta Repo

Dibuat otomatis dari commit `dcc3a0b` (14 file utama, 0 file tes, 10 relasi). Untuk detail implementasi, baca file dan rentang baris yang disebut di sini.

## File inti (paling banyak dipakai)
- server/audio.py: dipakai 3 file utama
- server/sync.py: dipakai 3 file utama
- server/main.py: dipakai 1 file utama
- server/player.py: dipakai 1 file utama
- server/session.py: dipakai 1 file utama
- server/ws.py: dipakai 1 file utama

## Entrypoint CLI (`__main__`)
- run.py

## Siklus ketergantungan
- Tidak ada siklus impor antarfile utama.

## Daftar file utama (baris)
- .github/workflows/build.yml (75)
- .github/workflows/ringkasan.yml (431)
- .gitignore (8)
- requirements.txt (6)
- run.py (5) — Titik masuk SatuSuara. Jalankan: python run.py (opsi: --port 8841 --ip 192.168.1.10)
- server/__init__.py (0)
- server/audio.py (341) — Audio PC -> chunk 40 ms (M3): WASAPI loopback, nada uji, dan penyiar chunk.
- server/main.py (467) — SatuSuara: server, token, kode gabung, QR, jam server, Tes Bunyi, siaran audio PC.
- server/player.py (488) — Pemutar speaker host (M4): memutar audio pada play_at yang sama dengan penerima (WASAPI).
- server/session.py (33) — Token dan kode gabung per sesi (S-02). Berganti setiap server dijalankan.
- server/sync.py (39) — Jam server dan Tes Bunyi (M1).
- server/ws.py (299) — WebSocket penerima: hello/welcome, ping/pong, Tes Bunyi, audio (M3).
- web/client.html (1029)
- web/host.html (378)

## Relasi antarfile utama
- run.py -> server/main.py
- server/audio.py -> server/sync.py
- server/main.py -> server/audio.py, server/player.py, server/session.py, server/sync.py, server/ws.py
- server/player.py -> server/audio.py
- server/ws.py -> server/audio.py, server/sync.py

## server/audio.py
> Audio PC -> chunk 40 ms (M3): WASAPI loopback, nada uji, dan penyiar chunk.
- L21-37 to_stereo_f32(raw: bytes, channels: int) -> np.ndarray  # PCM int16 interleaved (n kanal) -> float32 stereo (frame, 2).
- L40-41 to_pcm16(x: np.ndarray) -> bytes
- L50-59 volume_to_gain(volume: float, muted: bool=False, max_volume: float=100.0) -> float  # Skala 0..100 -> gain kuadrat (lebih sesuai pendengaran daripada linear).
- L62-68 apply_gain(pcm: bytes, gain: float) -> bytes
- L71-97 class LinearResampler  # Resampler linear streaming (menjaga fase antarblok). Cukup untuk MVP; Opus/filter lebih…
- L74-76 LinearResampler.__init__(self, in_rate: int, out_rate: int) -> None
- L78-80 LinearResampler.reset(self) -> None
- L82-97 LinearResampler.process(self, x: np.ndarray) -> np.ndarray
- L100-134 class Pipeline  # Menerima blok PCM dari perangkat, menghasilkan chunk 40 ms 48 kHz stereo bercap waktu…
- L103-108 Pipeline.__init__(self, in_rate: int, in_channels: int, on_chunk) -> None
- L110-115 Pipeline._clear(self) -> None
- L117-134 Pipeline.feed(self, raw: bytes, t_end_ms: float) -> None
- L138-200 class LoopbackSource  # WASAPI loopback pada output default Windows (mode Sumber saja, S-04).
- L141-145 LoopbackSource.__init__(self, on_chunk) -> None
- L147-176 LoopbackSource.start(self) -> None
- L179-189 LoopbackSource._find_loopback(p, pyaudio)
- L191-200 LoopbackSource.stop(self) -> None
- L203-237 class ToneSource  # Beep 1 kHz tiap detik untuk uji sinkron tanpa memutar apa pun di PC (--tone).
- L206-210 ToneSource.__init__(self, on_chunk) -> None
- L212-214 ToneSource.start(self) -> None
- L216-217 ToneSource.stop(self) -> None
- L219-226 ToneSource._render(self, n: int) -> bytes
- L228-237 ToneSource._run(self) -> None
- L241-341 class AudioEngine  # Memberi seq dan play_at pada tiap chunk lalu menyiarkannya ke semua penerima (S-05, S-06…
- L244-259 AudioEngine.__init__(self, manager, source_cls, delay_ms: int=500, host_player=None) -> None
- L261-272 AudioEngine.start(self, loop) -> None
- L274-283 AudioEngine.set_delay(self, delay_ms) -> int  # Ubah delay target untuk SEMUA perangkat (termasuk speaker PC). Berlaku mulai chunk berikutnya.
- L285-289 AudioEngine.set_master(self, volume=None, muted=None) -> None
- L291-296 AudioEngine.status(self) -> dict
- L298-302 AudioEngine.describe(self) -> str
- L304-308 AudioEngine.stop(self) -> None
- L310-311 AudioEngine._from_thread(self, capture_ms: float, pcm: bytes) -> None
- L313-328 AudioEngine._broadcast(self, capture_ms: float, pcm: bytes) -> None
- L330-341 AudioEngine.watch(self) -> None  # Loopback tidak mengirim data saat PC hening; beri tahu pengguna sekali.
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

## server/main.py
> SatuSuara: server, token, kode gabung, QR, jam server, Tes Bunyi, siaran audio PC.
- L29-41 get_lan_ip() -> str  # IP LAN yang dipakai rute keluar. UDP connect tidak mengirim paket apa pun.
- L44-58 explain_audio_error(e: BaseException) -> list[str]  # Galat mentah PortAudio/WASAPI membingungkan; terjemahkan ke penyebab dan langkah yang bisa…
- L61-73 port_error(port: int) -> str | None  # Pesan bila port tidak bisa dipakai, None bila bebas. Pemeriksaan sebelum banner agar QR tidak…
- L76-82 pause_if_frozen() -> None  # Dari .exe yang diklik dua kali, jendela langsung hilang saat galat. Tahan agar pesannya…
- L85-86 is_local(request: Request) -> bool
- L89-90 read_page(name: str) -> HTMLResponse
- L93-98 read_icon(name: str, media_type: str) -> Response  # Ikon dari folder web. Tidak ada berkasnya: 404 biasa, bukan galat server.
- L101-112 mode_label(engine: AudioEngine | None) -> str
- L115-332 create_app(session: Session, manager: ClientManager, click_test: ClickTest, engine: AudioEngine | None, ip: str, port: int) -> FastAPI
- L335-365 print_banner(ip: str, port: int, session: Session, plan: HostPlan | None=None, auto_ip: bool=False) -> None
- L368-376 pick_source(args)
- L379-394 main() -> None
- L397-467 run_main() -> None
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
- panggil: run_main -> server/ws.py:ClientManager

## server/player.py
> Pemutar speaker host (M4): memutar audio pada play_at yang sama dengan penerima (WASAPI).
- L32-43 host_gain(volume: float, muted: bool=False) -> float  # Skala slider speaker PC (0..HOST_MAX_VOLUME) -> gain.
- L47-49 config_path() -> Path
- L52-56 load_config() -> dict
- L59-65 save_config(cfg: dict) -> None
- L69-71 is_virtual(name: str) -> bool
- L74-82 list_wasapi_outputs(p, pyaudio)
- L85-104 pick_speaker(outs, hint=None, saved=None)  # Pilih speaker fisik (bukan perangkat virtual) untuk diputar oleh host.
- L107-126 print_devices() -> None
- L130-134 class HostPlan(host_play: bool, default_virtual: bool, speaker_name: str | None, lines: list)
- L137-205 plan_host(use_loopback: bool, force_host_play: bool, speaker_hint: str | None, host_as_client: bool=False) -> HostPlan  # Tentukan mode: 'PC ikut bersuara' (output default = virtual) atau 'Sumber saja'.
- L209-488 class HostPlayer  # Antrean linimasa audio yang dikonsumsi callback WASAPI sesuai jam server.
- L217-255 HostPlayer.__init__(self, speaker_name: str, offset_ms: float=0.0, gain: float=1.0, buffer_ms: float=HOST_BUFFER_MS) -> None
- L258-283 HostPlayer.start(self) -> None
- L285-294 HostPlayer.stop(self) -> None
- L296-301 HostPlayer.set_volume(self, volume=None, muted=None) -> None
- L303-307 HostPlayer.set_offset(self, ms: float) -> None  # Ubah offset saat berjalan. Selaraskan ulang presisi agar langkah di bawah TOL_MS pun berlaku.
- L310-342 HostPlayer.push(self, play_at_ms: float, pcm: bytes) -> None
- L345-360 HostPlayer._take(self, n: int)
- L362-365 HostPlayer._estimate_off(self) -> float  # Persentil ke-10 dari riwayat: lateness callback hanya menambah, jadi nilai rendah paling jujur.
- L367-393 HostPlayer._limit(self, data)  # Limiter dengan attack/release. Puncak di atas LIMIT_CEIL ditekan lewat gain yang turun cepat
- L395-410 HostPlayer.stats(self) -> dict
- L412-488 HostPlayer._callback(self, in_data, frame_count, time_info, status)
- panggil: HostPlayer.push -> server/audio.py:to_stereo_f32
- panggil: HostPlayer.start -> server/audio.py:LinearResampler

## server/session.py
> Token dan kode gabung per sesi (S-02). Berganti setiap server dijalankan.
- L10-33 class Session
- L11-14 Session.__init__(self) -> None
- L16-19 Session.valid_token(self, token: str | None) -> bool
- L21-33 Session.try_code(self, ip: str, code: str)  # Hasil: ("ok", token) | ("bad", sisa_percobaan) | ("locked", detik_tunggu).

## server/ws.py
> WebSocket penerima: hello/welcome, ping/pong, Tes Bunyi, audio (M3).
- L24-26 detect_kind(ua: str) -> str
- L37-52 clean_status(msg: dict) -> dict  # Laporan dari klien tidak dipercaya: hanya kunci dikenal, angka dibatasi, teks dari daftar…
- L56-92 class Client(id: int, name: str, kind: str, ip: str, ws: WebSocket, connected_at: float…)
- L78-80 Client.send_json(self, msg: dict) -> None  # Pesan kontrol (prioritas 0): mendahului audio agar pong tidak tertunda.
- L82-84 Client.close(self, code: int=KICK_CODE, reason: str='diputus_host') -> None  # Minta penulis tunggal menutup socket (prioritas 0: mendahului audio yang masih antre).
- L86-92 Client.send_audio(self, data: bytes) -> bool
- L95-194 class ClientManager
- L96-103 ClientManager.__init__(self) -> None
- L105-113 ClientManager.set_flags(self, nodrift=None, nowake=None) -> dict
- L115-136 ClientManager.add(self, ws, ua: str, ip: str, device_id: str | None, name: str | None) -> Client
- L138-139 ClientManager.remove(self, client_id: int) -> None
- L141-142 ClientManager.count(self) -> int
- L144-154 ClientManager.set_control(self, client_id: int, volume=None, muted=None) -> bool
- L156-158 ClientManager.broadcast_json(self, msg: dict) -> None
- L160-162 ClientManager.broadcast_audio(self, data: bytes) -> None
- L164-171 ClientManager.kick(self, client_id: int) -> bool  # Putuskan satu klien. Langsung dikeluarkan dari daftar sehingga audio berhenti dikirim.
- L173-175 ClientManager.kick_all(self) -> int
- L177-184 ClientManager.reap(self, dead_s: float | None=None) -> list[Client]  # Keluarkan klien yang sudah lama tak mengirim kabar (koneksi setengah putus). Penutupan soket…
- L186-194 ClientManager.snapshot(self) -> list[dict]
- L197-206 drop_client(client: Client, code: int, reason: str) -> None  # Tutup soket klien yang dianggap mati. Penulis tunggal bisa macet di send_bytes ke rekan yang…
- L209-215 reap_loop(manager: ClientManager) -> None
- L218-232 run_sender(client: Client) -> None  # Satu-satunya penulis ke socket klien: pesan kontrol lebih dulu, lalu audio.
- L235-299 make_ws_router(session, manager: ClientManager, click_test) -> APIRouter
- panggil: make_ws_router -> server/sync.py:now_ms
