$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager,Windows.Media.Control,ContentType=WindowsRuntime]
[void][Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties,Windows.Media.Control,ContentType=WindowsRuntime]
$apply = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Length -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
} | Select-Object -First 1
function Receive-Async($operation,[type]$type) {
    $task = $apply.MakeGenericMethod($type).Invoke($null,@($operation))
    if (-not $task.Wait(1750)) { return $null }
    $task.GetAwaiter().GetResult()
}
$manager = Receive-Async ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager]::RequestAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager])
if (-not $manager) { exit 1 }
while ($true) {
    # Stop when Wuzzy is gone, also after a crash or a forced stop.
    if ($ParentId -and -not (Get-Process -Id $ParentId -ErrorAction SilentlyContinue)) { exit 0 }
    try {
        $session = $manager.GetCurrentSession()
        if (-not $session -or [string]$session.GetPlaybackInfo().PlaybackStatus -ne 'Playing') {
            $session = $null
            foreach ($candidate in $manager.GetSessions()) {
                if ([string]$candidate.GetPlaybackInfo().PlaybackStatus -eq 'Playing') {
                    $session = $candidate
                    break
                }
            }
        }
        if ($session) {
            $info = $session.GetPlaybackInfo()
            $meta = Receive-Async ($session.TryGetMediaPropertiesAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties])
            $row = @{ source = $session.SourceAppUserModelId; state = [string]$info.PlaybackStatus
                      kind = [string]$info.PlaybackType; title = [string]$meta.Title; artist = [string]$meta.Artist }
            if (-not $row.kind -and $meta) { $row.kind = [string]$meta.PlaybackType }
        } else {
            $row = @{}
        }
        $line = $row | ConvertTo-Json -Compress
    } catch {
        $line = '{}'
    }
    try {
        [Console]::WriteLine($line)
    } catch {
        exit 0  # Wuzzy no longer reads the pipe.
    }
    Start-Sleep -Milliseconds 1800
}
