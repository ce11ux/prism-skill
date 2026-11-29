param([string]$ScriptPath, [string]$OwnerPath, [string]$ExpectedPrismPath)
$ErrorActionPreference = 'Stop'

function Get-PrismRecords {
    $leaf = [System.IO.Path]::GetFileName($ExpectedPrismPath)
    @(Get-CimInstance Win32_Process -Filter "Name='$leaf'" | ForEach-Object {
        $nativeProcess = Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue
        if ($nativeProcess) {
            [ordered]@{ pid = [int]$_.ProcessId; path = $_.ExecutablePath;
                start_filetime = [string]$nativeProcess.StartTime.ToUniversalTime().ToFileTimeUtc();
                command_line = $_.CommandLine }
        }
    })
}

function Write-OwnerState {
    $payload = $sessionState | ConvertTo-Json -Depth 6
    [System.IO.File]::WriteAllText($OwnerPath, $payload, [System.Text.UTF8Encoding]::new($false))
}

$beforeRecords = @(Get-PrismRecords)
$sessionState = [ordered]@{ phase = 'activating'; launcher_pid = $PID;
    baseline = $beforeRecords; owned = $null; quit_requested = $false; error = $null }
Write-OwnerState
$prismNative = $null
$ownsInstance = $false
$failedRun = $false
try {
    # Create a new command object; never attach to a user's active object.
    $prismNative = New-Object -ComObject Prism.command
    $beforeIds = @($beforeRecords | ForEach-Object { $_.pid })
    $candidates = @(Get-PrismRecords | Where-Object {
        $_.pid -notin $beforeIds -and $_.path -ieq $ExpectedPrismPath -and
        $_.command_line -match '(?i)/Automation\b'
    })
    if ($candidates.Count -ne 1) {
        $sessionState.phase = 'ownership_unconfirmed'
        $sessionState.candidates = $candidates
        throw 'Cannot prove one newly created Prism automation instance; no script or Quit was sent.'
    }
    $sessionState.owned = $candidates[0]
    $ownsInstance = $true
    $sessionState.phase = 'running'
    Write-OwnerState
    $prismNative.RunCommand($ScriptPath)
    $sessionState.phase = 'script_returned'
} catch {
    $failedRun = $true
    $sessionState.error = $_.Exception.Message
    [Console]::Error.WriteLine($sessionState.error)
} finally {
    if ($prismNative) {
        if ($ownsInstance) {
            $sessionState.quit_requested = $true
            $sessionState.phase = 'closing'
            Write-OwnerState
            try { $prismNative.Quit() } catch { $sessionState.quit_error = $_.Exception.Message }
        }
        try { [void][System.Runtime.InteropServices.Marshal]::FinalReleaseComObject($prismNative) } catch {}
        $prismNative = $null
    }
    if ($ownsInstance) { $sessionState.phase = 'released' }
    Write-OwnerState
}
if ($failedRun) { exit 1 }
