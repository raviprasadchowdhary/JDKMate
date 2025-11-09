# Code Signing Guide

This document explains how to sign the JDK Installer EXE for production use.

## Why sign the installer?

Code signing provides several benefits:
1. Verifies the authenticity of the installer
2. Prevents tampering
3. Improves Windows SmartScreen reputation
4. Builds user trust

## Prerequisites

1. Code signing certificate from a trusted CA:
   - DigiCert
   - Sectigo
   - GlobalSign
   - etc.

2. Windows SDK (for SignTool)

## Local signing

1. Install certificate:
   ```powershell
   # Import certificate (requires private key)
   Import-PfxCertificate -FilePath your-cert.pfx -CertStoreLocation Cert:\CurrentUser\My
   ```

2. Sign EXE:
   ```powershell
   # Find your cert
   $cert = Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert

   # Sign using Windows SDK SignTool
   & "C:\Program Files (x86)\Windows Kits\10\bin\x64\signtool.exe" sign /v /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 /f $cert dist\jdk-installer.exe
   ```

## CI/CD signing

The project's GitHub Actions workflow is set up to automatically sign builds when the required secrets are available.

### Setup Required Secrets

Add these secrets in your GitHub repository settings (Settings -> Secrets and variables -> Actions):

1. `SIGNING_CERT_BASE64`: Your code signing certificate converted to base64
   ```powershell
   # Convert PFX to base64
   [Convert]::ToBase64String([IO.File]::ReadAllBytes("path\to\your\certificate.pfx"))
   ```

2. `SIGNING_CERT_PASSWORD`: The password for your code signing certificate

### How Signing Works in CI

1. The workflow detects if signing secrets are available
2. Certificate is securely decoded during build
3. EXE is signed using the Windows SDK SignTool
4. Signature is verified
5. Certificate is securely cleaned up

Configuration details in `.github/workflows/build.yml`:
```yaml
env:
  SIGNING_CERT_PATH: ${{ runner.temp }}\code-signing.pfx
  TIMESTAMP_SERVER: http://timestamp.digicert.com
  WINDOWS_SDK_PATH: 'C:\Program Files (x86)\Windows Kits\10\bin\x64\signtool.exe'
```

The workflow will:
1. Build EXE for multiple Python versions
2. Sign each EXE if certificate is available
3. Create GitHub release for tags
4. Upload signed artifacts to release
5. Clean up securely

## Verification

Check signature:
```powershell
# View signature details
Get-AuthenticodeSignature dist\jdk-installer.exe

# Verify using SignTool
& "C:\Program Files (x86)\Windows Kits\10\bin\x64\signtool.exe" verify /pa /v dist\jdk-installer.exe
```

## Best practices

1. Use SHA256 for signatures
2. Always timestamp signatures
3. Keep certificates secure
4. Document signature verification
5. Sign all release builds

## Troubleshooting

Common issues:
1. Certificate not found
   - Check store location
   - Verify import
2. SignTool not found
   - Install Windows SDK
   - Add to PATH
3. Timestamp fails
   - Check network
   - Try alternate server