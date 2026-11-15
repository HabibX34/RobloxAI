# ============================================================================
# ROBLOXAI | CHECKOUT ENVIRONMENT SETUP
# Purpose: Create an isolated environment using an explicitly selected Python.
# Notes: Does not install Studio plugins, start servers or copy private data.
# ============================================================================
[CmdletBinding()]
param(
    [string] $PythonExe = $env:ROBLOXAI_PYTHON,
    [switch] $RuntimeOnly
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$repositoryRoot = Split-Path -Parent $PSScriptRoot
$serverRoot = Join-Path $repositoryRoot 'server'
$environmentRoot = Join-Path $serverRoot '.venv'
$environmentPython = Join-Path $environmentRoot 'Scripts\python.exe'

# Avoid py.exe registration and PATH ambiguity (for example MSYS Python).
if ([string]::IsNullOrWhiteSpace($PythonExe) -or
    -not [System.IO.Path]::IsPathRooted($PythonExe) -or
    -not (Test-Path -LiteralPath $PythonExe -PathType Leaf)) {
    throw 'Pass -PythonExe with the absolute path to a Python 3.11+ executable.'
}
& $PythonExe -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)'
if ($LASTEXITCODE -ne 0) { throw 'Python 3.11 or newer is required.' }

# Reuse only a recognizable environment; never clear or overwrite a folder.
if (Test-Path -LiteralPath $environmentRoot) {
    if (-not (Test-Path -LiteralPath (Join-Path $environmentRoot 'pyvenv.cfg')) -or
        -not (Test-Path -LiteralPath $environmentPython -PathType Leaf)) {
        throw 'server/.venv exists but is not a usable virtual environment.'
    }
} else {
    & $PythonExe -m venv $environmentRoot
    if ($LASTEXITCODE -ne 0) { throw 'Virtual environment creation failed.' }
}
& $environmentPython -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)'
if ($LASTEXITCODE -ne 0) { throw 'The existing environment needs Python 3.11 or newer.' }

$requirements = Join-Path $serverRoot 'requirements-dev.txt'
if ($RuntimeOnly) { $requirements = Join-Path $serverRoot 'requirements.txt' }
& $environmentPython -m pip install --disable-pip-version-check -r $requirements
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
& $environmentPython -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependency compatibility check failed.' }
& $environmentPython -B (Join-Path $serverRoot 'robloxai.py') --check
if ($LASTEXITCODE -ne 0) { throw 'RobloxAI configuration check failed.' }
Write-Output 'RobloxAI environment ready. Run scripts/start.ps1 or scripts/test.ps1.'
