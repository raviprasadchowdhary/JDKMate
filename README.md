# JDK Installer (Windows-focused)

This repository contains a Python-based, idempotent, defensive installer for Eclipse Temurin (Adoptium) OpenJDK LTS releases on Windows. It also includes a PowerShell bootstrap so machines without Python can run the installer.

Summary
- Primary implementation: Python modules under `jdk_installer/` (uses only standard library where possible).
- Non-Python option: `install.ps1` PowerShell bootstrap that performs the common install paths (winget preferred, MSI fallback).
- Packaging option: instructions to build a single-file EXE via PyInstaller.

Running without Python
----------------------
If the target machine does not have Python installed, use one of these approaches:

1) PowerShell bootstrap (no Python required)

- Script: `install.ps1` (in repository root). It supports flags for dry-run, arch, jdk version, and insecure mode.
- Run from an elevated PowerShell prompt. The script will self-elevate if not run as Administrator.

Example (elevated PowerShell):

```powershell
# dry-run: will not perform destructive actions
.\n+\install.ps1 -DryRun -NonInteractive -JdkVersion 25 -Arch x64
```

2) Build a standalone EXE
Troubleshooting & logs
----------------------
If something goes wrong during installation, check the installer log first. Default log location:

	%LOCALAPPDATA%\jdk-installer\install.log

Tips:
- If `winget` fails, inspect the `winget` output in the log — network or repository issues are common causes.
- If MSI download fails, ensure the host can reach `api.github.com` and GitHub release assets; check for firewall or proxy blocks.
- If checksum verification fails, do not proceed unless you understand and accept the risk. Use `--insecure` only for trusted networks or testing.
- If the `java` command still points to an older JDK after install, ensure the system PATH does not contain other Java bin entries before the new JDK. The installer attempts to put the new JDK `bin` in front of PATH, but you may need to restart shells or Explorer.

How to collect useful logs for support:
1. Re-run the tool with debug logging enabled:

```powershell
python installer.py --debug --log-file "C:\temp\jdk-install.log" --dry-run
```

2. For PowerShell bootstrap, run `install.ps1` and inspect the log at `%LOCALAPPDATA%\jdk-installer\install.log` or the `-LogFile` you supplied.

3. If you need to share logs, remove any sensitive data (usernames, credentials) and then attach the log file when asking for help.


On a developer machine that has Python, you can build a single-file executable using PyInstaller. This produces a portable EXE that you can copy to target machines.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip pyinstaller
pyinstaller --onefile --name jdk-installer jdk_installer\installer.py
# dist\jdk-installer.exe will contain the program
```

Security & auditing
- `install.ps1` and the Python installer both attempt to verify MSI checksums using SHA256 when available. Do not use `--insecure` in production.
- Both approaches operate with machine-level changes; they must be run as Administrator.

If you want me to optimize the PowerShell bootstrap further (e.g., embed checksum sources, vendor selection, or GPO-friendly behavior), tell me which features to prioritize and I will implement them next.

Rollback usage
--------------
If you previously ran the installer, a profile with a backup of the machine `Path` and `JAVA_HOME` is saved (by default) at:

	%LOCALAPPDATA%\jdk-installer\profile.json

To restore the environment and attempt an uninstall/rollback using the Python CLI:

```powershell
python installer.py --rollback --profile "C:\Users\you\AppData\Local\jdk-installer\profile.json"
```

For the PowerShell bootstrap, the script writes logs and you can manually call the restore flow by using the saved profile JSON produced by the Python installer (or manually restore the Path/JAVA_HOME keys via regedit/powershell).

Packaging to a single EXE
------------------------
If you need to distribute this tool to machines without Python, the recommended approach is to build a single-file EXE using PyInstaller on a developer machine:

1. Build on Windows of the same architecture you target (x64 or arm64). Cross-building is not recommended.
2. Use a virtualenv and install PyInstaller only for packaging.

Example:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip pyinstaller
pyinstaller --onefile --name jdk-installer jdk_installer\installer.py
# The EXE will be in dist\jdk-installer.exe
```

Notes on packaging and distribution
- PyInstaller is the minimal third-party dependency required to produce a single EXE; it is not required to run the tool when Python is available.
- Building a portable EXE for ARM64 requires an ARM64 build machine or runner. GitHub Actions can build artifacts for both architectures if configured with the appropriate runners.
- When distributing an EXE, include or document the `install.ps1` fallback for environments that prefer PowerShell scripts.

Build automation & code signing
----------------
This repository includes a GitHub Actions workflow that builds a Windows x64 EXE using PyInstaller, signs it (when certificates are available), and:
- Uploads build artifacts for each Python version
- Creates GitHub releases for tagged commits
- Signs all release artifacts when code signing is configured

### Build workflow

The workflow (`.github/workflows/build.yml`):
1. Builds for Python 3.11, 3.12, and 3.13
2. Signs EXEs if signing certificate is available
3. Creates GitHub release for tags (e.g., `v1.0.0`)
4. Uploads signed artifacts to the release

### Code signing

To enable code signing in CI:

1. Add these secrets in GitHub (Settings -> Secrets and variables -> Actions):
   - `SIGNING_CERT_BASE64`: Base64-encoded code signing certificate
     ```powershell
     # Convert PFX to base64
     [Convert]::ToBase64String([IO.File]::ReadAllBytes("path\to\your\certificate.pfx"))
     ```
   - `SIGNING_CERT_PASSWORD`: Certificate password

2. Push a tag to create a signed release:
   ```powershell
   git tag v1.0.0
   git push origin v1.0.0
   ```

See [Code signing guide](docs/code-signing.md) for details on:
- Local signing process
- Certificate requirements
- Signature verification
- Best practices

### Local builds

Use `build.ps1` to build the EXE locally with PyInstaller.

ARM64 builds
------------
Building a Windows ARM64 EXE requires running PyInstaller on an ARM64 Windows host (or a self-hosted ARM64 runner). The CI workflow includes a template job for self-hosted ARM64 runners; enable it when you have an appropriate runner.
