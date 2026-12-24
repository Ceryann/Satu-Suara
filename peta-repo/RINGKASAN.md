# Peta Repo

Dibuat otomatis. Relasi antarfile adalah perkiraan dari analisis kode. Untuk detail, minta file dan rentang baris yang disebut di sini.

## File inti (paling banyak dipakai)
- server/ws.py: dipakai 4 file
- server/audio.py: dipakai 3 file
- server/sync.py: dipakai 3 file
- server/player.py: dipakai 2 file
- server/session.py: dipakai 2 file
- server/main.py: dipakai 1 file

## Daftar file (baris)
- .github/workflows/build.yml (75)
- .github/workflows/ringkasan.yml (241)
- .gitignore (8)
- requirements.txt (6)
- run.py (5)
- server/__init__.py (0)
- server/audio.py (341)
- server/main.py (467)
- server/player.py (488)
- server/session.py (33)
- server/sync.py (39)
- server/ws.py (299)
- web/client.html (1029)
- web/host.html (378)

## Relasi antarfile
- run.py -> server/main.py
- server/audio.py -> server/player.py, server/sync.py, server/ws.py
- server/main.py -> server/audio.py, server/player.py, server/session.py, server/sync.py, server/ws.py
- server/player.py -> server/audio.py, server/ws.py
- server/sync.py -> server/ws.py
- server/ws.py -> server/audio.py, server/session.py, server/sync.py

## server/ws.py
- L24-26 detect_kind(ua: str)
- L37-52 clean_status(msg: dict)  # Laporan dari klien tidak dipercaya: hanya kunci dikenal, angka dibatas
- L56-92 class Client
- L78-80 Client.send_json(self, msg: dict)  # Pesan kontrol (prioritas 0): mendahului audio agar pong tidak tertunda
- L82-84 Client.close(self, code: int=KICK_CODE, reason: str='diputus_host')  # Minta penulis tunggal menutup socket (prioritas 0: mendahului audio ya
- L86-92 Client.send_audio(self, data: bytes)
- L95-194 class ClientManager
- L96-103 ClientManager.__init__(self)
- L105-113 ClientManager.set_flags(self, nodrift=None, nowake=None)
- L115-136 ClientManager.add(self, ws, ua: str, ip: str, device_id: str | None, name: str | None)
- L138-139 ClientManager.remove(self, client_id: int)
- L141-142 ClientManager.count(self)
- L144-154 ClientManager.set_control(self, client_id: int, volume=None, muted=None)
- L156-158 ClientManager.broadcast_json(self, msg: dict)
- L160-162 ClientManager.broadcast_audio(self, data: bytes)
- L164-171 ClientManager.kick(self, client_id: int)  # Putuskan satu klien. Langsung dikeluarkan dari daftar sehingga audio b
- L173-175 ClientManager.kick_all(self)
- L177-184 ClientManager.reap(self, dead_s: float | None=None)  # Keluarkan klien yang sudah lama tak mengirim kabar (koneksi setengah p
- L186-194 ClientManager.snapshot(self)
- L197-206 drop_client(client: Client, code: int, reason: str)  # Tutup soket klien yang dianggap mati. Penulis tunggal bisa macet di se
- L209-215 reap_loop(manager: ClientManager)
- L218-232 run_sender(client: Client)  # Satu-satunya penulis ke socket klien: pesan kontrol lebih dulu, lalu a
- L235-299 make_ws_router(session, manager: ClientManager, click_test)
- panggil: make_ws_router -> server/session.py:valid_token
- panggil: make_ws_router -> server/sync.py:now_ms

## server/audio.py
- L21-37 to_stereo_f32(raw: bytes, channels: int)  # PCM int16 interleaved (n kanal) -> float32 stereo (frame, 2).
- L40-41 to_pcm16(x: np.ndarray)
- L50-59 volume_to_gain(volume: float, muted: bool=False, max_volume: float=100.0)  # Skala 0..100 -> gain kuadrat (lebih sesuai pendengaran daripada linear
- L62-68 apply_gain(pcm: bytes, gain: float)
- L71-97 class LinearResampler
- L74-76 LinearResampler.__init__(self, in_rate: int, out_rate: int)
- L78-80 LinearResampler.reset(self)
- L82-97 LinearResampler.process(self, x: np.ndarray)
- L100-134 class Pipeline
- L103-108 Pipeline.__init__(self, in_rate: int, in_channels: int, on_chunk)
- L110-115 Pipeline._clear(self)
- L117-134 Pipeline.feed(self, raw: bytes, t_end_ms: float)
- L138-200 class LoopbackSource
- L141-145 LoopbackSource.__init__(self, on_chunk)
- L147-176 LoopbackSource.start(self)
- L179-189 LoopbackSource._find_loopback(p, pyaudio)
- L191-200 LoopbackSource.stop(self)
- L203-237 class ToneSource
- L206-210 ToneSource.__init__(self, on_chunk)
- L212-214 ToneSource.start(self)
- L216-217 ToneSource.stop(self)
- L219-226 ToneSource._render(self, n: int)
- L228-237 ToneSource._run(self)
- L241-341 class AudioEngine
- L244-259 AudioEngine.__init__(self, manager, source_cls, delay_ms: int=500, host_player=None)
- L261-272 AudioEngine.start(self, loop)
- L274-283 AudioEngine.set_delay(self, delay_ms)  # Ubah delay target untuk SEMUA perangkat (termasuk speaker PC). Berlaku
- L285-289 AudioEngine.set_master(self, volume=None, muted=None)
- L291-296 AudioEngine.status(self)
- L298-302 AudioEngine.describe(self)
- L304-308 AudioEngine.stop(self)
- L310-311 AudioEngine._from_thread(self, capture_ms: float, pcm: bytes)
- L313-328 AudioEngine._broadcast(self, capture_ms: float, pcm: bytes)
- L330-341 AudioEngine.watch(self)  # Loopback tidak mengirim data saat PC hening; beri tahu pengguna sekali
- panggil: AudioEngine._broadcast -> server/player.py:push
- panggil: AudioEngine._broadcast -> server/ws.py:broadcast_audio
- panggil: AudioEngine._broadcast -> server/ws.py:count
- panggil: AudioEngine.watch -> server/ws.py:count
- panggil: LoopbackSource.start -> server/sync.py:now_ms
- panggil: LoopbackSource.stop -> server/ws.py:close
- panggil: ToneSource._run -> server/sync.py:now_ms

## server/sync.py
- L6-9 now_ms()
- L12-39 class ClickTest
- L16-18 ClickTest.__init__(self, manager)
- L21-22 ClickTest.running(self)
- L24-28 ClickTest.start(self, count: int=10, interval_ms: int=1000, lead_ms: int=800)
- L30-39 ClickTest._run(self, count: int, interval_ms: int, lead_ms: int)
- panggil: ClickTest._run -> server/ws.py:broadcast_json

## server/player.py
- L32-43 host_gain(volume: float, muted: bool=False)  # Skala slider speaker PC (0..HOST_MAX_VOLUME) -> gain.
- L47-49 config_path()
- L52-56 load_config()
- L59-65 save_config(cfg: dict)
- L69-71 is_virtual(name: str)
- L74-82 list_wasapi_outputs(p, pyaudio)
- L85-104 pick_speaker(outs, hint=None, saved=None)  # Pilih speaker fisik (bukan perangkat virtual) untuk diputar oleh host.
- L107-126 print_devices()
- L130-134 class HostPlan
- L137-205 plan_host(use_loopback: bool, force_host_play: bool, speaker_hint: str | None, host_as_client: bool=False)  # Tentukan mode: 'PC ikut bersuara' (output default = virtual) atau 'Sum
- L209-488 class HostPlayer
- L217-255 HostPlayer.__init__(self, speaker_name: str, offset_ms: float=0.0, gain: float=1.0, buffer_ms: float=HOST_BUFFER_MS)
- L258-283 HostPlayer.start(self)
- L285-294 HostPlayer.stop(self)
- L296-301 HostPlayer.set_volume(self, volume=None, muted=None)
- L303-307 HostPlayer.set_offset(self, ms: float)  # Ubah offset saat berjalan. Selaraskan ulang presisi agar langkah di ba
- L310-342 HostPlayer.push(self, play_at_ms: float, pcm: bytes)
- L345-360 HostPlayer._take(self, n: int)
- L362-365 HostPlayer._estimate_off(self)  # Persentil ke-10 dari riwayat: lateness callback hanya menambah, jadi n
- L367-393 HostPlayer._limit(self, data)  # Limiter dengan attack/release. Puncak di atas LIMIT_CEIL ditekan lewat
- L395-410 HostPlayer.stats(self)
- L412-488 HostPlayer._callback(self, in_data, frame_count, time_info, status)
- panggil: HostPlayer.push -> server/audio.py:process
- panggil: HostPlayer.push -> server/audio.py:to_stereo_f32
- panggil: HostPlayer.start -> server/audio.py:LinearResampler
- panggil: HostPlayer.stop -> server/ws.py:close

## server/session.py
- L10-33 class Session
- L11-14 Session.__init__(self)
- L16-19 Session.valid_token(self, token: str | None)
- L21-33 Session.try_code(self, ip: str, code: str)  # Hasil: ("ok", token) | ("bad", sisa_percobaan) | ("locked", detik_tung

## server/main.py
- L29-41 get_lan_ip()  # IP LAN yang dipakai rute keluar. UDP connect tidak mengirim paket apa 
- L44-58 explain_audio_error(e: BaseException)  # Galat mentah PortAudio/WASAPI membingungkan; terjemahkan ke penyebab d
- L61-73 port_error(port: int)  # Pesan bila port tidak bisa dipakai, None bila bebas. Pemeriksaan sebel
- L76-82 pause_if_frozen()  # Dari .exe yang diklik dua kali, jendela langsung hilang saat galat. Ta
- L85-86 is_local(request: Request)
- L89-90 read_page(name: str)
- L93-98 read_icon(name: str, media_type: str)  # Ikon dari folder web. Tidak ada berkasnya: 404 biasa, bukan galat serv
- L101-112 mode_label(engine: AudioEngine | None)
- L115-332 create_app(session: Session, manager: ClientManager, click_test: ClickTest, engine: AudioEngine | None, ip: str, port: int)
- L335-365 print_banner(ip: str, port: int, session: Session, plan: HostPlan | None=None, auto_ip: bool=False)
- L368-376 pick_source(args)
- L379-394 main()
- L397-467 run_main()
- panggil: create_app -> server/audio.py:describe
- panggil: create_app -> server/audio.py:set_delay
- panggil: create_app -> server/audio.py:set_master
- panggil: create_app -> server/audio.py:status
- panggil: create_app -> server/audio.py:watch
- panggil: create_app -> server/player.py:load_config
- panggil: create_app -> server/player.py:save_config
- panggil: create_app -> server/player.py:set_offset
- panggil: create_app -> server/player.py:set_volume
- panggil: create_app -> server/player.py:stats
- panggil: create_app -> server/session.py:try_code
- panggil: create_app -> server/ws.py:kick
- panggil: create_app -> server/ws.py:kick_all
- panggil: create_app -> server/ws.py:make_ws_router
- panggil: create_app -> server/ws.py:reap_loop
- panggil: create_app -> server/ws.py:set_control
- panggil: create_app -> server/ws.py:set_flags
- panggil: create_app -> server/ws.py:snapshot
- panggil: get_lan_ip -> server/ws.py:close
- panggil: port_error -> server/ws.py:close
- panggil: run_main -> server/audio.py:AudioEngine
- panggil: run_main -> server/audio.py:set_master
- panggil: run_main -> server/player.py:HostPlayer
- panggil: run_main -> server/player.py:load_config
- panggil: run_main -> server/player.py:plan_host
