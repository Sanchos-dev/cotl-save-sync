# Build a standalone Windows package for Cult of the Lamb Save Sync.
# Run from PowerShell in the repository folder:  .\build_windows.ps1

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

function Assert-Command($name) {
    if (-not (Get-Command $name -ErrorAction SilentlyContinue)) {
        throw "'$name' was not found in PATH. Install it and reopen PowerShell."
    }
}

Assert-Command python
Assert-Command npm

Write-Host "==> Installing Python dependencies..." -ForegroundColor Cyan
python -m pip install --upgrade pip
python -m pip install pycryptodome pyinstaller

Write-Host "==> Installing Node.js dependencies..." -ForegroundColor Cyan
npm install --omit=dev

Write-Host "==> Building SaveSync.exe..." -ForegroundColor Cyan
python -m PyInstaller --noconfirm --onefile --windowed --name=SaveSync SaveSyncGUI.py

Write-Host "==> Packaging release folder..." -ForegroundColor Cyan
$outDir = Join-Path $PSScriptRoot "SaveSync_Windows_Release"
if (Test-Path $outDir) { Remove-Item -Recurse -Force $outDir }
New-Item -ItemType Directory -Path $outDir | Out-Null

Copy-Item (Join-Path $PSScriptRoot "dist\SaveSync.exe") $outDir
Copy-Item (Join-Path $PSScriptRoot "patch_switch_binary.js") $outDir
Copy-Item (Join-Path $PSScriptRoot "package.json") $outDir
Copy-Item -Recurse (Join-Path $PSScriptRoot "node_modules") (Join-Path $outDir "node_modules")

$zipPath = Join-Path $PSScriptRoot "SaveSync_Windows_Release.zip"
if (Test-Path $zipPath) { Remove-Item -Force $zipPath }
Compress-Archive -Path (Join-Path $outDir "*") -DestinationPath $zipPath

Write-Host ""
Write-Host "Done!" -ForegroundColor Green
Write-Host "Folder: $outDir"
Write-Host "ZIP:    $zipPath"
Write-Host "Run:    $outDir\SaveSync.exe"
