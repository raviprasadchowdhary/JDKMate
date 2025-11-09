<#
Simple helper to build the single-file EXE locally using PyInstaller.
Requires Python and PyInstaller installed in the active environment.
#>
param(
    [string]$PythonExe = "python",
    [switch]$Clean
)

if ($Clean) {
    Remove-Item -Recurse -Force dist build *.spec -ErrorAction SilentlyContinue
}

& $PythonExe -m pip install --upgrade pip pyinstaller
& $PythonExe -m pyinstaller --onefile --name jdk-installer jdk_installer\installer.py
Write-Host "Build complete. EXE is in dist\jdk-installer.exe"
