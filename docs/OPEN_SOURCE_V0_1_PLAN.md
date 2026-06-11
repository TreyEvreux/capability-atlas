# Capability Atlas Open Source v0.1 Plan

Date: 2026-06-09

## Release Name

Public release: Capability Atlas v0.1.

Internal development may continue using whatever internal version or phase number
is useful. The first public release is v0.1 regardless of the internal iteration
count.

## Goal

Atlas v0.1 is ready to open-source when it is a usable, local-first research
intelligence system that another technical user can clone, install, run, inspect,
and safely extend without access to private local projects or private runtime
state.

In one line:

> v0.1 ships the first public Atlas: a conservative local research intelligence
> tool for source review, capability mapping, project scouting, and reuse-aware
> planning.

## Product Promise

Atlas v0.1 should help a user answer:

- what useful systems, tools, sources, or capabilities have been found;
- what evidence supports each item;
- what source-review tier applies: full copy, copy/edit, adapt pattern,
  reference only, reject, or research deeper;
- what security, license, proof, and open-source release constraints exist;
- what project or capability a source might improve;
- what next review or proof step should happen.

Atlas v0.1 should not pretend weak evidence is verified truth.

## Shipping Scope

### In Scope

- Local CLI install and usage.
- Generic seed data and examples.
- Evidence, source reviews, claims, goals, opportunities, decision packets,
  research briefs, project reality packets, plan intent packets, opportunity
  matrices, system profiles, capability areas, capability rankings, and goal
  assemblies.
- Source review and reuse tiers.
- Open-source compatibility gate for dependencies and copied/adapted code.
- Read-only external source adapters for approved web, GitHub metadata,
  Hugging Face metadata, explicit documents, and comparisons.
- Governed queue and bounded worker.
- Free-only cost policy by default.
- Operator dashboard and human-readable reports.
- Public hygiene checks.
- Internal security posture audit.
- Optional Windows scheduled-task scripts that are opt-in and documented.
- Project-reality flow using generic Inspector-compatible artifacts and curated
  plan docs.
- Release-grade V2 project-reality scouting on public fixtures.
- Release-grade V3 Master Capability Registry with top options, context winners,
  freshness, and review boundaries.
- Release-grade V4-lite goal assembly from project reality, plan intent,
  opportunity matrices, and capability rankings.
- V5-lite opportunity discovery from already-saved Atlas objects only.

### Out Of Scope

- Autonomous broad web discovery.
- External code execution.
- Installing packages from inspected external sources.
- Loading models from inspected external sources.
- Mutating target projects.
- Auto-promoting generated findings or claims.
- Paid API calls by default.
- Private local-project assumptions.
- Production SaaS deployment.
- Polished full UI.
- Legal guarantee of license compliance.
- Autonomous "frontier map" reasoning that decides broad research direction
  without operator-provided queues, topics, or saved evidence.
- Semantic/vector ranking, local-model synthesis, and sandboxed code/model
  evaluation as release requirements.

## Expanded Product Completion Scope

The safety/release baseline is complete, but v0.1 should not be tagged until the
older concrete Atlas product layers are also finished to a public, usable
standard. This is the bounded open-source target:

1. V2 project reality is release-grade.
   Atlas can ingest Inspector-compatible artifacts and plan intent, compare them
   against saved source candidates, and produce an opportunity matrix that is
   understandable to a person. It must show project gaps, candidate fit, risk,
   license posture, missing proof, validation plan, and whether the candidate
   supports, changes, or warns against the current plan.

2. V3 capability registry is release-grade.
   Atlas can maintain a growing "best known options" map by capability area. It
   must show first, second, and third options when useful, explain why they
   differ, preserve context winners, expose stale rankings, and avoid treating
   old or thin rankings as authoritative.

3. V4-lite goal assembly is release-grade.
   Atlas can take a target capability and assemble a practical path from current
   project reality, plan intent, existing project pieces, opportunity matrices,
   and capability rankings. It must keep proof and security gates visible.

4. V5-lite opportunity discovery is included only as a deterministic report over
   existing Atlas data.
   It may surface stale rankings, registry gaps, duplicate/overlapping systems,
   strong project-candidate matches, and suggested research tasks. It may not
   autonomously browse, install, clone, execute, or claim quantified improvement
   without benchmark evidence.

Everything beyond those four bullets is post-v0.1 or internal planning until the
complete product is shippable.

### Concrete Completion Gates

These gates sit on top of the release checks below:

- `python -m atlas.cli report opportunity-matrices --markdown` returns useful
  public-fixture output.
- `python -m atlas.cli report capability-registry --markdown` returns useful
  public-fixture output and clearly identifies stale or thin areas.
- `python -m atlas.cli report goal-assemblies --markdown` returns useful
  public-fixture output with proof and security gates.
- `python -m atlas.cli report opportunity-discovery --project-ref PublicProofProject --markdown`
  returns a person-readable list of next opportunities from saved Atlas data.
- The public fixture proves the V2/V3/V4/V5-lite loop without committing private
  paths, private project names, generated runtime state, or secrets.

## Open Source Release Gates

v0.1 is not ready until all gates below pass or have an explicit documented
exception.

### Gate 1: Public Repo Hygiene

Required:

- no secrets or secret-like tokens in tracked files;
- no user-specific paths in tracked files;
- no private project names or local-only references in tracked files;
- no tracked runtime data;
- examples use generic paths and generic project names.

Proof:

```powershell
python -m atlas.cli security public-hygiene
python -m atlas.cli report public-hygiene --markdown
```

### Gate 2: License And Source Compatibility

Required:

- top-level project license is chosen and committed;
- third-party dependency licenses are reviewed;
- copied external code list is empty or every copied surface has a source review
  card;
- Apache-2.0 NOTICE obligations are tracked where applicable;
- AGPL/GPL/LGPL/custom/source-available/noncommercial/branding-restricted
  sources remain reference-only unless explicitly accepted;
- source review cards include open-source release compatibility class.

Recommended default:

- prefer MIT or Apache-2.0 for Atlas itself;
- if Apache-2.0 is chosen, include and maintain a NOTICE file when needed.

Proof:

```powershell
python -m atlas.cli security audit
python -m pip_audit . --format json --desc off --aliases off
```

### Gate 3: Security Baseline

Required:

- Atlas does not clone, install, execute, load models, or mutate projects through
  source adapters;
- task intake and worker execution remain security-gated;
- localhost/private-network/file URL blocking remains active for provided links;
- MCP surface remains read-only/status/context plus governed task intake;
- scanner state and quarantine behavior are documented.

Proof:

```powershell
python -m atlas.cli security audit
python -m atlas.cli security scan bandit
```

### Gate 4: Functionality And Regression Proof

Required:

- full tests pass;
- no active placeholder/stub markers in runtime code;
- quality evals pass or report documented accepted blockers;
- current state review is truth-synced.

Proof:

```powershell
python -m pytest -q
python -m atlas.cli eval quality
python -m atlas.cli validate plan-reality
```

### Gate 5: Human Usability

Required:

- README quick start works from a clean clone;
- operator docs explain normal commands without relying on private context;
- service runbook explains install, status, pause, resume, and uninstall;
- operator dashboard is readable by a person;
- source intelligence, capability registry, opportunity matrix, and goal assembly
  reports render as useful Markdown.

Proof:

```powershell
python -m atlas.cli report operator-dashboard --markdown
python -m atlas.cli report source-intelligence --markdown
python -m atlas.cli report capability-registry --markdown
python -m atlas.cli report goal-assemblies --markdown
```

### Gate 6: Background Safety

Required:

- no background task installs automatically during package install;
- scheduled task scripts are opt-in;
- status and uninstall scripts are documented;
- visible PowerShell-window behavior is documented or avoided;
- default cost policy remains free-only.

Proof:

```powershell
python -m atlas.cli service status
python -m atlas.cli cost status
```

### Gate 7: Release Packaging

Required:

- package name and version are correct;
- install command works;
- CLI entrypoints work;
- GitHub repo has clean tracked files;
- generated/runtime data is ignored by default;
- release notes explain known limits.

Proof:

```powershell
pip install -e ".[dev]"
atlas --help
atlas-mcp --help
git status --short
```

## v0.1 Work Packets

### OS-0.1.1 Release Identity And License

Status: complete.

Decision:

- Atlas public v0.1 uses Apache License, Version 2.0.
- The repository includes top-level `LICENSE` and `NOTICE` files.
- Package metadata declares the Apache-2.0 license through `pyproject.toml`.
- README links to the license files and the source-reuse contract.
- No external source files are currently pre-approved for direct copy into Atlas.

Decide and commit:

- top-level `LICENSE`;
- optional `NOTICE`;
- README license section;
- public version label.

Acceptance:

- license choice preserves intended open-source strategy;
- copied external code list is reconciled with `docs/SOURCING.md`.

Proof:

```powershell
python -m atlas.cli security public-hygiene
```

Follow-up:

- OS-0.1.4 still needs the fuller dependency and source ledger for the release
  candidate.

### OS-0.1.2 Public Hygiene Sweep

Status: complete.

Audit tracked files for:

- local/user-specific paths;
- private project names;
- personal names or handles beyond intended public repo ownership;
- secrets or tokens;
- runtime data;
- stale generated reports.

Acceptance:

- public hygiene command is clean;
- any intentionally retained public identifier is documented.

Proof:

```powershell
python -m atlas.cli security public-hygiene
python -m atlas.cli report public-hygiene --markdown
git ls-files data generated
```

Additional manual checks:

- fixed-string tracked-file checks for private project names, prior local plan
  filename, and Windows user-profile path roots returned no matches;
- narrowed token checks for OpenAI, GitHub, Hugging Face, AWS, and private-key
  patterns returned no matches;
- tracked `data/` and `generated/` files returned no matches.

Intentionally retained public-safe references:

- generic placeholder paths such as `C:\path\to\capability-atlas` and
  `C:\path\to\example-project`;
- synthetic example project names used in tests and docs;
- localhost, file URL, credential, token, and secret-like strings used in tests
  and security documentation to prove blocking/redaction behavior;
- public external source names and URLs listed in `docs/SOURCING.md` as
  reference/dependency candidates.

### OS-0.1.3 Clean Install And Quick Start

Status: complete.

Verify from a clean clone:

- editable install;
- seed command;
- dashboard/report commands;
- source adapter dry run;
- service status;
- tests.

Acceptance:

- README quick start matches reality;
- no step assumes private local files.

Proof:

Clean clone source:

```powershell
git clone <public-repo-url> <temp-clean-clone>
```

Clean clone commands verified:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\atlas.exe seed
.\.venv\Scripts\atlas.exe --help
.\.venv\Scripts\atlas.exe status
.\.venv\Scripts\atlas.exe list source_review
.\.venv\Scripts\atlas.exe show decision_packet dp-defer-durable-workflow-engine-p0
.\.venv\Scripts\atlas.exe eval quality
.\.venv\Scripts\atlas.exe security public-hygiene
.\.venv\Scripts\atlas.exe service status
.\.venv\Scripts\atlas.exe cost status
.\.venv\Scripts\atlas.exe report operator-dashboard --markdown
.\.venv\Scripts\atlas.exe report public-hygiene --markdown
.\.venv\Scripts\atlas.exe report source-intelligence --markdown
.\.venv\Scripts\atlas.exe validate plan-reality
.\.venv\Scripts\atlas.exe adapter document sample_source.md --project-ref CleanInstall
.\.venv\Scripts\python.exe -m pytest -q
```

Result:

- clean clone install succeeded;
- console script worked from the venv path;
- seed/status/review/report/security/service/cost/validation commands worked;
- document adapter dry run worked without clone, install, execution, or project
  mutation;
- clean clone tests passed;
- clean clone public hygiene was clean.

README update:

- minimal Quick Start now contains only commands that work without private local
  files;
- project-path, local-doc, network, registry, and MCP examples moved to an
  optional examples section.

### OS-0.1.4 Dependency And Source Ledger

Status: complete.

Create a release-facing ledger for:

- direct Python dependencies;
- optional dev dependencies;
- source candidates used only as reference;
- any copied/adapted external surfaces;
- license and open-source compatibility class.

Acceptance:

- no unknown dependency/source is used in runtime code;
- reference-only systems are clearly marked as not copied.

Artifact:

- `docs/DEPENDENCY_SOURCE_LEDGER.md`

Decision:

- direct runtime dependency: `mcp>=1.23`;
- optional dev dependency: `pytest>=8`;
- clean-clone resolved dependency metadata is recorded in the ledger;
- external systems listed in `docs/SOURCING.md` are documented as reference,
  product comparison, or future dependency/copy-review candidates only;
- no external source files, functions, directories, model files, datasets, or UI
  components are approved as copied/adapted implementation material for Atlas
  public v0.1.

Proof:

```powershell
python -m pip show capability-atlas mcp pytest
python -m pip_audit . --format json --desc off --aliases off
python -m pytest -q
python -m atlas.cli security public-hygiene
python -m atlas.cli security audit
```

### OS-0.1.5 Real Project Proof Without Private Leakage

Status: complete.

Run the project-reality loop on either:

- a synthetic public fixture project; or
- a real project whose output is sanitized before commit.

Acceptance:

- opportunity matrix is human-readable;
- goal assembly is useful;
- no private project data is committed.

Artifact:

- `examples/public_project_proof/`
- `scripts/run_public_project_proof.ps1`

Decision:

- use a synthetic public project fixture for v0.1 release proof;
- isolate proof runtime state under
  `generated\public_project_proof_workspace` through `CAPABILITY_ATLAS_HOME`;
- seed only generic Inspector-compatible artifacts, plan intent, capability
  areas, and public source candidates;
- write proof reports into ignored generated output, not tracked release files.

Proof:

```powershell
.\scripts\run_public_project_proof.ps1
python -m pytest tests\test_goal_assembly.py -q
git ls-files data generated
```

Result:

- opportunity matrix ranked Phoenix OpenTelemetry, Promptfoo red-team, and
  LangGraph human-in-the-loop persistence against a synthetic project reality
  and plan intent;
- matrix output gave a human-readable recommended order, proof gaps, security
  notes, license notes, and next actions;
- goal assembly detected the existing OpenTelemetry dependency, followed the
  matrix's recommended order, and preserved proof/security gates;
- a regression test now protects the assembly from leading with an
  avoid-for-now candidate when the opportunity matrix has a better first step;
- tracked `data/` and `generated/` files returned no matches.

### OS-0.1.6 Release Candidate Verification

Status: complete.

Run the full release proof checklist.

Acceptance:

- all gates pass;
- release notes list limits honestly;
- repository is ready for the v0.1 tag.

Artifact:

- `docs/RELEASE_NOTES_V0_1.md`
- `scripts/run_release_candidate_checks.ps1`

Decision:

- run release-candidate checks in an isolated generated workspace with its own
  temporary virtual environment;
- include `pip-audit` and `bandit` in the optional `dev` extra so release checks
  do not depend on globally installed tools;
- make `atlas-mcp --help` a real non-blocking entrypoint check;
- keep public project proof output in ignored generated workspaces;
- run the clean new-repo export proof from the same release-candidate script;
- install and smoke-test the exported tree as the publishable source tree.

Proof:

```powershell
.\scripts\run_release_candidate_checks.ps1
python -m pytest tests\test_mcp_server.py tests\test_goal_assembly.py -q
python -m atlas.mcp_server.server --help
```

Result:

- clean local virtual environment install passed with `.[dev]`;
- `atlas --help` and `atlas-mcp --help` both returned without starting a long
  running server;
- public hygiene was clean;
- dependency audit reported no known vulnerabilities;
- Bandit reported clean;
- full pytest suite passed inside the release-candidate workspace;
- quality eval passed in the isolated release-candidate runtime;
- plan-reality validation passed;
- operator, source-intelligence, capability-registry, and goal-assembly
  Markdown report commands completed;
- service status and cost status completed with free-only policy;
- public project proof fixture completed;
- clean new-repo export completed and exported-tree hygiene was clean;
- exported tree installed, ran tests, and completed smoke commands.
- release-candidate runner now checks external command exit codes explicitly and
  includes the v1-readiness report.

### OS-0.1.7 Expanded Product Completion

Status: complete.

Complete the concrete older plan layers that are already part of Atlas's product
shape, without adding broad autonomous discovery or local-model reasoning as
release blockers.

Acceptance:

- V2 public project opportunity matrix remains useful to a human;
- V3 capability registry report shows ranked options, staleness, and review
  boundaries;
- V4-lite goal assembly shows existing pieces, candidate pieces, proof gates,
  security gates, and suggested research;
- V5-lite opportunity discovery produces deterministic next opportunities from
  saved objects only;
- project-filtered proof commands do not require private local data.

Proof:

```powershell
.\scripts\run_public_project_proof.ps1
python -m atlas.cli report opportunity-matrices --markdown
python -m atlas.cli report capability-registry --markdown
python -m atlas.cli report goal-assemblies --markdown
python -m atlas.cli report opportunity-discovery --project-ref PublicProofProject --markdown
python -m pytest tests\test_opportunity_discovery.py tests\test_goal_assembly.py tests\test_capability_registry.py -q
```

Result:

- public project proof now writes opportunity-matrix, capability-registry,
  goal-assembly, and opportunity-discovery Markdown reports;
- opportunity discovery surfaced deterministic next moves from saved fixture
  data: project-candidate matches, assembly proof gaps, and suggested research
  tasks;
- focused opportunity-discovery tests passed;
- full pytest suite passed;
- public hygiene scan was clean against tracked files.

### OS-0.1.8 Clean New-Repo Export

Status: complete.

Because the development repository history may contain old private material, the
public release should be created as a new repository from a clean current-tree
export, not by pushing or transferring the old Git history.

Required:

- export only tracked files from the chosen release commit;
- include no `.git` history in the export;
- include no ignored runtime folders such as `data/` or `generated/`;
- scan the exported tree directly, not only the development repo's tracked file
  list;
- publish the new public repo from the clean export tree after final review.

Proof:

```powershell
.\scripts\create_public_release_export.ps1
python -m atlas.cli security public-hygiene --root generated\public_release_export --all-files
```

Acceptance:

- export script fails if the working tree is dirty;
- exported tree public hygiene status is `clean`;
- export manifest is written under ignored `generated/`;
- no release files require current-repo Git history.

Result:

- `scripts/create_public_release_export.ps1` created a tracked-tree export under
  ignored `generated\public_release_export`;
- export contained no `.git` history;
- exported-tree public hygiene scan was clean;
- export manifest was written under ignored `generated`;
- `scripts/run_release_candidate_checks.ps1` now includes this export proof as
  Gate 12.

### OS-0.1.9 Exported-Tree Install Proof

Status: complete.

The exported tree must work as the future public repository source tree. This
gate catches cases where the development repo passes checks but the clean export
is missing tests, scripts, package metadata, or runtime assumptions.

Required:

- create a fresh verification virtual environment outside the export tree;
- install the exported tree with `.[dev]`;
- run `atlas --help` and `atlas-mcp --help` from the exported install;
- run exported-tree public hygiene from the installed CLI;
- run the exported tree's pytest suite from the exported tree root;
- run representative smoke commands with an isolated Atlas home.

Proof:

```powershell
.\scripts\verify_public_release_export.ps1
.\scripts\run_release_candidate_checks.ps1
```

Acceptance:

- exported-tree install succeeds;
- exported-tree tests pass;
- exported-tree public hygiene is clean;
- smoke commands complete without needing the development repo's runtime data;
- verification manifest is written under ignored `generated/`.

Result:

- `scripts/verify_public_release_export.ps1` installs and tests the exported
  tree;
- `scripts/run_release_candidate_checks.ps1` now includes this proof as Gate 13.

### OS-0.1.10 Fail-Closed Release Runner

Status: complete.

The release-candidate runner must fail when any required command fails. This is
especially important on Windows PowerShell, where external native command
failures are not always fatal merely because `$ErrorActionPreference` is `Stop`.

Required:

- wrap each release-candidate command with explicit exit-code checking;
- fail if tracked runtime files appear under `data/` or `generated/`;
- fail if the working tree is dirty before creating the clean export;
- run the public project proof with the release-candidate virtual environment's
  Python;
- include `v1-readiness` in the human-readable release reports.

Proof:

```powershell
.\scripts\run_public_project_proof.ps1 -PythonExe python
.\scripts\run_release_candidate_checks.ps1
```

Acceptance:

- public fixture proof fails on any failed subcommand;
- release-candidate runner fails on any failed subcommand;
- v1-readiness reports `v1_complete_ready`;
- clean export and exported-tree verification still pass.

Result:

- `scripts/run_release_candidate_checks.ps1` now uses explicit command checks;
- `scripts/run_public_project_proof.ps1` accepts `-PythonExe` and uses explicit
  command checks;
- the release-candidate runner includes the v1-readiness report.

## Source Reuse Rule For v0.1

No external source code is pre-approved for direct copy into v0.1.

For v0.1, external systems are used as:

- dependency candidates only after review;
- copy/edit candidates only after exact file review;
- reference patterns and product comparisons by default.

The current default source posture is:

- LangGraph: reference/adapt pattern; possible future dependency spike.
- Haystack: reference/adapt retrieval patterns; possible future dependency spike.
- LlamaIndex: reference/adapt ingestion/indexing patterns; possible future
  dependency spike.
- Continue: reference developer-context patterns; possible small copy/edit only
  after exact review.
- OpenHands: reference runtime/sandbox patterns; possible small non-enterprise
  utility copy/edit only after exact review.
- Dify, Open WebUI, Khoj: reference-only for v0.1.

## Versioning Rule

Internal version numbers and public release numbers are separate.

- Internal versions can continue tracking planning phases.
- Public v0.1 is the first release intended for outside users.
- Public v0.2 should only start after v0.1 gates are met and the v0.1 release is
  tagged or explicitly deferred.

## Stop Rule

When all v0.1 gates pass, stop adding pre-release scope. New major ideas move to
v0.2+ unless they fix:

- a release blocker;
- a public hygiene issue;
- a security issue;
- a license/open-source compatibility issue;
- a broken install/test/doc path.
