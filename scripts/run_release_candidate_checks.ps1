$ErrorActionPreference = "Stop"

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

$RcRoot = Join-Path $RepoRoot "generated\release_candidate_workspace"
$Venv = Join-Path $RcRoot ".venv"
$AtlasHome = Join-Path $RcRoot "atlas_home"
$PipAuditCache = Join-Path $RcRoot "pip_audit_cache"
$Python = Join-Path $Venv "Scripts\python.exe"
$Atlas = Join-Path $Venv "Scripts\atlas.exe"
$AtlasMcp = Join-Path $Venv "Scripts\atlas-mcp.exe"

Write-Host "Capability Atlas v0.1 release-candidate checks"
Write-Host "Repository: $RepoRoot"
Write-Host "Workspace: $RcRoot"

if (-not $RcRoot.StartsWith((Join-Path $RepoRoot "generated"))) {
    throw "Release-candidate workspace must stay under the ignored generated folder."
}
if (Test-Path $RcRoot) {
    Remove-Item -LiteralPath $RcRoot -Recurse -Force
}
New-Item -ItemType Directory -Force -Path $RcRoot | Out-Null

Write-Host "`n1. Creating clean local virtual environment..."
Invoke-Checked "Create release-candidate virtual environment" { & python -m venv $Venv }
Invoke-Checked "Upgrade release-candidate pip" { & $Python -m pip install --upgrade pip }

Write-Host "`n2. Installing Atlas with dev release-check tools..."
Invoke-Checked "Install Atlas with dev release-check tools" { & $Python -m pip install -e ".[dev]" }

$env:CAPABILITY_ATLAS_HOME = $AtlasHome

Write-Host "`n3. Checking CLI entrypoints..."
Invoke-Checked "atlas --help" { & $Atlas --help }
Invoke-Checked "atlas-mcp --help" { & $AtlasMcp --help }

Write-Host "`n4. Seeding isolated Atlas runtime..."
Invoke-Checked "atlas seed" { & $Atlas seed }
Invoke-Checked "atlas status" { & $Atlas status }

Write-Host "`n5. Gate 1: public repo hygiene..."
Invoke-Checked "Public repo hygiene" { & $Atlas security public-hygiene }
Invoke-Checked "Public hygiene report" { & $Atlas report public-hygiene --markdown }
Invoke-Checked "Check tracked runtime files" { $script:TrackedRuntimeFiles = & git ls-files data generated }
if ($TrackedRuntimeFiles) {
    throw "Tracked runtime files found under data/ or generated/: $($TrackedRuntimeFiles -join ', ')"
}

Write-Host "`n6. Gate 2 and 3: dependency/source/security checks..."
Invoke-Checked "Security audit" { & $Atlas security audit }
Invoke-Checked "Dependency audit" { & $Python -m pip_audit . --format json --desc off --aliases off --progress-spinner off --cache-dir $PipAuditCache }
Invoke-Checked "Bandit scan" { & $Atlas security scan bandit }

Write-Host "`n7. Gate 4: functionality and quality checks..."
Invoke-Checked "Pytest suite" { & $Python -m pytest -q }
Invoke-Checked "Quality eval" { & $Atlas eval quality }
Invoke-Checked "Plan-reality validation" { & $Atlas validate plan-reality }

Write-Host "`n8. Gate 5: human-readable report checks..."
Invoke-Checked "Operator dashboard report" { & $Atlas report operator-dashboard --markdown }
Invoke-Checked "Source intelligence report" { & $Atlas report source-intelligence --markdown }
Invoke-Checked "Capability registry report" { & $Atlas report capability-registry --markdown }
Invoke-Checked "Goal assemblies report" { & $Atlas report goal-assemblies --markdown }
Invoke-Checked "Opportunity discovery report" { & $Atlas report opportunity-discovery --markdown }
Invoke-Checked "V1 readiness report" { & $Atlas report v1-readiness --markdown }

Write-Host "`n9. Gate 6: background safety and cost checks..."
Invoke-Checked "Service status" { & $Atlas service status }
Invoke-Checked "Cost status" { & $Atlas cost status }

Write-Host "`n10. Gate 7: packaging and git state..."
Invoke-Checked "Package metadata" { & $Python -m pip show capability-atlas mcp pytest pip-audit bandit }
Invoke-Checked "Git status" { $script:GitStatus = & git status --short }
if ($GitStatus) {
    throw "Working tree is not clean: $($GitStatus -join '; ')"
}

Write-Host "`n11. Public project proof fixture..."
Invoke-Checked "Public project proof fixture" { & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $RepoRoot "scripts\run_public_project_proof.ps1") -PythonExe $Python }

Write-Host "`n12. Clean new-repo export proof..."
Invoke-Checked "Clean new-repo export proof" { & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $RepoRoot "scripts\create_public_release_export.ps1") -PythonExe $Python }

Write-Host "`n13. Exported-tree install and smoke proof..."
Invoke-Checked "Exported-tree install and smoke proof" { & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $RepoRoot "scripts\verify_public_release_export.ps1") -PythonExe $Python }

Write-Host "`nRelease-candidate checks complete."
