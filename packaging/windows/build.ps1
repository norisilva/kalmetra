# Builds dist\Kalmetra (the program, Python included) and dist\Kalmetra-Setup-<version>.exe (the installer),
# in its own environment under build\, so the Python it starts from is left as it was.
param(
    [string]$Python = 'python',
    [string]$Iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    [switch]$ProgramOnly
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot\..\..").Path
$venv = "$root\build\venv"
$venvPython = "$venv\Scripts\python.exe"

function Invoke-Step([string]$Program, [string[]]$Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program failed with exit code $LASTEXITCODE" }
}

Invoke-Step $Python @('-m', 'venv', '--clear', $venv)
Invoke-Step $venvPython @('-m', 'pip', 'install', '--quiet', "$root[package]")
Invoke-Step $venvPython @('-m', 'PyInstaller', '--noconfirm', '--distpath', "$root\dist", '--workpath', "$root\build\pyinstaller",
    "$PSScriptRoot\kalmetra.spec")
if ($ProgramOnly) { return }
$version = (& $venvPython -c "from importlib.metadata import version; print(version('kalmetra'))" | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $version -notmatch '^\d+\.\d+\.\d+$') { throw "Could not read the Kalmetra version: '$version'" }
Invoke-Step $Iscc @("/DAppVersion=$version", "$PSScriptRoot\kalmetra.iss")
