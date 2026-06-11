# Capability Atlas v0.1 Release Notes

Date: 2026-06-09

Capability Atlas v0.1 is the first public release target for Atlas: a
local-first research intelligence system for source review, capability mapping,
project scouting, and reuse-aware planning.

## What Ships

- Local CLI install and usage through `atlas`.
- Read-only/task-intake MCP server through `atlas-mcp`.
- Evidence, claims, goals, opportunities, source reviews, decision packets,
  research briefs, system profiles, capability areas, capability rankings,
  project-reality packets, plan-intent packets, opportunity matrices, and goal
  assemblies.
- Source-review tiers: full copy, copy/edit, adapt pattern, reference only,
  reject, and research deeper.
- Public-safe seed data and a public project proof fixture.
- Read-only external adapters for governed web, GitHub metadata, Hugging Face
  metadata, explicit document, and comparison intake.
- Free-only cost policy by default.
- Public hygiene, security audit, Bandit, and pip-audit release checks.
- Optional Windows scheduled-task scripts; no background task installs
  automatically.
- Human-readable opportunity discovery from saved Atlas data, including stale
  rankings, registry gaps, project-candidate matches, assembly proof gaps,
  suggested research tasks, and duplicate source candidates.

## Known Limits

- Atlas does not autonomously perform broad web discovery in v0.1.
- Atlas does not execute external code, install inspected packages, load models,
  mutate target projects, or promote claims automatically.
- Worker outputs and generated research artifacts remain review material until a
  human or governed process promotes specific claims.
- Source adapters collect bounded metadata and text evidence; they do not prove
  that a source is safe to copy or adopt.
- Capability rankings are advisory deterministic rankings, not expert or legal
  certification.
- Opportunity discovery is deterministic and advisory. It reads saved Atlas data
  only; it does not autonomously browse, clone, install, execute code, load
  models, mutate projects, or promote claims.
- License and open-source compatibility notes are engineering review aids, not
  legal advice.
- The UI is CLI/report-first. A polished graphical UI is out of scope for v0.1.
- Background operation is Windows-oriented and opt-in.
- Paid API calls are blocked by default; local/free work is the default path.

## Source-Reuse Boundary

No external source files, functions, directories, model files, datasets, or UI
components are pre-approved for direct copy into Atlas v0.1.

External systems documented in Atlas are reference sources, product comparisons,
future dependency candidates, or future copy/edit candidates only after exact
surface review.

## Release Proof

The release-candidate proof runner is:

```powershell
.\scripts\run_release_candidate_checks.ps1
```

That runner performs install, tests, security checks, dependency audit, Bandit,
human-readable report checks, the public project proof fixture, the clean
new-repo export proof, and an install/test smoke pass from the exported tree
itself. Required subcommands are checked explicitly so the runner fails closed
instead of continuing after a failed external command.

The public project proof runner is:

```powershell
.\scripts\run_public_project_proof.ps1
```

Both write runtime output into ignored `generated/` workspaces. The
release-candidate runner invokes the public proof with its isolated virtual
environment's Python executable.

## Public Repository Creation

The public v0.1 repository should be created from a clean exported tree, not from
the development repository's old Git history.

Dry-run export command:

```powershell
.\scripts\create_public_release_export.ps1
.\scripts\verify_public_release_export.ps1
```

The script writes a tracked-file export to
`generated\public_release_export`, scans that exported tree for public hygiene
issues, and writes an ignored manifest to
`generated\public_release_export_manifest.json`.

The verifier installs that exported tree in a fresh virtual environment, runs
the exported tests, and writes
`generated\public_release_export_verify_manifest.json`.
