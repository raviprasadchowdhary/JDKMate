<#
Helper to open the installer log file in Notepad (or another editor) for quick inspection.
Usage: .\show_log.ps1 [-LogFile <path>]
#>
param(
    [string]$LogFile = "$env:LOCALAPPDATA\jdk-installer\install.log"
)

if (-not (Test-Path $LogFile)) {
    Write-Host "Log file not found: $LogFile"
    exit 1
}

Write-Host "Opening log: $LogFile"
Start-Process notepad.exe -ArgumentList $LogFile
