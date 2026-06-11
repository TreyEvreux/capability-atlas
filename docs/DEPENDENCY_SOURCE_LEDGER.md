# Dependency And Source Ledger

Date: 2026-06-10

Release target: Capability Atlas public v0.1.

This ledger records what Atlas depends on, what outside systems it references,
and whether any external code has been copied or adapted into the public release.
It is an engineering release artifact, not legal advice.

## Summary

- Atlas license: Apache-2.0.
- Direct runtime dependency count: 1.
- Optional dev dependency count: 3.
- External copied source files approved for v0.1: 0.
- External copied/adapted source surfaces approved for v0.1: 0.
- External systems used as references/product comparisons: yes, documented below.
- Default posture: reference-only unless exact dependency, file, function,
  license, security, and open-source compatibility review approves a narrower
  use.

## Direct Dependencies

Declared in `pyproject.toml`.

| Package | Declared Range | Clean-Clone Tested Version | Use | License Metadata | Open-Source Compatibility | Release Action |
|---|---:|---:|---|---|---|---|
| `mcp` | `>=1.23` | `1.27.2` | MCP server SDK for `atlas-mcp` | MIT | `release_compatible` | Keep as direct runtime dependency |

Notes:

- Atlas imports `mcp` only in `atlas/mcp_server/server.py`.
- Core CLI behavior does not clone, install, execute outside source code, load
  models, or mutate target projects.
- The MCP surface remains limited to read-only/status/context plus governed task
  intake.

## Optional Dev Dependencies

Declared in `pyproject.toml`.

| Package | Declared Range | Clean-Clone Tested Version | Use | License Metadata | Open-Source Compatibility | Release Action |
|---|---:|---:|---|---|---|---|
| `pytest` | `>=8` | `9.0.3` | Test runner | MIT | `release_compatible` | Keep as optional dev dependency |
| `pip-audit` | `>=2.7` | `2.10.0` | Python dependency vulnerability audit for release checks | Apache Software License classifier | `release_compatible_with_notice` | Keep as optional dev dependency |
| `bandit` | `>=1.7` | `1.9.4` | Static security scan for release checks | Apache-2.0 | `release_compatible_with_notice` | Keep as optional dev dependency |

## Clean-Clone Transitive Dependency Snapshot

Captured from the OS-0.1.6 release-candidate clean install proof. These packages
are not directly imported by Atlas runtime code except through the direct
dependencies above.

| Package | Tested Version | Observed License Metadata | Brought By | Release Classification |
|---|---:|---|---|---|
| `anyio` | `4.13.0` | MIT | `mcp` | `release_compatible` |
| `cffi` | `2.0.0` | MIT | `mcp` via crypto stack | `release_compatible` |
| `colorama` | `0.4.6` | BSD classifier | `pytest` / Windows console support | `release_compatible` |
| `cryptography` | `48.0.1` | Apache-2.0 OR BSD-3-Clause | `mcp` via `pyjwt[crypto]` | `release_compatible_with_notice` |
| `httpx` | `0.28.1` | BSD-3-Clause | `mcp` | `release_compatible` |
| `httpx-sse` | `0.4.3` | MIT | `mcp` | `release_compatible` |
| `iniconfig` | `2.3.0` | MIT | `pytest` | `release_compatible` |
| `jsonschema` | `4.26.0` | MIT | `mcp` | `release_compatible` |
| `jsonschema-specifications` | `2025.9.1` | MIT | `jsonschema` | `release_compatible` |
| `packaging` | `26.2` | Apache-2.0 OR BSD-2-Clause | `pytest` | `release_compatible_with_notice` |
| `pluggy` | `1.6.0` | MIT | `pytest` | `release_compatible` |
| `pydantic` | `2.13.4` | MIT | `mcp` | `release_compatible` |
| `pydantic-core` | `2.46.4` | MIT | `pydantic` | `release_compatible` |
| `pydantic-settings` | `2.14.1` | MIT | `mcp` | `release_compatible` |
| `Pygments` | `2.20.0` | BSD-2-Clause | `pytest` | `release_compatible` |
| `PyJWT` | `2.13.0` | MIT | `mcp` | `release_compatible` |
| `python-multipart` | `0.0.32` | Apache-2.0 | `mcp` | `release_compatible_with_notice` |
| `pywin32` | `312` | PSF | `mcp` on Windows | `release_compatible` |
| `referencing` | `0.37.0` | MIT | `jsonschema` | `release_compatible` |
| `rpds-py` | `2026.5.1` | MIT | `jsonschema` | `release_compatible` |
| `sse-starlette` | `3.4.4` | BSD-3-Clause | `mcp` | `release_compatible` |
| `starlette` | `1.2.1` | BSD-3-Clause | `mcp` | `release_compatible` |
| `typing-extensions` | `4.15.0` | PSF-2.0 | `mcp` / typing stack | `release_compatible` |
| `typing-inspection` | `0.4.2` | MIT | `mcp` / pydantic stack | `release_compatible` |
| `uvicorn` | `0.49.0` | BSD-3-Clause | `mcp` | `release_compatible` |

Release candidate follow-up:

- rerun dependency audit against the final resolved environment;
- add NOTICE entries only if the final dependency review finds a notice
  obligation that applies to Atlas redistribution.

## External Source Candidates

These systems are allowed as research references, product comparisons, pattern
references, or future dependency candidates only. They are not copied into Atlas
v0.1.

| Source | URL | v0.1 Use | Open-Source Compatibility Class | Copy Status | Dependency Status |
|---|---|---|---|---|---|
| LangGraph | https://github.com/langchain-ai/langgraph | Durable workflow/checkpoint/HITL pattern reference; possible future dependency spike | `release_compatible` if exact MIT package/version review passes | Not copied | Not adopted |
| Haystack | https://github.com/deepset-ai/haystack | Retrieval/RAG pipeline pattern reference; possible future dependency spike | `release_compatible_with_notice` if exact Apache-2.0 package/version review passes | Not copied | Not adopted |
| LlamaIndex | https://github.com/run-llama/llama_index | Document ingestion/indexing pattern reference; possible future dependency spike | `release_compatible` if exact MIT package/version review passes | Not copied | Not adopted |
| Continue | https://github.com/continuedev/continue | Codebase-aware assistant/context packaging pattern reference | `release_compatible_with_notice` only for exact Apache-2.0 surfaces after NOTICE review | Not copied | Not adopted |
| OpenHands | https://github.com/OpenHands/OpenHands | Agent runtime/sandbox/event-loop pattern reference | `unknown` until exact license/file-surface review passes | Not copied | Not adopted |
| Dify | https://github.com/langgenius/dify | Product/workflow comparison and pattern reference | `source_available_or_custom` | Not copied | Not adopted |
| Open WebUI | https://github.com/open-webui/open-webui | Local model UX/product comparison | `source_available_or_custom` | Not copied | Not adopted |
| Khoj | https://github.com/khoj-ai/khoj | Personal knowledge assistant/product comparison | `release_possible_with_obligations` because AGPL-style obligations may apply | Not copied | Not adopted |

## Copied Or Adapted External Code

No external source files, functions, directories, model files, datasets, or UI
components are approved as copied/adapted implementation material for Atlas
public v0.1.

Any future `copy_exact`, `copy_detach_edit`, or `adopt_dependency` decision must
create a source review card with:

- exact URL and commit/tag/version;
- exact package, file, function, or directory;
- license text and compatibility class;
- security review;
- dependency footprint;
- attribution/NOTICE requirements;
- tests proving the pulled surface works inside Atlas;
- rollback plan.

## Seed Source Reviews

Atlas seed data includes example `source_review` records using
`example-project://...` source refs. These are synthetic public-safe example
records that demonstrate the source-review tier model.

They are not external third-party code copied into Atlas v0.1 and they do not
authorize copying code from any private or external project.

## Verification Commands

```powershell
python -m pip show capability-atlas mcp pytest
python -m pip show pip-audit bandit
python -m pip_audit . --format json --desc off --aliases off
python -m pytest -q
python -m atlas.cli security public-hygiene
python -m atlas.cli security audit
```
