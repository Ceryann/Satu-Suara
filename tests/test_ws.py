"""Unit test untuk server/ws.py (dilewati otomatis bila fastapi belum terpasang di lingkungan lokal)."""
import pytest

pytest.importorskip("fastapi")

from server.ws import ClientManager, clean_status, detect_kind  # noqa: E402


def test_detect_kind():
    assert detect_kind("Mozilla/5.0 (Linux; Android 14)") == "HP"
    assert detect_kind("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) Mobile/15E148") == "HP"
    assert detect_kind("Mozilla/5.0 (Windows NT 10.0; Win64; x64)") == "Laptop"


def test_clean_status_sanitizes_untrusted_input():
    cleaned = clean_status({
        "buf_ms": 420.6,
        "min_buf_ms": -999999,
        "late": -5,
        "stalls": True,          # bool harus ditolak
        "vis": "visible",
        "wake": "invalid_mode",  # enum tak dikenal harus dibuang
        "synced": True,
        "unknown_key": "evil",
    })
    assert cleaned["buf_ms"] == 421
    assert cleaned["min_buf_ms"] == -60000
    assert cleaned["late"] == 0
    assert "stalls" not in cleaned
    assert cleaned["vis"] == "visible"
    assert "wake" not in cleaned
    assert cleaned["synced"] is True
    assert "unknown_key" not in cleaned


def test_client_manager_lifecycle():
    mgr = ClientManager()
    assert mgr.codec == "bfp8"
    c = mgr.add(None, "Android", "192.168.1.5", "dev-1", None)
    assert c.name == "HP 1"
    assert mgr.count() == 1
    assert mgr.set_control(c.id, volume=75, muted=True)
    assert c.volume == 75 and c.muted is True
    assert mgr.kick(c.id)
    assert mgr.count() == 0
