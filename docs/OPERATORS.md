# Operator Notes

Core commands:

```powershell
python -m atlas.cli seed
python -m atlas.cli inventory "C:\path\to\example-project" --project-id example-project-v2
python -m atlas.cli status
python -m atlas.cli search "source review"
python -m atlas.cli report all --write --markdown
```

Expected baseline output:

- source-review cards under `data/source_reviews/`
- seed objects under `data/`
- ExampleProject inventory under `generated/inventories/example-project-v2/`
- one decision packet under `data/decision_packets/`

## Queue Controls

Add and inspect tasks:

```powershell
python -m atlas.cli task add "Review durable worker options for Atlas" --type source_review --priority background
python -m atlas.cli task status
python -m atlas.cli task list
python -m atlas.cli task next
```

Inspect one task:

```powershell
python -m atlas.cli task show task_abc123
python -m atlas.cli task history task_abc123
```

Cancel or requeue:

```powershell
python -m atlas.cli task cancel task_abc123 --reason "No longer needed"
python -m atlas.cli task requeue task_abc123 --reason "Need another pass"
```

Task priority order:

1. `urgent`
2. `stale_recheck`
3. `normal`
4. `background`
5. `idle`

## Link Review

Atlas can process explicitly provided links as untrusted data:

```powershell
python -m atlas.cli task add "Review this source for Atlas" --type link_review --priority normal --link "https://example.com"
python -m atlas.cli task run
```

The worker will:

- run a security gate before execution;
- fetch a capped excerpt;
- scan for prompt-injection red flags;
- store unverified evidence;
- create conservative source-review cards;
- create a fit brief/opportunity;
- create a decision packet marked `needs_review`.

It will not execute code, install packages, or promote claims.

## Worker Controls

Run a bounded worker loop:

```powershell
python -m atlas.cli worker run-loop --max-tasks 3
```

Check worker and queue state:

```powershell
python -m atlas.cli worker status
```

Pause before starting new work:

```powershell
python -m atlas.cli worker pause --reason "Reviewing outputs"
```

Resume:

```powershell
python -m atlas.cli worker resume
```

The pause control is file-backed at `data/control/worker_pause.json`. If the pause
file exists, `task run` and `worker run-loop` will not start new work.

Worker outputs are always review artifacts. They remain `needs_review` and are not
promoted into verified truth automatically.

## Review Controls

List artifacts that need a human/governed decision:

```powershell
python -m atlas.cli review list
```

Mark a review outcome:

```powershell
python -m atlas.cli review mark decision_packet dp-defer-durable-workflow-engine-p0 --status accepted --reason "Useful first packet"
python -m atlas.cli review mark opportunity opp-atlas-reuse-sample_project-fit-briefs --status deferred --reason "Revisit after worker slice"
```

Allowed statuses:

- `needs_review`
- `accepted`
- `rejected`
- `deferred`
- `superseded`

Every review mark writes an append-only event to `data/audit/audit_log.jsonl`.
Review marking is not full claim promotion. It records a governed decision on an
artifact so later work can see what happened and why.

## Promotion Controls

Promotion is stricter than review marking. It upgrades specific evidence or claims
into a verified trust tier and records an audit event.

List unverified evidence and claims:

```powershell
python -m atlas.cli promote list
```

Promote evidence after review:

```powershell
python -m atlas.cli promote evidence ev-example --tier system_verified --reason "Source checked and accepted"
```

Promote a claim only after its evidence is already trusted:

```powershell
python -m atlas.cli promote claim claim-example --tier system_verified --reason "Evidence supports this claim" --confidence high
```

Claim promotion rules:

- claims must have `evidence_refs`;
- referenced evidence must exist;
- referenced evidence must already be `system_verified` or `operator_verified`;
- forecast claims must include `baseline`, `assumptions`, `method`, and
  `validation_plan`.

Promotion writes audit events to `data/audit/audit_log.jsonl`.

## Project/Agent Interface

Agents can request read-only context without needing to know the whole Atlas CLI:

```powershell
python -m atlas.cli agent context "source review" --project-ref ExampleProject --limit 5
```

By default, unverified evidence/claims are filtered from search results. To include
them visibly marked:

```powershell
python -m atlas.cli agent context "source review" --include-unverified
```

Agents can also submit research tasks through the governed queue:

```powershell
python -m atlas.cli agent request "Research options for project blocker" --priority urgent --requested-by ExampleProject --project-ref ExampleProject
```

This is the current P2-lite contract. It is intentionally CLI/file-backed so it can
be tested before wrapping it as MCP tools.

## MCP Server

Start the Atlas MCP server over stdio:

```powershell
python -m atlas.mcp_server.server
```

After editable install, the script entry point is:

```powershell
atlas-mcp
```

Current MCP tools:

- `atlas_health`
- `search_atlas`
- `get_atlas_object`
- `get_agent_context`
- `request_research`
- `list_research_queue`
- `get_research_task`
- `validate_plan`
- `list_review_items`
- `get_scheduler_status`

MCP deliberately does not expose claim promotion, review marking, package install,
code execution, local file ingestion, or project-repo mutation tools.

## Local Document Ingestion

Ingest explicit local docs as evidence:

```powershell
python -m atlas.cli ingest local-docs "C:\path\to\notes.md" --project-ref "Capability Atlas"
python -m atlas.cli ingest local-docs "C:\path\to\folder" --recursive --max-files 25
```

Allowed extensions:

- `.md`
- `.txt`
- `.rst`
- `.json`
- `.yaml`
- `.yml`
- `.toml`

Files are capped at 256 KB each. Ingestion creates evidence and ledger records only.
It does not create claims, execute code, or promote anything automatically.

## Stale And Idle Scheduling

Show scheduler status:

```powershell
python -m atlas.cli schedule status
```

Queue stale claim rechecks:

```powershell
python -m atlas.cli schedule stale-rechecks --limit 10
```

Queue stale capability-ranking refreshes:

```powershell
python -m atlas.cli schedule stale-rankings --limit 10
```

Queue stale capability-ranking refreshes with approved current sources:

```powershell
python -m atlas.cli schedule stale-rankings --limit 1 --source https://github.com/microsoft/playwright
```

Run the queued refreshes:

```powershell
python -m atlas.cli worker run-loop --max-tasks 1
```

The worker can inspect approved GitHub or Hugging Face refresh sources through
read-only metadata adapters before rebuilding the ranking. It creates unverified
evidence, a new capability ranking, and a Markdown report, then marks the task
`needs_review`. The refreshed ranking is advisory until reviewed; it does not
promote evidence, authorize source reuse, clone repositories, install packages,
load models, or execute external code.

Add an approved idle topic and queue one idle task:

```powershell
python -m atlas.cli schedule idle-topic "Research approved idle area" --project-ref "Capability Atlas" --reason "Approved by operator"
python -m atlas.cli schedule idle --limit 1
```

Scheduling only adds inspectable queue records. It does not run work automatically.

## Security Audit

Run the internal posture report:

```powershell
python -m atlas.cli security audit
python -m atlas.cli security public-hygiene
```

The report checks:

- risky evidence and risk flags;
- source-review security/license follow-up;
- task queue link exposure;
- scheduler surface;
- MCP write-tool exposure;
- URL policy fail-closed checks.
- whether task intake and worker execution are both using the task security gate.
- tracked public repository hygiene.

The public-hygiene check scans tracked Git files for local paths, personal
identifiers, private project references, secret-like tokens, and accidental
tracked runtime data under `data/` or `generated/`.

For the public v0.1 release, create a clean export for the new repository and
scan the exported tree directly:

```powershell
.\scripts\create_public_release_export.ps1
.\scripts\verify_public_release_export.ps1
python -m atlas.cli security public-hygiene --root generated\public_release_export --all-files
```

Use that exported tree for the new public repo after final review. Do not publish
the development repository's old Git history if that history may contain private
material.

For external scanners:

```powershell
python -m bandit -r atlas -f json
python -m pip_audit . --format json --desc off --aliases off
```

## Plan-Vs-Reality Validation

Run the conservative validator:

```powershell
python -m atlas.cli validate plan-reality
python -m atlas.cli validate plan-reality --project-ref "Capability Atlas"
```

The validator checks:

- whether project goals have modeled capability matches;
- whether internal capabilities have mechanical source proof when `source_ref` is a
  path;
- whether descriptive source references should be treated as `unknown` rather than
  passed.

Important rule:

```text
Missing mechanical proof is unknown, not green.
```

## Reports

```powershell
python -m atlas.cli status
python -m atlas.cli search "source review"
python -m atlas.cli report operator-dashboard --markdown
python -m atlas.cli report public-hygiene --markdown
python -m atlas.cli report opportunity-discovery --markdown
python -m atlas.cli report all --write --markdown
```

The operator dashboard is the recommended first command before starting or
resuming Atlas work. It summarizes the queue, review backlog, stale rankings,
stale claims, security posture, cost posture, worker/service controls, and the
next concrete command to run.

The opportunity-discovery report is the recommended second command when you want
to decide what to work on next. It reads saved Atlas objects and surfaces stale
rankings, registry gaps, strong project-candidate matches, goal-assembly proof
gaps, suggested research tasks, and repeated source candidates. It is advisory:
it does not browse, clone, install, execute code, load models, mutate projects,
or promote claims.

For a focused project pass, filter it:

```powershell
python -m atlas.cli report opportunity-discovery --project-ref PublicProofProject --markdown
```

## Capability Registry Baseline

Seed starter capability areas, advisory source candidates, ranked shortlists, and
Markdown reports:

```powershell
python -m atlas.cli registry seed-baseline --markdown
python -m atlas.cli registry report
python -m atlas.cli report capability-registry --markdown
```

The baseline currently covers agent observability, agent safety testing, durable
workflow orchestration, local model runtime, retrieval/vector memory, browser
automation, code security scanning, and web app scaffolding. These are starter
rankings, not verified truth; each candidate still needs current source,
security, license, and project-fit review before adoption.

Use `report capability-registry --markdown` for the human review artifact. It
writes a registry overview with the bottom line, recommended review order,
candidate shortlists, proof gaps, risk flags, and stale-ranking warnings.
The top candidate also shows a canonical identity, such as
`github:owner/repo` or `huggingface:model/org/name`, so multiple research
records for the same system can be reviewed as one profile instead of as
competing duplicates.

When creating custom capability areas, use `--required-term` and
`--excluded-term` to prevent broad source metadata from becoming a false match:

```powershell
python -m atlas.cli registry area --id caparea-example --name "Example Capability" --keyword "workflow orchestration" --required-term "workflow orchestration" --excluded-term guardrails --save
```
