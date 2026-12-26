"""Unit test untuk server/session.py dan logika AutoAudioSwitch di server/win_audio.py."""
from server.session import MAX_FAILS, Session
from server.win_audio import AutoAudioSwitch, RenderDevice, pick_virtual_device


def test_session_token_and_code_lockout():
    s = Session()
    assert len(s.code) == 4 and s.code.isdigit()
    assert s.valid_token(s.token)
    assert not s.valid_token("salah")
    assert not s.valid_token(None)

    wrong = "0000" if s.code != "0000" else "9999"
    for i in range(MAX_FAILS):
        status, left = s.try_code("192.168.1.10", wrong)
        assert status == "bad"
        assert left == MAX_FAILS - (i + 1)

    # Percobaan berikutnya terkunci untuk IP yang sama, tapi IP lain tetap bebas
    status, retry_after = s.try_code("192.168.1.10", s.code)
    assert status == "locked"
    assert retry_after >= 1

    ok_status, tok = s.try_code("192.168.1.11", s.code)
    assert ok_status == "ok"
    assert tok == s.token


def test_pick_virtual_device_prefers_stereo_cable():
    devs = [
        RenderDevice("id-spk", "Speakers (Realtek(R) Audio)", is_default=True, volume_pct=100, muted=False),
        RenderDevice("id-16", "CABLE In 16ch (VB-Audio Virtual Cable)", is_default=False, volume_pct=100, muted=False),
        RenderDevice("id-2", "CABLE Input (VB-Audio Virtual Cable)", is_default=False, volume_pct=100, muted=False),
    ]
    picked = pick_virtual_device(devs)
    assert picked is not None
    assert picked.id == "id-2"
    assert pick_virtual_device([devs[0]]) is None


def test_auto_audio_switch_activate_and_restore(monkeypatch):
    import server.win_audio as wa

    fake_devs = [
        RenderDevice("id-spk", "Speakers (Realtek(R) Audio)", is_default=True, volume_pct=60, muted=False),
        RenderDevice("id-cab", "CABLE Input (VB-Audio Virtual Cable)", is_default=False, volume_pct=50, muted=False),
    ]
    switched_to: list[str] = []
    full_vol: list[str] = []
    saved_cfg: list[dict] = []

    monkeypatch.setattr(wa.sys, "platform", "win32")
    monkeypatch.setattr(wa, "list_render_devices", lambda: fake_devs)
    monkeypatch.setattr(wa, "set_default_render_device", lambda dev_id: switched_to.append(dev_id) or True)
    monkeypatch.setattr(wa, "ensure_device_full_volume", lambda dev_id: full_vol.append(dev_id) or True)
    monkeypatch.setattr(wa, "load_config", lambda: {})
    monkeypatch.setattr(wa, "save_config", lambda cfg: saved_cfg.append(cfg))
    monkeypatch.setattr(wa.atexit, "register", lambda fn: None)
    monkeypatch.setattr(AutoAudioSwitch, "_register_console_handler", lambda self: None)

    sw = AutoAudioSwitch()
    notes = sw.activate()
    assert sw.switched is True
    assert switched_to == ["id-cab"]
    assert full_vol == ["id-cab"]
    assert saved_cfg and saved_cfg[-1]["speaker"] == "Speakers (Realtek(R) Audio)"
    assert any("Auto-switch" in line for line in notes)
    assert any("60%" in line for line in notes)

    # Restore harus mengembalikan ke speaker asli dan bersifat idempoten
    assert sw.restore() is True
    assert switched_to == ["id-cab", "id-spk"]
    assert sw.restore() is False
    assert switched_to == ["id-cab", "id-spk"]
