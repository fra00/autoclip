"""GoPro MTP import backend.

GoPro cameras (HERO12 and newer) expose only the Windows WPD/MTP protocol,
not a drive letter. This module talks to the WPD API directly (via the
vendored mtp_access.py) to enumerate and download clips without the
unreliable Shell COM CopyHere API.
"""

from __future__ import annotations

import ctypes
import io
from pathlib import Path
from typing import Any, Callable, Optional

from .vendor import mtp_access


def mtp_available() -> bool:
    try:
        import comtypes  # noqa: F401
        return True
    except ImportError:
        return False


def find_gopro() -> Optional[Any]:
    """Return the first connected GoPro device, or None."""
    try:
        devices = mtp_access.get_portable_devices()
    except Exception:
        return None
    for dev in devices:
        name = (getattr(dev, "name", "") or "").lower()
        if "hero" in name or "gopro" in name:
            return dev
    return None


def close(dev) -> None:
    """Release a device.

    IMPORTANT: the vendored PortableDevice.close() calls
    comtypes.CoUninitialize(), which tears down COM for the whole thread
    but leaves the module-level DEVICE_MANAGER cached — the next scan
    would crash the process at the native level. We therefore never call
    it; we just drop the COM references and reset the manager so the
    next find_gopro() reconnects cleanly.
    """
    mtp_access.DEVICE_MANAGER = None
    try:
        import ctypes as _ctypes
        _ctypes.pythonapi.Py_DecRef  # noqa: B018 — no-op, keeps import honest
    except Exception:
        pass


def refresh(dev):
    """Reconnect a device whose MTP connection went stale.

    Windows can drop the WPD connection after long enumerations; this
    resets the cached manager and re-opens the camera. Returns the new
    device (or None).
    """
    close(dev)
    return find_gopro()


def _storage(dev) -> Any:
    """Return the first storage volume of a device."""
    for stor in dev.get_content():
        if stor.name:
            return stor
    return None


def list_videos(
    dev,
    progress_cb: Optional[Callable[[str, int], None]] = None,
    children_map: Optional[dict] = None,
) -> list[dict]:
    """Enumerate all MP4/MOV clips on the device's DCIM/GOPRO folders.

    progress_cb(folder_name, items_so_far) is called for every file read
    from the device (so the counter advances continuously during the
    slow enumeration). If children_map is given, it is filled with
    {UPPER_NAME: PortableDeviceContent} for every entry read (folders,
    videos and THM files) — the lookups stay valid as long as the same
    device connection is used, making later get_clip() calls instant
    instead of re-scanning the whole card (~55 s).

    Returns a list of dicts with keys: name, size, relpath, date, thm
    (relpath of the .THM first-frame JPEG, if any).
    """
    stor = _storage(dev)
    if stor is None:
        return []
    try:
        dcim = stor.get_path("DCIM")
    except Exception:
        return []
    if dcim is None:
        return []

    # First pass: read everything from the device in a single loop,
    # reporting progress on every entry (this is where all the time
    # goes, ~25ms per file on a GoPro).
    raw: dict[str, dict] = {}
    count = 0
    for folder in dcim.get_children():
        folder_name = folder.name or ""
        if "gopro" not in folder_name.lower():
            continue
        if children_map is not None:
            children_map[folder_name.upper()] = folder
        for f in folder.get_children():
            count += 1
            fname = f.name or ""
            lower = fname.lower()
            if children_map is not None:
                children_map[fname.upper()] = f
            if lower.endswith(".thm"):
                raw[fname.upper()] = {"kind": "thm", "relpath": f"DCIM/{folder_name}/{fname}"}
            elif lower.endswith((".mp4", ".mov")):
                day = f.date_modified.date().isoformat() if f.date_modified else ""
                raw[fname.upper()] = {
                    "kind": "vid",
                    "name": fname,
                    "size": f.size,
                    "relpath": f"DCIM/{folder_name}/{fname}",
                    "date": day,
                }
            if progress_cb:
                progress_cb(folder_name, count)

    # Second pass: instant — link each clip to its THM thumbnail.
    videos = []
    for key, entry in raw.items():
        if entry["kind"] != "vid":
            continue
        entry["thm"] = ""
        thm_key = key.rsplit(".", 1)[0] + ".THM"
        if thm_key in raw and raw[thm_key]["kind"] == "thm":
            entry["thm"] = raw[thm_key]["relpath"]
        videos.append(entry)
    return videos


def get_clip(dev, relpath: str, children_map: Optional[dict] = None):
    """Navigate to a clip by relative path and return its content object.

    If children_map (as filled by list_videos) is given and contains the
    file, the object is returned directly — no re-scan of the card
    (~55 s on a full GoPro). Otherwise it navigates the tree, using the
    WPD name filter first and the plain scan as fallback.
    """
    parts = relpath.replace("\\", "/").split("/")
    if children_map is not None:
        target = children_map.get(parts[-1].upper())
        if target is not None:
            return target
    stor = _storage(dev)
    if stor is None:
        raise RuntimeError("Nessuna memoria trovata sul dispositivo MTP")
    cur = stor
    for part in parts:
        parent = cur
        if cur is stor:
            cur = parent.get_path(part)
        else:
            cur = parent.get_child_fast(part)
            if cur is None:
                cur = parent.get_child(part)
        if cur is None:
            raise RuntimeError(f"Clip non trovato: {relpath}")
    return cur


def download_stream(
    content,
    dest: str | Path,
    progress_cb: Callable[[int, int], None],
    cancel_cb: Optional[Callable[[], bool]] = None,
    chunk_size: int = 1024 * 1024,
) -> None:
    """Download a clip via the WPD IStream API with progress + cancel.

    progress_cb(received_bytes, total_bytes) is called after each chunk.
    Raises RuntimeError if cancel_cb() returns True (partial file removed
    by the caller).
    """
    total = int(getattr(content, "size", 0) or 0)
    resources = content._content.Transfer()
    stgm_read = ctypes.c_uint(0)
    opt_size = ctypes.pointer(ctypes.c_ulong(0))
    _opt, q_stream = resources.GetStream(
        content._object_id,
        mtp_access.WPD_RESOURCE_DEFAULT,
        stgm_read,
        opt_size,
    )
    stream = q_stream.value
    done = 0
    with io.FileIO(str(dest), "w") as out:
        while True:
            if cancel_cb and cancel_cb():
                raise RuntimeError("annullato")
            buf, length = stream.RemoteRead(chunk_size)
            if length == 0:
                break
            out.write(bytearray(buf[:length]))
            done += length
            if progress_cb:
                progress_cb(done, total)
