"""Utilitas Core Audio Windows (tanpa dependensi eksternal): baca/ganti perangkat output default & cek volume."""
from __future__ import annotations

import atexit
import ctypes
from ctypes import POINTER, Structure, byref, c_float, c_int, c_uint, c_ulong, c_ushort, c_void_p, c_wchar_p
import sys
from dataclasses import dataclass

from .player import is_virtual, load_config, save_config


@dataclass
class RenderDevice:
    id: str
    name: str
    is_default: bool = False
    volume_pct: int | None = None
    muted: bool | None = None


if sys.platform == "win32":
    ole32 = ctypes.windll.ole32

    class GUID(Structure):
        _fields_ = [
            ("Data1", c_ulong),
            ("Data2", c_ushort),
            ("Data3", c_ushort),
            ("Data4", ctypes.c_ubyte * 8),
        ]

        @classmethod
        def from_string(cls, s: str) -> "GUID":
            import uuid
            u = uuid.UUID(s)
            b = u.bytes_le
            return cls.from_buffer_copy(b)

    class PROPERTYKEY(Structure):
        _fields_ = [("fmtid", GUID), ("pid", c_ulong)]

    class PROPVARIANT(Structure):
        _fields_ = [
            ("vt", c_ushort),
            ("wReserved1", c_ushort),
            ("wReserved2", c_ushort),
            ("wReserved3", c_ushort),
            ("pwszVal", c_void_p),
            ("pad", c_void_p),
        ]

    CLSID_MMDeviceEnumerator = GUID.from_string("BCDE0395-E52F-467C-8E3D-C4579291692E")
    IID_IMMDeviceEnumerator = GUID.from_string("A95664D2-9614-4F35-A746-DE8DB63617E6")
    IID_IAudioEndpointVolume = GUID.from_string("5CDF2C82-841E-4546-9722-0CF74078229A")
    CLSID_PolicyConfigClient = GUID.from_string("870AF99C-171D-4F9E-AF0D-E63DF40C2BC9")
    IID_IPolicyConfig = GUID.from_string("F8679F50-850A-41CF-9C72-430F290290C8")
    PKEY_Device_FriendlyName = PROPERTYKEY(GUID.from_string("A45C254E-DF1C-4EFD-8020-67D146A850E0"), 14)
    GUID_NULL = GUID()

    CLSCTX_ALL = 23
    COINIT_MULTITHREADED = 0
    ERENDER = 0
    DEVICE_STATE_ACTIVE = 1
    VT_LPWSTR = 31

    ole32.CoInitializeEx.argtypes = [c_void_p, c_ulong]
    ole32.CoInitializeEx.restype = c_int
    ole32.CoCreateInstance.argtypes = [POINTER(GUID), c_void_p, c_ulong, POINTER(GUID), POINTER(c_void_p)]
    ole32.CoCreateInstance.restype = c_int
    ole32.CoTaskMemFree.argtypes = [c_void_p]
    ole32.CoTaskMemFree.restype = None
    ole32.PropVariantClear.argtypes = [POINTER(PROPVARIANT)]
    ole32.PropVariantClear.restype = c_int

    def _vfunc(ptr: c_void_p, index: int, restype, *argtypes):
        vtbl = ctypes.cast(ptr, POINTER(POINTER(c_void_p))).contents
        proto = ctypes.WINFUNCTYPE(restype, c_void_p, *argtypes)
        return proto(vtbl[index])

    def _release(ptr: c_void_p | None) -> None:
        if ptr and ptr.value:
            try:
                _vfunc(ptr, 2, c_ulong)(ptr)
            except Exception:
                pass

    def _co_init() -> None:
        ole32.CoInitializeEx(None, COINIT_MULTITHREADED)

    def _get_device_id(dev: c_void_p) -> str:
        pid = c_wchar_p()
        hr = _vfunc(dev, 5, c_int, POINTER(c_wchar_p))(dev, byref(pid))
        if hr != 0 or not pid.value:
            return ""
        try:
            return str(pid.value)
        finally:
            ole32.CoTaskMemFree(ctypes.cast(pid, c_void_p))

    def _get_friendly_name(dev: c_void_p) -> str:
        store = c_void_p()
        hr = _vfunc(dev, 4, c_int, c_ulong, POINTER(c_void_p))(dev, 0, byref(store))
        if hr != 0 or not store.value:
            return ""
        try:
            pv = PROPVARIANT()
            key = PKEY_Device_FriendlyName
            hr = _vfunc(store, 5, c_int, POINTER(PROPERTYKEY), POINTER(PROPVARIANT))(store, byref(key), byref(pv))
            if hr != 0:
                return ""
            try:
                if pv.vt == VT_LPWSTR and pv.pwszVal:
                    return ctypes.wstring_at(pv.pwszVal)
                return ""
            finally:
                ole32.PropVariantClear(byref(pv))
        finally:
            _release(store)

    def _get_volume(dev: c_void_p) -> tuple[int | None, bool | None]:
        vol = c_void_p()
        iid = IID_IAudioEndpointVolume
        hr = _vfunc(dev, 3, c_int, POINTER(GUID), c_ulong, c_void_p, POINTER(c_void_p))(
            dev, byref(iid), CLSCTX_ALL, None, byref(vol)
        )
        if hr != 0 or not vol.value:
            return None, None
        try:
            scalar = c_float()
            muted = c_int()
            hr1 = _vfunc(vol, 9, c_int, POINTER(c_float))(vol, byref(scalar))
            hr2 = _vfunc(vol, 15, c_int, POINTER(c_int))(vol, byref(muted))
            pct = int(round(scalar.value * 100.0)) if hr1 == 0 else None
            is_muted = bool(muted.value) if hr2 == 0 else None
            return pct, is_muted
        finally:
            _release(vol)

    def _set_volume(dev: c_void_p, scalar: float, muted: bool = False) -> bool:
        vol = c_void_p()
        iid = IID_IAudioEndpointVolume
        hr = _vfunc(dev, 3, c_int, POINTER(GUID), c_ulong, c_void_p, POINTER(c_void_p))(
            dev, byref(iid), CLSCTX_ALL, None, byref(vol)
        )
        if hr != 0 or not vol.value:
            return False
        try:
            guid = GUID_NULL
            hr1 = _vfunc(vol, 14, c_int, c_int, POINTER(GUID))(vol, int(muted), byref(guid))
            hr2 = _vfunc(vol, 7, c_int, c_float, POINTER(GUID))(vol, float(max(0.0, min(1.0, scalar))), byref(guid))
            return hr1 == 0 and hr2 == 0
        finally:
            _release(vol)

    def list_render_devices() -> list[RenderDevice]:
        """Daftar perangkat output aktif Windows beserta status default & volumenya."""
        _co_init()
        enum_ptr = c_void_p()
        clsid, iid = CLSID_MMDeviceEnumerator, IID_IMMDeviceEnumerator
        if ole32.CoCreateInstance(byref(clsid), None, CLSCTX_ALL, byref(iid), byref(enum_ptr)) != 0:
            return []
        devices: list[RenderDevice] = []
        try:
            def_id = ""
            def_dev = c_void_p()
            if _vfunc(enum_ptr, 4, c_int, c_int, c_int, POINTER(c_void_p))(enum_ptr, ERENDER, 0, byref(def_dev)) == 0:
                try:
                    def_id = _get_device_id(def_dev)
                finally:
                    _release(def_dev)
            col = c_void_p()
            if _vfunc(enum_ptr, 3, c_int, c_int, c_ulong, POINTER(c_void_p))(
                enum_ptr, ERENDER, DEVICE_STATE_ACTIVE, byref(col)
            ) != 0:
                return []
            try:
                count = c_uint()
                if _vfunc(col, 3, c_int, POINTER(c_uint))(col, byref(count)) != 0:
                    return []
                for i in range(count.value):
                    dev = c_void_p()
                    if _vfunc(col, 4, c_int, c_uint, POINTER(c_void_p))(col, i, byref(dev)) != 0:
                        continue
                    try:
                        dev_id = _get_device_id(dev)
                        name = _get_friendly_name(dev)
                        pct, muted = _get_volume(dev)
                        devices.append(RenderDevice(dev_id, name, dev_id == def_id, pct, muted))
                    finally:
                        _release(dev)
            finally:
                _release(col)
        finally:
            _release(enum_ptr)
        return devices

    def set_default_render_device(device_id: str) -> bool:
        """Ganti perangkat output default Windows (Console, Multimedia, Communications)."""
        if not device_id:
            return False
        _co_init()
        policy = c_void_p()
        clsid, iid = CLSID_PolicyConfigClient, IID_IPolicyConfig
        if ole32.CoCreateInstance(byref(clsid), None, CLSCTX_ALL, byref(iid), byref(policy)) != 0:
            return False
        try:
            fn = _vfunc(policy, 13, c_int, c_wchar_p, c_int)
            ok = True
            for role in (0, 1, 2):
                if fn(policy, device_id, role) != 0:
                    ok = False
            return ok
        finally:
            _release(policy)

    def ensure_device_full_volume(device_id: str) -> bool:
        """Pastikan perangkat output tertentu tidak bisu dan volumenya 100% (untuk bus VB-Cable)."""
        if not device_id:
            return False
        _co_init()
        enum_ptr = c_void_p()
        clsid, iid = CLSID_MMDeviceEnumerator, IID_IMMDeviceEnumerator
        if ole32.CoCreateInstance(byref(clsid), None, CLSCTX_ALL, byref(iid), byref(enum_ptr)) != 0:
            return False
        try:
            dev = c_void_p()
            if _vfunc(enum_ptr, 5, c_int, c_wchar_p, POINTER(c_void_p))(enum_ptr, device_id, byref(dev)) != 0:
                return False
            try:
                return _set_volume(dev, 1.0, muted=False)
            finally:
                _release(dev)
        finally:
            _release(enum_ptr)
else:
    def list_render_devices() -> list[RenderDevice]:
        return []

    def set_default_render_device(device_id: str) -> bool:
        return False

    def ensure_device_full_volume(device_id: str) -> bool:
        return False


def pick_virtual_device(devices: list[RenderDevice]) -> RenderDevice | None:
    """Pilih perangkat output virtual terbaik (utamakan 'CABLE Input' stereo, hindari '16ch')."""
    virtuals = [d for d in devices if is_virtual(d.name)]
    if not virtuals:
        return None

    def score(d: RenderDevice) -> int:
        n = d.name.lower()
        s = 0
        if "cable input" in n:
            s += 10
        if "16ch" in n:
            s -= 5
        return s

    return max(virtuals, key=score)


class AutoAudioSwitch:
    """Otomatis mengalihkan output default Windows ke VB-Cable saat mulai, dan mengembalikannya saat keluar."""

    def __init__(self) -> None:
        self.original_id: str | None = None
        self.original_name: str | None = None
        self.virtual_name: str | None = None
        self.switched: bool = False
        self.notes: list[str] = []
        self._ctrl_handler = None

    def activate(self) -> list[str]:
        """Jika output default bukan virtual dan VB-Cable tersedia, alihkan otomatis."""
        if sys.platform != "win32":
            return []
        try:
            devices = list_render_devices()
        except Exception:
            return []
        if not devices:
            return []
        current = next((d for d in devices if d.is_default), None)
        if current is None:
            return []
        if is_virtual(current.name):
            # Sudah di perangkat virtual: pastikan bus virtual tidak pelan/bisu, dan beri tip jika speaker asli pelan
            if current.muted or (current.volume_pct is not None and current.volume_pct < 95):
                if ensure_device_full_volume(current.id):
                    self.notes.append(f"Volume '{current.name}' dinaikkan ke 100% agar sinyal audio tidak pelan.")
            self._check_physical_volume(devices)
            return self.notes

        virt = pick_virtual_device(devices)
        if virt is None:
            return []

        # Simpan speaker asli ke config agar plan_host() memilihnya sebagai speaker fisik
        cfg = load_config()
        if cfg.get("speaker") != current.name:
            save_config({**cfg, "speaker": current.name})

        if set_default_render_device(virt.id):
            self.original_id = current.id
            self.original_name = current.name
            self.virtual_name = virt.name
            self.switched = True
            ensure_device_full_volume(virt.id)
            atexit.register(self.restore)
            self._register_console_handler()
            self.notes.append(
                f"Auto-switch: output Windows dialihkan otomatis ke '{virt.name}' "
                f"(akan dikembalikan ke '{current.name}' saat SatuSuara ditutup)."
            )
            if current.muted or (current.volume_pct is not None and current.volume_pct < 80):
                st = "bisu" if current.muted else f"{current.volume_pct}%"
                self.notes.append(
                    f"Catatan   : volume Windows '{current.name}' saat ini {st}; naikkan di Windows Sound jika suara terasa pelan."
                )
        return self.notes

    def _check_physical_volume(self, devices: list[RenderDevice]) -> None:
        saved = load_config().get("speaker")
        phys = next((d for d in devices if not is_virtual(d.name) and (not saved or d.name == saved)), None)
        if phys is None:
            phys = next((d for d in devices if not is_virtual(d.name)), None)
        if phys is not None and (phys.muted or (phys.volume_pct is not None and phys.volume_pct < 80)):
            st = "bisu" if phys.muted else f"{phys.volume_pct}%"
            self.notes.append(
                f"Catatan   : volume Windows '{phys.name}' saat ini {st}; naikkan di Windows Sound jika suara PC terasa pelan."
            )

    def _register_console_handler(self) -> None:
        """Tangkap penutupan jendela konsol (tombol X / logoff) di Windows agar speaker asli selalu kembali."""
        if sys.platform != "win32" or self._ctrl_handler is not None:
            return
        try:
            handler_type = ctypes.WINFUNCTYPE(ctypes.c_int, c_ulong)

            def _on_ctrl(ctrl_type: int) -> int:
                # CTRL_C_EVENT=0, CTRL_BREAK_EVENT=1, CTRL_CLOSE_EVENT=2, CTRL_LOGOFF_EVENT=5, CTRL_SHUTDOWN_EVENT=6
                if ctrl_type in (2, 5, 6):
                    self.restore()
                return 0                    # teruskan ke handler bawaan agar proses tetap berhenti normal

            self._ctrl_handler = handler_type(_on_ctrl)
            ctypes.windll.kernel32.SetConsoleCtrlHandler(self._ctrl_handler, 1)
        except Exception:
            self._ctrl_handler = None

    def restore(self) -> bool:
        """Kembalikan output default Windows ke speaker asli (idempoten)."""
        if not self.switched or not self.original_id:
            return False
        orig_id, orig_name = self.original_id, self.original_name
        self.switched = False
        try:
            ok = set_default_render_device(orig_id)
            if ok:
                print(f"  Output Windows dikembalikan ke '{orig_name}'.", flush=True)
            return ok
        except Exception:
            return False
