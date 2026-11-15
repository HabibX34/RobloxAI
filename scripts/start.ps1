# ============================================================================
# ROBLOXAI | FOREGROUND CHAT LAUNCHER
# Purpose: Run the existing chat/planner with the checkout's virtual environment.
# Notes: Ctrl+C or /exit closes this foreground process through provider cleanup.
# ============================================================================
[CmdletBinding()]
param(
    [string] $PythonExe,
    [string] $DataDir,
    [switch] $Check
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$serverRoot = Join-Path (Split-Path -Parent $PSScriptRoot) 'server'
if (-not $PythonExe) { $PythonExe = Join-Path $serverRoot '.venv\Scripts\python.exe' }
if (-not (Test-Path -LiteralPath $PythonExe -PathType Leaf)) {
    throw 'Run scripts/setup.ps1 first, or supply -PythonExe.'
}
$launchArguments = @('-B', (Join-Path $serverRoot 'robloxai.py'))
if ($Check) { $launchArguments += '--check' }
if ($DataDir) { $launchArguments += @('--data-dir', $DataDir) }
& $PythonExe @launchArguments
exit $LASTEXITCODE
