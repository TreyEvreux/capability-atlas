param(
    [string]$ExportRoot = "",
    [string]$WorkRoot = "",
    [string]$PythonExe = "python"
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
        throw "$Label must stay under generated for this verification workflow: $Path"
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
if (-not $ExportRoot) {
    $ExportRoot = Join-Path $GeneratedRoot "public_release_export"
}
if (-not $WorkRoot) {
    $WorkRoot = Join-Path $GeneratedRoot "public_release_export_verify"
}

$ExportRootFull = [System.IO.Path]::GetFullPath($ExportRoot)
$WorkRootFull = [System.IO.Path]::GetFullPath($WorkRoot)
$GeneratedFull = [System.IO.Path]::GetFullPath($GeneratedRoot)
Assert-UnderRoot -Path $ExportRootFull -Root $GeneratedFull -Label "Export root"
Assert-UnderRoot -Path $WorkRootFull -Root $GeneratedFull -Label "Verification workspace"
if (-not (Test-Path (Join-Path $ExportRootFull "pyproject.toml"))) {
    throw "Export root does not look like an Atlas source tree: $ExportRootFull"
}
if (Test-Path (Join-Path $ExportRootFull ".git")) {
    throw "Export root contains .git history; refusing to verify as clean public export."
}

$Venv = Join-Path $WorkRootFull ".venv"
$AtlasHome = Join-Path $WorkRootFull "atlas_home"
$Python = Join-Path $Venv "Scripts\python.exe"
$Atlas = Join-Path $Venv "Scripts\atlas.exe"
$AtlasMcp = Join-Path $Venv "Scripts\atlas-mcp.exe"
$InstallTarget = "$ExportRootFull[dev]"

Write-Host "Capability Atlas exported-tree verification"
Write-Host "Export root: $ExportRootFull"
Write-Host "Workspace: $WorkRootFull"

if (Test-Path $WorkRootFull) {
    Remove-Item -LiteralPath $WorkRootFull -Recurse -Force
}
New-Item -ItemType Directory -Force -Path $WorkRootFull | Out-Null

Write-Host "`n1. Creating verification virtual environment..."
Invoke-Checked "Create verification virtual environment" { & $PythonExe -m venv $Venv }
Invoke-Checked "Upgrade verification pip" { & $Python -m pip install --upgrade pip }

Write-Host "`n2. Installing exported tree with dev tools..."
Invoke-Checked "Install exported tree" { & $Python -m pip install $InstallTarget }

$env:CAPABILITY_ATLAS_HOME = $AtlasHome

Write-Host "`n3. Checking exported-tree CLI entrypoints..."
Invoke-Checked "atlas --help" { & $Atlas --help }
Invoke-Checked "atlas-mcp --help" { & $AtlasMcp --help }

Write-Host "`n4. Running exported-tree hygiene from installed CLI..."
Invoke-Checked "Exported-tree public hygiene" { & $Atlas security public-hygiene --root $ExportRootFull --all-files }

Write-Host "`n5. Running exported-tree tests..."
Push-Location $ExportRootFull
try {
    Invoke-Checked "Exported-tree tests" { & $Python -m pytest -q }
}
finally {
    Pop-Location
}

Write-Host "`n6. Running exported-tree smoke commands..."
Invoke-Checked "atlas seed" { & $Atlas seed }
Invoke-Checked "atlas eval quality" { & $Atlas eval quality }
Invoke-Checked "atlas security audit" { & $Atlas security audit }
Invoke-Checked "atlas report operator-dashboard" { & $Atlas report operator-dashboard --markdown }

Write-Host "`n7. Writing verification manifest..."
$Files = Get-ChildItem -LiteralPath $ExportRootFull -File -Recurse
$Manifest = [ordered]@{
    verified_at_utc = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    export_root = $ExportRootFull
    workspace = $WorkRootFull
    file_count = $Files.Count
    python_exe = $PythonExe
    install_target = $InstallTarget
    result = "pass"
    rule = "Verifies the clean export as the publishable tree, not the development repository history."
}
$ManifestPath = Join-Path $GeneratedRoot "public_release_export_verify_manifest.json"
$Manifest | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $ManifestPath -Encoding UTF8

Write-Host "`nExport verification complete."
Write-Host "Manifest: $ManifestPath"
