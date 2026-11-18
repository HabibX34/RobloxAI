# ============================================================================
# ROBLOXAI | LOCAL REGRESSION RUNNER
# Purpose: Run tests from the correct source directory with one interpreter.
# Notes: Synthetic transports use loopback; no native Studio acceptance is claimed.
# ============================================================================
[CmdletBinding()]
param(
    [string] $PythonExe,
    [string[]] $TestPath = @()
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$serverRoot = Join-Path (Split-Path -Parent $PSScriptRoot) 'server'
if (-not $PythonExe) { $PythonExe = Join-Path $serverRoot '.venv\Scripts\python.exe' }
if (-not (Test-Path -LiteralPath $PythonExe -PathType Leaf)) {
    throw 'Run scripts/setup.ps1 first, or supply -PythonExe.'
}
$savedBytecodeSetting = $env:PYTHONDONTWRITEBYTECODE
try {
    $env:PYTHONDONTWRITEBYTECODE = '1'
    Push-Location $serverRoot
    try {
        & $PythonExe -m pytest -q @TestPath
        $testExit = $LASTEXITCODE
    } finally {
        Pop-Location
    }
} finally {
    $env:PYTHONDONTWRITEBYTECODE = $savedBytecodeSetting
}
exit $testExit
