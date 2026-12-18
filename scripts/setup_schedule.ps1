param(
    [string]$HomeDir = "",
    [string]$TaskName = "DailyIndustryBrief-Send",
    [string]$PythonExe = "",
    [switch]$Unregister
)

# Registers a Windows Task Scheduler job that runs scripts\daily_send.py every day at
# config.schedule.send (retrying every 5 minutes for 45 minutes).
# Usage (from the workspace that holds config.json):
#   powershell -ExecutionPolicy Bypass -File <skill>\scripts\setup_schedule.ps1
#   powershell -ExecutionPolicy Bypass -File <skill>\scripts\setup_schedule.ps1 -HomeDir D:\my-brief -PythonExe C:\Python312\pythonw.exe
#   powershell -ExecutionPolicy Bypass -File <skill>\scripts\setup_schedule.ps1 -Unregister

$ErrorActionPreference = "Stop"

if (-not $HomeDir) { $HomeDir = (Get-Location).Path }
$HomeDir = (Resolve-Path -LiteralPath $HomeDir).Path

if ($Unregister) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Output "Unregistered task: $TaskName"
    exit 0
}

$cfgPath = Join-Path $HomeDir "config.json"
if (-not (Test-Path -LiteralPath $cfgPath)) {
    Write-Error "config.json not found in $HomeDir. Copy config.example.json to config.json first."
    exit 1
}
$cfg = Get-Content -LiteralPath $cfgPath -Raw -Encoding UTF8 | ConvertFrom-Json
$at = [string]$cfg.schedule.send
if ($at -notmatch '^\d{1,2}:\d{2}$') {
    Write-Error "config.schedule.send must look like HH:MM, got '$at'"
    exit 1
}

if (-not $PythonExe) {
    $cmd = Get-Command pythonw.exe -ErrorAction SilentlyContinue
    if (-not $cmd) { $cmd = Get-Command python.exe -ErrorAction SilentlyContinue }
    if (-not $cmd) {
        Write-Error "python not found in PATH; pass -PythonExe explicitly."
        exit 1
    }
    $PythonExe = $cmd.Source
}

$sendScript = Join-Path $PSScriptRoot "daily_send.py"
if (-not (Test-Path -LiteralPath $sendScript)) {
    Write-Error "daily_send.py not found next to this script: $PSScriptRoot"
    exit 1
}

$action = New-ScheduledTaskAction -Execute $PythonExe -Argument ('"' + $sendScript + '"') -WorkingDirectory $HomeDir
$trigger = New-ScheduledTaskTrigger -Daily -At $at
$rep = New-ScheduledTaskTrigger -Once -At $at -RepetitionInterval (New-TimeSpan -Minutes 5) -RepetitionDuration (New-TimeSpan -Minutes 45)
$trigger.Repetition = $rep.Repetition
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 5) -MultipleInstances IgnoreNew

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings `
    -Description "DailyIndustryBrief send at $at (retry every 5 min, 45 min window)" -Force | Out-Null

$t = Get-ScheduledTask -TaskName $TaskName
$info = Get-ScheduledTaskInfo -TaskName $TaskName
Write-Output ("TaskName   : " + $t.TaskName)
Write-Output ("State      : " + $t.State)
Write-Output ("Daily at   : " + $at + " (retry every 5 min, 45 min window)")
Write-Output ("Execute    : " + $PythonExe)
Write-Output ("Script     : " + $sendScript)
Write-Output ("WorkingDir : " + $HomeDir)
Write-Output ("NextRun    : " + $info.NextRunTime)
