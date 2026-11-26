<#
.SYNOPSIS
    Build the CampusBank Windows one-folder distribution using PyInstaller.
#>
param(
    [string]$PythonExe = "C:\Users\mishr\AppData\Local\Programs\Python\Python312\python.exe"
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $PythonExe)) {
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) {
        $PythonExe = $cmd.Source
    } else {
        throw "Python executable not found. Pass -PythonExe <path-to-python.exe>."
    }
}

Write-Host "1/3 Running CampusBank automated tests..."
& $PythonExe -m unittest test_banking.py -v
if ($LASTEXITCODE -ne 0) {
    throw "Tests failed. Aborting build."
}

Write-Host "2/3 Building one-folder executable with PyInstaller..."
& $PythonExe -m PyInstaller --noconfirm --clean CampusBank.spec
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller build failed."
}

$distDir = Join-Path $PSScriptRoot "dist\CampusBank"
$bundledDbs = Get-ChildItem -Path $distDir -Filter "*.db*" -Recurse -ErrorAction SilentlyContinue
if ($bundledDbs) {
    throw "Found database files inside dist\CampusBank! Live DBs must never be bundled."
}

Write-Host "3/3 Build verified!"
Write-Host "Executable: $(Join-Path $distDir 'CampusBank.exe')"
Write-Host "Live database path at runtime: %LOCALAPPDATA%\CampusBank\campusbank.db"
