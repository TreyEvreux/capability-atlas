param(
    [string]$TaskName = "CapabilityAtlasBackground",
    [string]$TaskPath = "\CapabilityAtlas\",
    [string]$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path,
    [string]$AtlasHome = "",
    [string]$PythonExe = "",
    [int]$IntervalMinutes = 5,
    [int]$MaxTasksPerCycle = 1,
    [switch]$CreateVenv
)

$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($AtlasHome)) {
    $AtlasHome = $RepoRoot
}

if ($IntervalMinutes -lt 1) {
    throw "IntervalMinutes must be at least 1."
}
if ($MaxTasksPerCycle -lt 1) {
    throw "MaxTasksPerCycle must be at least 1."
}

$RepoRoot = (Resolve-Path $RepoRoot).Path
New-Item -ItemType Directory -Path (Join-Path $AtlasHome "data\logs") -Force | Out-Null

$VenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if ($CreateVenv -and -not (Test-Path $VenvPython)) {
    Set-Location $RepoRoot
    python -m venv .venv
    & $VenvPython -m pip install -e ".[dev]"
}

if ([string]::IsNullOrWhiteSpace($PythonExe)) {
    if (Test-Path $VenvPython) {
        $PythonExe = $VenvPython
    }
    else {
        $PythonExe = (Get-Command python).Source
    }
}

if (-not (Test-Path $PythonExe)) {
    throw "Python executable not found: $PythonExe"
}

$Runner = Join-Path $RepoRoot "scripts\atlas_background_cycle.ps1"
if (-not (Test-Path $Runner)) {
    throw "Background runner not found: $Runner"
}

$Argument = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$Runner`" -RepoRoot `"$RepoRoot`" -AtlasHome `"$AtlasHome`" -PythonExe `"$PythonExe`" -MaxTasks $MaxTasksPerCycle"
$Action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $Argument -WorkingDirectory $RepoRoot
$Trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes $IntervalMinutes) -RepetitionDuration (New-TimeSpan -Days 3650)
$Settings = New-ScheduledTaskSettingsSet `
    -MultipleInstances IgnoreNew `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 10)
$Principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited
$Task = New-ScheduledTask -Action $Action -Trigger $Trigger -Settings $Settings -Principal $Principal -Description "Capability Atlas bounded free-only background research cycle."

Register-ScheduledTask -TaskName $TaskName -TaskPath $TaskPath -InputObject $Task -Force | Out-Null

[pscustomobject]@{
    task_name = "$TaskPath$TaskName"
    repo_root = $RepoRoot
    atlas_home = $AtlasHome
    python_exe = $PythonExe
    interval_minutes = $IntervalMinutes
    max_tasks_per_cycle = $MaxTasksPerCycle
    mode = "free_only_by_default"
} | ConvertTo-Json -Depth 4
