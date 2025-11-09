"""A small wrapper around winget detection and invocation.

This module isolates winget interactions for easier testing.
"""
from __future__ import annotations

import logging
import shutil
import subprocess
from typing import Tuple

logger = logging.getLogger(__name__)


def has_winget() -> bool:
    return shutil.which("winget") is not None


def winget_version() -> Tuple[bool, str]:
    if not has_winget():
        return False, ""
    try:
        r = subprocess.run(["winget", "--version"], capture_output=True, text=True, timeout=10)
        if r.returncode == 0:
            return True, r.stdout.strip()
        return True, r.stderr.strip() or r.stdout.strip()
    except Exception as exc:  # pragma: no cover - simple wrapper
        logger.debug("winget version check failed: %s", exc)
        return False, ""


def install_with_winget(package_id: str, silent: bool = True, timeout: int = 300) -> subprocess.CompletedProcess:
    cmd = ["winget", "install", "--id", package_id, "-e"]
    if silent:
        cmd += ["--silent"]
    logger.info("Running winget install: %s", " ".join(cmd))
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


__all__ = ["has_winget", "winget_version", "install_with_winget"]
