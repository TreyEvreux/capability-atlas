# Inspector To Atlas Contract

Date: 2026-06-04

## Purpose

Inspector gives Atlas the live project-reality layer. Atlas combines that with
curated plan docs and saved research candidates to produce project-specific
opportunity matrices.

Inspector output is evidence, not automatic truth.

## Atlas Trust Rules

- Mechanical facts with extractor proof can be high-trust.
- Raw scanner findings are candidate findings until reviewed.
- Plan docs are intent evidence, not implementation proof.
- Atlas recommendations stay `needs_review` until a human or governed verifier
  promotes them.
- Scanner false positives must be visible and reusable.

## Required Packet Sections

Inspector should eventually emit a compact JSON packet with these sections:

- `project_identity`: project name, path, repo type, language/runtime, commit,
  scan date.
- `scan_profile`: included roots, excluded roots, files scanned, analyzers run,
  tool status, limitations, errors, caveats.
- `architecture_map`: modules, entrypoints, worker paths, agent paths, UI/API/CLI
  surfaces, service boundaries.
- `capability_inventory`: detected project capabilities and where they live.
- `runtime_surfaces`: schedulers, queues, background workers, tool-call
  boundaries, external network calls, approval gates.
- `data_and_state`: databases, local files, caches, generated artifacts, logs,
  state stores.
- `security_posture`: secrets, Semgrep, SCA/OSV, auth surfaces, taint flows,
  supply-chain state, prompt-injection surfaces.
- `quality_posture`: tests, coverage, dead-code candidates, duplicates,
  complexity, hotspots, reliability concerns.
- `hotspots`: high-risk or high-change-pressure files/subsystems.
- `known_false_positives`: scanner findings that should be downgraded.
- `verified_findings`: human/system-reviewed findings.
- `candidate_findings`: raw scanner/model findings needing review.
- `adoption_constraints`: architecture, cost, security, licensing, or operational
  constraints that affect external adoption.
- `upgrade_questions`: questions Atlas should answer with research.
- `evidence_refs`: file/report refs that support the packet.

## Current Atlas Adapter

Until Inspector emits the compact packet directly, Atlas reads existing artifact
directories through:

```powershell
python -m atlas.cli adapter inspector <artifact_dir> --project-ref <project> --save
```

The adapter currently summarizes:

- `trust_envelope.json`
- `analysis_status.json`
- `strategic_review.json`
- `health_score.json`
- `dependency_scan.json`
- security/SCA/secrets/Semgrep summaries when available

Large graph/model files are not copied into Atlas. They remain source refs.

## Noisy Scan Handling

Atlas should downgrade confidence when scans include or may include:

- artifacts;
- generated outputs;
- temporary workspaces;
- cloned external repos;
- tests treated as product code;
- old snapshots;
- local credentials/config files.

Inspector should record exclusions explicitly so Atlas can tell whether a scan is
clean project reality or broad exploratory evidence.

## Desired Future Inspector Output

Preferred file:

`atlas_project_reality_packet.json`

That file should already be compact, normalized, and safe for Atlas ingestion.
Atlas should not need to parse multi-megabyte call graphs for routine scouting.
