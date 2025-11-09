# Changelog

All notable changes to this project are documented in this file.

## 0.1.0 - 2025-11-09

Initial public alpha release. Major features:

- Core installer (`installer_core.py`) that orchestrates installation via `winget` or MSI fallback.
- CLI entrypoint (`installer.py`) with flags: `--jdk-version`, `--arch`, `--dry-run`, `--force`, `--non-interactive`, `--insecure`, `--log-file`, `--yes`, `--debug`, `--profile`, `--rollback`, `--rollback-only`, `--version`.
- MSI handling (`msi.py`) with GitHub Releases lookup, download, SHA256 verification against checksum assets, retry/backoff, and msiexec wrappers.
- Environment utilities (`envutils.py`) to read/write machine env via registry, normalize PATH entries, set `JAVA_HOME`, backup/restore profiles, and broadcast environment changes (WM_SETTINGCHANGE).
- Winget wrapper (`winget.py`) to detect and run `winget` installs.
- Validation (`validator.py`) to run `java -version`/`javac -version`, compile and run a Hello.java test program, and attempt self-heal by adjusting PATH order.
- Logging (`logger.py`) with rotating file handler and debug mode support.
- PowerShell bootstrap (`install.ps1`) to allow installation on machines without Python.
- Packaging automation: GitHub Actions workflow to build a PyInstaller single-file EXE for Windows x64 and helper `build.ps1` for local builds.
- Robust rollback: backup/restore machine env, ProductCode enumeration via Windows MSI APIs, and uninstall via ProductCode when available.
- Tests: multiple unit tests that mock system interactions so running `pytest` is safe (see `requirements-dev.txt`).
- Troubleshooting docs and `show_log.ps1` helper.

For details, see the README and individual module docstrings.
