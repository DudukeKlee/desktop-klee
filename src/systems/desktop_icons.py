"""Read desktop icon screen positions from the Explorer ListView (pure ctypes).

Desktop icons live in a SysListView32 owned by Explorer.exe. We allocate memory
inside Explorer with VirtualAllocEx, have the ListView write item text / item
position there, then ReadProcessMemory it back and map to screen coordinates.

Public API:
    locate(filename) -> (cx, cy) screen center of that icon, or None.

Caveats (told to the user up front): only finds icons actually shown on the
desktop; affected by view mode / auto-arrange / OneDrive redirect. Returns None
when an icon can't be matched, and the caller falls back gracefully.
"""
from __future__ import annotations
import ctypes
from ctypes import wintypes

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

LVM_GETITEMCOUNT = 0x1004
LVM_GETITEMTEXTW = 0x1073
LVM_GETITEMPOSITION = 0x1010
PROCESS_VM = 0x0008 | 0x0010 | 0x0020 | 0x0400
MEM_COMMIT_RESERVE = 0x1000 | 0x2000
MEM_RELEASE = 0x8000
PAGE_RW = 0x04
ICON_HALF = 24  # approx half an icon cell, to aim at its center


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class LVITEM(ctypes.Structure):
    _fields_ = [
        ("mask", wintypes.UINT), ("iItem", ctypes.c_int), ("iSubItem", ctypes.c_int),
        ("state", wintypes.UINT), ("stateMask", wintypes.UINT),
        ("pszText", ctypes.c_void_p), ("cchTextMax", ctypes.c_int),
        ("iImage", ctypes.c_int), ("lParam", wintypes.LPARAM),
        ("iIndent", ctypes.c_int), ("iGroupId", ctypes.c_int),
        ("cColumns", wintypes.UINT), ("puColumns", ctypes.c_void_p),
        ("piColFmt", ctypes.c_void_p), ("iGroup", ctypes.c_int),
    ]


def _find_listview():
    progman = user32.FindWindowW("Progman", None)
    defview = user32.FindWindowExW(progman, 0, "SHELLDLL_DefView", None)
    if defview:
        lv = user32.FindWindowExW(defview, 0, "SysListView32", None)
        if lv:
            return lv
    found = []
    WNDENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        dv = user32.FindWindowExW(hwnd, 0, "SHELLDLL_DefView", None)
        if dv:
            lv = user32.FindWindowExW(dv, 0, "SysListView32", None)
            if lv:
                found.append(lv)
        return True

    user32.EnumWindows(WNDENUM(cb), 0)
    return found[0] if found else 0


def all_icons() -> dict[str, tuple[int, int]]:
    """Return {icon_label: (screen_cx, screen_cy)} for every desktop icon.

    Note: labels are the *display* names without extension (e.g. "美食食物",
    not "美食食物.txt"), so callers should match on stem, not full filename.
    """
    lv = _find_listview()
    if not lv:
        return {}
    count = user32.SendMessageW(lv, LVM_GETITEMCOUNT, 0, 0)
    if count <= 0:
        return {}

    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(lv, ctypes.byref(pid))
    proc = kernel32.OpenProcess(PROCESS_VM, False, pid)
    if not proc:
        return {}

    remote = kernel32.VirtualAllocEx(proc, 0, 4096, MEM_COMMIT_RESERVE, PAGE_RW)
    result: dict[str, tuple[int, int]] = {}
    try:
        for i in range(min(count, 500)):
            item = LVITEM()
            item.mask = 0x0001  # LVIF_TEXT
            item.iItem = i
            item.cchTextMax = 260
            item.pszText = remote + ctypes.sizeof(LVITEM)
            kernel32.WriteProcessMemory(proc, remote, ctypes.byref(item),
                                        ctypes.sizeof(item), 0)
            user32.SendMessageW(lv, LVM_GETITEMTEXTW, i, remote)
            buf = (ctypes.c_wchar * 260)()
            kernel32.ReadProcessMemory(proc, remote + ctypes.sizeof(LVITEM),
                                       buf, 520, 0)
            name = buf.value
            if not name:
                continue
            pt = POINT()
            user32.SendMessageW(lv, LVM_GETITEMPOSITION, i, remote)
            kernel32.ReadProcessMemory(proc, remote, ctypes.byref(pt),
                                       ctypes.sizeof(pt), 0)
            cpt = wintypes.POINT(pt.x + ICON_HALF, pt.y + ICON_HALF)
            user32.ClientToScreen(lv, ctypes.byref(cpt))
            result[name] = (cpt.x, cpt.y)
    finally:
        kernel32.VirtualFreeEx(proc, remote, 0, MEM_RELEASE)
        kernel32.CloseHandle(proc)
    return result


def locate(filename: str) -> tuple[int, int] | None:
    """Screen center of the icon for `filename`. Matches on the name stem since
    Explorer hides known extensions. Returns None if not found on the desktop."""
    from pathlib import Path
    stem = Path(filename).stem
    icons = all_icons()
    if filename in icons:
        return icons[filename]
    if stem in icons:
        return icons[stem]
    # Loose match: an icon label that starts with the stem
    for label, pos in icons.items():
        if label == stem or label.startswith(stem):
            return pos
    return None
