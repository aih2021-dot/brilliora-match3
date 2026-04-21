Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$python = "C:\Users\AI\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
$pyinstaller = "C:\Users\AI\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\Scripts\pyinstaller.exe"

Write-Host "Preparing generated assets..."
& $python "$PSScriptRoot\prepare_assets.py"

Write-Host "Generating audio..."
& $python "$PSScriptRoot\generate_audio.py"

Write-Host "Cleaning previous build..."
Remove-Item -LiteralPath "$root\Build\Brilliora" -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath "$root\Build\build-temp" -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath "$root\Build\Brilliora.spec" -Force -ErrorAction SilentlyContinue

Write-Host "Running PyInstaller..."
& $pyinstaller `
  --noconfirm `
  --windowed `
  --name Brilliora `
  --distpath "$root\Build" `
  --workpath "$root\Build\build-temp" `
  --specpath "$root\Build" `
  --icon "$root\Assets\generated\icons\brilliora.ico" `
  --add-data "$root\Assets;Assets" `
  --add-data "$root\Config;Config" `
  "$root\main.py"

Write-Host "Copying external Assets and Config folders next to the executable..."
Copy-Item -LiteralPath "$root\Assets" -Destination "$root\Build\Brilliora\Assets" -Recurse -Force
Copy-Item -LiteralPath "$root\Config" -Destination "$root\Build\Brilliora\Config" -Recurse -Force

Write-Host "Build ready at $root\Build\Brilliora\Brilliora.exe"
