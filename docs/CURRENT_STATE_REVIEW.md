# Atlas Current State Review

Date: 2026-06-09

## Bottom Line

Atlas is no longer just a research-note tool. It is now a local-first research
intelligence system with governed intake, a review queue, source scoring, a
project-reality layer, a first-pass master capability registry, and early goal
assembly.

The core architecture is sound. The safety/release baseline is complete, and the
already-planned V2/V3/V4 product layers now have public-fixture proof. Atlas also
has a small deterministic V5-lite opportunity-discovery report over saved Atlas
data.

As of the v0.1 release-candidate pass, `v1-readiness` reports
`v1_complete_ready`, the release-candidate runner is fail-closed for external
commands, and the clean exported tree installs, tests, and smoke-runs as the
future public repository source tree.

## What Works Now

- Stores evidence, source reviews, claims, goals, opportunities, decision
  packets, research briefs, project reality packets, plan intent packets,
  opportunity matrices, system profiles, capability areas, capability rankings,
  and goal assemblies.
- Ingests approved local documents and governed external candidates.
- Inspects approved web, GitHub, Hugging Face, explicit document, and comparison
  sources through read-only adapters.
- Scores source candidates with explicit reuse guidance: full copy, copy/edit,
  adapt pattern, reference only, reject, or research deeper.
- Runs tasks through a governed queue and bounded worker.
- Keeps worker outputs advisory and marks them `needs_review`.
- Supports pause/resume and bounded background service cycles.
- Defaults to free-only cost policy with paid API disabled.
- Runs internal security posture checks and keeps promotion separate from review.
- Builds project reality from Inspector-style artifacts and plan intent from
  curated project docs.
- Produces opportunity matrices that connect real project state, plan intent,
  saved source candidates, risk, proof gaps, and recommended next moves.
- Maintains a first-pass master capability registry with canonical system
  profiles, top-three rankings, context winners, stale windows, proof gaps, and
  source reuse boundaries.
- Refreshes stale capability rankings, optionally gathering approved GitHub or
  Hugging Face source candidates first.
- Assembles a target capability from project reality, plan intent, opportunity
  matrices, and capability rankings.

## What Looks Strong

- The safety posture is conservative in the right places: Atlas does not clone,
  install, execute, load models, mutate target projects, or promote claims
  automatically.
- The capability registry is already useful as a "known best options" layer. It
  can explain why first, second, and third place differ, and when a lower-ranked
  option might be better.
- The source-review tier model directly addresses the original rebuild problem:
  reuse decisions can now distinguish full copy, copy/edit, adapt pattern,
  reference only, reject, and research deeper.
- Staleness is modeled instead of hidden. Rankings can expire, queue refresh
  work, and return as review-required artifacts.
- The GitHub repository can remain clean because runtime data is not tracked.

## What Still Feels Weak

- Human operator visibility is usable but still CLI/report-first. The operator
  dashboard is human-readable, while some lower-level status commands still
  return raw JSON that is better for agents than people.
- Idea alignment is useful but still lexical. It now filters project scope and
  low-signal terms, but it should eventually use better semantic matching and
  capability-area routing.
- The registry baseline is useful but still shallow. It has strong seed
  candidates, but most still need current source refresh, security/license
  review, and project-fit proof before adoption.
- Project-specific proof is public-fixture proven. A private real-project run is
  useful internal validation, but it is not required as a tracked open-source
  release artifact.
- The background system is bounded and safe. It is opt-in for public release, and
  scheduled task install/status/uninstall scripts exist. Atlas should not install
  or run persistent background automation by default.
- Local model reasoning is policy-allowed but not truly integrated as a quality
  lane yet.
- Opportunity discovery is deterministic and bounded. It surfaces useful next
  moves from saved data, but it is not autonomous broad discovery or a semantic
  reasoning layer.

## v0.1 Readiness State

The concrete v0.1 gates are complete:

- A public fixture proves Inspector artifact intake, plan intent intake,
  source/capability matching, opportunity matrix, goal assembly, and V5-lite
  opportunity discovery.
- Human-readable operator status exists through the operator dashboard,
  capability registry report, goal assembly report, opportunity discovery report,
  and public hygiene report.
- The public repo hygiene gate is repeatable and documented.
- Background process behavior is opt-in, documented, inspectable, pausable, and
  removable. A safely disabled scheduled task is acceptable for public release.
- Full tests, security audit, Bandit, dependency audit, placeholder scan, clean
  export, and exported-tree install proof pass through the release-candidate
  runner.

## Best Next Work

1. Continue testing output quality on real project copies or sanitized fixtures.
   The public fixture passes; private real-project use should remain untracked
   and should be reviewed for usefulness before any product claims expand.

2. Tighten project/capability matching.
   Keep reducing false positives in idea alignment, opportunity matching, and
   registry rankings. Favor honest "thin coverage" over confident but weak
   matches.

3. Define the local reasoning lane.
   Atlas should eventually use local models for synthesis, clustering, and
   matching, but only behind cost, quality, and safety controls.

## Later Versions To Preserve

- V3 expansion: broader and fresher master capability registry coverage with
  stronger evidence refresh.
- V4 expansion: richer target parsing, stronger project-piece matching, and
  multi-area assembly.
- V5 expansion: deterministic opportunity discovery can grow into deeper
  cross-system matching after stronger ontology and reasoning controls exist.
- V5+ direction: detect cross-system matches and combinations, such as one
  capability improving another, duplicate systems across projects, or multiple
  candidates forming a larger capability.
- Future scope: broader source discovery, richer product/comps intelligence,
  semantic search, local-model reasoning, watchlists, and eventually sandboxed
  source/code evaluation.
