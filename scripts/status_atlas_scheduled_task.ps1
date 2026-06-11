param(
    [string]$TaskName = "CapabilityAtlasBackground",
    [string]$TaskPath = "\CapabilityAtlas\"
)

$ErrorActionPreference = "Stop"

$Task = Get-ScheduledTask -TaskName $TaskName -TaskPath $TaskPath -ErrorAction SilentlyContinue
if (-not $Task) {
    [pscustomobject]@{
        installed = $false
        task_name = "$TaskPath$TaskName"
    } | ConvertTo-Json -Depth 4
    exit 0
}

$Info = Get-ScheduledTaskInfo -TaskName $TaskName -TaskPath $TaskPath
[pscustomobject]@{
    installed = $true
    task_name = "$TaskPath$TaskName"
    state = $Task.State.ToString()
    last_run_time = $Info.LastRunTime
    last_task_result = $Info.LastTaskResult
    next_run_time = $Info.NextRunTime
    actions = $Task.Actions | ForEach-Object {
        [pscustomobject]@{
            execute = $_.Execute
            arguments = $_.Arguments
            working_directory = $_.WorkingDirectory
        }
    }
} | ConvertTo-Json -Depth 6
