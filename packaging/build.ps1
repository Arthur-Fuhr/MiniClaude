# Gera packaging\dist\MiniClaude\ (PyInstaller) e packaging\Output\MiniClaude-Setup.exe (Inno Setup)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
python make_icon.py
pyinstaller miniclaude.spec --noconfirm --distpath dist --workpath build
$iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw "Inno Setup 6 (ISCC.exe) não encontrado" }
$version = (Get-Content ..\VERSION -Raw).Trim()
& $iscc "/DAppVersion=$version" installer.iss
