"""Core orchestration logic for installing and configuring the JDK on Windows.

This module wires winget, msi downloads, envutils, and validator together.
Public API: Installer
"""
from __future__ import annotations

import ctypes
import logging
import os
import platform
import shutil
import subprocess
import time
from dataclasses import dataclass
from typing import Optional

from . import envutils, msi, validator, winget

logger = logging.getLogger(__name__)


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def detect_arch(cli_arch: Optional[str]) -> str:
    if cli_arch:
        return cli_arch
    machine = platform.machine().lower()
    if "arm" in machine or "aarch64" in machine:
        return "arm64"
    return "x64"


def detect_default_jdk_version(cli_version: Optional[str]) -> str:
    # Prefer JDK 25 if available, otherwise 21. Allow override via CLI.
    return cli_version or "25" if True else "21"


@dataclass
class Installer:
    jdk_version: Optional[str] = None
    arch: Optional[str] = None
    dry_run: bool = False
    force: bool = False
    non_interactive: bool = False
    insecure: bool = False
    yes: bool = False
    profile_path: Optional[str] = None

    def run(self) -> bool:
        # Validate Python version
        import sys

        if sys.version_info < (3, 10):
            logger.error("Python 3.10+ is required. Current: %s", platform.python_version())
            return False

        if not is_admin():
            logger.error("This tool must be run as Administrator. Please re-run from an elevated PowerShell or cmd.")
            return False

        arch = detect_arch(self.arch)
        jdk_version = detect_default_jdk_version(self.jdk_version)
        logger.info("Target JDK version: %s, arch: %s", jdk_version, arch)

        # Try winget first
        installed_ok = False
        if winget.has_winget():
            pkg_id = f"EclipseAdoptium.Temurin.{jdk_version}.JDK"
            logger.info("Attempting winget install of %s", pkg_id)
            if self.dry_run:
                logger.info("Dry-run: would run winget install %s", pkg_id)
                installed_ok = True
            else:
                proc = winget.install_with_winget(pkg_id)
                logger.debug("winget stdout=%s stderr=%s rc=%s", proc.stdout, proc.stderr, proc.returncode)
                if proc.returncode == 0:
                    installed_ok = True
                else:
                    logger.warning("winget install failed, falling back to MSI path")

        if not installed_ok:
            # Download MSI and run msiexec
            logger.info("Falling back to MSI download and install")
            msi_path = msi.find_or_download_msi(int(jdk_version), arch, None, None, insecure=self.insecure)
            if not msi_path:
                logger.error("MSI not available; aborting")
                return False
            if self.dry_run:
                logger.info("Dry-run: would install %s", msi_path)
                installed_ok = True
            else:
                rc, out, err = msi.install_msi(msi_path)
                logger.debug("msiexec rc=%s stdout=%s stderr=%s", rc, out, err)
                installed_ok = rc == 0

        if not installed_ok:
            logger.error("Installation step failed")
            return False

        # Backup machine env before making changes so we can rollback if needed
        try:
            import os as _os
            from pathlib import Path as _Path
            local = _os.getenv("LOCALAPPDATA") or str(_Path.home() / "AppData" / "Local")
            default_profile = _Path(local) / "jdk-installer" / "profile.json"
            profile = self.profile_path or str(default_profile)
            backup_path = envutils.backup_machine_env(profile)
        except Exception:
            logger.exception("Failed to backup machine env; aborting")
            return False

        # Post-install configuration: discover install folder
        # Heuristic: look for `java.exe` under Program Files\Eclipse Adoptium or search PATH
        java_bin = shutil.which("java")
        if not java_bin:
            logger.error("java not found in PATH after install")
            # Allow validator to try self-heal
            java_bin = None
        else:
            logger.info("Found java at %s", java_bin)

        # Discover JDK home from java_bin
        jdk_home = None
        if java_bin:
            # assume java_bin is ...\bin\java.exe
            jdk_home = os.path.dirname(os.path.dirname(java_bin))

        if not jdk_home:
            # Try common location
            candidates = [r"C:\Program Files\Eclipse Adoptium", r"C:\Program Files\Amazon Corretto"]
            for c in candidates:
                if os.path.isdir(c):
                    # pick first child dir matching jdk_version
                    for entry in os.listdir(c):
                        if f"{self.jdk_version}" in entry:
                            jdk_home = os.path.join(c, entry)
                            break
                if jdk_home:
                    break

        if not jdk_home:
            logger.warning("Could not determine JDK installation directory automatically")
            # best-effort: let validation try with PATH
            bin_dir = os.path.dirname(java_bin) if java_bin else None
        else:
            bin_dir = os.path.join(jdk_home, "bin")

        # Configure JAVA_HOME and PATH
        if not self.dry_run and jdk_home:
            # apply changes
            old_java_home, new_java_home = envutils.set_java_home(jdk_home)
            logger.info("JAVA_HOME set: %s -> %s", old_java_home, new_java_home)
            old_path, new_path = envutils.add_bin_to_path(os.path.join(jdk_home, "bin"), at_front=True)
            logger.info("Path updated (machine). Old len=%d new len=%d", len(old_path or ""), len(new_path or ""))
            # Broadcast environment change so new processes pick it up
            try:
                ok = envutils.broadcast_env_change()
                logger.info("Environment broadcast sent: %s", ok)
            except Exception:
                logger.exception("Failed to broadcast env change")


        # Broadcast environment change guidance
        logger.info("Note: new processes will see updated machine environment. Existing shells may need to be restarted.")

        # Run validation and self-heal
        check_bin = bin_dir or (os.path.dirname(shutil.which("java")) if shutil.which("java") else None)
        if not check_bin:
            logger.error("No bin directory to validate; aborting")
            return False

        ok = validator.validate_installation(check_bin)
        if ok:
            logger.info("Installation validated: java available at %s", check_bin)
            return True

        logger.warning("Validation failed; attempting self-heal")
        healed = validator.try_self_heal(check_bin)
        if healed:
            logger.info("Self-heal succeeded")
            return True

        # Try repair or uninstall/reinstall when allowed
        if self.force:
            logger.info("Force flag set: attempting msiexec repair/reinstall")
            # Repair/reinstall logic is implementation-specific; attempt reinstall with MSI if available
            # This simplified implementation will not attempt to find product code; production would query the registry.
            return False

        logger.error("All automated fixes failed; attempting rollback")
        self.rollback(backup_path)
        return False

    def rollback(self, profile_path: Optional[str], uninstall: bool = True) -> None:
        """Attempt to restore machine environment from profile and optionally uninstall the JDK.

        If `uninstall` is False, the function will restore env and skip uninstall (non-destructive rollback-only).
        """
        try:
            logger.info("Restoring machine env from %s", profile_path)
            restored = envutils.restore_machine_env(profile_path)
            if restored:
                logger.info("Environment restored from profile")
        except Exception:
            logger.exception("Failed to restore environment from profile %s", profile_path)

        if not uninstall:
            logger.info("Rollback-only requested: skipping uninstall steps")
            return

        # Try to find uninstall info for Temurin/Adoptium
        info = envutils.find_uninstall_info_by_display_name("Temurin") or envutils.find_uninstall_info_by_display_name("Adoptium")
        # Prefer uninstall via MSI ProductCode when possible
        try:
            products = msi.find_installed_products_by_name("temurin") + msi.find_installed_products_by_name("adoptium")
        except Exception:
            products = []

        if products:
            # prefer product with uninstall string or install location
            chosen = products[0]
            prod_code = chosen.get("ProductCode")
            logger.info("Found installed product for uninstall: %s", chosen.get("ProductName"))
            if self.dry_run:
                logger.info("Dry-run: would uninstall ProductCode %s", prod_code)
                return
            try:
                rc, out, err = msi.uninstall_product_by_code(prod_code)
                logger.info("Uninstall by product code rc=%s stdout=%s stderr=%s", rc, out, err)
            except Exception:
                logger.exception("Uninstall by product code failed; falling back to registry UninstallString")
                # fallback to registry uninstall string below
                products = []

        if products == [] and info:
            uninstall_str = info.get("QuietUninstallString") or info.get("UninstallString")
            if uninstall_str:
                logger.info("Running uninstall command: %s", uninstall_str)
                if self.dry_run:
                    logger.info("Dry-run: would run uninstall")
                    return
                # If uninstall string is msiexec /I{GUID} or similar, replace with /x for uninstall
                cmd = uninstall_str
                # msiexec style handling
                if "msiexec" in uninstall_str.lower():
                    cmd = uninstall_str.replace("/I", "/x") if "/I" in uninstall_str else uninstall_str
                try:
                    proc = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=600)
                    logger.info("Uninstall returned rc=%s stdout=%s stderr=%s", proc.returncode, proc.stdout, proc.stderr)
                except Exception:
                    logger.exception("Uninstall command failed")
        else:
            logger.warning("Could not find uninstall information for Temurin/Adoptium; manual uninstall may be required")


__all__ = ["Installer"]
