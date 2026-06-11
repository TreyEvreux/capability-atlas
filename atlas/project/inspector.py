"""Inspector artifact intake for Atlas project reality packets."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List

from atlas.schemas.core import ProjectRealityPacket
from atlas.errors import MissingInspectorArtifactError
from atlas.store.files import write_object


NOISY_SURFACE_HINTS = {
    "artifact",
    "artifacts",
    "generated",
    "tmp",
    "temp",
    "workspace",
    "workspaces",
    "clone",
    "clones",
    "validation_external",
    "proving_gate_corpus",
}


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def _digest(*parts: str) -> str:
    basis = "|".join(parts)
    return hashlib.sha256(basis.encode("utf-8")).hexdigest()[:12]


def _clean_items(items: Any, limit: int = 12) -> List[Any]:
    if not isinstance(items, list):
        return []
    out = []
    seen = set()
    for item in items:
        key = json.dumps(item, sort_keys=True, default=str) if isinstance(item, dict) else str(item)
        if not key.strip() or key in seen:
            continue
        seen.add(key)
        out.append(item)
        if len(out) >= limit:
            break
    return out


def _first_strings(items: Any, limit: int = 12) -> List[str]:
    out = []
    for item in _clean_items(items, limit=limit):
        if isinstance(item, dict):
            text = str(item.get("title") or item.get("detail") or item.get("reason") or item.get("name") or "").strip()
        else:
            text = str(item or "").strip()
        if text:
            out.append(text)
    return out


def _candidate_finding(item: Dict[str, Any], *, source_file: str) -> Dict[str, Any]:
    return {
        "title": item.get("title") or item.get("name") or "Inspector finding",
        "category": item.get("category") or source_file.replace(".json", ""),
        "severity": item.get("severity") or "unknown",
        "evidence": _first_strings(item.get("evidence"), limit=6),
        "impact": item.get("impact") or "",
        "recommendation": item.get("recommendation") or "",
        "source_file": source_file,
        "trust_status": "candidate",
    }


def _security_summary(root: Path) -> Dict[str, Any]:
    strategic = _read_json(root / "strategic_review.json")
    security = _read_json(root / "security_analysis.json")
    semgrep = _read_json(root / "semgrep_analysis.json")
    sca = _read_json(root / "sca_analysis.json")
    secrets = _read_json(root / "secrets_analysis.json")
    dependency = _read_json(root / "dependency_scan.json")

    metrics = strategic.get("metrics_dashboard") if isinstance(strategic.get("metrics_dashboard"), dict) else {}
    exposure = metrics.get("security_exposure") if isinstance(metrics.get("security_exposure"), dict) else {}
    dep_stats = dependency.get("statistics") if isinstance(dependency.get("statistics"), dict) else {}
    return {
        "scanner_status": {
            "semgrep": semgrep.get("status") or semgrep.get("result") or "unknown",
            "sca": sca.get("status") or sca.get("result") or "unknown",
            "secrets": secrets.get("status") or secrets.get("result") or "unknown",
        },
        "security_exposure": exposure,
        "dependency_vulnerabilities": dep_stats.get("total_vulnerabilities"),
        "dependency_data_source": dep_stats.get("data_source"),
        "raw_security_keys": sorted(security.keys())[:12],
        "trust_status": "candidate_until_reviewed",
    }


def _quality_summary(root: Path) -> Dict[str, Any]:
    strategic = _read_json(root / "strategic_review.json")
    health = _read_json(root / "health_score.json")
    metrics = strategic.get("metrics_dashboard") if isinstance(strategic.get("metrics_dashboard"), dict) else {}
    return {
        "health_score": health.get("score"),
        "health_grade": health.get("grade"),
        "scoring_scope": health.get("scoring_scope"),
        "dead_code": metrics.get("dead_code_pct"),
        "legacy_patterns": metrics.get("legacy_patterns"),
        "exception_handlers": metrics.get("exception_handlers"),
        "documentation_coverage": metrics.get("documentation_coverage"),
        "trust_status": "candidate_until_reviewed",
    }


def _capabilities_from_dependency_scan(root: Path) -> List[Dict[str, Any]]:
    dependency = _read_json(root / "dependency_scan.json")
    deps = dependency.get("dependencies") if isinstance(dependency.get("dependencies"), list) else []
    capabilities = []
    for dep in deps[:40]:
        name = str(dep.get("name") or "").strip()
        if not name:
            continue
        capabilities.append({
            "name": name,
            "kind": "dependency",
            "version": dep.get("version") or "",
            "ecosystem": dep.get("ecosystem") or "",
            "license": dep.get("license") or "",
            "source": dep.get("file_path") or "dependency_scan.json",
        })
    return capabilities


def _architecture_map(root: Path, trust: Dict[str, Any]) -> Dict[str, Any]:
    codebase_map = _read_json(root / "codebase_map.json")
    return {
        "files_scanned": trust.get("files_scanned"),
        "languages_parsed": trust.get("languages_parsed") or [],
        "commit_sha": trust.get("commit_sha") or "",
        "codebase_map_keys": sorted(codebase_map.keys())[:20],
    }


def _scan_caveats(root: Path, trust: Dict[str, Any], status: Dict[str, Any]) -> List[str]:
    caveats = _first_strings(trust.get("limitations"), limit=12)
    caveats.extend(_first_strings(status.get("limitations"), limit=12))
    for error in status.get("errors") or []:
        text = str(error or "").strip()
        if text:
            caveats.append(text.splitlines()[0])
    project_path = str(trust.get("project_path") or "").lower()
    if any(hint in project_path for hint in NOISY_SURFACE_HINTS):
        caveats.append("Project path itself includes a known noisy surface hint.")
    artifact_names = {path.name.lower() for path in root.iterdir()} if root.exists() else set()
    if {"analysis_status.json", "trust_envelope.json", "strategic_review.json"} - artifact_names:
        caveats.append("Inspector artifact directory is missing one or more expected summary files.")
    return list(dict.fromkeys(caveats))


def build_project_reality_from_inspector(artifact_dir: str, *, project_ref: str) -> ProjectRealityPacket:
    root = Path(artifact_dir).resolve()
    if not root.exists() or not root.is_dir():
        raise MissingInspectorArtifactError(str(artifact_dir))

    trust = _read_json(root / "trust_envelope.json")
    status = _read_json(root / "analysis_status.json")
    strategic = _read_json(root / "strategic_review.json")
    health = _read_json(root / "health_score.json")

    project_path = str(trust.get("project_path") or "")
    scan_caveats = _scan_caveats(root, trust, status)
    limitations = _clean_items(trust.get("limitations"), limit=12) + _clean_items(status.get("limitations"), limit=12)
    candidate_findings = []
    for key in ["risk_intersections", "blockers", "quick_wins"]:
        for item in _clean_items(strategic.get(key), limit=10):
            if isinstance(item, dict):
                candidate_findings.append(_candidate_finding(item, source_file="strategic_review.json"))

    candidate_findings.append({
        "title": f"Inspector health score {health.get('score', 'unknown')} ({health.get('grade', 'unknown')})",
        "category": "health_score",
        "severity": "candidate",
        "evidence": [f"health_score.json score={health.get('score')} grade={health.get('grade')}"],
        "impact": "Overall scanner score may point to review pressure, but needs human interpretation.",
        "recommendation": "Use as prioritization signal, not final project truth.",
        "source_file": "health_score.json",
        "trust_status": "candidate",
    })

    packet = ProjectRealityPacket(
        id=f"prj-{project_ref.lower().replace(' ', '-')}-{_digest(project_ref, str(root))}",
        project_ref=project_ref,
        project_path=project_path,
        source_ref=str(root),
        scan_profile={
            "inspector_version": trust.get("inspector_version"),
            "scan_timestamp": trust.get("scan_timestamp"),
            "depth_level": trust.get("depth_level"),
            "files_scanned": trust.get("files_scanned"),
            "languages_parsed": trust.get("languages_parsed") or [],
            "tool_availability": trust.get("tool_availability") or {},
            "limitations": limitations,
            "caveats": scan_caveats,
            "trust_rule": "Raw scanner findings are candidate findings until reviewed.",
        },
        architecture_map=_architecture_map(root, trust),
        capability_inventory=_capabilities_from_dependency_scan(root),
        runtime_surfaces=[
            "background workers/queues require project-specific review",
            "auth/tool-call boundaries require project-specific review",
        ],
        data_and_state=[
            "Inspector packet summarizes code and dependency state; runtime data stores require targeted review.",
        ],
        security_posture=_security_summary(root),
        quality_posture=_quality_summary(root),
        hotspots=[finding for finding in candidate_findings if finding.get("category") in {"risk_intersection", "blocker"}][:12],
        known_false_positives=[
            "Broad static scans may include artifacts, generated files, tests, cloned code, or experimental workspaces unless scan profile proves exclusion.",
        ],
        verified_findings=[],
        candidate_findings=candidate_findings[:25],
        adoption_constraints=[
            "Treat scanner output as candidate evidence until reviewed.",
            "Prefer adapters/prototypes before replacing project architecture.",
            "Do not install or execute external code through Atlas.",
        ],
        upgrade_questions=[
            "Which saved candidates reduce verified project risk without increasing architecture coupling?",
            "Which candidates support current roadmap goals with the smallest prototype?",
            "Which scanner findings need human verification before plan changes?",
        ],
        evidence_refs=[str(root / name) for name in [
            "trust_envelope.json",
            "analysis_status.json",
            "strategic_review.json",
            "health_score.json",
            "dependency_scan.json",
        ] if (root / name).exists()],
    )
    return packet


def save_project_reality(packet: ProjectRealityPacket) -> Dict[str, Any]:
    path = write_object("project_reality", packet.id, packet.to_dict())
    return {"id": packet.id, "path": str(path), "packet": packet.to_dict()}
