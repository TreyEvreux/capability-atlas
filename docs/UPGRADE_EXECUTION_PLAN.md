# Capability Atlas Upgrade Execution Plan

Date: 2026-06-02

This plan turns the five upgrade waves into implementation-ready work. The goal is
to make Atlas a stronger active research intelligence system before expanding
autonomy.

## North Star

Atlas should not merely store research. It should turn research into reusable,
source-grounded, security-aware decision intelligence:

- what was found;
- what source/evidence supports it;
- what project or goal it helps;
- how it may improve the goal;
- what proof exists;
- what proof is missing;
- what risks/security/licensing constraints apply;
- whether to copy, copy/edit, adapt, reference, reject, or research deeper;
- what exact next action should happen.

## V1 Boundary

The V1 completion contract is maintained in `docs/V1_COMPLETION_CONTRACT.md`.
That document is the stop rule for scope control: after its acceptance gates pass,
new major capabilities move to post-V1 unless they fix a V1 blocker, safety issue,
test failure, or truth-sync defect.

## Open Source v0.1 Target

The first public release target is maintained in
`docs/OPEN_SOURCE_V0_1_PLAN.md`.

Public v0.1 is the release goal for the current overall plan. Internal Atlas
iterations may use different phase/version labels, but v0.1 is the first version
intended for outside users.

Release work must preserve the ability to open-source Atlas safely:

- no private local project assumptions;
- no tracked runtime data;
- no secrets, user-specific paths, or private project names;
- no unreviewed copied external code;
- no dependency adoption without license, security, and open-source compatibility
  review;
- no automatic background install on package install.

## External Alignment

Current agent/research system patterns to align with:

- OpenAI deep research guidance emphasizes multi-source research, structured
  reports, citations, and background execution for long-running tasks:
  https://developers.openai.com/api/docs/guides/deep-research
- OpenAI agent eval guidance emphasizes traces, graders, datasets, and eval runs:
  https://developers.openai.com/api/docs/guides/agent-evals
- Google ADK evaluation criteria cover response quality, tool-use quality,
  hallucination/grounding, and safety rubrics:
  https://adk.dev/evaluate/criteria/
- Anthropic eval guidance emphasizes that agent evals are harder because agents
  call tools, modify state, and compound mistakes over multiple turns:
  https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents

Atlas-specific implication:

- citations/evidence refs must be first-class;
- evals must grade usefulness and grounding, not only command success;
- persistent/background work needs budgets, logs, and safety gates;
- no generated suggestion becomes verified truth without review/promotion.

## Current Baseline

Repository:

`C:\path\to\capability-atlas`

Verified state:

- `118 passed`
- `89%` coverage
- security audit clean
- golden queries pass
- task queue clean
- no active placeholder/stub markers in active code/docs/data

Current strengths:

- source-review reuse grading is genuinely useful;
- task intake and worker execution are security-gated;
- worker creates unverified review artifacts instead of laundering findings into
  truth;
- CLI and narrow MCP surfaces are usable;
- tests cover functionality, stress behavior, and important safety rules.

Current weaknesses:

- opportunity and decision outputs are too thin;
- benefits are prose, not structured forecast hypotheses;
- goal/capability linkage is weak;
- mechanical proof links are incomplete;
- evals grade behavior more than intelligence quality;
- persistent service operation is not hardened yet;
- research adapters are intentionally narrow.

## Execution Rules

1. Do not expand autonomy before output quality and evals improve.
2. Do not add broad web/GitHub research before persistent-service hardening.
3. Do not treat forecasts as facts.
4. Do not auto-promote generated evidence, claims, opportunities, or decisions.
5. Do not add external-code execution or install flows.
6. Preserve backward compatibility for existing data where practical.
7. Every wave must include tests, docs, and a proof command.
8. After each wave, truth-sync:
   - `generated/reports/qa_current_functionality.md`;
   - `generated/reports/full_review_improvement_plan.md` if scope changes;
   - `docs\V1_COMPLETION_CONTRACT.md`;
   - `docs\V2_PROJECT_REALITY_PLAN.md`;
   - `docs\SECURITY.md`;
   - `docs\SERVICE_RUNBOOK.md`.

## Source Utilization Contract

The detailed source-use plan is maintained in `docs/SOURCING.md`.

Build fresh is not the default. Before any major Atlas capability is implemented
or expanded, the work packet must explicitly classify relevant internal and
external sources as:

- `adopt_dependency`;
- `copy_exact`;
- `copy_detach_edit`;
- `reference_pattern`;
- `reference_product`;
- `reject`.

Current source decisions:

- LangGraph: reference durable workflow/checkpoint/HITL patterns now; run a
  dependency spike only if Atlas proves the current file-backed worker cannot
  support multi-day, multi-branch, or human-approval workflows.
- Haystack: reference retrieval/RAG pipeline design now; consider dependency
  only if simple Atlas evidence search fails a measured project-analysis task.
- LlamaIndex: reference document/indexing patterns now; consider dependency only
  if Atlas document ingestion grows beyond simple local intake.
- Continue: reference codebase-aware assistant/context-packaging patterns; allow
  copy/edit only for small Apache-licensed config/schema/test surfaces after
  exact file review.
- OpenHands: reference agent runtime, sandbox, and event-loop design; allow
  copy/edit only for small non-enterprise MIT-licensed utilities after exact file
  and license review.
- Dify, Open WebUI, and Khoj: reference only unless a separate license decision
  approves a narrower use.

No external source is pre-approved for direct copy. Every dependency adoption or
copy/edit action needs a source review card with exact files/packages, license,
security posture, old-system ties, tests, attribution, and rollback plan.

Atlas should preserve the option to open-source the project later. For that
reason, source review cards must assign an open-source release compatibility
class before any dependency adoption, direct copy, or copy/edit work. Unknown,
custom, source-available, noncommercial, branding-restricted, GPL, LGPL, AGPL,
SSPL, Elastic, Polyform, Commons Clause, or additional-condition licenses remain
reference-only unless the owner explicitly accepts the release obligations.

### Reuse Enforcement In Work Packets

Every future implementation packet must include:

- `existing_internal_reuse`: Atlas or internal sibling-tool code to use first;
- `external_dependency_candidates`: packages to adopt instead of rebuilding;
- `copy_candidates`: exact files/functions to copy, or `none`;
- `copy_edit_candidates`: exact surfaces to detach, test, and edit, or `none`;
- `reference_sources`: systems used only for design/product comparison;
- `open_source_compatibility`: release compatibility class and obligations;
- `rebuild_justification`: required when the packet builds fresh.

Acceptance:

- no packet can proceed with a vague "research existing tools" note;
- no packet can copy code from public metadata alone;
- no packet can adopt/copy/edit a source without open-source compatibility
  classification;
- no packet can rebuild a major system without explaining why adoption,
  copy/edit, or pattern adaptation is worse.

## Wave 1: Research Brief v2

### Goal

Make every research output decision-useful and reviewable.

### Product Outcome

An operator should be able to open one brief and know:

- why this matters;
- what project/goal it affects;
- what capability/source is involved;
- what evidence exists;
- what is still unknown;
- what security/license/reuse constraints apply;
- what to do next.

### Build Packets

#### 1.1 Add ResearchBriefV2 schema

Status: complete. `research_brief` is a first-class stored/searchable kind and
`ResearchBriefV2` validates required decision fields, explicit missing proof, and
numeric forecast context.

Likely files:

- `atlas/schemas/core.py`
- new `atlas/research/briefs.py` or upgrade `atlas/research/fit_brief.py`
- tests in `tests/test_research_brief_v2.py`

Fields:

- `id`
- `title`
- `finding`
- `affected_project`
- `linked_goal_refs`
- `linked_capability_refs`
- `source_refs`
- `evidence_refs`
- `source_review_refs`
- `benefit_hypothesis`
- `benefit_type`
- `baseline`
- `assumptions`
- `confidence`
- `evidence_quality`
- `security_status`
- `license_status`
- `reuse_tier`
- `risk_summary`
- `implementation_path`
- `recommended_next_action`
- `validation_plan`
- `missing_proof`
- `follow_up_tasks`
- `created_at`
- `status`

Important distinction:

- `benefit_hypothesis` is not a fact.
- Any numeric improvement forecast must include `baseline`, `assumptions`,
  `method`, `confidence`, and `validation_plan`.

Acceptance:

- schema serializes to stable JSON;
- missing proof is explicit, not omitted;
- forecast-like benefits cannot be marked as verified fact;
- existing fit brief tests still pass or are intentionally migrated.

#### 1.2 Add Markdown renderer

Likely files:

- new `atlas/reports/research_brief.py`
- `atlas/cli.py`
- tests in `tests/test_research_brief_v2.py`

Output sections:

- Finding
- Why It Matters
- Project/Goal Fit
- Evidence
- Benefit Hypothesis
- Security/License/Reuse
- Risks
- Missing Proof
- Recommended Next Action
- Validation Plan
- Follow-Up Research Tasks

Acceptance:

- Markdown is readable without opening JSON;
- empty fields render as "unknown" or "missing proof", not blank ambiguity;
- no irrelevant empty report sections.

#### 1.3 Upgrade worker generation

Likely files:

- `atlas/research/worker.py`
- `atlas/research/fit_brief.py`
- `atlas/store/files.py` if adding `research_brief` kind
- tests in `tests/test_worker_and_safety.py`

Behavior:

- worker writes a v2 research brief for each completed research task;
- brief links evidence, source reviews, related search results, and decision packet;
- worker-generated opportunities use v2 fields;
- worker-generated decision packets include v2 summary fields.

Acceptance:

- isolated worker E2E produces:
  - evidence;
  - source review;
  - research brief v2;
  - opportunity;
  - decision packet;
- all outputs remain `needs_review` or equivalent unverified state;
- unsafe content remains flagged and does not affect recommendation authority.

#### 1.4 Upgrade report surfaces

Likely files:

- `atlas/reports/planning.py`
- `atlas/agent_interface.py`
- `atlas/mcp_server/server.py`
- tests in `tests/test_agent_interface.py`, `tests/test_mcp_server.py`

Behavior:

- `agent context` includes top relevant research briefs;
- reports summarize brief quality and missing proof;
- MCP can read/search briefs but not promote them.

Acceptance:

- a project agent can ask for context and see:
  - relevant capability;
  - opportunity;
  - research brief;
  - missing proof;
  - next action.

### Wave 1 Risks

- Overfitting schema too early.
- Making Markdown verbose but not useful.
- Treating weak forecasts as authoritative.

### Wave 1 Tests

Run:

```powershell
python -m pytest
python -m atlas.cli report all --markdown
python -m atlas.cli agent context "source review" --limit 3
```

New tests:

- schema required fields;
- forecast hypothesis handling;
- Markdown completeness;
- worker E2E brief creation;
- no auto-promotion.

## Wave 2: Intelligence Evals

### Goal

Make Atlas fail thin outputs even when they are technically valid.

### Product Outcome

Atlas should say: "This output is not good enough yet" when a brief lacks
evidence, goal linkage, risk coverage, source grounding, or a real next action.

### Build Packets

#### 2.1 Add quality rubric

Likely files:

- new `atlas/evals/quality.py`
- `atlas/cli.py`
- tests in `tests/test_quality_evals.py`

Rubric fields:

- evidence grounded;
- goal/capability linked;
- benefit hypothesis present;
- forecast has baseline/assumptions/method when numeric;
- risks present;
- security/license/reuse status present;
- next action is specific;
- validation plan exists;
- missing proof explicit;
- no verified claim without trusted evidence.

Scoring:

- 0 = missing;
- 1 = present but weak;
- 2 = strong/actionable.

Acceptance:

- `atlas eval quality` returns:
  - total objects checked;
  - per-object scores;
  - failed rubric fields;
  - overall pass/fail.

#### 2.2 Add known-good and known-bad fixtures

Likely files:

- `tests/fixtures/quality/good_brief.json`
- `tests/fixtures/quality/thin_brief.json`
- `tests/fixtures/quality/unsafe_forecast.json`
- tests in `tests/test_quality_evals.py`

Acceptance:

- good fixture passes;
- thin fixture fails;
- unsafe forecast fails;
- missing evidence is not inferred.

#### 2.3 Add worker-output quality gate

Behavior:

- worker does not block artifact creation if quality is low;
- worker tags low-quality artifacts as `needs_deeper_research`;
- result includes quality score;
- follow-up tasks can be proposed, not automatically queued unless policy allows.

Acceptance:

- low-quality generated brief is visible and actionable;
- system does not hide weak outputs;
- no quality failure promotes or verifies anything.

### Wave 2 Risks

- Eval rubric becoming too subjective.
- Quality scores becoming decorative.
- Accidentally blocking useful partial findings.

### Wave 2 Tests

Run:

```powershell
python -m pytest
python -m atlas.cli eval golden-queries
python -m atlas.cli eval quality
```

New tests:

- rubric scoring;
- pass/fail thresholds;
- known-bad outputs fail;
- worker result includes quality result.

## Wave 3: Goal And Proof Graph

### Goal

Make Atlas connect capabilities, goals, evidence, claims, opportunities, and proof.

### Product Outcome

Atlas should answer:

- "Which goals does this source/capability improve?"
- "Which goals are blocked by missing proof?"
- "Which claims are useful but not verified?"
- "Which capabilities are mechanically proven by exact files/tests?"

### Build Packets

#### 3.1 Add relation records

Likely files:

- `atlas/schemas/core.py`
- new `atlas/store/relations.py`
- new `atlas/graph/query.py`
- tests in `tests/test_relations.py`

Relation fields:

- `id`
- `from_kind`
- `from_id`
- `relation`
- `to_kind`
- `to_id`
- `evidence_refs`
- `claim_refs`
- `confidence`
- `status`
- `created_at`

Relations:

- `satisfies_goal`
- `improves_goal`
- `unblocks_goal`
- `supports_claim`
- `contradicts_claim`
- `reuse_candidate_for`
- `depends_on`
- `mechanically_proven_by`
- `requires_research`

Acceptance:

- relations are stored as first-class data;
- bad object IDs are rejected;
- search/context can include relation summaries.

#### 3.2 Add proof pointers

Likely files:

- `atlas/validation/plan_reality.py`
- `atlas/inventory/repo_inventory.py`
- tests in `tests/test_plan_reality.py`

Proof pointer fields:

- exact source file;
- test file;
- command proving behavior;
- evidence ref;
- source review ref;
- inventory ref.

Acceptance:

- current unknown mechanical proof count drops where exact proof can be linked;
- unknown remains unknown where proof is descriptive;
- no false green.

#### 3.3 Upgrade plan-reality validation

Statuses:

- `missing`
- `modeled`
- `mechanically_proven`
- `evidence_backed`
- `verified`
- `unknown`
- `contradicted`

Acceptance:

- report explains why each status was assigned;
- no status relies solely on name similarity;
- high-trust status requires proof/evidence.

### Wave 3 Risks

- Overbuilding graph machinery.
- Creating relationship noise without proof.
- Making search slower or harder to interpret.

### Wave 3 Tests

Run:

```powershell
python -m pytest
python -m atlas.cli validate plan-reality
python -m atlas.cli agent context "persistent research worker"
```

New tests:

- relation CRUD/read/list/search;
- proof pointer validation;
- no false verified status;
- context includes useful relation summaries.

## Wave 4: Persistent Research Service Hardening

### Goal

Make Atlas safe to run actively and persistently.

### Product Outcome

Atlas can sit in the background, process approved queues, block unsafe tasks, log
what happened, and tell the operator what it did.

### Build Packets

#### 4.1 Dedicated runtime environment plan

Artifacts:

- `docs/SERVICE_RUNBOOK.md`
- optional PowerShell setup script after approval

Rules:

- dedicated virtual environment;
- no shared-environment dependency ambiguity;
- pinned/minimal dependencies;
- clear scanner commands;
- logs outside source code or under `data/logs`.

Acceptance:

- runbook explains setup and rollback;
- no automatic install into project repos.

#### 4.2 Service runner

Likely files:

- new `atlas/research/service_runner.py`
- `atlas/cli.py`
- tests in `tests/test_service_runner.py`

Features:

- loop with interval;
- max tasks per cycle;
- stop file;
- pause file;
- structured run logs;
- health snapshot;
- no infinite unbounded execution in tests.

Acceptance:

- service can run one cycle, multiple bounded cycles, and stop cleanly;
- pause prevents new tasks;
- failures are logged but do not corrupt queue.

#### 4.3 Monitoring and security scans

Likely files:

- `atlas/security/audit.py`
- new `atlas/security/scanners.py`
- `docs/SECURITY.md`
- tests in `tests/test_security_audit.py`

Scans:

- Bandit;
- pip-audit;
- Semgrep once executable/path issue is fixed;
- placeholder/stub scan;
- stale claim scan;
- task queue exposure scan.

Acceptance:

- `security audit` reports last scan timestamps and missing scanner warnings;
- failed scanner is visible, not silently ignored;
- whole-environment pip-audit findings are not confused with project dependency
  findings.

#### 4.4 Quarantine workspace

Likely files:

- new `atlas/security/quarantine.py`
- `docs/SOURCING.md`
- tests in `tests/test_security_hardening.py`

Rules:

- outside code/source candidates land in quarantine metadata first;
- no execution;
- no install;
- no project mutation;
- source review required before copy/adapt.

Acceptance:

- source candidate can be recorded safely;
- unsafe source receives reference/reject tier;
- code content is never executed.

### Wave 4 Risks

- Background service runs too freely.
- Logs become noisy/unusable.
- Security scanners create false confidence if missing.

### Wave 4 Tests

Run:

```powershell
python -m pytest
python -m atlas.cli security audit
python -m atlas.cli worker status
```

New tests:

- bounded service cycle;
- pause/stop behavior;
- scanner result shape;
- quarantine metadata;
- unsafe tasks blocked before and during worker execution.

## Wave 5: Broader Research Adapters

### Goal

Expand research intake beyond manually provided links without sacrificing safety.

### Product Outcome

Atlas can research approved topics, inspect approved sources, compare candidates,
and produce richer briefs without becoming an uncontrolled web/code agent.

### Preconditions

Do not start Wave 5 until:

- Wave 1 brief quality is strong;
- Wave 2 quality evals exist;
- Wave 4 service hardening exists;
- security audit can report scanner state;
- quarantine workflow exists.

### Build Packets

#### 5.1 Adapter interface

Likely files:

- new `atlas/research/adapters/base.py`
- `atlas/research/task_types.py`
- tests in `tests/test_research_adapters.py`

Adapter contract:

- `search(query, budget) -> source candidates`
- `fetch(candidate_id) -> evidence candidate`
- no execution;
- no install;
- source metadata included;
- policy result included.

Acceptance:

- adapters are read/fetch only;
- each result includes source URL/ref, title, excerpt, metadata, and policy state;
- task budgets are enforced.

#### 5.2 Approved-domain web adapter

Features:

- only approved domains or explicit source classes;
- max result count;
- max bytes;
- redirect and URL policy reused;
- source evidence remains unverified.

Acceptance:

- blocked domains/private URLs fail closed;
- results become evidence candidates;
- no auto-promotion.

#### 5.3 GitHub/repo adapter

Status: richer read-only metadata and bounded file-surface pass complete for
public GitHub repositories. Atlas now fetches public repository metadata and
selected repository path listings through the GitHub API without cloning,
installing, importing, or executing code.

Current features:

- inspect public repo metadata and license;
- inspect bounded file surface metadata, including dependency manifests, tests,
  CI workflows, docs, and security files;
- capture adoption and maintenance signals;
- detect archived/disabled/private flags;
- generate advisory source-intelligence scorecard;
- source-review candidate generation;
- no clone/execute by default unless quarantine policy later allows clone-only
  inspection.

Planned extensions:

- release metadata;
- deeper recursive file-surface analysis for repos where bounded listings are
  insufficient;
- dependency/security signals where available;

Acceptance:

- repo candidate receives advisory reuse tier recommendation;
- license unknown is explicit when metadata does not provide it;
- security/dependency unknown is explicit;
- no code execution.

Current implementation captures owner/repo, description, language, topics, stars,
forks, watchers, open issue count, default branch, created/updated/pushed dates,
archived/disabled/private flags, license metadata, dependency manifests, package
ecosystems, test-like file count, CI files, docs files, security files, policy
state, source intelligence score, strengths, weaknesses, and next actions.

#### 5.4 Paper/document adapter

Features:

- ingest explicit papers/docs;
- extract claims, methods, limitations, applicability;
- source refs/citations preserved;
- no unsupported claims.

Acceptance:

- brief cites source refs;
- limitations are included;
- applicability is linked to goals/capabilities where possible.

#### 5.5 Hugging Face Hub adapter

Status: initial implementation complete. Atlas can inspect model, dataset, and
Space metadata through the public Hugging Face Hub API without downloading,
loading, installing, or executing artifacts.

Features:

- parse model, dataset, and Space URLs;
- fetch read-only Hub metadata;
- capture license, task/pipeline tag, library, tags, downloads, likes, and
  modified date when available;
- inspect listed file names for README/model card, safetensors presence, code
  files, and binary/pickle-like weight files;
- attach Hugging Face source candidates to worker evidence/source-review output.
- save adapter candidates as unverified evidence for source-intelligence reports.

Acceptance:

- no model files are downloaded;
- no inference is performed;
- binary or pickle-like weights are flagged for safe-loading review;
- license and security posture remain review inputs, not verified truth.

#### 5.6 Source intelligence scorecard

Status: initial implementation complete. Atlas now normalizes saved source
candidates into an advisory scorecard.

Features:

- score source candidates across policy, license, risk, maintenance, adoption,
  documentation, source-specific safety signals, and proof gaps;
- produce strengths, weaknesses, risk flags, recommended reuse tier, and next
  actions;
- feed scores into candidate comparison;
- surface saved candidates through `atlas report source-intelligence`.

Acceptance:

- score is advisory only;
- no score promotes evidence or claims;
- no score authorizes execution, install, model loading, or project mutation;
- low-proof items remain review candidates.

#### 5.7 Comparison and contradiction detection

Features:

- compare multiple candidates for one goal;
- identify conflicting evidence;
- rank options by fit, risk, proof, cost/effort estimate, and confidence.

Acceptance:

- decision packet includes ranked options;
- contradiction is explicit;
- low-proof option cannot be ranked as verified.

#### 5.8 Idea alignment briefs

Status: initial implementation complete. Atlas can now align a project idea
against saved source candidates and existing Atlas objects without performing new
external research.

Features:

- rank saved source candidates by source intelligence and lexical idea fit;
- cap alignment scores when source proof is still missing;
- include related capabilities, goals, opportunities, evidence, source reviews,
  and decision packets;
- generate a SWOT-style lens;
- list missing proof and recommended next actions;
- write JSON and Markdown idea-alignment reports.

Acceptance:

- idea alignment is advisory only;
- no market claims are verified;
- no evidence or claims are promoted;
- no code/model execution, install, clone, or project mutation is authorized.

#### 5.9 Idea-to-research queue bridge

Status: initial implementation complete. Atlas can now turn an idea-alignment
brief into governed follow-up research task suggestions, and can queue them when
explicitly requested.

Features:

- suggest source-review, dependency-review, security-review, opportunity-scan,
  and proof-plan tasks from idea gaps;
- keep default mode read-only unless `--queue` is used;
- route queued tasks through existing task intake, URL policy, and cost gates;
- skip duplicate active tasks to avoid background queue clutter;
- preserve free/background defaults unless the caller chooses another priority.

Acceptance:

- no task is queued without the explicit queue flag;
- queued tasks still require worker/review promotion before anything becomes
  trusted Atlas knowledge;
- provided links stay bounded by task security policy;
- max cost remains zero by default.

### Wave 5 Risks

- Expanding source intake before safety catches up.
- Citation/source mismatch.
- Comparing sources with incompatible evidence quality.
- Overconfident recommendations from weak public data.

### Wave 5 Tests

Run:

```powershell
python -m pytest
python -m atlas.cli eval quality
python -m atlas.cli security audit
```

New tests:

- adapter budget limits;
- URL/domain policy;
- no execution/no install;
- source metadata completeness;
- comparison packet quality;
- contradiction handling.

## Cross-Wave Acceptance Gates

After every wave:

1. Full tests pass.
2. Security audit is clean or reports only acknowledged warnings.
3. Placeholder/stub scan has no active implementation hits.
4. Queue has no test residue.
5. Docs reflect the new surface.
6. At least one live output is inspected for usefulness.
7. If output quality regresses, stop and fix before expanding scope.

## Work Order

Recommended concrete sequence:

0. Source utilization pass: for the next packet, fill the reuse-enforcement
   fields from `docs/SOURCING.md`.
1. Wave 1.1: schema.
2. Wave 1.2: renderer.
3. Wave 1.3: worker output.
4. Wave 1.4: reports/context/MCP read surface.
5. Wave 2.1: quality rubric.
6. Wave 2.2: fixtures.
7. Wave 2.3: worker quality tagging.
8. Wave 3.1: relations.
9. Wave 3.2: proof pointers.
10. Wave 3.3: upgraded plan-reality.
11. Wave 4.1: service runbook/env.
12. Wave 4.2: bounded service runner.
13. Wave 4.3: scanner/monitoring state.
14. Wave 4.4: quarantine.
15. Wave 5.1: adapter interface.
16. Wave 5.2: approved web adapter.
17. Wave 5.3: GitHub/repo adapter.
18. Wave 5.4: paper/document adapter.
19. Wave 5.5: Hugging Face Hub adapter.
20. Wave 5.6: source intelligence scorecard.
21. Wave 5.7: comparison/contradiction.
22. Wave 5.8: idea alignment briefs.
23. Wave 5.9: idea-to-research queue bridge.

## Definition Of "Steamroll Ready"

This execution plan has been implemented through the public v0.1 release target.
The active release truth is now `docs\OPEN_SOURCE_V0_1_PLAN.md`; new major work
belongs in v0.2+ planning unless it fixes a release blocker, safety issue,
install/test/doc mismatch, or public hygiene issue.

Historical open decisions from before implementation:

- Should quality evals use deterministic rubric checks first, LLM-as-judge later,
  or both?
- Should follow-up tasks from low-quality briefs be proposed only, or can they be
  auto-queued into background/idle after Wave 4?
- Which exact approved domains/sources should Wave 5 web research be allowed to
  use first?
- Should GitHub adapter use installed GitHub connector only, local `gh`, or public
  HTTP metadata first?
- Which source review card should be created first for an exact dependency or
  copy/edit spike?

Recommended defaults:

- `research_brief` is now a first-class stored kind.
- Start quality evals with deterministic rubric checks.
- Propose follow-up tasks only until persistent service hardening is complete.
- Start Wave 5 with explicitly provided/approved domains only.
- Use read-only metadata first for GitHub/repo research; no clone/execute in the
  first adapter slice.
- Start with reference/adapt analysis for LangGraph, Haystack, LlamaIndex,
  Continue, OpenHands, Dify, Open WebUI, and Khoj. Do not copy external files
  until an exact source review card approves them.
