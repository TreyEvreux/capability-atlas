# Public Proof Project Plan

## Active Goals

- Goal: make agent runs observable with tracing, evaluation review, and clear operator handoff.
- Goal: add prompt-injection and red-team security checks before expanding tool use.
- Goal: make human approval workflows durable enough to resume safely after a process restart.

## Current Gaps

- Gap: agent traces exist only as ad hoc logs, so reviewers cannot compare runs or inspect reasoning handoffs.
- Gap: prompt-injection tests are not wired into the release flow.
- Gap: human approval decisions are not persisted with enough context for later audit.

## Constraints

- Constraint: use free/local systems by default.
- Constraint: do not execute, install, or copy outside code during research.
- Constraint: every adoption candidate needs license, security, and proof review before use.
- Constraint: keep the open-source release safe for public users.

## Success Criteria

- Success: the opportunity matrix recommends a short, reviewable order of work.
- Success: the goal assembly identifies existing project pieces, candidate systems, proof gates, and security gates.
- Success: output is useful to a human operator and still structured enough for an AI agent to consume.
