# Atlas Service Runbook

Capability Atlas can run bounded service cycles. This is not an unbounded
autonomous agent; it processes approved queued work under the same task security
gate used by manual worker runs.

## Setup

Use a dedicated project virtual environment for persistent operation.

Recommended pattern:

```powershell
cd C:\path\to\capability-atlas
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
```

## Bounded Service Commands

Run one bounded cycle:

```powershell
python -m atlas.cli service cycle --max-tasks 1
```

Run several bounded cycles:

```powershell
python -m atlas.cli service run --cycles 5 --max-tasks-per-cycle 1 --sleep-seconds 10
```

Inspect status:

```powershell
python -m atlas.cli service status
```

Request stop:

```powershell
python -m atlas.cli service stop --reason "maintenance"
```

Clear stop:

```powershell
python -m atlas.cli service clear-stop
```

## Logs

Service cycles write:

- `data/logs/service_health.json`
- `data/logs/service_runs.jsonl`

## Windows Scheduled Task

Use this when Atlas should run persistently in the background. The scheduled task
does not create a separate autonomous mode; it repeatedly starts the same bounded
service cycle used by the manual commands above.

Install or refresh the scheduled task:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\install_atlas_scheduled_task.ps1 -RepoRoot "C:\path\to\capability-atlas" -AtlasHome "C:\path\to\capability-atlas" -IntervalMinutes 5 -MaxTasksPerCycle 1
```

Check scheduled-task state:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\status_atlas_scheduled_task.ps1
```

Manually request a graceful service stop:

```powershell
python -m atlas.cli service stop --reason "maintenance"
```

Remove the scheduled task:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\uninstall_atlas_scheduled_task.ps1
```

Scheduled-task logs:

- `data/logs/background_task_stdout.log`
- `data/logs/background_task_stderr.log`

Default scheduled-task safeguards:

- least-privilege interactive user principal;
- one cycle per wakeup by default;
- overlapping runs ignored;
- 10-minute execution limit;
- cost status logged before each cycle;
- paid API lane disabled unless explicitly enabled through policy and task budget.

## Cost Controls

Atlas defaults to free-only operation. The service can run local deterministic
work without spending money, but paid API calls are blocked unless cost policy and
task budget explicitly allow them.

Inspect cost status:

```powershell
python -m atlas.cli cost status
```

Inspect current policy:

```powershell
python -m atlas.cli cost policy
```

Ledger location:

- `data/cost/cost_ledger.jsonl`

Default policy:

- free lane enabled;
- local model lane enabled as a future hook;
- paid API lane disabled;
- default task budget is `$0`;
- paid API calls require explicit task budget.

Do not enable paid API mode for a scheduled/background process until task-level,
daily, weekly, or monthly caps have been intentionally set.

## Security Monitoring

Run scanner status:

```powershell
python -m atlas.cli security scan-status
```

Run supported scans:

```powershell
python -m atlas.cli security scan placeholder
python -m atlas.cli security scan bandit
python -m atlas.cli security scan pip-audit
python -m atlas.cli security scan semgrep
```

If Semgrep is unavailable, Atlas records that as a scanner warning/state instead
of pretending the scan passed.

## Quarantine

Record outside source candidates before review:

```powershell
python -m atlas.cli security quarantine-source "https://example.com/repo" --reason "Candidate source"
```

Quarantined candidates are metadata only. Forbidden actions remain:

- execute code;
- install packages;
- mutate project repos.
