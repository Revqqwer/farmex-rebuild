"""90 saniyelik gozlem: KnightOnLine sureclerinin komut satiri + pencereler.

Cikti: her yeni KO pid icin komut satiri, ust surec, pencere listesi
(ozellikle ' Auto UPGRADE' basligi ve Tfrm* formlari).
"""
import ctypes
import subprocess as sp
import time
from ctypes import wintypes

u = ctypes.WinDLL("user32", use_last_error=True)
CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, ctypes.c_void_p)


def proc_info():
    ps = ("Get-CimInstance Win32_Process | "
          "Where-Object { $_.Name -match 'KnightOnLine|Loader|Farmex' } | "
          "ForEach-Object { "
          "'PID={0};PPID={1};NAME={2};CMD={3}' -f $_.ProcessId, "
          "$_.ParentProcessId, $_.Name, $_.CommandLine }")
    out = sp.run(["powershell.exe", "-NoProfile", "-Command", ps],
                 capture_output=True, text=True, errors="replace")
    rows = {}
    for line in (out.stdout or "").splitlines():
        line = line.strip()
        if not line.startswith("PID="):
            continue
        d = {}
        for part in line.split(";"):
            if "=" in part:
                k, v = part.split("=", 1)
                d[k.strip()] = v.strip()
        try:
            pid = int(d.get("PID", "0"))
        except ValueError:
            continue
        d["ProcessId"] = pid
        d["Name"] = d.get("NAME", "")
        d["CommandLine"] = d.get("CMD", "")
        d["ParentProcessId"] = d.get("PPID", "")
        rows[pid] = d
    return rows


def windows_for(pid):
    found = []

    def cb(hwnd, _l):
        wpid = wintypes.DWORD(0)
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(wpid))
        if wpid.value == pid:
            title = ctypes.create_unicode_buffer(512)
            u.GetWindowTextW(hwnd, title, 512)
            cls = ctypes.create_unicode_buffer(256)
            u.GetClassNameW(hwnd, cls, 256)
            found.append((cls.value, title.value))
        return True

    u.EnumWindows(CB(cb), None)
    return found


def tcp_for(pid):
    out = sp.run(["netstat", "-ano"], capture_output=True, text=True, errors="replace")
    rows = []
    for line in (out.stdout or "").splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[-1] == str(pid):
            rows.append(line.strip())
    return rows


seen = {}
deadline = time.time() + 240
last_status = ""
while time.time() < deadline:
    rows = proc_info()
    for pid, d in rows.items():
        name = d.get("Name", "")
        if name.lower().startswith("knightonline") and pid not in seen:
            seen[pid] = d
            print(f"[{time.strftime('%H:%M:%S')}] YENI KO pid={pid}", flush=True)
            print(f"    cmdline = {d.get('CommandLine')!r}", flush=True)
            print(f"    parent  = {d.get('ParentProcessId')}", flush=True)
            for cls, title in windows_for(pid):
                print(f"    win cls={cls!r} title={title!r}", flush=True)
        if name.lower().startswith("knightonline"):
            continue
    for pid in list(seen):
        if pid not in rows:
            print(f"[{time.strftime('%H:%M:%S')}] KO pid={pid} sonlandi", flush=True)
            seen.pop(pid, None)
    status = "|".join(f"{d.get('Name')}:{pid}" for pid, d in sorted(rows.items()))
    if status != last_status:
        print(f"[{time.strftime('%H:%M:%S')}] surecler: {status}", flush=True)
        last_status = status
    time.sleep(2)

print("\n=== ozet ===")
for pid, d in seen.items():
    print(f"pid={pid} cmdline={d.get('CommandLine')!r}")
    for cls, title in windows_for(pid):
        print(f"   win cls={cls!r} title={title!r}")
    for row in tcp_for(pid):
        print(f"   tcp {row}")

print("\n=== tum pencereler (Tfrm / UPGRADE) ===")
for pid, d in proc_info().items():
    for cls, title in windows_for(pid):
        if cls.startswith("Tfrm") or "UPGRADE" in title.upper() or "Loader" in title:
            print(f"  pid={pid} cls={cls!r} title={title!r}")
