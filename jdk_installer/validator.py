"""Validation and self-heal logic for installed JDK.

Performs java/javac checks and attempts safe automated fixes.
"""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

from .envutils import add_bin_to_path, set_java_home

logger = logging.getLogger(__name__)


HELLO_JAVA = """
public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello from installed JDK");
    }
}
"""


def java_exists_in_path(bin_dir: str) -> bool:
    java = Path(bin_dir) / "java.exe"
    javac = Path(bin_dir) / "javac.exe"
    return java.exists() and javac.exists()


def run_java_version(timeout: int = 10) -> Optional[str]:
    # Respect shutil.which in tests and in environments where java is not on PATH
    if shutil.which("java") is None:
        return None
    try:
        r = subprocess.run(["java", "-version"], capture_output=True, text=True, timeout=timeout)
        out = r.stderr.strip() or r.stdout.strip()
        return out
    except Exception:
        return None


def run_javac_version(timeout: int = 10) -> Optional[str]:
    if shutil.which("javac") is None:
        return None
    try:
        r = subprocess.run(["javac", "-version"], capture_output=True, text=True, timeout=timeout)
        out = r.stderr.strip() or r.stdout.strip()
        return out
    except Exception:
        return None


def compile_and_run_hello(bin_dir: str, timeout: int = 15) -> bool:
    tmp = Path(tempfile.mkdtemp(prefix="jdk_inst_"))
    try:
        src = tmp / "Hello.java"
        src.write_text(HELLO_JAVA)
        env = os.environ.copy()
        env["PATH"] = str(bin_dir) + os.pathsep + env.get("PATH", "")
        javac = shutil.which("javac", path=env["PATH"])
        java = shutil.which("java", path=env["PATH"])
        if not javac or not java:
            logger.warning("javac/java not found in PATH for test run")
            return False
        r = subprocess.run([javac, str(src)], capture_output=True, text=True, timeout=timeout, env=env)
        if r.returncode != 0:
            logger.error("javac failed: %s", r.stderr)
            return False
        r2 = subprocess.run([java, "Hello"], capture_output=True, text=True, timeout=timeout, cwd=str(tmp), env=env)
        if r2.returncode != 0:
            logger.error("java run failed: %s", r2.stderr)
            return False
        out = r2.stdout.strip()
        logger.info("Program output: %s", out)
        return "Hello from installed JDK" in out
    finally:
        try:
            for f in tmp.iterdir():
                f.unlink()
            tmp.rmdir()
        except Exception:
            pass


def validate_installation(bin_dir: str) -> bool:
    logger.info("Validating JDK bin at %s", bin_dir)
    if not java_exists_in_path(bin_dir):
        logger.error("java or javac missing in %s", bin_dir)
        return False
    jv = run_java_version()
    jcv = run_javac_version()
    logger.debug("java -version: %s", jv)
    logger.debug("javac -version: %s", jcv)
    ok = compile_and_run_hello(bin_dir)
    logger.info("Hello program run OK: %s", ok)
    return ok


def try_self_heal(bin_dir: str, max_retries: int = 3) -> bool:
    """Attempts safe automated fixes: ensure bin in PATH for session, and re-run validation."""
    for attempt in range(1, max_retries + 1):
        logger.info("Self-heal attempt %d/%d", attempt, max_retries)
        # Prepend bin_dir to current PATH for this process
        os.environ["PATH"] = str(bin_dir) + os.pathsep + os.environ.get("PATH", "")
        if validate_installation(bin_dir):
            logger.info("Self-heal succeeded on attempt %d", attempt)
            return True
    logger.error("Self-heal failed after %d attempts", max_retries)
    return False


__all__ = ["validate_installation", "try_self_heal", "run_java_version", "run_javac_version"]
