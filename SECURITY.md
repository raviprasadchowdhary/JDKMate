# Security Policy

## Supported Versions

| Version | Supported          |
| ------- | ------------------ |
| 0.1.x   | :white_check_mark: |

## Reporting a Vulnerability

If you discover a security vulnerability in JDK Installer, please:

1. **DO NOT** open a public issue
2. Email security@your-domain.com or use GitHub's private vulnerability reporting feature
3. Include:
   - Description of the vulnerability
   - Steps to reproduce
   - Potential impact
   - Suggested fix (if any)

We will:
1. Acknowledge receipt within 24 hours
2. Provide an initial assessment within 72 hours
3. Work on a fix if confirmed
4. Release a security advisory when fixed

## Security considerations

JDK Installer requires administrative privileges and makes system-wide changes:

1. **MSI downloads**
   - Downloads are verified using SHA256 checksums
   - Checksums are fetched from GitHub releases
   - `--insecure` flag skips verification (not recommended)

2. **System changes**
   - Modifies machine-level PATH and JAVA_HOME
   - Creates backups before changes
   - Supports rollback via `--rollback`

3. **Best practices**
   - Run with minimal necessary privileges
   - Review changes in dry-run mode first
   - Keep backups of environment variables
   - Use signed releases when available

## Code signing

Official releases are signed. To verify:
1. Right-click the EXE
2. Select Properties
3. Check the Digital Signatures tab

## Build verification

To verify builds:
1. Compare checksums with published values
2. Build from source using instructions in CONTRIBUTING.md
3. Use only official releases for production

## Known limitations

1. **Elevation**
   - Requires administrator privileges
   - No non-privileged install mode

2. **Network**
   - Downloads from GitHub (api.github.com)
   - Proxy support via system settings

3. **Environment**
   - Windows 10/11 only
   - x64 and ARM64 builds available
   - Python 3.10+ required (if not using EXE)

## Third-party dependencies

Runtime:
- Python standard library only

Build-time:
- PyInstaller (for EXE packaging)
- pytest (for testing)

## Security-related configuration

1. **Checksum verification**
   - Default: enabled
   - Override: `--insecure` flag
   - Recommendation: always verify

2. **Network settings**
   - GitHub API rate limits apply
   - Proxy: uses system settings
   - TLS: system defaults

3. **Privileges**
   - Requires Administrator
   - UAC prompts if not elevated
   - No partial-privilege mode

## Audit logging

Installation logs are written to:
```
%LOCALAPPDATA%\jdk-installer\install.log
```

Debug logging:
```powershell
jdk-installer.exe --debug --log-file path\to\log.txt
```

## Common vulnerabilities considered

1. **TOCTOU**
   - File operations use atomic moves
   - Registry updates are transactional

2. **Path injection**
   - Paths are normalized
   - No relative paths in sensitive ops

3. **Network security**
   - TLS verification enabled
   - Checksums validated
   - Rate limit awareness

4. **Privilege escalation**
   - Early privilege checks
   - Clear error messages
   - No privilege persistence