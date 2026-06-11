# Capability Atlas V2 Project Reality Plan

Date: 2026-06-04

## Implementation Status

Status: implemented, hardened, and proof-run on ExampleProject-v2.

Proof artifacts:

- Project reality packet: `prj-example-project-v2-f2776fb788b4`
- Plan intent packet: `plan-example-project-v2-47c70360416d`
- Opportunity matrix: `matrix-example-project-v2-cd38ebfdfef9`
- Human report:
  `C:\path\to\capability-atlas\generated\reports\matrix-example-project-v2-cd38ebfdfef9.md`

Verification:

- `python -m pytest --cov=atlas --cov-report=term-missing`: 123 passed, 88%
  coverage.
- `python -m atlas.cli eval quality`: intentionally stricter now; older saved
  artifacts can fail as `reviewable_with_blockers` instead of receiving a false
  green pass.
- Regenerated ExampleProject opportunity matrix:
  `evaluate_opportunity_matrix_payload(...)`: `decision_ready`, 22/22.
- `python -m atlas.cli security audit`: clean.
- `python -m atlas.cli report v1-readiness --markdown --write`: background
  scheduling is treated as opt-in; an absent or safely disabled scheduled task is
  acceptable for public release.

Hardening completed after the first full output review:

- CLI report output is Windows-safe and no longer crashes on Unicode rendering.
- Expected operator errors return structured user-facing messages with next
  actions instead of raw tracebacks.
- Project-scoped agent context no longer mixes unrelated project evidence by
  default.
- Quality evals separate `decision_ready` output from reviewable-but-blocked
  artifacts.
- Plan-intent extraction is section-aware and stricter about inferred goals,
  gaps, constraints, and success criteria.
- Opportunity rows include `fit_rationale` and `gap_confidence`.
- The human report starts with recommended order and keeps the agent appendix
  optional.

## V2 Name

Project Reality and Opportunity Matrix.

## V2 Goal

Atlas V2 is complete when Atlas can inspect a real local project, compare its
current state and plans against saved research/source candidates, and produce a
ranked, human-usable opportunity matrix.

One line:

> Given a project, Atlas should say what the project really is, what it is trying
> to become, what outside or internal pieces may help, how those pieces fit, what
> risks exist, and what the next proof step should be.

## Why V2 Exists

The ExampleProject trial showed that Atlas V1 can find and save useful external
research, but its synthesis is still too generic when asked how those materials
fit a real project.

Observed V1 strengths:

- outside candidate intake works;
- source safety and trust grading work;
- task queue and generated artifacts work;
- human briefs are useful for narrow research and proof review;
- costs can stay near zero with free/local defaults.

Observed V1 gap:

- Atlas can look online, but it does not yet understand a local project deeply
  enough to make strong project-specific decisions.

V2 fixes that gap by adding a Project Reality Layer.

## Hard Scope Boundary

V2 is not open-ended autonomy. It is a bounded upgrade that makes Atlas useful
for real project scouting.

### In Scope

- Read Inspector output for a target local project.
- Read curated project plan/roadmap docs.
- Use Atlas saved evidence, source reviews, and external candidates.
- Produce ranked opportunity rows.
- Link each row to project-state evidence, plan-intent evidence, and research
  evidence.
- Separate mechanical facts, scanner findings, plan claims, LLM judgments, and
  forecasts.
- Show impact, effort, risk, reuse tier, confidence, plan effect, next action,
  and proof needed.
- Fail quality checks when a broad scouting request produces a generic brief
  instead of ranked actionable rows.
- Keep default cost policy free/local.

### Out Of Scope

- Autonomous broad discovery.
- Auto-changing project plans or project code.
- External code execution or package installation inside target projects.
- Auto-promotion of scanner findings, claims, opportunities, or forecasts.
- Exact improvement percentages unless supported by benchmark or project
  measurement evidence.
- Full V3 master capability registry.
- Full V4 goal assembly.
- Full V5 unsupervised opportunity discovery.

## Product Output

The main V2 artifact is an opportunity matrix:

| Rank | Candidate | Project Gap | Improves | Impact | Effort | Risk | Reuse | Confidence | Next Action |
|---:|---|---|---|---|---|---|---|---:|---|
| 1 | Phoenix/OpenTelemetry | Weak agent traceability | Reviewability and evals | High | Medium | Low-Med | Integrate dependency | 0.78 | Prototype trace export |
| 2 | Promptfoo/PyRIT | Limited adversarial testing | Agent/tool safety | High | Medium | Med | Test harness | 0.74 | Add gated red-team suite |
| 3 | LangGraph HITL | Pause/resume patterns need comparison | Human approval workflows | Medium | High | Med | Reference/adapt | 0.61 | Compare to governance path |

Every row must also carry:

- project evidence refs;
- plan evidence refs;
- Atlas research/source refs;
- security and license status;
- known uncertainty;
- validation plan;
- whether the recommendation changes the project plan, supports it, or warns
  against it.

## Core Objects

### ProjectRealityPacket

A normalized bundle created from Inspector output plus curated project files.

Required sections:

- `project_identity`: name, path, language/runtime, repo type, scan date.
- `scan_profile`: what was included, what was excluded, known scan caveats.
- `architecture_map`: major modules, services, entrypoints, worker paths, agent
  paths, UI surfaces, CLI surfaces, API surfaces.
- `capability_inventory`: detected current capabilities and where they live.
- `runtime_surfaces`: schedulers, background workers, queues, external calls,
  auth boundaries, tool-call boundaries.
- `data_and_state`: databases, files, caches, logs, generated artifacts, state
  stores.
- `security_posture`: current scanner results, verified risks, candidate risks,
  supply-chain state, secrets state, network exposure.
- `quality_posture`: tests, coverage, dead code candidates, hotspots, complexity,
  reliability concerns.
- `hotspots`: files or subsystems that are high-risk or high-change-pressure.
- `known_false_positives`: scanner results that should be downgraded or ignored.
- `verified_findings`: claims already reviewed by a human or trusted process.
- `candidate_findings`: raw scanner or model findings that need review.
- `adoption_constraints`: project-specific constraints that affect tool adoption.
- `upgrade_questions`: questions Atlas should answer with research.
- `evidence_refs`: file/report refs that support the packet.

### PlanIntentPacket

A normalized view of what the project is trying to become.

Required sections:

- active goals;
- roadmap items;
- stated constraints;
- known gaps;
- planned capabilities;
- abandoned/deferred directions;
- success criteria;
- evidence refs to plan docs.

### ExternalCandidateProfile

A normalized profile for a researched external or internal reusable piece.

Required sections:

- capability provided;
- source refs;
- license;
- maturity signals;
- maintenance signals;
- security status;
- prompt-injection/content risk status;
- reuse tier;
- integration surface;
- proof gaps;
- known competitors/alternatives when available.

### OpportunityMatrix

The V2 decision artifact.

Required row fields:

- `rank`;
- `candidate_ref`;
- `candidate_name`;
- `target_project`;
- `project_gap`;
- `plan_goal_refs`;
- `improves`;
- `impact_score`;
- `effort_score`;
- `risk_score`;
- `confidence`;
- `reuse_tier`;
- `plan_effect`;
- `recommended_next_action`;
- `validation_plan`;
- `fit_rationale`;
- `gap_confidence`;
- `missing_proof`;
- `project_evidence_refs`;
- `plan_evidence_refs`;
- `research_evidence_refs`;
- `security_notes`;
- `license_notes`;
- `status`.

Allowed `plan_effect` values:

- `supports_existing_plan`;
- `changes_plan_sequence`;
- `reduces_custom_build`;
- `adds_required_gate`;
- `warns_against_current_plan`;
- `needs_more_research`.

Allowed `status` values:

- `candidate`;
- `needs_review`;
- `approved_for_prototype`;
- `rejected`;
- `adopted`;
- `superseded`.

## Trust Rules

V2 must preserve the Atlas truth model.

- Inspector mechanical facts can be high-trust when extractor proof is present.
- Raw scanner findings are candidate findings until reviewed.
- Plan docs are intent evidence, not proof the feature exists.
- External docs are source evidence, not proof of project fit.
- LLM reasoning can connect evidence into recommendations, but it cannot promote
  facts.
- Forecasts must include assumptions and validation plans.
- Missing proof must be visible.

## Scoring Model

Scores should be simple, explainable, and stable.

### Impact

High impact means the candidate maps to a verified project gap, important plan
goal, security need, developer-speed bottleneck, reliability issue, or major
custom-build reduction.

Impact inputs:

- direct match to project gap;
- direct match to roadmap goal;
- risk reduction;
- effort saved;
- quality improvement;
- future optionality;
- number of affected workflows.

### Effort

High effort means adoption touches many project surfaces, adds operational
burden, requires architecture replacement, needs paid services, or introduces
complex migration work.

Effort inputs:

- dependency/install needs;
- adapter complexity;
- data migration;
- runtime service burden;
- learning curve;
- project coupling;
- test burden.

### Risk

High risk means licensing uncertainty, weak maintenance, supply-chain concerns,
security-sensitive integration, prompt-injection exposure, or unclear trust
boundaries.

Risk inputs:

- license;
- maintenance;
- dependency surface;
- security posture;
- external network behavior;
- code execution surface;
- prompt/content injection exposure;
- mismatch with project trust model.

### Confidence

Confidence is not excitement. It is evidence strength.

Confidence inputs:

- project evidence quality;
- plan evidence quality;
- external source quality;
- source recency;
- security/license certainty;
- fit clarity;
- amount of missing proof.

## Required Workflow

V2 project scouting should run in this order:

1. Create or read an Inspector ProjectRealityPacket.
2. Read curated plan docs into a PlanIntentPacket.
3. Retrieve relevant Atlas source candidates and source reviews.
4. Build candidate-to-gap matches.
5. Score each match for impact, effort, risk, and confidence.
6. Produce an OpportunityMatrix.
7. Render a human decision report.
8. Run quality checks.
9. Save artifacts as `needs_review`.

## Implementation Waves

### Wave 1: Inspector Contract

Goal:

Define the packet Atlas needs from Inspector and support reading existing
Inspector artifact directories.

Build:

- Add `docs/INSPECTOR_ATLAS_CONTRACT.md`.
- Add schema objects for project reality packets and findings.
- Add an Inspector adapter that can read an artifact directory.
- Capture scan caveats, exclusions, and known false positives.
- Store raw scanner findings separately from verified findings.

Acceptance:

- Atlas can read the current ExampleProject Inspector artifact directory.
- The resulting project packet records that the ExampleProject scan included noisy
  surfaces such as artifacts or workspaces when present.
- Raw scanner concerns do not become verified claims.
- Tests cover clean packets, noisy packets, missing fields, and false-positive
  downgrades.

### Wave 2: Project Reality and Plan Intent

Goal:

Make Atlas understand both current project state and intended direction.

Build:

- Add `ProjectRealityPacket` storage/search support.
- Add `PlanIntentPacket` builder from curated docs.
- Add a target-project registry entry for local projects.
- Improve repo inventory exclusions so generated artifacts, snapshots,
  temporary workspaces, and sensitive files do not pollute analysis.
- Link project packets and plan packets to evidence refs.

Acceptance:

- ExampleProject produces a compact project reality packet.
- ExampleProject plan docs produce a compact plan intent packet.
- Atlas can show the difference between "exists in code", "planned", and
  "scanner candidate".
- Tests cover project-specific scoping so one project's evidence does not leak
  into another project's scouting output.

### Wave 3: Opportunity Matrix Builder

Goal:

Replace generic broad-scouting briefs with ranked, project-specific opportunity
rows.

Build:

- Add `OpportunityMatrix` schema and storage.
- Reuse candidate comparison logic where useful.
- Add candidate-to-gap matching using project reality, plan intent, and source
  profiles.
- Add impact/effort/risk/confidence scoring.
- Add plan-effect classification.
- Add validation-plan and missing-proof generation.

Acceptance:

- A ExampleProject scouting run produces ranked rows for Phoenix/OpenTelemetry,
  Promptfoo/PyRIT, OpenAI guardrails/tracing, LangGraph, Temporal, and other
  relevant saved candidates when available.
- Each row names the project gap it maps to.
- Each row includes evidence refs from all relevant layers.
- Weak matches are downgraded or rejected instead of padded into the report.

### Wave 4: Human Report and CLI

Goal:

Make the output useful to a human operator first, and useful to agents second.

Build:

- Add Markdown renderer for opportunity matrices.
- Add CLI commands to run project scouting and render reports.
- Make the report concise, ranked, and decision-oriented.
- Include a separate agent appendix with fuller refs and machine-readable IDs.

Acceptance:

- A human operator can read the first page and understand the actual decisions.
- The report includes no generic "review these files" fallback for broad
  scouting.
- Agent appendix preserves IDs, refs, and proof links.
- Report separates recommendations from unknowns.

### Wave 5: Quality, Security, and Cost Gates

Goal:

Ensure V2 fails loudly when it produces weak or unsafe output.

Build:

- Add quality evaluator rules for broad scouting tasks.
- Require ranked rows for project-upgrade, optimize, scouting, or reuse tasks.
- Require evidence refs across project, plan, and research layers when those
  layers are available.
- Require visible missing proof.
- Extend security audit checks for project packet intake.
- Keep paid API use disabled by default.

Acceptance:

- The old weak ExampleProject-style output fails quality.
- A valid opportunity matrix earns quality approval.
- Unsafe paths, secret-like files, and untrusted external content are blocked or
  downgraded.
- V2 tests run cleanly with free/local defaults.

### Wave 6: ExampleProject Proof Run

Goal:

Prove V2 works on a real project before calling it complete.

Build:

- Run Inspector packet intake for ExampleProject.
- Run plan intent intake for ExampleProject.
- Run project scouting using saved candidates.
- Generate the opportunity matrix and human report.
- Compare output against the earlier weak run.
- Truth-sync docs and readiness report.

Acceptance:

- The ExampleProject report includes ranked actionable opportunities.
- At least five candidate rows are grounded in current ExampleProject state and plan
  intent.
- At least one row changes or improves the plan, not just names a tool.
- At least one row warns against adoption or defers a candidate because effort or
  risk is too high.
- No row claims exact numeric improvement without proof.
- V1 readiness remains clean after V2 additions.

## V2 Done Criteria

V2 is complete when all of these are true:

- Inspector artifact intake works for ExampleProject.
- Project reality and plan intent packets are stored and searchable.
- Broad project scouting produces an OpportunityMatrix, not only a research
  brief.
- Human Markdown report is readable and actionable.
- Quality eval rejects generic scouting output.
- Security audit remains clean.
- Tests cover packet intake, opportunity scoring, report rendering, quality
  rejection, and project isolation.
- An ExampleProject proof run produces a report a human operator considers useful for real planning.

## V2 Stop Rule

After the V2 done criteria pass, stop expanding V2.

New ideas move to V3 or later unless they fix:

- a V2 correctness issue;
- a security issue;
- a report usefulness issue;
- a test failure;
- a truth-sync defect.

## Later Version Notes

These are preserved so V2 does not accidentally absorb them.

### V3: Master Capability Registry

Atlas should maintain a living, deduplicated map of important capability areas
and the best currently known systems, tools, codebases, models, libraries,
patterns, papers, standards, and vendors for each area.

V3 is the point where Atlas stops being only a project-scouting tool and starts
becoming the broader "frontier capability intelligence" layer.

Core idea:

> Given a capability area, Atlas should know the top candidates, why they rank
> that way, when each one should beat the others, how fresh that judgment is,
> and what proof is still missing.

Required objects:

- `SystemProfile`: a canonical record for a tool/system/repo/model/library/API,
  with aliases, sources, maturity, maintenance, license, security posture,
  reuse tier, project refs, and freshness.
- `CapabilityArea`: a master capability record such as "agent observability",
  "prompt-injection testing", "durable workflow orchestration", or "local model
  reasoning".
- `CapabilityRanking`: a ranked shortlist linking one capability area to its
  top candidates.
- `CandidatePosition`: why a candidate is first, second, third, watchlist,
  reference-only, rejected, or superseded.

Each capability area should support:

- top 3 recommended candidates by default;
- deeper longlist only when the area is broad or strategically important;
- context winners, such as:
  - best open source;
  - best local/offline;
  - best lowest cost;
  - best fastest prototype;
  - best mature/enterprise;
  - best for ExampleProject;
  - best for Atlas;
  - best reference-only pattern;
  - best "watch closely, not ready yet";
- freshness policy by category;
- last-reviewed date;
- stale status;
- refresh trigger;
- proof level.

Example:

```text
Capability: Agent Observability

Top candidates:
1. Arize Phoenix
   Best for: open-source tracing/evals and local project adoption.
   Why: strong agent-observability fit and practical integration path.
   Weakness: license/security/adoption surface still needs project review.

2. OpenAI Agents SDK Tracing
   Best for: projects already built around the OpenAI Agents SDK.
   Why: native integration and low conceptual overhead.
   Weakness: narrower ecosystem fit.

3. LangSmith
   Best for: LangChain/LangGraph-heavy projects where SaaS is acceptable.
   Why: mature tracing/eval product.
   Weakness: may conflict with free/local-first constraints.

Context winners:
- Fastest prototype: OpenAI Agents SDK Tracing
- Best open/local candidate: Phoenix
- Lowest dependency risk: minimal custom OpenTelemetry adapter
- Avoid for now: anything requiring broad architecture replacement
```

V3 must also solve overlap and staleness:

- multiple sources can point to the same canonical system;
- new docs, repos, changelogs, benchmarks, and security advisories update the
  same system profile instead of creating duplicate isolated records;
- newer candidates can supersede older candidates;
- stale rankings are visible and should trigger refresh before confident answers;
- rankings can be different for different contexts, not one universal
  leaderboard.

V3 acceptance:

- Atlas can create and update canonical `SystemProfile` records from multiple
  source candidates.
- Atlas can create a `CapabilityArea` with at least three ranked candidates.
- Atlas can explain first, second, and third place, including when lower-ranked
  options are better for a specific project.
- Atlas can mark a ranking stale and queue a refresh task before returning a
  confident result.
- Atlas can connect a V2 project opportunity matrix row to a master capability
  area rather than only to isolated source candidates.

Initial V3 slice implemented on 2026-06-05:

- Added first-class storage for `system_profile`, `capability_area`, and
  `capability_ranking`.
- Added CLI commands for creating capability areas, ranking saved source
  candidates, rendering ranking reports, and summarizing the registry.
- Added `registry seed-baseline`, which seeds starter source candidates and
  ranked shortlists for agent observability, agent safety testing, durable
  workflow orchestration, local model runtime, retrieval/vector memory, browser
  automation, code security scanning, and web app scaffolding.
- Added deterministic candidate ranking with canonicalization, dedupe, context
  winners, freshness windows, proof level, missing proof, security status,
  license status, and "when this loses" explanations.
- Added dynamic stale-ranking detection and a governed `schedule stale-rankings`
  refresh queue so old capability judgments do not silently remain authoritative.
- Added worker execution for queued capability-ranking refresh tasks. Refresh
  outputs produce new advisory rankings/reports and remain `needs_review`.
- Added a human-readable Master Capability Registry overview report with bottom
  line, review order, per-area candidate shortlists, proof gaps, stale warnings,
  and use boundaries for operator review.
- Added optional capability-area match policy fields (`required_terms` and
  `excluded_terms`) plus word/phrase-aware ranking so broad metadata, CI files,
  or unrelated docs do not become false top recommendations.
- Added provider-aware canonical system identities for registry profiles. GitHub
  candidates now collapse by `owner/repo`, Hugging Face candidates by
  `repo_type/repo_id`, and duplicate evidence/source refs accumulate on the same
  profile instead of creating competing duplicate systems.
- Added optional source gathering for stale capability-ranking refreshes. A
  refresh task can now carry approved GitHub or Hugging Face URLs; the worker
  inspects them through read-only adapters, saves unverified source-candidate
  evidence, and rebuilds the ranking as a review-required artifact.
- Tightened idea-alignment behavior so project refs scope the answer without
  becoming scoring terms, global source candidates remain available, unrelated
  project candidates are filtered out, and low-signal idea words do not create
  false confidence.
- Seeded the first local proof area: `caparea-agent-observability`, with the
  current top candidate `Arize-ai/phoenix` for ExampleProject-v2 agent observability.
- Post-v0.1 V3 expansion: test the expanded registry against more real project
  runs and refine capability-area match policies where outputs are too broad or
  too narrow.

### V4: Goal Assembly

Given a target capability, Atlas should assemble a path using current project
capabilities, saved research, master capability rankings, outside candidates,
missing pieces, proof gates, and an adoption sequence.

Example:

> Target: make ExampleProject safely run autonomous research agents in the background.

Expected output:

- target capability;
- existing project pieces;
- missing pieces;
- candidate additions;
- security/proof gates;
- assembly path;
- confidence;
- recommended next research or prototype step.

V4 is close to V2, but starts from a desired capability instead of a general
project improvement scan. After the Master Capability Registry exists, this
becomes more reliable because Atlas can start from ranked capability shortlists
instead of raw research candidates.

Initial V4-lite slice implemented on 2026-06-05:

- Added `goal_assembly` artifacts.
- Added `project assemble` and `project assembly` CLI commands.
- Goal assemblies now combine project reality, plan intent, latest opportunity
  matrix rows, matching capability areas, and current capability rankings.
- Opportunity matrix rows can link to `capability_area_refs`, creating the bridge
  from project-specific recommendations back into the Master Capability Registry.
- Seed proof on ExampleProject-v2: target capability "agent observability and tracing
  for ExampleProject agent runs" identifies existing OpenTelemetry dependencies,
  chooses `Arize-ai/phoenix` as the first ranked candidate, and records proof,
  license, and security gates before adoption.
- Post-v0.1 V4 expansion: richer target parsing, stronger project-piece
  matching, optional queueing of suggested research tasks, and better handling
  when several capability areas must be assembled together.

### V5: Opportunity Discovery

Atlas should proactively look across saved pieces and projects to find useful
matches, overlaps, combinations, and consolidation opportunities without being
given a specific target.

Example outputs:

- this internal capability could help another project;
- these two external systems combine into a larger capability;
- this planned custom system overlaps with an existing library;
- this project has duplicated capability with another project;
- this research area has become valuable enough for a focused run.

V5 requires stronger capability ontology, local reasoning, confidence controls,
freshness controls, and higher-quality library data.

### V6 Or Later: Stronger Persistent Intelligence

Potential later work:

- stronger local reasoning models;
- semantic/vector memory;
- monitored source refresh;
- richer product/comps/business intelligence;
- broader multi-project capability graph;
- governed background discovery lanes;
- deeper integration with build agents.

None of these are part of V2.
