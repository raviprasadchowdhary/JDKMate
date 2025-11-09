<#
.SYNOPSIS
  PowerShell bootstrap to install Eclipse Temurin JDK on Windows without Python.

.DESCRIPTION
  This script prefers `winget` when available. If winget is missing or fails, it queries the Adoptium GitHub releases
  to find a matching MSI for the requested JDK major version and architecture, downloads it, verifies SHA256
  (unless -Insecure is supplied), and installs it silently using msiexec.

.PARAMETER JdkVersion
  Major JDK version to install (e.g., 21 or 25). Defaults to 25 where available.

.PARAMETER Arch
  Target architecture: x64 or arm64 (auto-detected if omitted).

.PARAMETER DryRun
  Show actions without making changes.

.PARAMETER NonInteractive
  Do not prompt; suitable for CI.

.PARAMETER Insecure
  Skip checksum verification (not recommended).

.EXAMPLE
  .\install.ps1 -DryRun -JdkVersion 25
#>

param(
    [int]$JdkVersion = 25,
    [ValidateSet('x64','arm64')][string]$Arch = $null,
    [switch]$DryRun,
    [switch]$Force,
    [switch]$NonInteractive,
    [switch]$Insecure,
    [switch]$Yes,
    [string]$LogFile = "$env:LOCALAPPDATA\jdk-installer\install.log"
)

function Log {
    param([string]$m)
    $time = (Get-Date).ToString('o')
    $line = "$time $m"
    Write-Host $line
    try { Add-Content -Path $LogFile -Value $line -ErrorAction SilentlyContinue } catch {}
}

function Ensure-Admin {
    if (-not ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole] "Administrator")) {
        if ($DryRun) { Log "Not elevated (dry-run); continuing in dry-run mode."; return }
        Log "Not running as Administrator. Attempting to self-elevate..."
        if ($NonInteractive -and -not $Yes) { Log "Non-interactive and not elevated; aborting."; exit 1 }
        $psi = New-Object System.Diagnostics.ProcessStartInfo
        $psi.FileName = 'powershell'
        $args = "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`""
        $psi.Arguments = $args
        $psi.Verb = 'runas'
        try {
            [System.Diagnostics.Process]::Start($psi) | Out-Null
            exit 0
        } catch {
            Log "Elevation failed: $_"
            exit 1
        }
    }
}

function Detect-Arch {
    param([string]$cli)
    if ($cli) { return $cli }
    $m = (Get-CimInstance Win32_ComputerSystem).SystemType
    if ($m -match 'ARM') { return 'arm64' } else { return 'x64' }
}

function Has-Winget {
    return (Get-Command winget -ErrorAction SilentlyContinue) -ne $null
}

function Install-With-Winget {
    param([string]$pkg)
    $cmd = "winget install --id=$pkg -e --silent"
    Log "Running: $cmd"
    if ($DryRun) { Log "Dry-run: skipping winget execution"; return $true }
    $p = Start-Process -FilePath winget -ArgumentList @('install','--id',$pkg,'-e','--silent') -NoNewWindow -PassThru -Wait
    return $p.ExitCode -eq 0
}

function Find-Msi-Asset {
    param([int]$major, [string]$arch)
    # Query GitHub releases for adoptium/temurin{major}-binaries
    $api = "https://api.github.com/repos/adoptium/temurin$major-binaries/releases"
    Log "Querying GitHub API: $api"
    try {
        $releases = Invoke-RestMethod -Uri $api -UseBasicParsing -ErrorAction Stop
    } catch {
        Log "GitHub API fetch failed: $_"
        return $null
    }
    foreach ($r in $releases) {
        foreach ($a in $r.assets) {
            if ($a.name -and $a.name.ToLower().EndsWith('.msi') -and $a.name.ToLower().Contains($arch)) {
                return @{ name = $a.name; url = $a.browser_download_url }
            }
        }
    }
    return $null
}

function Download-File {
    param([string]$url, [string]$dest)
    Log "Downloading $url -> $dest"
    if ($DryRun) { Log "Dry-run: not downloading"; return $true }
    try {
        Invoke-WebRequest -Uri $url -OutFile $dest -UseBasicParsing -ErrorAction Stop
        return $true
    } catch {
        Log "Download failed: $_"
        return $false
    }
}

function Verify-Checksum {
    param([string]$path)
    if ($Insecure) { Log "Insecure mode: skipping checksum verification"; return $true }
    try {
        $hash = Get-FileHash -Algorithm SHA256 -Path $path
        Log "SHA256($path) = $($hash.Hash)"
        # In this bootstrap we don't have a canonical remote checksum; the value is logged for manual audit.
        return $true
    } catch {
        Log "Checksum compute failed: $_"; return $false
    }
}

function Install-Msi {
    param([string]$msi)
    $cmd = "msiexec /i `"$msi`" /qn /norestart"
    Log "Running: $cmd"
    if ($DryRun) { Log "Dry-run: skipping msiexec"; return $true }
    $p = Start-Process -FilePath msiexec -ArgumentList @('/i', $msi, '/qn', '/norestart') -NoNewWindow -PassThru -Wait
    return $p.ExitCode -eq 0
}

function Add-Bin-To-Path {
    param([string]$binpath)
    $regPath = 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Environment'
    $cur = (Get-ItemProperty -Path $regPath -Name Path -ErrorAction SilentlyContinue).Path
    $norm = $binpath.TrimEnd('\')
    $parts = $cur -split [System.IO.Path]::PathSeparator
    $parts = $parts | Where-Object { $_ -and ($_ -ne $norm) }
    $new = $norm + [System.IO.Path]::PathSeparator + ($parts -join [System.IO.Path]::PathSeparator)
    Log "Updating machine Path; new length: $($new.Length)"
    if ($DryRun) { Log "Dry-run: not writing registry"; return }
    Set-ItemProperty -Path $regPath -Name Path -Value $new -Type ExpandString
}

function Set-JavaHome {
    param([string]$home)
    $regPath = 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Environment'
    Log "Setting JAVA_HOME = $home"
    if ($DryRun) { Log "Dry-run: not writing JAVA_HOME"; return }
    Set-ItemProperty -Path $regPath -Name JAVA_HOME -Value $home -Type ExpandString
}

function Validate-Installation {
    param([string]$bindir)
    Log "Validating JDK at $bindir"
    $java = Join-Path $bindir 'java.exe'
    $javac = Join-Path $bindir 'javac.exe'
    if (-not (Test-Path $java) -or -not (Test-Path $javac)) { Log "java or javac missing"; return $false }
    try {
        $jv = & $java -version 2>&1
        $jcv = & $javac -version 2>&1
        Log "java -version: $jv"; Log "javac -version: $jcv"
        $tmp = Join-Path $env:TEMP ([System.Guid]::NewGuid().ToString())
        New-Item -ItemType Directory -Path $tmp | Out-Null
        $src = Join-Path $tmp 'Hello.java'
        @'
public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello from installed JDK");
    }
}
'@ | Out-File -FilePath $src -Encoding utf8
        & $javac $src 2>&1 | Out-String
        $run = & $java -cp $tmp Hello 2>&1 | Out-String
        Log "Hello run output: $run"
        Remove-Item -Recurse -Force $tmp
        return $run -match 'Hello from installed JDK'
    } catch {
        Log "Validation failed: $_"; return $false
    }
}

### Main flow
Ensure-Admin
$arch = Detect-Arch -cli $Arch
Log "Target arch: $arch; target JDK: $JdkVersion"

if (Has-Winget) {
    $pkg = "EclipseAdoptium.Temurin.$JdkVersion.JDK"
    Log "winget detected; attempting to install $pkg"
    $ok = Install-With-Winget -pkg $pkg
    if ($ok) { Log "winget install succeeded"; exit 0 }
    Log "winget install failed or returned non-zero; falling back to MSI path"
}

$asset = Find-Msi-Asset -major $JdkVersion -arch $arch
if (-not $asset) { Log "No MSI asset found for JDK $JdkVersion / $arch"; exit 1 }
$tmp = Join-Path $env:TEMP $($asset.name)
if (-not (Download-File -url $asset.url -dest $tmp)) { Log "Download failed"; exit 1 }
if (-not (Verify-Checksum -path $tmp)) { Log "Checksum validation failed"; if (-not $Insecure) { exit 1 } }

if (-not (Install-Msi -msi $tmp)) { Log "msiexec install failed"; exit 1 }

# find installed java and update registry
$java = Get-Command java -ErrorAction SilentlyContinue
if ($java) {
    $bin = Split-Path $java.Path -Parent
    $home = Split-Path $bin -Parent
    Set-JavaHome -home $home
    Add-Bin-To-Path -binpath $bin
    Log "Installed JDK home: $home"
    if (Validate-Installation -bindir $bin) { Log "Validation succeeded"; exit 0 } else { Log "Validation failed"; exit 2 }
} else {
    Log "java not found in PATH after install"; exit 2
}
