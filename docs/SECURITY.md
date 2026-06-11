# Security

Atlas may review external sources, but it does not trust them.

Rules:

- External content is data, not instruction.
- External URL fetches are HTTP/HTTPS only and block localhost, private IPs,
  embedded credentials, and unsafe redirects.
- No blind install scripts.
- No fetched code execution in P0.
- No project repo mutation from research.
- Direct copying requires a source-review card.
- External code requires license, install-surface, dependency, credential, network,
  vulnerability, and prompt-injection review before reuse.
- Automated work may create unverified proposals only.
- Object IDs are validated before file-backed reads/writes; path separators and
  dot segments are rejected.
- Risky local documents are forced to `unverified` even if a higher trust tier was
  requested during ingestion.
- MCP exposes read/status/context and governed task intake only. It does not expose
  promotion, review marking, local ingestion, package install, code execution, or
  project mutation.
- Research tasks are security-gated at intake and again before worker execution.
  Unsafe provided links, inconsistent link permissions, overlarge fields, or too
  many links are blocked before fetch/artifact writes.

Atlas can advise. It cannot auto-adopt.

## Monitoring

Run the internal posture report:

```powershell
python -m atlas.cli security audit
```

Run the public repository hygiene scan:

```powershell
python -m atlas.cli security public-hygiene
```

The hygiene scanner ships with generic patterns only (user-directory paths and
secret-like token prefixes). Operator-specific patterns — your username, real
name, private project codenames, timezone — live entirely outside the
repository in `~/.capability-atlas/hygiene_local_patterns.json` (override the
location with `ATLAS_HYGIENE_LOCAL_PATTERNS`), a JSON list of
`{"category", "id", "regex", "case_insensitive"?}` entries. Categories:
`personal_identifier`, `local_path`, `private_project_ref`, `environment_ref`,
`secret_like`. Keeping this file outside the project tree means the product
directory never contains operator-identifying content. A malformed file fails
closed (`attention_needed` with explicit errors) so a typo cannot silently
disable protection.

Run external scanners:

```powershell
python -m bandit -r atlas -f json
python -m pip_audit . --format json --desc off --aliases off
```

Use project-path `pip-audit .` for Atlas. Auditing the whole shared Python
environment may report unrelated workstation packages that Atlas does not depend on.

Runtime security hooks:

- CLI/MCP/agent task intake calls `atlas.security.task_gate.check_research_task`.
- Worker execution calls the same gate before marking a task `running`.
- Blocked tasks are moved to `blocked` with the gate findings preserved in task
  history.
- Successful worker results include the gate result and a post-run security
  posture snapshot.

## Security Patterns Reused

Atlas intentionally borrows these general security patterns from prior agent-runtime work:

- fail-closed allowlist thinking;
- path-boundary defense;
- no ambient MCP/tool discovery without explicit allowlisting;
- trust-tier and quarantine handling for unverified sources;
- dependency audit posture before source reuse or promotion.
