"""V1 completion readiness report."""

from __future__ import annotations

import json
import platform
import shutil
import subprocess  # nosec B404
from typing import Any, Dict, List

from atlas.cost.governor import cost_status
from atlas.paths import repo_root
from atlas.reports.idea_alignment import idea_alignment_report
from atlas.research.service_runner import service_status
from atlas.research.task_log import queue_status
from atlas.security.audit import security_audit
from atlas.security.public_hygiene import public_hygiene_report
from atlas.security.scanners import scan_state
from atlas.store.files import KIND_DIRS, list_objects
from atlas.store.query import search


EXPECTED_KINDS = {
    "capability",
    "claim",
    "decision_packet",
    "evidence",
    "goal",
    "opportunity",
    "relation",
    "research_brief",
    "system_profile",
    "capability_area",
    "capability_ranking",
    "goal_assembly",
    "source_review",
}
REQUIRED_SCANS = {"placeholder", "bandit", "pip-audit"}


def _gate(id: str, title: str, status: str, evidence: str, next_action: str = "") -> Dict[str, Any]:
    return {
        "id": id,
        "title": title,
        "status": status,
        "evidence": evidence,
        "next_action": next_action,
    }


def _scan_gate(scans: Dict[str, Any]) -> Dict[str, Any]:
    state = scans.get("scans") or {}
    missing = sorted(REQUIRED_SCANS - set(state))
    not_clean = {
        name: payload.get("status")
        for name, payload in state.items()
        if name in REQUIRED_SCANS and payload.get("status") != "clean"
    }
    if missing:
        return _gate(
            "scanner_state",
            "Placeholder, Bandit, and dependency scanners are clean",
            "attention",
            f"Missing scanner runs: {', '.join(missing)}.",
            "Run security scan placeholder, bandit, and pip-audit.",
        )
    if not_clean:
        return _gate(
            "scanner_state",
            "Placeholder, Bandit, and dependency scanners are clean",
            "attention",
            f"Non-clean scanner states: {not_clean}.",
            "Review scanner findings before declaring V1 complete.",
        )
    return _gate(
        "scanner_state",
        "Placeholder, Bandit, and dependency scanners are clean",
        "pass",
        "Required scanner state is present and clean.",
    )


def _scheduled_task_status() -> Dict[str, Any]:
    if platform.system().lower() != "windows":
        return {
            "available": False,
            "status": "manual",
            "reason": "Scheduled Task verification is Windows-specific.",
        }
    script = repo_root() / "scripts" / "status_atlas_scheduled_task.ps1"
    if not script.exists():
        return {"available": False, "status": "attention", "reason": "status script missing"}
    powershell = shutil.which("powershell.exe") or shutil.which("powershell")
    if not powershell:
        return {"available": False, "status": "attention", "reason": "PowerShell executable not found"}
    try:
        completed = subprocess.run(  # nosec B603
            [
                powershell,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(script),
            ],
            cwd=str(repo_root()),
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )
    except Exception as exc:
        return {"available": False, "status": "attention", "reason": str(exc)}
    if completed.returncode != 0:
        return {
            "available": False,
            "status": "attention",
            "reason": completed.stderr[-500:] or "scheduled task status command failed",
        }
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return {"available": False, "status": "attention", "reason": "status output was not JSON"}
    arguments = str((payload.get("actions") or {}).get("arguments") or "")
    installed = bool(payload.get("installed"))
    hidden = "-WindowStyle Hidden" in arguments
    bounded = "-MaxTasks 1" in arguments
    state = str(payload.get("state") or "").lower()
    enabled_state = state in {"ready", "running"}
    disabled_state = state == "disabled"
    clean_result = int(payload.get("last_task_result") or 0) == 0
    safe_if_installed = hidden and bounded and clean_result and (enabled_state or disabled_state)
    status = "pass" if installed and safe_if_installed else "attention"
    return {
        "available": True,
        "status": status,
        "installed": installed,
        "hidden_window": hidden,
        "bounded": bounded,
        "state": state,
        "enabled_or_running": enabled_state,
        "disabled": disabled_state,
        "last_task_result": payload.get("last_task_result"),
    }


def _scheduled_task_gate() -> Dict[str, Any]:
    status = _scheduled_task_status()
    if status.get("status") == "pass":
        state = status.get("state") or "unknown"
        return _gate(
            "scheduled_background",
            "Background scheduling is opt-in, bounded, and hidden",
            "pass",
            (
                "Scheduled task is installed with safe settings "
                f"(state: {state}, hidden window: {status.get('hidden_window')}, "
                f"bounded: {status.get('bounded')}, last result: {status.get('last_task_result')})."
            ),
        )
    reason = str(status.get("reason") or "")
    optional_not_installed = not status.get("installed") and not reason
    optional_not_applicable = (
        not status.get("installed")
        and status.get("status") == "manual"
        and "Windows-specific" in reason
    )
    if optional_not_installed or optional_not_applicable:
        return _gate(
            "scheduled_background",
            "Background scheduling is opt-in, bounded, and hidden",
            "pass",
            (
                "No scheduled background task is installed; public release remains opt-in by default."
                if optional_not_installed
                else "Scheduled Task verification is Windows-specific; public release remains opt-in by default."
            ),
        )
    return _gate(
        "scheduled_background",
        "Background scheduling is opt-in, bounded, and hidden",
        str(status.get("status") or "attention"),
        (
            f"Installed: {status.get('installed')}; state: {status.get('state')}; "
            f"hidden window: {status.get('hidden_window')}; bounded: {status.get('bounded')}; "
            f"last result: {status.get('last_task_result')}; reason: {status.get('reason', '')}"
        ),
        "Review scripts/status_atlas_scheduled_task.ps1, then reinstall or uninstall the scheduled task.",
    )


def _docs_gate() -> Dict[str, Any]:
    required = [
        repo_root() / "README.md",
        repo_root() / "docs" / "V1_COMPLETION_CONTRACT.md",
        repo_root() / "docs" / "UPGRADE_EXECUTION_PLAN.md",
        repo_root() / "docs" / "V2_PROJECT_REALITY_PLAN.md",
        repo_root() / "docs" / "SECURITY.md",
        repo_root() / "docs" / "SERVICE_RUNBOOK.md",
    ]
    missing = [str(path) for path in required if not path.exists()]
    if missing:
        return _gate(
            "truth_synced_docs",
            "Authoritative repo docs exist",
            "attention",
            f"Missing docs: {missing}.",
            "Restore or regenerate missing Atlas repo docs.",
        )
    return _gate(
        "truth_synced_docs",
        "Authoritative repo docs exist",
        "pass",
        "README, V1 contract, upgrade plan, V2 plan, security doc, and service runbook exist.",
    )


def v1_readiness_report() -> Dict[str, Any]:
    from atlas.reports.idea_research import idea_research_plan

    audit = security_audit()
    scans = scan_state()
    public_hygiene = public_hygiene_report()
    cost = cost_status()
    queue = queue_status()
    service = service_status()
    source_candidates = [
        item for item in list_objects("evidence")
        if item.get("source_candidate")
    ]
    idea = "agent research product using source intelligence"
    idea_report = idea_alignment_report(idea, project_ref="Atlas")
    research_plan = idea_research_plan(idea, project_ref="Atlas", max_tasks=3)
    missing_kinds = sorted(EXPECTED_KINDS - set(KIND_DIRS))
    search_results = search("source review", limit=1)

    active_queue_statuses = {"queued", "running", "blocked"}
    active_queue_count = sum(
        int(count or 0)
        for status, count in (queue.get("by_status") or {}).items()
        if status in active_queue_statuses
    )

    gates = [
        _gate(
            "storage_surface",
            "Persistent storage kinds exist",
            "pass" if not missing_kinds else "attention",
            "All expected store kinds are configured." if not missing_kinds else f"Missing kinds: {missing_kinds}.",
            "" if not missing_kinds else "Add missing store kind directories before V1 close.",
        ),
        _gate(
            "search_surface",
            "Search returns Atlas objects",
            "pass" if search_results else "attention",
            "Search returned at least one object for 'source review'." if search_results else "Search returned no objects.",
            "" if search_results else "Seed or ingest Atlas objects before V1 close.",
        ),
        _gate(
            "source_intelligence",
            "Saved source candidates have source intelligence",
            "pass" if source_candidates else "attention",
            f"Saved source candidates: {len(source_candidates)}.",
            "" if source_candidates else "Save at least one governed adapter candidate.",
        ),
        _gate(
            "idea_alignment",
            "Idea alignment produces actionable output",
            "pass" if idea_report.get("best_fit_candidates") and idea_report.get("recommended_actions") else "attention",
            f"Posture: {idea_report.get('posture')}; candidates: {len(idea_report.get('best_fit_candidates') or [])}.",
            "" if idea_report.get("best_fit_candidates") else "Capture source candidates before relying on idea alignment.",
        ),
        _gate(
            "idea_research",
            "Idea research produces explicit follow-up task suggestions",
            "pass" if research_plan.get("suggested_tasks") and not research_plan.get("queue_enabled") else "attention",
            f"Suggested tasks: {len(research_plan.get('suggested_tasks') or [])}; queue enabled: {research_plan.get('queue_enabled')}.",
            "" if research_plan.get("suggested_tasks") else "Improve idea-to-research planning before V1 close.",
        ),
        _gate(
            "security_audit",
            "Security audit is clean",
            "pass" if audit.get("status") == "clean" else "attention",
            f"Security audit status: {audit.get('status')}; warnings: {audit.get('warnings') or []}.",
            "" if audit.get("status") == "clean" else "Resolve audit warnings.",
        ),
        _scan_gate(scans),
        _gate(
            "public_hygiene",
            "Tracked public repo hygiene is clean",
            "pass" if public_hygiene.get("status") == "clean" else "attention",
            (
                "Tracked Git files have no public hygiene findings."
                if public_hygiene.get("status") == "clean"
                else f"Findings: {public_hygiene.get('findings_count')}; tracked runtime files: {public_hygiene.get('tracked_runtime_file_count')}."
            ),
            "" if public_hygiene.get("status") == "clean" else "Run security public-hygiene and remove tracked private/local/runtime references.",
        ),
        _gate(
            "cost_policy",
            "Cost policy defaults to free-only",
            "pass" if cost.get("mode") == "free_only" and not (cost.get("policy") or {}).get("paid_api_enabled") else "attention",
            f"Mode: {cost.get('mode')}; paid API enabled: {(cost.get('policy') or {}).get('paid_api_enabled')}.",
            "" if cost.get("mode") == "free_only" else "Reset cost policy to free-only before V1 close.",
        ),
        _gate(
            "queue_clean",
            "Queue has no accidental active residue",
            "pass" if active_queue_count == 0 and not queue.get("next_task") else "attention",
            f"Queue total: {queue.get('total')}; statuses: {queue.get('by_status')}.",
            "" if active_queue_count == 0 and not queue.get("next_task") else "Review, complete, or cancel active queued tasks before V1 close.",
        ),
        _gate(
            "service_ready",
            "Service runner is not stopped or paused",
            "pass" if not (service.get("stop") or {}).get("stop_requested") and not (service.get("worker") or {}).get("paused") else "attention",
            f"Stop requested: {(service.get('stop') or {}).get('stop_requested')}; paused: {(service.get('worker') or {}).get('paused')}.",
            "" if not (service.get("stop") or {}).get("stop_requested") and not (service.get("worker") or {}).get("paused") else "Clear stop and resume worker before V1 close.",
        ),
        _scheduled_task_gate(),
        _docs_gate(),
    ]
    blockers = [gate for gate in gates if gate["status"] == "attention"]
    manual = [gate for gate in gates if gate["status"] == "manual"]
    return {
        "status": "v1_complete_ready" if not blockers and not manual else "not_ready",
        "blocker_count": len(blockers),
        "manual_count": len(manual),
        "gates": gates,
        "live_output_proof": {
            "source_candidates": len(source_candidates),
            "idea_alignment_posture": idea_report.get("posture"),
            "idea_research_suggested_tasks": len(research_plan.get("suggested_tasks") or []),
        },
        "stop_rule": "If status is v1_complete_ready, stop adding V1 scope. Move new major ideas to the post-V1 roadmap.",
    }


def render_v1_readiness_markdown(report: Dict[str, Any]) -> str:
    lines = [
        "# Capability Atlas V1 Readiness",
        "",
        f"Status: `{report.get('status')}`",
        f"Blockers: `{report.get('blocker_count')}`",
        f"Manual gates: `{report.get('manual_count')}`",
        "",
        "## Gates",
        "",
    ]
    for gate in report.get("gates") or []:
        lines.append(f"- **{gate.get('status')}** `{gate.get('id')}`: {gate.get('title')}")
        lines.append(f"  Evidence: {gate.get('evidence')}")
        if gate.get("next_action"):
            lines.append(f"  Next: {gate.get('next_action')}")
    lines.extend([
        "",
        "## Live Output Proof",
        "",
        f"- Source candidates: {report.get('live_output_proof', {}).get('source_candidates')}",
        f"- Idea alignment posture: {report.get('live_output_proof', {}).get('idea_alignment_posture')}",
        f"- Idea research suggested tasks: {report.get('live_output_proof', {}).get('idea_research_suggested_tasks')}",
        "",
        report.get("stop_rule") or "",
    ])
    return "\n".join(lines)
