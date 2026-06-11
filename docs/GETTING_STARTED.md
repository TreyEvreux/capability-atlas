# Getting Started

## What Atlas Is For

Capability Atlas solves one problem: **deciding what to reuse instead of
rebuild, and remembering why.**

When you (or your coding agents) find a library, framework, model, or pattern
worth considering, Atlas gives that finding a place to live: it records the
evidence, grades the source into an explicit reuse tier (full copy, copy/edit,
adapt pattern, reference only, reject), connects it to your project's goals,
and produces decision packets you can act on. Months later, when the question
comes up again, the answer — and the reasoning — is still there.

Without something like Atlas, research findings evaporate into chat history
and you re-evaluate the same tools repeatedly. With it, research becomes
durable, reviewable intelligence.

## Who Operates It

Atlas is designed to be **operated by agents and governed by a human**. The
two roles are deliberately different sizes:

**Agents** (coding assistants, automation, MCP clients) do the heavy work:
queue research tasks, run the worker, ingest documents, inspect sources
through the governed adapters, and write research briefs. Everything they
produce is marked `needs_review` — advisory until a human says otherwise.
Agent instructions live in [AGENTS.md](../AGENTS.md).

**You** (the operator) hold the small, high-authority loop. You never need
most of the CLI. Your whole job is three commands:

```bash
# 1. What's going on, and what should I do next?
atlas report operator-dashboard --markdown

# 2. What did my agents produce that needs a decision?
atlas review list
atlas review mark decision_packet <id> --status accepted --reason "..."

# 3. Upgrade the things I actually trust into verified truth.
atlas promote list
atlas promote evidence <id> --tier operator_verified --reason "..."
```

The dashboard's `recommended_actions` section literally tells you the next
command to run. If you only ever run the dashboard and act on what it says,
you are using Atlas correctly.

## First Ten Minutes (clean install)

After the install in the [README](../README.md#quick-start):

```bash
atlas seed                          # load generic example data
atlas report operator-dashboard --markdown   # see the control room
atlas review list                   # see what awaits a decision
atlas show decision_packet dp-defer-durable-workflow-engine-p0
```

That decision packet is seeded so you can see what Atlas's end product looks
like: a bounded question, options, a recommendation, evidence references,
risks, unknowns, and a validation plan.

## Worked Scenario: "Should I adopt this GitHub project?"

```bash
# 1. Pull bounded read-only metadata about the candidate (no clone, no install)
atlas adapter github https://github.com/owner/repo --project-ref MyProject

# 2. See how Atlas scores it: license, risk, maintenance, proof gaps, reuse tier
atlas report source-intelligence --markdown

# 3. Queue a deeper governed review and run it
atlas task add "Review owner/repo for adoption" --type link_review --priority normal --link "https://github.com/owner/repo"
atlas task run

# 4. Review what the worker produced, then promote what you trust
atlas review list
atlas promote list
```

## Worked Scenario: "What should I work on next?"

```bash
# 1. Give Atlas mechanical reality about your project
atlas inventory "/path/to/my-project" --project-id my-project

# 2. Seed the starter capability registry (one-time)
atlas registry seed-baseline --markdown

# 3. Ask for deterministic, advisory next moves from saved intelligence
atlas report opportunity-discovery --project-ref my-project --markdown
```

## Core Concepts (the object model in one screen)

| Object | What it is |
| --- | --- |
| **Evidence** | A sourced piece of information (a doc, a repo's metadata, a fetched page). Carries a trust tier. |
| **Claim** | A statement Atlas believes, linked to the evidence that supports it. |
| **Source review** | A reuse grading of a candidate source: `full_copy` / `copy_edit` / `adapt_pattern` / `reference_only` / `reject`. |
| **Research brief** | A decision-shaped research summary: fit, evidence, missing proof, risk, recommended next action. |
| **Decision packet** | A bounded recommendation: question, options, evidence, risks, unknowns, validation plan. |
| **Opportunity** | A concrete "you could reuse X for Y" record linked to goals and capabilities. |
| **Capability area / ranking** | A named capability (e.g. "browser automation") and a ranked, advisory shortlist of candidate systems for it. |
| **Project reality / plan intent** | Mechanical facts about a target project, and what its plans say it intends. |
| **Trust tiers** | `unverified` → `system_verified` → `operator_verified`. Worker output starts unverified; only promotion moves it up; only trusted evidence drives confident recommendations. |

Two verbs matter and are not the same:

- **Review marking** records a governed decision on an artifact
  (accepted/rejected/deferred/superseded). It is a judgment, logged to the
  audit trail.
- **Promotion** upgrades specific evidence or claims into a verified trust
  tier. It is stricter, requires existing trusted evidence for claims, and is
  the only way anything becomes "truth."

## Connecting Agents Over MCP

Atlas ships a read-only/task-intake MCP server. For Claude Code, add to your
project's `.mcp.json` (or equivalent client config):

```json
{
  "mcpServers": {
    "atlas": {
      "command": "atlas-mcp"
    }
  }
}
```

The server exposes search, object reads, agent context, plan validation,
queue inspection, and governed research-task intake — and deliberately does
not expose promotion, review marking, ingestion, package install, code
execution, or project mutation. An agent can ask Atlas anything and request
work; it cannot make anything become trusted truth.

## Going Deeper

- [AGENTS.md](../AGENTS.md) — operating instructions for agents driving Atlas.
- [docs/OPERATORS.md](OPERATORS.md) — the full command reference for every subsystem.
- [docs/SERVICE_RUNBOOK.md](SERVICE_RUNBOOK.md) — bounded background operation, cost controls, scheduled tasks.
- [docs/SECURITY.md](SECURITY.md) — the security model and hygiene tooling.
- [docs/SOURCING.md](SOURCING.md) — the rules for reusing external source material.
