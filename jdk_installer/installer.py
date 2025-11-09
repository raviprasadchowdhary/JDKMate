"""Entry point for the JDK installer tool.

Usage: python installer.py [flags]
Or: python -m jdk_installer
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# When this module is executed as a script (pytest runs it via subprocess),
# the package import machinery may not find the `jdk_installer` package if
# the parent directory isn't on sys.path. Ensure the repository root is
# available so imports like `from jdk_installer.logger import ...` work
# when executing `python jdk_installer/installer.py` directly.
if __name__ == "__main__":
    repo_root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(repo_root))

from jdk_installer.logger import configure_logging
from jdk_installer.installer_core import Installer


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="jdk-installer")
    p.add_argument("--jdk-version", type=str, choices=["21", "25"], help="JDK LTS version to install (defaults to latest LTS)")
    p.add_argument("--arch", choices=["x64", "arm64"], help="Target architecture. Auto-detected if omitted.")
    p.add_argument("--version", action="store_true", help="Print installer version and exit")
    p.add_argument("--dry-run", action="store_true", help="Print actions without making changes")
    p.add_argument("--force", action="store_true", help="Force destructive actions without prompts")
    p.add_argument("--non-interactive", action="store_true", help="Run without interactive prompts (CI)")
    p.add_argument("--insecure", action="store_true", help="Skip checksum verification (not recommended)")
    p.add_argument("--log-file", type=Path, default=None, help="Path to write log file")
    p.add_argument("--yes", action="store_true", help="Auto-confirm prompts")
    p.add_argument("--debug", action="store_true", help="Verbose logging")
    p.add_argument("--profile", type=Path, help="Path to a JSON profile to persist choices")
    p.add_argument("--rollback", action="store_true", help="Restore machine env from profile and attempt uninstall/recovery")
    p.add_argument("--rollback-only", action="store_true", help="Restore machine env from profile only (do not uninstall)")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    log_file = args.log_file
    # support a quick version print and exit before configuring logging
    if getattr(args, "version", False):
        try:
            from jdk_installer import __version__

            print(__version__)
            return 0
        except Exception:
            print("unknown")
            return 0
    if log_file is None:
        # default local appdata
        from os import getenv
        local = getenv("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
        log_file = Path(local) / "jdk-installer" / "install.log"

    configure_logging(log_file=log_file, debug=args.debug)

    installer = Installer(
        jdk_version=args.jdk_version,
        arch=args.arch,
        dry_run=args.dry_run,
        force=args.force,
        non_interactive=args.non_interactive,
        insecure=args.insecure,
        yes=args.yes,
        profile_path=args.profile,
    )

    try:
        if args.rollback_only:
            logger = __import__("logging").getLogger(__name__)
            logger.info("Rollback-only requested via CLI (no uninstall)")
            installer.rollback(str(args.profile) if args.profile else None, uninstall=False)
            return 0
        if args.rollback:
            # perform rollback using profile path provided or default inside installer
            logger = __import__("logging").getLogger(__name__)
            logger.info("Rollback requested via CLI")
            installer.rollback(str(args.profile) if args.profile else None)
            return 0
        success = installer.run()
        return 0 if success else 2
    except SystemExit:
        raise
    except Exception as exc:  # pragma: no cover - high level guard
        import logging

        logging.exception("Unhandled exception in installer: %s", exc)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
