"""Unit test untuk server/audio.py: gain, resampler Lanczos-3, kompresi BFP-8, Pipeline, dan AudioEngine."""
import math
import numpy as np
import pytest

from server.audio import (
    AUDIO_TYPE,
    AUDIO_TYPE_BFP8,
    BFP_BLOCK,
    CHUNK_FRAMES,
    CHUNK_MS,
    HEADER,
    HOST_BOOST_DB,
    HOST_MAX_VOLUME,
    MAX_DELAY_MS,
    MIN_DELAY_MS,
    RATE,
    AudioEngine,
    LinearResampler,
    Pipeline,
    SincResampler,
    apply_gain,
    decode_bfp8,
    encode_bfp8,
    to_pcm16,
    to_stereo_f32,
    volume_to_gain,
)


def test_volume_to_gain_curve_and_boost():
    assert volume_to_gain(0) == 0.0
    assert volume_to_gain(100, muted=True) == 0.0
    assert math.isclose(volume_to_gain(50), 0.25, rel_tol=1e-6)
    assert math.isclose(volume_to_gain(100), 1.0, rel_tol=1e-6)
    # Di atas 100% hanya berlaku bila max_volume > 100
    assert math.isclose(volume_to_gain(200, max_volume=100), 1.0, rel_tol=1e-6)
    expected_200 = 10.0 ** (HOST_BOOST_DB / 20.0)
    expected_300 = 10.0 ** (2.0 * HOST_BOOST_DB / 20.0)
    assert math.isclose(volume_to_gain(200, max_volume=HOST_MAX_VOLUME), expected_200, rel_tol=1e-5)
    assert math.isclose(volume_to_gain(300, max_volume=HOST_MAX_VOLUME), expected_300, rel_tol=1e-5)
    # Clamp di atas HOST_MAX_VOLUME
    assert math.isclose(volume_to_gain(999, max_volume=HOST_MAX_VOLUME), expected_300, rel_tol=1e-5)


def test_apply_gain():
    sig = np.full((64, 2), 0.5, dtype=np.float32)
    pcm = to_pcm16(sig)
    assert apply_gain(pcm, 1.0) == pcm
    assert apply_gain(pcm, 0.0) == bytes(len(pcm))
    half = np.frombuffer(apply_gain(pcm, 0.5), dtype="<i2")
    orig = np.frombuffer(pcm, dtype="<i2")
    assert np.allclose(half, orig * 0.5, atol=2)


def test_to_stereo_f32_channel_layouts():
    mono = np.array([16384, -16384], dtype="<i2").tobytes()
    st = to_stereo_f32(mono, 1)
    assert st.shape == (2, 2)
    assert np.allclose(st[:, 0], st[:, 1])

    surround51 = np.zeros((4, 6), dtype="<i2")
    surround51[:, 0] = 10000   # FL
    surround51[:, 1] = -10000  # FR
    st51 = to_stereo_f32(surround51.tobytes(), 6)
    assert st51.shape == (4, 2)
    assert st51[0, 0] > 0 and st51[0, 1] < 0


def test_sinc_resampler_dc_and_streaming_continuity():
    assert LinearResampler is SincResampler
    # Sinyal DC konstan 0.5 harus tetap 0.5 di bagian steady-state (tidak berubah gain)
    rs = SincResampler(44100, 48000)
    dc = np.full((2000, 2), 0.5, dtype=np.float32)
    out = rs.process(dc)
    assert len(out) > 2000
    assert np.allclose(out[10:-10], 0.5, atol=1e-4)

    # Memproses dalam potongan kecil harus menghasilkan output identik dengan sekali proses
    t = np.arange(4410, dtype=np.float64) / 44100.0
    sine = np.stack([np.sin(2 * np.pi * 1000.0 * t), np.cos(2 * np.pi * 1000.0 * t)], axis=1).astype(np.float32)
    full_out = SincResampler(44100, 48000).process(sine)

    rs_stream = SincResampler(44100, 48000)
    parts = [rs_stream.process(sine[i:i + 441]) for i in range(0, len(sine), 441)]
    stream_out = np.concatenate(parts)
    assert stream_out.shape == full_out.shape
    assert np.allclose(stream_out, full_out, atol=1e-5)


def test_sinc_resampler_sine_quality_up_and_down():
    # Upsampling 44.1 kHz -> 48 kHz pada nada 1 kHz harus punya SNR tinggi (> 55 dB)
    t_in = np.arange(4410, dtype=np.float64) / 44100.0
    x = np.sin(2 * np.pi * 1000.0 * t_in).astype(np.float32)
    out = SincResampler(44100, 48000).process(np.stack([x, x], axis=1))
    t_out = np.arange(len(out), dtype=np.float64) / 48000.0
    ref = np.sin(2 * np.pi * 1000.0 * t_out)
    err = out[20:-20, 0] - ref[20:-20]
    snr_db = 10.0 * math.log10(float(np.mean(ref[20:-20] ** 2)) / float(np.mean(err ** 2)))
    assert snr_db > 55.0

    # Downsampling 96 kHz -> 48 kHz pada nada 1 kHz juga akurat
    t_hi = np.arange(9600, dtype=np.float64) / 96000.0
    xh = np.sin(2 * np.pi * 1000.0 * t_hi).astype(np.float32)
    outh = SincResampler(96000, 48000).process(np.stack([xh, xh], axis=1))
    t_lo = np.arange(len(outh), dtype=np.float64) / 48000.0
    refh = np.sin(2 * np.pi * 1000.0 * t_lo)
    errh = outh[20:-20, 0] - refh[20:-20]
    snr_down = 10.0 * math.log10(float(np.mean(refh[20:-20] ** 2)) / float(np.mean(errh ** 2)))
    assert snr_down > 50.0


def test_bfp8_roundtrip_bandwidth_and_snr():
    t = np.arange(CHUNK_FRAMES, dtype=np.float64) / RATE
    # Kanal kiri keras (-3 dBFS), kanal kanan sangat pelan (-40 dBFS) -> uji independensi skala kanal
    left = (0.7 * np.sin(2 * np.pi * 440.0 * t)).astype(np.float32)
    right = (0.01 * np.sin(2 * np.pi * 880.0 * t)).astype(np.float32)
    sig = np.stack([left, right], axis=1)
    pcm = to_pcm16(sig)

    encoded = encode_bfp8(pcm)
    assert len(encoded) == (CHUNK_FRAMES // BFP_BLOCK) * (4 + BFP_BLOCK * 2)
    assert len(encoded) < len(pcm) * 0.55   # hemat ~47% bandwidth

    decoded = decode_bfp8(encoded)
    assert decoded.shape == (CHUNK_FRAMES, 2)
    snr_l = 10.0 * math.log10(float(np.mean(left ** 2)) / float(np.mean((decoded[:, 0] - left) ** 2)))
    snr_r = 10.0 * math.log10(float(np.mean(right ** 2)) / float(np.mean((decoded[:, 1] - right) ** 2)))
    assert snr_l > 42.0
    assert snr_r > 40.0

    # Hening total harus tepat 0
    silent = decode_bfp8(encode_bfp8(bytes(CHUNK_FRAMES * 4)))
    assert np.all(silent == 0.0)

    with pytest.raises(ValueError):
        encode_bfp8(bytes(10 * 4))
    with pytest.raises(ValueError):
        decode_bfp8(b"123")


def test_pipeline_emits_exact_chunks_and_reanchors():
    emitted = []
    pipe = Pipeline(RATE, 2, lambda ts, pcm: emitted.append((ts, pcm)))
    block = bytes(CHUNK_FRAMES * 4)
    pipe.feed(block, 1040.0)
    pipe.feed(block, 1080.0)
    assert len(emitted) == 2
    assert math.isclose(emitted[0][0], 1000.0, abs_tol=1e-6)
    assert math.isclose(emitted[1][0], 1040.0, abs_tol=1e-6)
    assert len(emitted[0][1]) == CHUNK_FRAMES * 4

    # Celah hening > REANCHOR_MS memicu jangkar waktu baru
    pipe.feed(block, 2040.0)
    assert len(emitted) == 3
    assert math.isclose(emitted[2][0], 2000.0, abs_tol=1e-6)


class _DummyManager:
    def __init__(self, clients: int = 1):
        self.delay_ms = 500
        self.codec = "bfp8"
        self._clients = clients
        self.sent: list[bytes] = []

    def count(self) -> int:
        return self._clients

    def broadcast_audio(self, data: bytes) -> None:
        self.sent.append(data)


def test_audio_engine_codec_and_delay():
    mgr = _DummyManager(clients=1)
    eng = AudioEngine(mgr, None, delay_ms=500, codec="bfp8")
    pcm = to_pcm16(np.zeros((CHUNK_FRAMES, 2), dtype=np.float32))
    eng._broadcast(1000.0, pcm)
    assert len(mgr.sent) == 1
    pkt_type, seq, play_at = HEADER.unpack_from(mgr.sent[0])
    assert pkt_type == AUDIO_TYPE_BFP8
    assert seq == 0
    assert math.isclose(play_at, 1500.0, abs_tol=1e-6)

    # Turunkan delay: chunk yang jadwalnya lebih awal dari akhir chunk sebelumnya dilewati
    assert eng.set_delay(MIN_DELAY_MS - 100) == MIN_DELAY_MS
    assert eng.set_delay(MAX_DELAY_MS + 100) == MAX_DELAY_MS
    eng.set_delay(300)
    eng._broadcast(1000.0 + CHUNK_MS, pcm)   # play_at = 1340 < 1540 -> dilewati
    assert len(mgr.sent) == 1
    eng._broadcast(1300.0, pcm)              # play_at = 1600 >= 1540 -> dikirim
    assert len(mgr.sent) == 2

    # Codec PCM mengirim AUDIO_TYPE = 1 dengan payload mentah
    mgr_pcm = _DummyManager(clients=1)
    eng_pcm = AudioEngine(mgr_pcm, None, delay_ms=500, codec="pcm")
    eng_pcm._broadcast(1000.0, pcm)
    pkt_type2, _, _ = HEADER.unpack_from(mgr_pcm.sent[0])
    assert pkt_type2 == AUDIO_TYPE
    assert len(mgr_pcm.sent[0]) == HEADER.size + len(pcm)
