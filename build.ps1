# Rebuild the Windows app folder: dist\locutor\locutor.exe
$ErrorActionPreference = "Continue"
Set-Location $PSScriptRoot
& .\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --windowed --name locutor `
  --icon assets\locutor.ico --version-file assets\version_info.txt `
  --collect-all faster_whisper --collect-all ctranslate2 --collect-all onnxruntime `
  --collect-submodules av --collect-all tokenizers launcher.py 2>&1 | Tee-Object -FilePath build.log
if ($LASTEXITCODE -ne 0) { throw "pyinstaller failed, see build.log" }
Write-Host "built: dist\locutor\locutor.exe"
