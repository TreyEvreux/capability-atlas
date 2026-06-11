param(
    [string]$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path,
    [string]$AtlasHome = "",
    [string]$PythonExe = "python",
    [int]$MaxTasks = 1
)

$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($AtlasHome)) {
    $AtlasHome = $RepoRoot
}

if ($MaxTasks -lt 1) {
    throw "MaxTasks must be at least 1."
}

$LogDir = Join-Path $AtlasHome "data\logs"
New-Item -ItemType Directory -Path $LogDir -Force | Out-Null

$RunLog = Join-Path $LogDir "background_task_stdout.log"
$ErrorLog = Join-Path $LogDir "background_task_stderr.log"
$StartedAt = Get-Date -Format "yyyy-MM-ddTHH:mm:ssK"

Set-Location $RepoRoot
$env:CAPABILITY_ATLAS_HOME = $AtlasHome

"[$StartedAt] Atlas background cycle starting. RepoRoot=$RepoRoot AtlasHome=$AtlasHome MaxTasks=$MaxTasks" | Out-File -FilePath $RunLog -Append -Encoding utf8

try {
    & $PythonExe -m atlas.cli cost status 2>> $ErrorLog | Out-File -FilePath $RunLog -Append -Encoding utf8
    & $PythonExe -m atlas.cli service cycle --max-tasks $MaxTasks 2>> $ErrorLog | Out-File -FilePath $RunLog -Append -Encoding utf8
    $ExitCode = $LASTEXITCODE
    $FinishedAt = Get-Date -Format "yyyy-MM-ddTHH:mm:ssK"
    "[$FinishedAt] Atlas background cycle finished. ExitCode=$ExitCode" | Out-File -FilePath $RunLog -Append -Encoding utf8
    exit $ExitCode
}
catch {
    $FinishedAt = Get-Date -Format "yyyy-MM-ddTHH:mm:ssK"
    "[$FinishedAt] Atlas background cycle failed. $($_.Exception.Message)" | Out-File -FilePath $ErrorLog -Append -Encoding utf8
    exit 1
}
