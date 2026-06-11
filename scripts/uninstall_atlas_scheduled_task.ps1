param(
    [string]$TaskName = "CapabilityAtlasBackground",
    [string]$TaskPath = "\CapabilityAtlas\"
)

$ErrorActionPreference = "Stop"

$Task = Get-ScheduledTask -TaskName $TaskName -TaskPath $TaskPath -ErrorAction SilentlyContinue
if ($Task) {
    Unregister-ScheduledTask -TaskName $TaskName -TaskPath $TaskPath -Confirm:$false
    $Removed = $true
}
else {
    $Removed = $false
}

[pscustomobject]@{
    task_name = "$TaskPath$TaskName"
    removed = $Removed
} | ConvertTo-Json -Depth 4
