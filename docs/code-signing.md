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

1. Store certificate:
   ```yaml
   # GitHub Secrets
   SIGNING_CERT_BASE64: your-base64-encoded-pfx
   SIGNING_CERT_PASSWORD: your-pfx-password
   ```

2. Add to workflow:
   ```yaml
   - name: Decode certificate
     run: |
       $certBytes = [Convert]::FromBase64String($env:SIGNING_CERT_BASE64)
       $certPath = "certificate.pfx"
       [IO.File]::WriteAllBytes($certPath, $certBytes)
     env:
       SIGNING_CERT_BASE64: ${{ secrets.SIGNING_CERT_BASE64 }}

   - name: Sign EXE
     run: |
       & "C:\Program Files (x86)\Windows Kits\10\bin\x64\signtool.exe" sign `
         /f certificate.pfx `
         /p $env:SIGNING_CERT_PASSWORD `
         /tr http://timestamp.digicert.com `
         /td SHA256 `
         /fd SHA256 `
         /v `
         dist\jdk-installer.exe
     env:
       SIGNING_CERT_PASSWORD: ${{ secrets.SIGNING_CERT_PASSWORD }}
   ```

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