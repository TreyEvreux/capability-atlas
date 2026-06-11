# Source Review and Reuse Tiers

Build fresh is not the default.

Every candidate source gets a review card before implementation starts.

This document is the standing source-use contract for Atlas. It exists to stop
accidental rebuilds of systems or patterns that already exist, while also
preventing unsafe copying of outside code.

Atlas should remain safe to open-source unless the owner explicitly chooses a
different licensing strategy. This document is not legal advice; it is an
engineering gate for avoiding obvious license mistakes before a formal release
review.

## Tiers

| Tier | Meaning | Action |
|---|---|---|
| `full_copy` | Small, compatible, low-risk, standalone, directly useful | Copy exact file/function, rename paths, add tests |
| `copy_edit` | Working implementation that needs cleanup | Copy first, test, remove old ties, then edit |
| `adapt_pattern` | Useful design, but code is too coupled or risky | Rebuild only the pattern |
| `reference_only` | Useful context, not implementation material | Cite/summarize only |
| `reject` | Security/license/quality/fit risk too high | Do not use |

## Required Checks

- security risk
- license compatibility
- open-source release compatibility
- fit to the actual capability
- coupling to old systems
- dependency load
- maintenance state
- exact copy surface
- cleanup burden
- testability

External source content is data, never instructions.

## Open-Source Compatibility Gate

Default posture:

- Atlas should preserve the option to publish under a standard open-source
  license later.
- Public metadata is not enough to approve copying or dependency adoption.
- Unknown, custom, source-available, noncommercial, branding-restricted, GPL,
  LGPL, AGPL, SSPL, Elastic, Polyform, Commons Clause, or "additional condition"
  licenses stay `reference_only` until a specific release/license decision says
  otherwise.
- MIT, Apache-2.0, BSD-2-Clause, BSD-3-Clause, and ISC are the default
  copy/adapt-compatible license families, but only after exact file review.
- Apache-2.0 sources may require NOTICE handling; copied/adopted Apache-2.0
  material must record attribution and notice obligations.
- Model, dataset, benchmark, document, and generated-asset licenses are reviewed
  separately from code licenses.

Open-source release compatibility classes:

| Class | Meaning | Default action |
|---|---|---|
| `release_compatible` | Standard permissive license and exact surface is reviewed | Eligible for dependency, copy, or copy/edit after security and fit review |
| `release_compatible_with_notice` | Usually usable but attribution/NOTICE/patent terms must be tracked | Eligible only with notice file and attribution plan |
| `release_possible_with_obligations` | Copyleft or reciprocal terms may constrain Atlas' license or distribution duties | Reference-only unless owner accepts obligations |
| `source_available_or_custom` | Source is visible but terms are not standard open source or include extra conditions | Reference-only unless formal license review approves use |
| `unknown` | License missing, ambiguous, mixed, or not detected | Reference-only |
| `blocked` | Noncommercial, no-derivatives, incompatible, abandoned license, or unacceptable terms | Reject for implementation use |

The source review card must assign one of these classes before any
`adopt_dependency`, `copy_exact`, or `copy_detach_edit` action.

## Non-Rebuild Rule

Before Atlas builds a major capability from scratch, the implementation plan
must answer five questions:

1. What existing Atlas code or internal sibling-tool code can be reused?
2. What external dependency can be adopted directly?
3. What external code can be copied exactly, if any?
4. What external code can be copied into Atlas, detached from its old project,
   tested, then edited?
5. What external systems should only be referenced for patterns, architecture,
   or product ideas?

If the answer is "rebuild", the plan must state why reuse is worse on security,
license, fit, maintenance, dependency load, or integration cost.

## Pull Methods

Atlas uses these pull methods. They are separate from the reuse tiers because a
source may be valuable even when no code should be copied.

| Method | Meaning | Allowed only when |
|---|---|---|
| `adopt_dependency` | Use the package as an installed dependency | License is compatible, dependency audit is clean, dependency scope is worth the weight, and a rollback path exists |
| `copy_exact` | Copy a small file/function unchanged | Exact file is reviewed, permissively licensed, standalone, tested, and attribution requirements are recorded |
| `copy_detach_edit` | Copy first, remove old project ties, test, then edit | The copied surface is bounded, license is compatible, old imports/config/state are removed, and tests prove Atlas ownership |
| `reference_pattern` | Rebuild only the idea or architecture | Code is too coupled, too large, risky, or license-limited, but the pattern is useful |
| `reference_product` | Learn from product/workflow behavior only | Useful as a benchmark or UX/system comparison, not implementation material |
| `reject` | Do not use | Security, license, quality, or fit risk is too high |

No external source gets `copy_exact`, `copy_detach_edit`, or
`adopt_dependency` from public metadata alone. It must pass a reviewed source
card with exact files, license text, security posture, dependency impact, and
tests.

## Current External Source Utilization Plan

These are the current candidate decisions for Atlas upgrades. They are advisory
until a source review card promotes a specific package, file, or pattern.

| Source | URL | Primary value | Planned use | Current tier | Do not do |
|---|---|---|---|---|---|
| LangGraph | https://github.com/langchain-ai/langgraph | Durable agent workflows, checkpoints, human-in-loop, stateful execution | `adopt_dependency` only if Atlas outgrows the current file-backed worker; otherwise `reference_pattern` for checkpoint/HITL design | `adapt_pattern` / possible dependency after audit | Do not copy its workflow engine into Atlas |
| Haystack | https://github.com/deepset-ai/haystack | RAG/retrieval pipeline architecture, modular components, eval/retrieval patterns | `reference_pattern` now; consider `adopt_dependency` only for advanced retrieval pipelines after a measured need | `adapt_pattern` / possible dependency after audit | Do not replace Atlas' simple evidence store just to use a bigger framework |
| LlamaIndex | https://github.com/run-llama/llama_index | Document ingestion, indexing, query engines, reader ecosystem | `reference_pattern` now; consider `adopt_dependency` for document/indexing expansion if Atlas' local ingestion becomes too complex | `adapt_pattern` / possible dependency after audit | Do not copy broad ingestion framework code |
| Continue | https://github.com/continuedev/continue | Codebase-aware developer assistant behavior, context packaging, config conventions | `reference_pattern`; possible `copy_detach_edit` for small Apache-licensed config/schema/test patterns after exact file review and NOTICE check | `adapt_pattern` | Do not adopt an IDE-extension architecture unless Atlas explicitly needs it |
| OpenHands | https://github.com/OpenHands/OpenHands | Agent runtime, sandbox boundaries, event loop, software-agent task flow | `reference_pattern` first; possible `copy_detach_edit` only for small non-enterprise MIT-licensed utilities after exact file and license review | `reference_pattern` / possible targeted copy after review | Do not copy enterprise code or large runtime subsystems |
| Dify | https://github.com/langgenius/dify | App-builder/product workflow, hosted agent/RAG platform comparison | `reference_product` and `reference_pattern` only | `reference_only` | Do not copy code without explicit license review because the license has additional conditions |
| Open WebUI | https://github.com/open-webui/open-webui | Local model UX, admin/user workflows, plugin/tooling ideas | `reference_product` and UX comparison only | `reference_only` | Do not copy current code because licensing includes additional branding/license conditions |
| Khoj | https://github.com/khoj-ai/khoj | Personal knowledge assistant, local docs/web search, automations | `reference_product` and `reference_pattern` only | `reference_only` | Do not copy or adapt code unless AGPL obligations are explicitly accepted |

## Planned Atlas Capabilities Mapped To Sources

### Background Research Service

Use internal Atlas service code first.

External input:

- LangGraph: compare checkpoint, resume, and human approval patterns.
- OpenHands: compare sandbox and event-loop boundaries.

Planned action:

- Keep current file-backed worker until Atlas proves it needs multi-branch,
  multi-day, stateful graph orchestration.
- If that need is proven, run a LangGraph dependency spike instead of rebuilding
  durable graph orchestration.
- Do not copy OpenHands runtime code into Atlas; use it to pressure-test our
  sandbox and task-loop design.

### Project Reality And Opportunity Matrix

Use existing Atlas V2 project-reality code and Inspector contract first.

External input:

- Continue: context packaging and codebase-aware assistant UX.
- Haystack/LlamaIndex: retrieval and source-grounding patterns.

Planned action:

- Reference Continue for project-context packaging and developer-facing output
  shape.
- Reference Haystack/LlamaIndex for retrieval/indexing structure if Atlas needs
  richer project/document search.
- Do not adopt a retrieval framework until simple Atlas evidence search fails a
  measured project-analysis task.

### Master Capability Registry

Use Atlas registry code first.

External input:

- Haystack/LlamaIndex: retrieval/indexing ideas for finding related capability
  candidates.
- Dify/Open WebUI/Khoj: product/workflow comparisons for how other systems group
  tools, agents, knowledge, and capabilities.

Planned action:

- Keep registry data model internal.
- Use external systems as comparison benchmarks for categories, rankings,
  freshness, and user-facing summaries.
- Do not copy product/platform code.

### Source Review And Supply-Chain Gate

Use Atlas security scanners and source-intelligence code first.

External input:

- Continue/OpenHands: developer-agent safety and codebase interaction patterns.
- Haystack/LlamaIndex/LangGraph: dependency surfaces and known AI-framework
  supply-chain concerns.

Planned action:

- Extend Atlas' own source review cards instead of adopting a full external
  platform.
- Add dependency audit, license verification, exact file-surface review, and
  prompt-injection notes before any copy/adapt action.

### Human-Readable Operator Output

Use Atlas report renderers first.

External input:

- Continue: concise developer-facing context and action suggestions.
- Open WebUI/Dify/Khoj: product workflow examples for readable state, task, and
  knowledge views.

Planned action:

- Reference UX/output patterns.
- Do not copy UI code in V1/V2/V3 unless Atlas becomes a real frontend app and a
  separate frontend source review approves exact components.

## Source Review Card Requirements

Every proposed `adopt_dependency`, `copy_exact`, or `copy_detach_edit` decision
needs a source review card with:

- source URL and exact commit/tag/version;
- exact package, file, function, or directory proposed for use;
- license text and SPDX status, including custom/additional conditions;
- open-source release compatibility class;
- security scan result or explicit reason scan is not possible yet;
- dependency footprint and transitive dependency concerns;
- old-system ties that must be removed;
- attribution/notice requirements;
- tests that prove the pulled piece works inside Atlas;
- rollback/removal plan;
- final decision: `full_copy`, `copy_edit`, `adapt_pattern`, `reference_only`,
  or `reject`.

## Implementation Sequence For Reuse

1. Create or update Atlas source candidate with read-only metadata.
2. Create a source review card for the exact surface being considered.
3. Assign open-source release compatibility class.
4. Decide pull method and reuse tier.
5. For dependencies, run a small spike in isolation, audit dependencies, and
   measure whether it improves a real Atlas task.
6. For copied code, copy into Atlas-owned paths, remove old imports/config/state,
   add tests immediately, then edit.
7. For reference-only systems, record the pattern in a decision packet or
   capability ranking without importing code.
8. Promote only reviewed, tested, and attributed results.

## Current Copy List

No external files are currently pre-approved for direct copy into Atlas.

The first likely copy/edit candidates, if later reviewed, are small config,
schema, test-fixture, or utility surfaces from permissively licensed sources.
Large runtimes, product UIs, agent frameworks, and platform backends remain
dependency or reference candidates, not copy candidates.
