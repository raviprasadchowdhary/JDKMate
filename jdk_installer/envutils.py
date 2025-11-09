"""Environment utilities: registry helpers, PATH normalization, JAVA_HOME set/restore.

This module focuses on machine-level environment modifications using the Windows registry.
All registry writes are defensive and preserve backups for rollback.
"""
from __future__ import annotations

import os
import logging
import winreg
from typing import List, Optional, Tuple
import json
from pathlib import Path
from datetime import datetime, timezone
import ctypes
import ctypes.wintypes

logger = logging.getLogger(__name__)


def _normalize_path(p: str) -> str:
    # Normalize and remove trailing slashes; comparisons are case-insensitive on Windows
    return os.path.normpath(p).rstrip("\\/")


def split_path_entries(path_value: str) -> List[str]:
    if not path_value:
        return []
    return [ _normalize_path(p) for p in path_value.split(os.pathsep) if p.strip() ]


def join_path_entries(entries: List[str]) -> str:
    return os.pathsep.join(entries)


def read_machine_env(name: str) -> Optional[str]:
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment", 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, name)
            return value
    except FileNotFoundError:
        return None


def write_machine_env(name: str, value: str) -> None:
    # Use REG_EXPAND_SZ to allow %SystemRoot% references
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment", 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, name, 0, winreg.REG_EXPAND_SZ, value)
    logger.info("Wrote machine env %s=%s", name, value)


def add_bin_to_path(bin_path: str, at_front: bool = True) -> Tuple[str, str]:
    """Add bin_path to machine Path if missing. Returns (old, new).

    This is idempotent and preserves order when possible.
    """
    old = read_machine_env("Path") or ""
    entries = split_path_entries(old)
    norm = _normalize_path(bin_path)
    # remove existing occurrences
    entries = [e for e in entries if e.lower() != norm.lower()]
    if at_front:
        entries.insert(0, norm)
    else:
        entries.append(norm)
    new = join_path_entries(entries)
    if new != old:
        write_machine_env("Path", new)
    return old, new


def set_java_home(path: str) -> Tuple[Optional[str], str]:
    old = read_machine_env("JAVA_HOME")
    write_machine_env("JAVA_HOME", path)
    return old, path


def find_uninstall_info_by_display_name(substring: str) -> Optional[dict]:
    """Scan Uninstall registry key for products whose display name contains substring.

    Returns a dict with keys like UninstallString, QuietUninstallString, DisplayVersion, etc.
    """
    uninstall_paths = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    for hive, base in uninstall_paths:
        try:
            with winreg.OpenKey(hive, base) as key:
                for i in range(0, winreg.QueryInfoKey(key)[0]):
                    subkey_name = winreg.EnumKey(key, i)
                    try:
                        with winreg.OpenKey(key, subkey_name) as sk:
                            try:
                                disp, _ = winreg.QueryValueEx(sk, "DisplayName")
                            except FileNotFoundError:
                                continue
                            if substring.lower() in disp.lower():
                                info = {}
                                # collect a few useful values
                                for v in ("UninstallString", "QuietUninstallString", "DisplayVersion", "Publisher"):
                                    try:
                                        info[v] = winreg.QueryValueEx(sk, v)[0]
                                    except FileNotFoundError:
                                        info[v] = None
                                info["RegistryKey"] = f"{base}\\{subkey_name}"
                                return info
                    except OSError:
                        continue
        except FileNotFoundError:
            continue
    return None


def backup_machine_env(profile_path: Optional[str] = None) -> str:
    """Save current machine Path and JAVA_HOME to a JSON profile and return path."""
    path = Path(profile_path) if profile_path else Path(Path.home()) / "AppData" / "Local" / "jdk-installer" / "profile.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        # Use timezone-aware UTC timestamp to avoid deprecation of utcnow()
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "Path": read_machine_env("Path"),
        "JAVA_HOME": read_machine_env("JAVA_HOME"),
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    logger.info("Backed up machine env to %s", path)
    return str(path)


def restore_machine_env(profile_path: str) -> bool:
    """Restore machine Path and JAVA_HOME from a JSON profile created by backup_machine_env."""
    p = Path(profile_path)
    if not p.exists():
        logger.error("Profile %s does not exist", p)
        return False
    try:
        with open(p, "r", encoding="utf-8") as f:
            data = json.load(f)
        if "Path" in data and data["Path"] is not None:
            write_machine_env("Path", data["Path"])
        if "JAVA_HOME" in data and data["JAVA_HOME"] is not None:
            write_machine_env("JAVA_HOME", data["JAVA_HOME"])
        logger.info("Restored machine env from %s", p)
        return True
    except Exception:
        logger.exception("Failed to restore profile %s", p)
        return False


def broadcast_env_change(timeout: int = 5000) -> bool:
    """Broadcast WM_SETTINGCHANGE so other applications pick up machine environment changes.

    Returns True on success, False on failure or when unsupported.
    """
    try:
        HWND_BROADCAST = 0xFFFF
        WM_SETTINGCHANGE = 0x001A
        SMTO_ABORTIFHUNG = 0x0002
        user32 = ctypes.windll.user32
        result = ctypes.wintypes.DWORD()
        # Use wide char version; lParam expects LPWSTR pointing to 'Environment'
        SendMessageTimeoutW = user32.SendMessageTimeoutW
        SendMessageTimeoutW.argtypes = [
            ctypes.wintypes.HWND,
            ctypes.wintypes.UINT,
            ctypes.wintypes.WPARAM,
            ctypes.wintypes.LPARAM,
            ctypes.wintypes.UINT,
            ctypes.wintypes.UINT,
            ctypes.POINTER(ctypes.wintypes.DWORD),
        ]
        SendMessageTimeoutW.restype = ctypes.wintypes.LPARAM

        # Create a wide-char pointer for the string and pass it directly; avoid
        # ctypes.cast() which can raise when casting array types to integer
        # pointer types under different Python/Windows builds (seen in tests).
        lparam = ctypes.c_wchar_p("Environment")
        res = SendMessageTimeoutW(
            HWND_BROADCAST,
            WM_SETTINGCHANGE,
            0,
            lparam,
            SMTO_ABORTIFHUNG,
            timeout,
            ctypes.byref(result),
        )
        logger.info("Broadcast WM_SETTINGCHANGE result=%s", res)
        return bool(res)
    except Exception:
        logger.exception("Failed to broadcast environment change")
        return False


__all__ = [
    "split_path_entries",
    "join_path_entries",
    "read_machine_env",
    "write_machine_env",
    "add_bin_to_path",
    "set_java_home",
    "find_uninstall_info_by_display_name",
]
