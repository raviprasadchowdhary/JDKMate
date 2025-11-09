"""MSI download, checksum verification, and msiexec wrapper.

This module uses the GitHub Releases API to locate Adoptium/Temurin MSI assets and
downloads them. It verifies SHA256 when available and installs via msiexec.

Note: network interactions are logged and defensive.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import subprocess
import tempfile
import time
from typing import Optional, Tuple
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
import ctypes
import ctypes.wintypes


class MSIError(Exception):
    """Generic MSI-related error"""


class DownloadError(MSIError):
    pass


class ChecksumError(MSIError):
    pass


logger = logging.getLogger(__name__)


GITHUB_API = "https://api.github.com/repos/adoptium/temurin{major}-binaries/releases"


def _fetch_json(url: str, timeout: int = 15, retries: int = 3, backoff: float = 1.0) -> dict:
    req = Request(url, headers={"User-Agent": "jdk-installer/1.0"})
    attempt = 0
    while True:
        attempt += 1
        try:
            with urlopen(req, timeout=timeout) as resp:
                # Check rate-limit headers if present
                try:
                    remaining = resp.getheader("X-RateLimit-Remaining")
                    reset = resp.getheader("X-RateLimit-Reset")
                    if remaining is not None and int(remaining) == 0:
                        logger.warning("GitHub API rate limit reached; reset at %s", reset)
                except Exception:
                    pass
                text = resp.read().decode("utf-8")
                return json.loads(text)
        except HTTPError as he:
            # If rate-limited, surface a clearer error
            if he.code == 403:
                hdr = he.headers.get("X-RateLimit-Remaining")
                if hdr == "0":
                    raise DownloadError("GitHub API rate limit exceeded")
            if attempt >= retries:
                logger.exception("HTTPError fetching %s", url)
                raise
            time.sleep(backoff * attempt)
        except URLError as ue:
            if attempt >= retries:
                logger.exception("URLError fetching %s", url)
                raise
            time.sleep(backoff * attempt)


def find_msi_asset_for_version(jdk_major: int, version_hint: Optional[str], arch: str) -> Optional[Tuple[dict, Optional[dict]]]:
    """Locate an MSI asset and optional checksum asset in Adoptium Temurin releases for given major and arch.

    Returns a tuple (msi_asset, checksum_asset_or_none).
    """
    url = GITHUB_API.format(major=f"-{jdk_major}" if jdk_major else "")
    try:
        releases = _fetch_json(url)
    except Exception:
        logger.exception("Failed to fetch release metadata from GitHub API %s", url)
        return None

    for rel in releases:
        tag = rel.get("tag_name", "")
        if version_hint and version_hint not in tag:
            continue
        msi_asset = None
        checksum_asset = None
        for a in rel.get("assets", []):
            name = a.get("name", "")
            if not name:
                continue
            low = name.lower()
            if low.endswith(".msi") and arch in low:
                msi_asset = a
            if "sha256" in low or low.endswith('.sha256') or low.endswith('.sha256.txt'):
                checksum_asset = a
        if msi_asset:
            return msi_asset, checksum_asset
    return None


def download_file(url: str, dest: str, timeout: int = 60, retries: int = 3, backoff: float = 1.0) -> None:
    logger.info("Downloading %s -> %s", url, dest)
    req = Request(url, headers={"User-Agent": "jdk-installer/1.0"})
    attempt = 0
    while True:
        attempt += 1
        try:
            with urlopen(req, timeout=timeout) as resp, open(dest, "wb") as out:
                out.write(resp.read())
                return
        except Exception as exc:
            logger.warning("Download attempt %d failed: %s", attempt, exc)
            if attempt >= retries:
                logger.exception("Failed to download %s after %d attempts", url, attempt)
                raise DownloadError(exc)
            time.sleep(backoff * attempt)


def sha256_of_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def install_msi(msi_path: str, timeout: int = 600, retries: int = 2, backoff: float = 2.0) -> Tuple[int, str, str]:
    cmd = ["msiexec", "/i", msi_path, "/qn", "/norestart"]
    logger.info("Running msiexec install: %s", " ".join(cmd))
    attempt = 0
    while True:
        attempt += 1
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
            if proc.returncode == 0:
                return proc.returncode, proc.stdout, proc.stderr
            logger.warning("msiexec returned rc=%s (attempt %d)", proc.returncode, attempt)
            if attempt >= retries:
                return proc.returncode, proc.stdout, proc.stderr
            time.sleep(backoff * attempt)
        except subprocess.TimeoutExpired:
            logger.error("msiexec timed out on attempt %d", attempt)
            if attempt >= retries:
                return -1, "", "timeout"
            time.sleep(backoff * attempt)


def find_or_download_msi(jdk_major: int, arch: str, version_hint: Optional[str], download_dir: Optional[str], insecure: bool) -> Optional[str]:
    found = find_msi_asset_for_version(jdk_major, version_hint, arch)
    if not found:
        logger.error("No MSI asset found for JDK %s arch %s", jdk_major, arch)
        return None
    msi_asset, checksum_asset = found
    url = msi_asset.get("browser_download_url")
    name = msi_asset.get("name")
    if not url or not name:
        logger.error("Asset missing download url or name")
        return None
    download_dir = download_dir or tempfile.gettempdir()
    dest = os.path.join(download_dir, name)
    if not os.path.exists(dest):
        download_file(url, dest)

    # If checksum asset is available, download and verify
    if checksum_asset and not insecure:
        chk_url = checksum_asset.get("browser_download_url")
        chk_name = checksum_asset.get("name") or (name + ".sha256")
        chk_dest = os.path.join(download_dir, chk_name)
        try:
            if not os.path.exists(chk_dest):
                download_file(chk_url, chk_dest)
            # parse checksum file: find a 64-char hex string that matches filename or first token
            txt = open(chk_dest, "r", encoding="utf-8", errors="ignore").read()
            import re

            m = re.search(r"([A-Fa-f0-9]{64})", txt)
            if not m:
                logger.error("Checksum file %s did not contain a SHA256", chk_dest)
                return None
            expected = m.group(1).lower()
            actual = sha256_of_file(dest).lower()
            if actual != expected:
                logger.error("Checksum mismatch for %s: expected %s got %s", dest, expected, actual)
                return None
            logger.info("Checksum verified for %s", dest)
        except Exception:
            logger.exception("Failed to verify checksum; aborting")
            return None
    else:
        if insecure:
            logger.warning("Insecure mode: skipping checksum verification for %s", dest)
        else:
            # No checksum asset available; compute and log local sha256 and abort to be conservative
            logger.warning("No checksum asset available for %s; refusing to continue unless --insecure is set", name)
            return None

    return dest


__all__ = [
    "find_msi_asset_for_version",
    "download_file",
    "sha256_of_file",
    "install_msi",
    "find_or_download_msi",
    "enumerate_installed_products",
    "find_installed_products_by_name",
    "uninstall_product_by_code",
]


def enumerate_installed_products() -> list:
    """Enumerate installed MSI products using MsiEnumProducts and MsiGetProductInfo.

    Returns a list of dicts: {ProductCode, ProductName, InstallLocation, Version, UninstallString}
    If not on Windows or MSI API unavailable, returns empty list.
    """
    products = []
    try:
        msi = ctypes.windll.msi
    except Exception:
        logger.debug("MSI APIs unavailable on this platform")
        return products

    # Buffer sizes
    GUID_BUF = ctypes.create_unicode_buffer(39)
    idx = 0
    MsiEnumProductsW = msi.MsiEnumProductsW
    MsiGetProductInfoW = msi.MsiGetProductInfoW
    while True:
        res = MsiEnumProductsW(idx, GUID_BUF)
        if res != 0:
            break
        prodcode = GUID_BUF.value
        # helper to get property
        def _get(prop: str) -> str | None:
            buf = ctypes.create_unicode_buffer(1024)
            size = ctypes.c_uint(ctypes.sizeof(buf))
            # Use ctypes.pointer so test mocks that write to size_ptr.contents work
            rc = MsiGetProductInfoW(prodcode, prop, buf, ctypes.pointer(size))
            if rc == 0:
                return buf.value
            return None

        info = {
            "ProductCode": prodcode,
            "ProductName": _get("ProductName"),
            "InstallLocation": _get("InstallLocation"),
            "Version": _get("VersionString"),
            "UninstallString": _get("UninstallString"),
        }
        products.append(info)
        idx += 1
    return products


def find_installed_products_by_name(substring: str) -> list:
    """Return installed MSI products whose ProductName contains substring (case-insensitive)."""
    out = []
    for p in enumerate_installed_products():
        name = (p.get("ProductName") or "").lower()
        if substring.lower() in name:
            out.append(p)
    return out


def uninstall_product_by_code(product_code: str, timeout: int = 600) -> Tuple[int, str, str]:
    """Uninstall an MSI product by ProductCode using msiexec /x {product_code} /qn.

    Returns (returncode, stdout, stderr).
    """
    if not product_code:
        raise ValueError("product_code is required")
    cmd = ["msiexec", "/x", product_code, "/qn", "/norestart"]
    logger.info("Running msiexec uninstall: %s", " ".join(cmd))
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired:
        logger.error("msiexec uninstall timed out")
        return -1, "", "timeout"
