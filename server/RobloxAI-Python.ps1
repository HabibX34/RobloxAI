# ============================================================================
# ROBLOXAI | DIRECT PYTHON PROCESS SUPERVISION FOR WINDOWS
# File: server/RobloxAI-Python.ps1
# Version: 0.1.1
# Purpose: Use one pinned CPython executable without a py.exe launcher; inspect
#          or explicitly stop the exact supervised disposable dispatcher.
# Security: No Studio commands, automatic queue, source write, rollback,
#          auto-recovery, stale-lock deletion or automatic process termination.
#          Starting and terminating always require separate user action.
# ============================================================================

[CmdletBinding()]
param(
    [ValidateSet('doctor', 'status', 'audit', 'start', 'stop')]
    [string] $Action = 'doctor',

    [ValidateSet('A', 'B')]
    [string] $Target = 'A',

    [string] $PythonExe = $env:ROBLOXAI_PYTHON,
    [string] $ProposedFile,
    [string] $BackupDir,
    [string] $JournalDir,
    [string] $PolicyDir,
    [string] $LockDir,

    [switch] $PermitLaunch,
    [switch] $PermitStop
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Refuse([string] $Reason) {
    throw "ROBLOXAI PROCESS: BLOCKED: $Reason"
}

# Do not select a python.exe through PATH. On this workstation that can be an
# unrelated MSYS Python or a Windows launcher, with a different environment.
if ([string]::IsNullOrWhiteSpace($PythonExe)) {
    Refuse 'Pin the absolute python.exe path using ROBLOXAI_PYTHON first.'
}
if (-not [System.IO.Path]::IsPathRooted($PythonExe)) {
    Refuse 'PythonExe must be an absolute path, never python or py from PATH.'
}
if ([System.IO.Path]::GetExtension($PythonExe) -ine '.exe') {
    Refuse 'PythonExe must point to the actual python.exe executable.'
}
try {
    $PythonExe = [System.IO.Path]::GetFullPath($PythonExe)
} catch {
    Refuse 'PythonExe path is invalid.'
}
if (-not (Test-Path -LiteralPath $PythonExe -PathType Leaf)) {
    Refuse 'Pinned python.exe file does not exist.'
}
if ([System.IO.Path]::GetFileName($PythonExe) -ine 'python.exe') {
    Refuse 'Only a concrete python.exe is accepted, not py.exe or a shim.'
}

# Verify the interpreter we execute is the expected real binary.
$pythonProbe = @(& $PythonExe -c 'import sys;print(sys.executable);print(sys.version.split()[0])')
if ($LASTEXITCODE -ne 0 -or $pythonProbe.Count -ne 2) {
    Refuse 'Could not validate pinned Python interpreter.'
}
$actualExe = [string] $pythonProbe[0]
if (-not [string]::Equals(
    [System.IO.Path]::GetFullPath($actualExe),
    $PythonExe,
    [System.StringComparison]::OrdinalIgnoreCase
)) {
    Refuse 'Pinned executable and runtime sys.executable disagree.'
}

$trustedCli = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot 'try_trusted_scoped_dispatch.py'))
$auditCli = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot 'try_scoped_cas_lab.py'))
if (-not (Test-Path -LiteralPath $trustedCli -PathType Leaf) -or
    -not (Test-Path -LiteralPath $auditCli -PathType Leaf)) {
    Refuse 'Expected RobloxAI server CLI files are missing.'
}

if ([string]::IsNullOrWhiteSpace($env:LOCALAPPDATA)) {
    Refuse 'LOCALAPPDATA is required for the private disposable lab directories.'
}
$privateRoot = Join-Path $env:LOCALAPPDATA 'RobloxAI'
if (-not $BackupDir)  { $BackupDir  = Join-Path $privateRoot 'backups' }
if (-not $JournalDir) { $JournalDir = Join-Path $privateRoot 'scoped_journals' }
if (-not $PolicyDir)  { $PolicyDir  = Join-Path $privateRoot 'scoped_policy_receipts' }
if (-not $LockDir)    { $LockDir    = Join-Path $privateRoot 'write_locks' }

# Discover only a direct, managed Python invocation of THIS absolute script.
# This deliberately ignores legacy `py.exe` wrappers and unrelated scripts.
$managedPattern = '(?i)^\s*"?' + [regex]::Escape($PythonExe) +
    '"?\s+-u\s+"?' + [regex]::Escape($trustedCli) + '"?(?=\s|$)'
$targetPattern = '(?i)(?:^|\s)--target\s+' + [regex]::Escape($Target) + '(?=\s|$)'

function Find-ManagedWorkers {
    param([switch] $AnyTarget)
    $found = @(Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" |
        Where-Object {
            $_.ExecutablePath -and $_.CommandLine -and
            ([string]::Equals($_.ExecutablePath, $PythonExe,
                [System.StringComparison]::OrdinalIgnoreCase)) -and
            ($_.CommandLine -match $managedPattern) -and
            ($AnyTarget -or ($_.CommandLine -match $targetPattern)) -and
            ($_.CommandLine -match '(?i)(?:^|\s)--enable-disposable-trusted-dispatch(?=\s|$)')
        })
    return $found
}

# During migration, also discover OLD launcher-based or relative-path workers.
# Never auto-terminate them. They require separate review and normal CLI exit.
function Find-LegacyWorkers {
    $legacy = @(Get-CimInstance Win32_Process |
        Where-Object {
            $_.Name -in @('python.exe', 'py.exe') -and
            $_.CommandLine -and
            ($_.CommandLine -match '(?i)try_trusted_scoped_dispatch\.py(?=\s|"|$)') -and
            -not (
                $_.ExecutablePath -and
                [string]::Equals($_.ExecutablePath, $PythonExe,
                    [System.StringComparison]::OrdinalIgnoreCase) -and
                ($_.CommandLine -match $managedPattern)
            )
        })
    return $legacy
}

if ($Action -eq 'doctor') {
    Write-Host 'ROBLOXAI | WINDOWS PYTHON DOCTOR - READ ONLY'
    Write-Host 'Runner version: 0.1.1'
    Write-Host "Pinned interpreter: $PythonExe"
    Write-Host "Runtime interpreter: $actualExe"
    Write-Host "Python version:      $($pythonProbe[1])"
    Write-Host "Trusted CLI:         $trustedCli"
    Write-Host 'Launch model: PowerShell -> python.exe -> trusted CLI'
    Write-Host 'py.exe launcher in managed execution path: FALSE'
    Write-Host 'No dispatcher launched. No locks or Studio source touched.'
    return
}

# Keep each action's worker observations local to that action. No action may
# read a variable initialized in a different action branch under StrictMode.
# Status is deliberately read-only and never calls Start/Stop/lock APIs.
if ($Action -eq 'status') {
    $statusManaged = @(Find-ManagedWorkers)
    $statusLegacy = @(Find-LegacyWorkers)
    Write-Host "ROBLOXAI | MANAGED PYTHON WORKERS - TARGET $Target"
    Write-Host 'Runner version: 0.1.1'
    Write-Host "Matching managed worker count: $($statusManaged.Count)"
    foreach ($worker in $statusManaged) {
        Write-Host ("Worker PID {0} | created {1:o} | parent PID {2}" -f
            $worker.ProcessId, $worker.CreationDate, $worker.ParentProcessId)
    }
    Write-Host "Legacy/unmanaged launcher or worker count: $($statusLegacy.Count)"
    foreach ($worker in $statusLegacy) {
        Write-Host ("LEGACY: {0} PID {1} | created {2:o} | parent PID {3}" -f
            $worker.Name, $worker.ProcessId, $worker.CreationDate, $worker.ParentProcessId)
    }
    Write-Host 'No worker was started or stopped; no lock was touched.'
    return
}

if ($Action -eq 'audit') {
    Write-Host 'ROBLOXAI | OFFLINE SCOPED JOURNAL AUDIT (NO STUDIO CONNECTION)'
    & $PythonExe -u $auditCli --audit --backup-dir $BackupDir --journal-dir $JournalDir --lock-dir $LockDir
    if ($LASTEXITCODE -ne 0) { Refuse 'Offline journal audit failed.' }
    return
}

if ($Action -eq 'start') {
    if (-not $PermitLaunch) { Refuse 'Explicit -PermitLaunch is required to start a dispatcher.' }
    $startManaged = @(Find-ManagedWorkers -AnyTarget)
    $startLegacy = @(Find-LegacyWorkers)
    if ($startManaged.Count -ne 0 -or $startLegacy.Count -ne 0) {
        Refuse 'An existing managed or legacy trusted dispatcher is running.'
    }
    if ([string]::IsNullOrWhiteSpace($ProposedFile)) {
        Refuse 'Explicit reviewed -ProposedFile path is required.'
    }
    if (-not [System.IO.Path]::IsPathRooted($ProposedFile)) {
        Refuse 'Proposed source must use an absolute path outside Git.'
    }
    if (-not (Test-Path -LiteralPath $ProposedFile -PathType Leaf)) {
        Refuse 'Proposed source file not found.'
    }
    # Prevent new tests while an earlier disposable transaction remains unresolved.
    $auditOutput = @(& $PythonExe -u $auditCli --audit --backup-dir $BackupDir --journal-dir $JournalDir --lock-dir $LockDir)
    if ($LASTEXITCODE -ne 0) { Refuse 'Offline journal audit failed; no dispatcher launched.' }
    $auditSummary = [string]::Join("`n", [string[]]$auditOutput)
    if ($auditSummary -notmatch '(?m)^Transactions:\s+[0-9]+\s+\|\s+unresolved:\s+0\s*$') {
        Refuse 'Unresolved scoped journal transactions; recover read-only before launching.'
    }
    Write-Host "ROBLOXAI | FOREGROUND DISPATCHER START - TARGET $Target"
    Write-Host "Interpreter: $PythonExe"
    Write-Host 'No py.exe launcher. Review each requested human confirmation in CLI/Studio.'
    $cliArgs = @(
        '-u', $trustedCli,
        '--target', $Target,
        '--proposed-file', $ProposedFile,
        '--backup-dir', $BackupDir,
        '--journal-dir', $JournalDir,
        '--policy-dir', $PolicyDir,
        '--lock-dir', $LockDir,
        '--enable-disposable-trusted-dispatch'
    )
    & $PythonExe @cliArgs
    $resultCode = $LASTEXITCODE
    Write-Host "Dispatcher exited (code $resultCode). Audit journal before any new run."
    if ($resultCode -ne 0) { Refuse 'Dispatcher exited nonzero; inspect journal read-only.' }
    return
}

if ($Action -eq 'stop') {
    if (-not $PermitStop) { Refuse 'Explicit -PermitStop required for supervised worker termination.' }
    $stopWorkers = @(Find-ManagedWorkers)
    if ($stopWorkers.Count -eq 0) {
        Write-Host 'No managed worker found. Nothing terminated.'
        return
    }
    if ($stopWorkers.Count -ne 1) { Refuse 'Ambiguous matching workers. Nothing terminated.' }
    $candidate = $stopWorkers[0]
    $candidatePid = [int] $candidate.ProcessId
    $candidateCreated = $candidate.CreationDate.ToUniversalTime().Ticks
    Write-Host ("Candidate: PID {0}; created {1:o}; target {2}" -f
        $candidatePid, $candidate.CreationDate, $Target)
    Write-Host 'WARNING: Forced termination intentionally simulates an interrupted transaction.'
    Write-Host 'Only use when a disposable H2 negative test has already been explicitly reviewed.'
    $phrase = "STOP $candidatePid $Target"
    $typed = Read-Host "To terminate exactly this worker, type $phrase"
    if ($typed -cne $phrase) { Refuse 'Human termination confirmation mismatch.' }

    # Re-read right before stop. A previously copied PID is NEVER sufficient.
    $fresh = @(Find-ManagedWorkers)
    if ($fresh.Count -ne 1 -or
        [int]$fresh[0].ProcessId -ne $candidatePid -or
        $fresh[0].CreationDate.ToUniversalTime().Ticks -ne $candidateCreated -or
        -not [string]::Equals([string]$fresh[0].CommandLine,
            [string]$candidate.CommandLine, [System.StringComparison]::Ordinal)) {
        Refuse 'Worker identity changed during confirmation. Nothing terminated.'
    }
    Stop-Process -Id $candidatePid -Force -ErrorAction Stop
    Write-Host "Stop requested for verified worker PID $candidatePid."
    Write-Host 'Do not relaunch, requeue, or delete any lock files.'
    Write-Host 'Disable scoped CAS plugins; use read-only queued incident audit and recovery.'
    return
}

Refuse 'Unsupported action.'
