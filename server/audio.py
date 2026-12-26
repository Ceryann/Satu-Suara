"""Audio PC -> chunk 40 ms (M3): WASAPI loopback, nada uji, dan penyiar chunk."""
import asyncio
import struct
import threading
import time

import numpy as np

from .sync import now_ms

RATE = 48000
CHANNELS = 2
CHUNK_MS = 40
CHUNK_FRAMES = RATE * CHUNK_MS // 1000      # 1920 frame = 7.680 byte (stereo, 16-bit)
REANCHOR_MS = 50                            # selisih jam yang memicu jangkar waktu baru
HEADER = struct.Struct("<BId")              # tipe u8, seq u32, play_at_ms f64 = 13 byte
AUDIO_TYPE = 1                              # PCM s16le stereo 48 kHz
AUDIO_TYPE_BFP8 = 2                         # BFP-8 stereo 48 kHz (hemat ~47% bandwidth)
BFP_BLOCK = 32                              # 32 frame per blok (1920 / 32 = 60 blok per chunk)
VALID_CODECS = ("bfp8", "pcm")


# ---------------------------------------------------------------- konversi format
def to_stereo_f32(raw: bytes, channels: int) -> np.ndarray:
    """PCM int16 interleaved (n kanal) -> float32 stereo (frame, 2)."""
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    x = x.reshape(-1, channels)
    if channels == 2:
        return x
    if channels == 1:
        return np.repeat(x, 2, axis=1)
    if channels in (6, 8):                  # 5.1 / 7.1: FL FR FC LFE BL BR [SL SR]
        k = 0.7071
        left = x[:, 0] + k * x[:, 2] + k * x[:, 4]
        right = x[:, 1] + k * x[:, 2] + k * x[:, 5]
        if channels == 8:
            left = left + k * x[:, 6]
            right = right + k * x[:, 7]
        return np.stack([left, right], axis=1) * 0.6
    return x[:, :2]


def to_pcm16(x: np.ndarray) -> bytes:
    return np.clip(x * 32767.0, -32768, 32767).astype("<i2").tobytes()


def encode_bfp8(pcm: bytes) -> bytes:
    """Kompresi Block Floating-Point 8-bit (NICAM-style) untuk PCM s16le stereo.
    Tiap blok 32 frame: [u16 scale_L][u16 scale_R][32×i8 mantissa_L][32×i8 mantissa_R] = 68 byte
    (dibanding 128 byte PCM mentah -> hemat ~47% bandwidth tanpa latensi tambahan)."""
    s = np.frombuffer(pcm, dtype="<i2").reshape(-1, 2)
    n = len(s)
    if n == 0 or n % BFP_BLOCK != 0:
        raise ValueError(f"panjang frame ({n}) harus kelipatan {BFP_BLOCK}")
    blocks = n // BFP_BLOCK
    lr = s.reshape(blocks, BFP_BLOCK, 2)
    left = lr[:, :, 0].astype(np.float32)
    right = lr[:, :, 1].astype(np.float32)
    scale_l = np.minimum(32767.0, np.max(np.abs(left), axis=1))
    scale_r = np.minimum(32767.0, np.max(np.abs(right), axis=1))
    inv_l = np.where(scale_l > 0.0, 127.0 / np.maximum(scale_l, 1.0), 0.0)[:, None]
    inv_r = np.where(scale_r > 0.0, 127.0 / np.maximum(scale_r, 1.0), 0.0)[:, None]
    ql = np.clip(np.rint(left * inv_l), -127, 127).astype(np.int8)
    qr = np.clip(np.rint(right * inv_r), -127, 127).astype(np.int8)
    out = np.empty((blocks, 4 + BFP_BLOCK * 2), dtype=np.uint8)
    scales = np.stack([scale_l.astype("<u2"), scale_r.astype("<u2")], axis=1)
    out[:, :4] = scales.view(np.uint8).reshape(blocks, 4)
    out[:, 4:4 + BFP_BLOCK] = ql.view(np.uint8)
    out[:, 4 + BFP_BLOCK:] = qr.view(np.uint8)
    return out.tobytes()


def decode_bfp8(payload: bytes) -> np.ndarray:
    """Dekode payload BFP-8 ke float32 stereo (frame, 2) dalam rentang [-1, 1]."""
    stride = 4 + BFP_BLOCK * 2
    if len(payload) == 0 or len(payload) % stride != 0:
        raise ValueError(f"panjang payload BFP-8 ({len(payload)}) tidak valid")
    raw = np.frombuffer(payload, dtype=np.uint8).reshape(-1, stride)
    blocks = len(raw)
    scales = raw[:, :4].copy().view("<u2").reshape(blocks, 2).astype(np.float32) / (32767.0 * 127.0)
    ql = raw[:, 4:4 + BFP_BLOCK].view(np.int8).astype(np.float32)
    qr = raw[:, 4 + BFP_BLOCK:].view(np.int8).astype(np.float32)
    left = (ql * scales[:, 0:1]).reshape(-1)
    right = (qr * scales[:, 1:2]).reshape(-1)
    return np.clip(np.stack([left, right], axis=1), -1.0, 1.0)


MIN_DELAY_MS = 200          # delay target yang bisa diatur dari dashboard
MAX_DELAY_MS = 2000
HOST_MAX_VOLUME = 300       # batas slider speaker PC (%); harus sama dengan max slider di web/host.html
HOST_BOOST_DB = 12.0        # tambahan dB untuk TIAP +100% di atas 100% (200% = +12 dB, 300% = +24 dB)


def volume_to_gain(volume: float, muted: bool = False, max_volume: float = 100.0) -> float:
    """Skala 0..100 -> gain kuadrat (lebih sesuai pendengaran daripada linear).
    Di atas 100 (hanya bila max_volume > 100): naik HOST_BOOST_DB dB tiap +100%, sehingga tiap langkah
    slider terasa merata di telinga. Menyambung mulus di 100 (gain 1,0)."""
    if muted:
        return 0.0
    v = max(0.0, min(float(max_volume), float(volume)))
    if v <= 100.0:
        return (v / 100.0) ** 2
    return 10.0 ** ((v - 100.0) / 100.0 * HOST_BOOST_DB / 20.0)


def apply_gain(pcm: bytes, gain: float) -> bytes:
    if gain >= 0.999:
        return pcm
    if gain <= 0.0:
        return bytes(len(pcm))
    x = np.frombuffer(pcm, dtype="<i2").astype(np.float32) * gain
    return np.clip(x, -32768, 32767).astype("<i2").tobytes()


class SincResampler:
    """Resampler Lanczos-4 (8-tap windowed sinc) streaming yang menjaga fase antarblok.
    Jauh lebih jernih (lebih sedikit aliasing) dibanding interpolasi linear, tanpa dependensi eksternal."""

    A = 4                                   # jari-jari kernel Lanczos (8 tap: -3..+4)

    def __init__(self, in_rate: int, out_rate: int) -> None:
        self.step = in_rate / out_rate
        self.fc = min(1.0, out_rate / in_rate)   # filter anti-aliasing saat downsampling
        self._offsets = np.arange(-self.A + 1, self.A + 1, dtype=np.int64)   # [-3..+4]
        self.reset()

    def reset(self) -> None:
        pad = self.A - 1                    # 2 sampel padding kiri agar sampel pertama tepat di indeks 2
        self.pos = float(pad)
        self.buf = np.zeros((pad, 2), dtype=np.float32)

    def process(self, x: np.ndarray) -> np.ndarray:
        buf = np.concatenate([self.buf, x]) if len(self.buf) else x
        n = len(buf)
        limit = n - self.A                  # butuh hingga floor(p) + A < n -> p < n - A
        if self.pos >= limit:
            self.buf = buf
            return np.zeros((0, 2), dtype=np.float32)
        count = int(np.ceil((limit - self.pos) / self.step))
        while count > 0 and int(self.pos + (count - 1) * self.step) + self.A >= n:
            count -= 1
        if count <= 0:
            self.buf = buf
            return np.zeros((0, 2), dtype=np.float32)
        p = self.pos + np.arange(count, dtype=np.float64) * self.step
        i0 = p.astype(np.int64)
        idx = i0[:, None] + self._offsets[None, :]
        d = (p[:, None] - idx).astype(np.float64)
        w = np.sinc(d * self.fc) * np.sinc(d / self.A)
        w_sum = w.sum(axis=1, keepdims=True)
        w = (w / np.where(w_sum != 0.0, w_sum, 1.0)).astype(np.float32)
        out = np.einsum("ij,ijk->ik", w, buf[idx])
        nxt = self.pos + count * self.step
        drop = max(0, int(nxt) - (self.A - 1))
        self.buf = buf[drop:]
        self.pos = nxt - drop
        return out


LinearResampler = SincResampler             # alias kompatibilitas mundur


class Pipeline:
    """Menerima blok PCM dari perangkat, menghasilkan chunk 40 ms 48 kHz stereo bercap waktu capture."""

    def __init__(self, in_rate: int, in_channels: int, on_chunk) -> None:
        self.in_rate = in_rate
        self.in_channels = in_channels
        self.on_chunk = on_chunk            # on_chunk(capture_ms, pcm_bytes)
        self.resampler = None if in_rate == RATE else LinearResampler(in_rate, RATE)
        self._clear()

    def _clear(self) -> None:
        self.anchor = None                  # waktu capture (ms) frame output ke-0
        self.emitted = 0                    # frame output terkirim sejak jangkar
        self.pending = np.zeros((0, 2), dtype=np.float32)
        if self.resampler is not None:
            self.resampler.reset()

    def feed(self, raw: bytes, t_end_ms: float) -> None:
        if not raw:
            return
        x = to_stereo_f32(raw, self.in_channels)
        t_start = t_end_ms - len(x) * 1000.0 / self.in_rate
        if self.anchor is not None:
            expected = self.anchor + (self.emitted + len(self.pending)) * 1000.0 / RATE
            if abs(t_start - expected) > REANCHOR_MS:   # mis. setelah hening: loopback berhenti mengirim
                self._clear()
        if self.anchor is None:
            self.anchor = t_start
        y = x if self.resampler is None else self.resampler.process(x)
        self.pending = np.concatenate([self.pending, y]) if len(self.pending) else y
        while len(self.pending) >= CHUNK_FRAMES:
            chunk, self.pending = self.pending[:CHUNK_FRAMES], self.pending[CHUNK_FRAMES:]
            capture_ms = self.anchor + self.emitted * 1000.0 / RATE
            self.emitted += CHUNK_FRAMES
            self.on_chunk(capture_ms, to_pcm16(chunk))


# ---------------------------------------------------------------- sumber audio
class LoopbackSource:
    """WASAPI loopback pada output default Windows (mode Sumber saja, S-04)."""

    def __init__(self, on_chunk) -> None:
        self.on_chunk = on_chunk
        self.description = ""
        self._p = None
        self._stream = None

    def start(self) -> None:
        import pyaudiowpatch as pyaudio     # hanya ada di Windows

        p = pyaudio.PyAudio()
        try:
            dev = self._find_loopback(p, pyaudio)
            rate = int(dev["defaultSampleRate"])
            channels = int(dev["maxInputChannels"])
            pipe = Pipeline(rate, channels, self.on_chunk)
            failed = []

            def callback(in_data, frame_count, time_info, status):
                try:
                    pipe.feed(in_data, now_ms())
                except Exception as e:       # jangan matikan stream; lapor sekali
                    if not failed:
                        failed.append(1)
                        print(f"  ! Kesalahan olah audio: {e!r}", flush=True)
                return (None, pyaudio.paContinue)

            self._stream = p.open(
                format=pyaudio.paInt16, channels=channels, rate=rate,
                frames_per_buffer=max(128, rate // 100), input=True,
                input_device_index=dev["index"], stream_callback=callback,
            )
        except Exception:
            p.terminate()
            raise
        self._p = p
        self.description = f"loopback '{dev['name']}', {rate} Hz, {channels} kanal -> 48000 Hz stereo"

    @staticmethod
    def _find_loopback(p, pyaudio):
        if hasattr(p, "get_default_wasapi_loopback"):
            return p.get_default_wasapi_loopback()
        wasapi = p.get_host_api_info_by_type(pyaudio.paWASAPI)
        spk = p.get_device_info_by_index(wasapi["defaultOutputDevice"])
        if spk.get("isLoopbackDevice"):
            return spk
        for lb in p.get_loopback_device_info_generator():
            if spk["name"] in lb["name"]:
                return lb
        raise RuntimeError("loopback untuk output default tidak ditemukan")

    def stop(self) -> None:
        try:
            if self._stream is not None:
                self._stream.stop_stream()
                self._stream.close()
            if self._p is not None:
                self._p.terminate()
        except Exception:
            pass
        self._stream = self._p = None


class ToneSource:
    """Beep 1 kHz tiap detik untuk uji sinkron tanpa memutar apa pun di PC (--tone)."""

    def __init__(self, on_chunk) -> None:
        self.on_chunk = on_chunk
        self.description = "nada uji: beep 1 kHz tiap detik (bukan audio PC)"
        self._stop = threading.Event()
        self._thread = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="tone", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _render(self, n: int) -> bytes:
        idx = (n * CHUNK_FRAMES + np.arange(CHUNK_FRAMES)) % RATE
        t = idx / RATE
        beep = 0.06
        fade = 0.005
        env = np.clip(np.minimum(t, beep - t) / fade, 0.0, 1.0) * (t < beep)
        mono = (np.sin(2 * np.pi * 1000.0 * t) * env * 0.6).astype(np.float32)
        return to_pcm16(np.stack([mono, mono], axis=1))

    def _run(self) -> None:
        t0 = now_ms() + 100.0
        n = 0
        while not self._stop.is_set():
            capture_ms = t0 + n * CHUNK_MS
            wait = (capture_ms + CHUNK_MS - now_ms()) / 1000.0   # chunk "selesai ditangkap"
            if wait > 0 and self._stop.wait(wait):
                break
            self.on_chunk(capture_ms, self._render(n))
            n += 1


# ---------------------------------------------------------------- penyiar
class AudioEngine:
    """Memberi seq dan play_at pada tiap chunk lalu menyiarkannya ke semua penerima (S-05, S-06, S-13)."""

    def __init__(self, manager, source_cls, delay_ms: int = 500, host_player=None,
                 codec: str = "bfp8") -> None:
        self.manager = manager
        self.source_cls = source_cls
        self.codec = codec if codec in VALID_CODECS else "bfp8"
        self.delay_ms = int(max(MIN_DELAY_MS, min(MAX_DELAY_MS, delay_ms)))
        self.manager.delay_ms = self.delay_ms   # dipakai pesan welcome klien baru
        self.manager.codec = self.codec         # dipakai pesan welcome klien baru
        self._delay_dirty = False           # True sesudah delay diubah, sampai linimasa baru menyusul
        self._next_play_at = 0.0            # akhir chunk terakhir yang dikirim (ms, jam server)
        self.host_player = host_player      # M4: speaker PC ikut memutar pada play_at yang sama
        self.host_as_client = False         # True: PC host tidak memutar sendiri, browser-nya jadi penerima
        self.master_volume = 100            # volume utama untuk SEMUA perangkat (0..100)
        self.master_muted = False
        self.seq = 0
        self.source = None
        self._loop = None
        self._last_chunk = 0.0
        self._warned = False

    def start(self, loop) -> None:
        self._loop = loop
        if self.host_player is not None:
            try:
                self.host_player.start()
            except Exception as e:
                print(f"  ! Speaker PC tidak bisa dibuka: {e}", flush=True)
                print("    Lanjut tanpa speaker PC; HP tetap menerima. Daftar speaker: python run.py --list-devices", flush=True)
                print("    Jika suara PC jadi senyap, pilih speaker asli di Settings > System > Sound > Output.", flush=True)
                self.host_player = None
        self.source = self.source_cls(self._from_thread)
        self.source.start()

    def set_delay(self, delay_ms) -> int:
        """Ubah delay target untuk SEMUA perangkat (termasuk speaker PC). Berlaku mulai chunk berikutnya.
        Naik: ada jeda hening sepanjang selisihnya, lalu lanjut. Turun: audio sepanjang selisih dilewati
        agar tidak ada chunk yang dijadwalkan lebih awal dari chunk sebelumnya (klien akan menumpuknya)."""
        new = int(max(MIN_DELAY_MS, min(MAX_DELAY_MS, round(float(delay_ms)))))
        if new != self.delay_ms:
            self.delay_ms = new
            self.manager.delay_ms = new
            self._delay_dirty = True
        return self.delay_ms

    def set_master(self, volume=None, muted=None) -> None:
        if volume is not None:
            self.master_volume = int(max(0, min(100, volume)))
        if muted is not None:
            self.master_muted = bool(muted)

    def status(self) -> dict:
        age = (time.monotonic() - self._last_chunk) if self._last_chunk else None
        return {
            "capture": getattr(self.source, "description", "") if self.source is not None else "",
            "audio_active": age is not None and age < 1.5,
        }

    def describe(self) -> str:
        codec_desc = "BFP-8 (~816 kbps)" if self.codec == "bfp8" else "PCM 16-bit (~1.54 Mbps)"
        text = f"{getattr(self.source, 'description', '')} [{codec_desc}]"
        if self.host_player is not None:
            text += f"\n  Speaker PC: {self.host_player.description} (ikut bersuara, delay {self.delay_ms} ms)"
        return text

    def stop(self) -> None:
        if self.source is not None:
            self.source.stop()
        if self.host_player is not None:
            self.host_player.stop()

    def _from_thread(self, capture_ms: float, pcm: bytes) -> None:
        self._loop.call_soon_threadsafe(self._broadcast, capture_ms, pcm)

    def _broadcast(self, capture_ms: float, pcm: bytes) -> None:
        self._last_chunk = time.monotonic()
        play_at = capture_ms + self.delay_ms
        if self._delay_dirty:               # delay baru lebih kecil: lewati chunk sampai linimasa menyusul
            if play_at < self._next_play_at - 1.0:
                return
            self._delay_dirty = False
        self._next_play_at = play_at + len(pcm) / 4 * 1000.0 / RATE     # s16 stereo = 4 byte per frame
        pcm = apply_gain(pcm, volume_to_gain(self.master_volume, self.master_muted))
        if self.host_player is not None:    # speaker PC selalu ikut, walau belum ada HP
            self.host_player.push(play_at, pcm)
        if self.manager.count() == 0:       # S-13: tidak ada penerima, tidak mengirim
            return
        if self.codec == "bfp8":
            data = HEADER.pack(AUDIO_TYPE_BFP8, self.seq & 0xFFFFFFFF, play_at) + encode_bfp8(pcm)
        else:
            data = HEADER.pack(AUDIO_TYPE, self.seq & 0xFFFFFFFF, play_at) + pcm
        self.seq += 1
        self.manager.broadcast_audio(data)

    async def watch(self) -> None:
        """Loopback tidak mengirim data saat PC hening; beri tahu pengguna sekali."""
        while True:
            await asyncio.sleep(2)
            idle = time.monotonic() - self._last_chunk > 3
            if idle and self.manager.count() > 0 and not self._warned:
                print("  ! Belum ada audio dari PC. Putar sesuatu di PC host (YouTube, Spotify, dll).", flush=True)
                print("    Baru mengganti output default Windows? Jalankan ulang SatuSuara agar menangkap perangkat yang baru.",
                      flush=True)
                self._warned = True
            elif not idle:
                self._warned = False
