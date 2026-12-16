# Builds dist\Kalmetra.exe, the portable program with Python inside, and dist\Kalmetra-notices.txt, the licenses
# of everything in it, in their own environment under build\, so the Python it starts from is left as it was.
param([string]$Python = 'python')
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot\..\..").Path
$venv = "$root\build\venv"
$venvPython = "$venv\Scripts\python.exe"

function Invoke-Step([string]$Program, [string[]]$Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program failed with exit code $LASTEXITCODE" }
}

# The dashboard pages are not kept in the repository: they are built here, from dashboard/, for the dashboard program.
Invoke-Step $Python @('-m', 'venv', '--clear', $venv)
Push-Location "$root\dashboard"
try {
    Invoke-Step 'npm' @('ci')
    Invoke-Step 'npm' @('run', 'build')
} finally {
    Pop-Location
}
# The dashboard program first: Kalmetra needs it, and it is not on PyPI before a release.
Invoke-Step $venvPython @('-m', 'pip', 'install', '--quiet', "$root\dashboard\server")
Invoke-Step $venvPython @('-m', 'pip', 'install', '--quiet', "$root[package]")
# From build\: run from the project folder, an editable install's metadata there would be bundled instead.
Push-Location "$root\build"
try {
    Invoke-Step $venvPython @('-m', 'PyInstaller', '--noconfirm', '--distpath', "$root\dist", '--workpath', "$root\build\pyinstaller",
        "$PSScriptRoot\kalmetra.spec")
    Invoke-Step $venvPython @("$PSScriptRoot\notices.py", "$root\dist\Kalmetra-notices.txt")
} finally {
    Pop-Location
}
