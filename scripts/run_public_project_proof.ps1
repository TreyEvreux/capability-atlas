param(
    [string]$PythonExe = "python"
)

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

$ProjectRef = "PublicProofProject"
$AtlasHome = Join-Path $RepoRoot "generated\public_project_proof_workspace"
$FixtureRoot = "examples\public_project_proof"
$InspectorArtifacts = Join-Path $FixtureRoot "inspector_artifacts"
$PlanPath = Join-Path $FixtureRoot "PLAN.md"
$SourceCandidateDir = Join-Path $FixtureRoot "source_candidates"
$EvidenceDir = Join-Path $AtlasHome "data\evidence"

Write-Host "Atlas public project proof"
Write-Host "Repository: $RepoRoot"
Write-Host "Project ref: $ProjectRef"
Write-Host "Proof workspace: $AtlasHome"

if (-not $AtlasHome.StartsWith((Join-Path $RepoRoot "generated"))) {
    throw "Proof workspace must stay under the ignored generated folder."
}
if (Test-Path $AtlasHome) {
    Remove-Item -LiteralPath $AtlasHome -Recurse -Force
}

New-Item -ItemType Directory -Force -Path $EvidenceDir | Out-Null
Copy-Item -Path (Join-Path $SourceCandidateDir "*.json") -Destination $EvidenceDir -Force
$env:CAPABILITY_ATLAS_HOME = $AtlasHome

Write-Host "`n1. Importing Inspector-compatible project reality..."
Invoke-Checked "Import Inspector-compatible project reality" { & $PythonExe -m atlas.cli adapter inspector $InspectorArtifacts --project-ref $ProjectRef --save }

Write-Host "`n2. Importing plan intent..."
Invoke-Checked "Import plan intent" { & $PythonExe -m atlas.cli project plan-intent $PlanPath --project-ref $ProjectRef --save }

Write-Host "`n3. Creating capability areas..."
Invoke-Checked "Create observability capability area" { & $PythonExe -m atlas.cli registry area --id caparea-public-agent-observability --name "Public Agent Observability" --description "Tracing and evaluation visibility for agent runs." --keyword "agent observability" --keyword tracing --keyword evals --keyword OpenTelemetry --required-term tracing --freshness-days 14 --save }
Invoke-Checked "Create safety capability area" { & $PythonExe -m atlas.cli registry area --id caparea-public-agent-safety --name "Public Agent Safety" --description "Prompt-injection and red-team safety checks for tool-using agents." --keyword security --keyword guardrail --keyword prompt --keyword "prompt injection" --keyword red-team --keyword promptfoo --freshness-days 14 --save }
Invoke-Checked "Create workflow capability area" { & $PythonExe -m atlas.cli registry area --id caparea-public-agent-workflow --name "Public Agent Workflow" --description "Durable human approval and workflow persistence for agent systems." --keyword workflow --keyword durable --keyword persistence --keyword human --keyword approval --keyword LangGraph --freshness-days 30 --save }

Write-Host "`n4. Ranking fixture source candidates..."
Invoke-Checked "Rank observability fixture candidates" { & $PythonExe -m atlas.cli registry rank caparea-public-agent-observability --project-ref $ProjectRef --max-candidates 3 --save --markdown }
Invoke-Checked "Rank safety fixture candidates" { & $PythonExe -m atlas.cli registry rank caparea-public-agent-safety --project-ref $ProjectRef --max-candidates 3 --save --markdown }
Invoke-Checked "Rank workflow fixture candidates" { & $PythonExe -m atlas.cli registry rank caparea-public-agent-workflow --project-ref $ProjectRef --max-candidates 3 --save --markdown }

Write-Host "`n5. Building opportunity matrix..."
Invoke-Checked "Build opportunity matrix" { & $PythonExe -m atlas.cli project scout --project-ref $ProjectRef --max-rows 5 --save --markdown }

Write-Host "`n6. Building goal assembly..."
Invoke-Checked "Build goal assembly" { & $PythonExe -m atlas.cli project assemble "agent observability, safety, and workflow upgrade" --project-ref $ProjectRef --save --markdown }

Write-Host "`n7. Human-readable proof reports..."
Invoke-Checked "Render opportunity matrix report" { & $PythonExe -m atlas.cli report opportunity-matrices --markdown }
Invoke-Checked "Render capability registry report" { & $PythonExe -m atlas.cli report capability-registry --markdown }
Invoke-Checked "Render goal assembly report" { & $PythonExe -m atlas.cli report goal-assemblies --markdown }
Invoke-Checked "Render opportunity discovery report" { & $PythonExe -m atlas.cli report opportunity-discovery --project-ref $ProjectRef --markdown }

Write-Host "`nProof complete. Review generated Markdown reports in generated\public_project_proof_workspace\generated\reports."
