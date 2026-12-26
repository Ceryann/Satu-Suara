"""Unit test untuk server/player.py: host_gain, limiter, stats (peak_out_db), dan pick_speaker."""
import math
import numpy as np
import pytest

from server.audio import HOST_MAX_VOLUME, RATE, to_pcm16, volume_to_gain
from server.player import HostPlayer, host_gain, is_virtual, pick_speaker


def test_host_gain_matches_volume_to_gain():
    for v in (0, 25, 50, 100, 150, 200, 250, 300, 400):
        assert math.isclose(host_gain(v), volume_to_gain(v, max_volume=HOST_MAX_VOLUME), rel_tol=1e-9)
    assert host_gain(200, muted=True) == 0.0


def test_limiter_transparent_and_compresses_peaks():
    hp = HostPlayer("Dummy Speaker")
    hp.rate = RATE
    # Sinyal normal di bawah LIMIT_CEIL tidak tersentuh limiter
    quiet = np.full((960, 2), 0.5, dtype=np.float32)
    out_q = hp._limit(quiet)
    assert np.allclose(out_q, quiet)
    assert hp.n_limit == 0

    # Sinyal sangat keras (boost +12 dB = ~4x) ditekan agar tidak melampaui +-1.0
    loud = np.full((960, 2), 3.0, dtype=np.float32)
    out_l = hp._limit(loud)
    assert hp.n_limit == 1
    assert float(np.abs(out_l).max()) <= 1.0
    assert hp._lim_gain < 0.5

    # Setelah kembali hening, gain limiter pulih secara bertahap
    prev = hp._lim_gain
    hp._limit(np.zeros((960, 2), dtype=np.float32))
    assert hp._lim_gain > prev


def test_stats_includes_peak_in_and_peak_out():
    import time

    hp = HostPlayer("Dummy Speaker")
    hp.rate = RATE
    hp.ch = 2
    hp.set_volume(200)
    sig = np.full((960, 2), 0.25, dtype=np.float32)
    t_dac_ms = (time.perf_counter() + 0.01) * 1000.0
    hp.push(t_dac_ms, to_pcm16(sig))
    # Panggil callback langsung dengan latensi DAC +10 ms terhadap perf_counter saat ini
    hp._callback(None, 960, {"current_time": 1.00, "output_buffer_dac_time": 1.01}, 0)
    st = hp.stats()
    assert "peak_in_db" in st
    assert "peak_out_db" in st
    assert "limiter_db" in st
    # Input ~ -12 dBFS, output sesudah +12 dB boost ~ 0 dBFS (dibatasi limiter ~ -0.3 dBFS)
    assert st["peak_in_db"] > -15.0
    assert st["peak_out_db"] > st["peak_in_db"]


def test_pick_speaker_scoring_and_hints():
    devices = [
        {"name": "CABLE Input (VB-Audio Virtual Cable)"},
        {"name": "Monitor HDMI (NVIDIA High Definition Audio)"},
        {"name": "Speakers (Realtek(R) Audio)"},
    ]
    assert is_virtual(devices[0]["name"])
    assert not is_virtual(devices[2]["name"])
    assert pick_speaker(devices)["name"] == "Speakers (Realtek(R) Audio)"
    assert pick_speaker(devices, hint="nvidia")["name"] == "Monitor HDMI (NVIDIA High Definition Audio)"
    assert pick_speaker(devices, saved="Monitor HDMI (NVIDIA High Definition Audio)")["name"] == (
        "Monitor HDMI (NVIDIA High Definition Audio)"
    )
    with pytest.raises(RuntimeError):
        pick_speaker([devices[0]])
    with pytest.raises(RuntimeError):
        pick_speaker(devices, hint="tidak-ada")
