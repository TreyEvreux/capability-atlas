# Capability Atlas V1 Completion Contract

Date: 2026-06-03

V1 is complete when Atlas is a usable, safe, persistent research intelligence
system. V1 is not the final vision; it is the point where the baseline becomes
solid enough to use regularly without expanding the core scope.

## V1 Must Include

- persistent storage and search for capabilities, goals, evidence, source
  reviews, opportunities, decision packets, relations, and research briefs;
- governed source intake for local documents, approved web URLs, GitHub metadata,
  Hugging Face metadata, documents, and candidate comparison;
- source intelligence scoring with explicit reuse guidance: full copy,
  copy/edit, adapt pattern, reference only, reject, or research deeper;
- idea alignment against saved Atlas intelligence, including SWOT-style review,
  missing proof, related objects, and recommended actions;
- idea-to-research follow-up task planning, with explicit queueing only;
- task queue, worker, review, promotion, cost, security, scanner, and audit gates;
- bounded persistent background operation through the scheduled service cycle;
- CLI plus JSON/Markdown outputs that are usable without a polished UI;
- current docs that match tested reality.

## V1 Acceptance Gates

- full test suite passes;
- security audit is clean or has only documented accepted warnings;
- placeholder/stub scan is clean for active code/docs/data;
- Bandit and dependency audit are clean;
- cost policy defaults to free-only with paid API disabled;
- background scheduling is opt-in by default; if a scheduled task is installed,
  it is bounded, inspectable, removable, and does not show recurring visible
  PowerShell windows;
- queue has no accidental test residue;
- at least one live source-intelligence report, idea-alignment brief, and
  idea-research plan has been inspected for usefulness;
- authoritative docs and desktop handoff docs are truth-synced.

## V1 Stop Rule

After the gates above pass, stop adding major new capabilities to V1. New ideas
move to the post-V1 roadmap unless they fix a V1 blocker, safety issue, test
failure, or documentation mismatch.

## Explicitly Post-V1

| Rank | Goal | Value | Achievability | Why it is ordered here |
|---|---|---:|---:|---|
| 1 | V2 Project Reality and Opportunity Matrix | Very High | Medium | Turns saved research into project-specific upgrade decisions using Inspector, plan docs, and Atlas evidence. |
| 2 | Better CLI/report usability and runbooks | High | High | Improves daily use immediately without changing the authority model. |
| 3 | External source discovery within approved domains | High | Medium | Lets Atlas find new candidates, but must stay inside source and cost gates. |
| 4 | Richer source/comps/product intelligence adapters | High | Medium | Expands usefulness beyond code while reusing the adapter/review pattern. |
| 5 | Semantic search/vector index | High | Medium | Improves matching quality, but adds storage/model choices. |
| 6 | Local-model reasoning lane | High | Medium | Can improve synthesis while protecting cost, but needs model/runtime choices. |
| 7 | Master Capability Registry and ranked frontier shortlists | Very High | Medium | Turns isolated candidates into canonical system profiles, capability areas, top-3 rankings, context winners, freshness checks, and supersession tracking. |
| 8 | Goal assembly from capability rankings | Very High | Medium | Lets Atlas start from a target capability and piece together project reality, existing research, missing pieces, adoption path, and proof gates. |
| 9 | Lightweight functional UI/dashboard | Medium | High | Useful, but CLI/Markdown is enough for V1. |
| 10 | Alerts and watchlists for stale claims or new candidates | Medium | Medium | Valuable once the research library is larger. |
| 11 | Sandboxed code/model inspection and test execution | Very High | Low | Powerful but security-sensitive; needs a stricter sandbox design. |
| 12 | Multi-agent orchestration beyond governed task intake | Medium | Low | Attractive later, but risky before single-worker behavior is mature. |
| 13 | Paid API research/reasoning lane | Medium | Medium | Useful only with explicit budgets and cost reporting. |
| 14 | Auto-promotion of evidence or claims | Low | Low | Deliberately deferred; human/governed review protects Atlas quality. |

## Near-Term Rule

Finish V1 first. Post-V1 work starts with the highest-ranked item that still
matches the active need at the time.
