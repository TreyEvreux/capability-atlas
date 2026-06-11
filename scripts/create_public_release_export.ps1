param(
    [string]$Destination = "",
    [string]$Ref = "HEAD",
    [string]$PythonExe = "python",
    [switch]$AllowDirty
)

$ErrorActionPreference = "Stop"

function Assert-UnderRoot {
    param(
        [string]$Path,
        [string]$Root,
        [string]$Label
    )

    $NormalizedRoot = $Root.TrimEnd(
        [System.IO.Path]::DirectorySeparatorChar,
        [System.IO.Path]::AltDirectorySeparatorChar
    )
    if (
        -not $Path.Equals($NormalizedRoot, [System.StringComparison]::OrdinalIgnoreCase) -and
        -not $Path.StartsWith(
            $NormalizedRoot + [System.IO.Path]::DirectorySeparatorChar,
            [System.StringComparison]::OrdinalIgnoreCase
        ) -and
        -not $Path.StartsWith(
            $NormalizedRoot + [System.IO.Path]::AltDirectorySeparatorChar,
            [System.StringComparison]::OrdinalIgnoreCase
        )
    ) {
        throw "$Label must stay under the ignored generated folder for the dry-run export: $Path"
    }
}

function Invoke-Checked {
    param(
        [string]$Label,
        [scriptblock]$Command
    )

    & $Command
    if ($LASTEXITCODE -ne 0) {
        throw "$Label failed with exit code $LASTEXITCODE"
    }
}

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $RepoRoot

$GeneratedRoot = Join-Path $RepoRoot "generated"
if (-not $Destination) {
    $Destination = Join-Path $GeneratedRoot "public_release_export"
}

$DestinationFull = [System.IO.Path]::GetFullPath($Destination)
$GeneratedFull = [System.IO.Path]::GetFullPath($GeneratedRoot)
Assert-UnderRoot -Path $DestinationFull -Root $GeneratedFull -Label "Destination"

Write-Host "Capability Atlas public release export"
Write-Host "Repository: $RepoRoot"
Write-Host "Ref: $Ref"
Write-Host "Destination: $DestinationFull"
Write-Host "Python: $PythonExe"

if (-not $AllowDirty) {
    $Dirty = & git status --porcelain
    if ($Dirty) {
        throw "Working tree is not clean. Commit or stash changes before creating a release export, or pass -AllowDirty for local testing."
    }
}

New-Item -ItemType Directory -Force -Path $GeneratedRoot | Out-Null

$ArchivePath = Join-Path $GeneratedRoot "public_release_export.zip"
if (Test-Path $ArchivePath) {
    Remove-Item -LiteralPath $ArchivePath -Force
}
if (Test-Path $DestinationFull) {
    Remove-Item -LiteralPath $DestinationFull -Recurse -Force
}

Write-Host "`n1. Creating tracked-tree archive..."
Invoke-Checked "Create tracked-tree archive" { & git archive --format=zip --output $ArchivePath $Ref }

Write-Host "`n2. Expanding clean export tree..."
New-Item -ItemType Directory -Force -Path $DestinationFull | Out-Null
Expand-Archive -LiteralPath $ArchivePath -DestinationPath $DestinationFull -Force
Remove-Item -LiteralPath $ArchivePath -Force

Write-Host "`n3. Verifying export has no git history..."
$GitDirs = Get-ChildItem -LiteralPath $DestinationFull -Force -Recurse -Directory -Filter ".git"
if ($GitDirs) {
    throw "Export unexpectedly contains a .git directory."
}

Write-Host "`n4. Running exported-tree public hygiene scan..."
Invoke-Checked "Exported-tree public hygiene scan" {
    $script:HygieneRaw = & $PythonExe -m atlas.cli security public-hygiene --root $DestinationFull --all-files
}
Write-Output $HygieneRaw
$Hygiene = $HygieneRaw | ConvertFrom-Json
if ($Hygiene.status -ne "clean") {
    throw "Public release export hygiene is not clean."
}

Write-Host "`n5. Writing export manifest..."
$Commit = (& git rev-parse $Ref).Trim()
$Files = Get-ChildItem -LiteralPath $DestinationFull -File -Recurse
$Manifest = [ordered]@{
    exported_at_utc = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    ref = $Ref
    commit = $Commit
    destination = $DestinationFull
    file_count = $Files.Count
    hygiene_status = $Hygiene.status
    findings_count = $Hygiene.findings_count
    rule = "Dry-run export only. Publish by creating a new repository from this clean tree, not by pushing old git history."
}
$ManifestPath = Join-Path $GeneratedRoot "public_release_export_manifest.json"
$Manifest | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $ManifestPath -Encoding UTF8

Write-Host "`nExport complete."
Write-Host "Export tree: $DestinationFull"
Write-Host "Manifest: $ManifestPath"
