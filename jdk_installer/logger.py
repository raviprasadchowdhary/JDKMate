"""Logging configuration helpers.

Creates a RotatingFileHandler and configures console logging. Keeps logs under `%LOCALAPPDATA%\\jdk-installer` by default.
"""
from __future__ import annotations

import logging
import logging.handlers
from pathlib import Path
from typing import Optional


def configure_logging(log_file: Path | str | None = None, debug: bool = False) -> None:
    level = logging.DEBUG if debug else logging.INFO
    logger = logging.getLogger()
    logger.setLevel(level)

    fmt = logging.Formatter("%(asctime)s %(levelname)-5s %(name)s: %(message)s")

    # Console handler
    ch = logging.StreamHandler()
    ch.setLevel(level)
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    if log_file:
        path = Path(log_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.handlers.RotatingFileHandler(str(path), maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8")
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(fmt)
        logger.addHandler(fh)


__all__ = ["configure_logging"]
