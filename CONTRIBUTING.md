# Contributing to JDK Installer

Thank you for your interest in contributing! This guide explains how to set up your development environment and submit changes.

## Development setup

1. Requirements
   - Python 3.11 or newer
   - Git
   - Windows 10/11 (for testing)
   - (Optional) PowerShell 7+ for bootstrap script testing

2. Clone and setup
   ```powershell
   git clone <your-fork-url>
   cd JDKMate
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements-dev.txt
   ```

3. Run tests
   ```powershell
   python -m pytest
   ```

## Making changes

1. Create a feature branch
   ```powershell
   git checkout -b feature/your-feature-name
   ```

2. Development workflow
   - Make focused, logical changes
   - Add tests for new functionality
   - Run tests locally before committing
   - Use descriptive commit messages

3. Code style
   - Follow PEP 8
   - Use type hints where helpful
   - Add docstrings to public functions
   - Keep functions focused and testable

## Testing

The project uses pytest for testing. Tests are in the `jdk_installer/tests/` directory.

Key test types:
- Unit tests: Mock system calls to test logic
- Integration tests: Test CLI in dry-run mode
- Validation tests: Test environment detection

Run specific test files:
```powershell
python -m pytest jdk_installer/tests/test_specific.py
```

Run with coverage:
```powershell
python -m pytest --cov=jdk_installer
```

## Building the installer

Build a local EXE:
```powershell
python -m pip install pyinstaller
pyinstaller --onefile --name jdk-installer jdk_installer/installer.py
```

The EXE will be in `dist/jdk-installer.exe`.

## Pull Request process

1. Update documentation
   - Add/update docstrings
   - Update README.md if needed
   - Document new features

2. Run checks
   - All tests pass
   - No linting errors
   - Documentation is current

3. Create PR
   - Use descriptive title
   - Link related issues
   - Describe changes clearly
   - Note any special review needs

4. Code review
   - Address review feedback
   - Keep changes focused
   - Rebase if needed

## Release process

Releases are automated via GitHub Actions:

1. Tag and push
   ```powershell
   git tag -a v1.2.3 -m "Release v1.2.3"
   git push origin v1.2.3
   ```

2. CI will:
   - Run all tests
   - Build EXEs for each Python version
   - Create GitHub Release
   - Upload assets

## Code signing

For production use, we recommend signing the EXE with a code signing certificate:

1. Purchase a code signing cert from a trusted CA
2. Set up signing in CI:
   - Store cert in GitHub Secrets
   - Add signing step after build
   - Sign using SignTool

Example signing step:
```powershell
# Local signing (requires Windows SDK)
$cert = Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert
Set-AuthenticodeSignature dist\jdk-installer.exe -Certificate $cert
```

## Getting help

- Open an issue for bugs
- Start a discussion for questions
- Join our community chat

## Security issues

Please report security issues according to our security policy in SECURITY.md.