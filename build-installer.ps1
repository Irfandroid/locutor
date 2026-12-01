# Build the exe folder, then the per-user installer.
# Requires Inno Setup 6/7 (ISCC.exe). Pass -Iscc "C:\path\ISCC.exe" if not on PATH.
param([string]$Iscc = "ISCC.exe")

$ErrorActionPreference = "Continue"
Set-Location $PSScriptRoot
& .\build.ps1
if ($LASTEXITCODE -ne 0) { throw "app build failed" }

& $Iscc installer\locutor.iss
if ($LASTEXITCODE -ne 0) { throw "installer build failed" }
Write-Host "installer: installer\output\locutor-setup-1.0.0.exe"
