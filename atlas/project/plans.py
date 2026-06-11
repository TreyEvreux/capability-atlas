"""Curated project plan-intent intake."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Dict, Iterable, List

from atlas.errors import AtlasUserError
from atlas.schemas.core import Evidence, PlanIntentPacket
from atlas.store.evidence_ledger import append_ledger_record
from atlas.store.files import write_object


GOAL_TERMS = {
    "goal",
    "objective",
    "target",
    "outcome",
    "north star",
    "success",
    "ready",
    "complete",
}
GAP_TERMS = {
    "gap",
    "missing",
    "blocker",
    "risk",
    "weak",
    "needs",
    "need",
    "not yet",
    "todo",
    "readiness",
}
CAPABILITY_TERMS = {
    "capability",
    "system",
    "agent",
    "worker",
    "queue",
    "dashboard",
    "observability",
    "tracing",
    "guardrail",
    "eval",
    "evaluation",
    "security",
    "research",
    "workflow",
    "persistence",
}
CONSTRAINT_TERMS = {
    "constraint",
    "do not",
    "must not",
    "must",
    "security",
    "budget",
    "cost",
    "approval",
    "human",
    "governed",
}
DEFER_TERMS = {
    "defer",
    "later",
    "post-v",
    "out of scope",
    "not now",
}
SKIP_SECTION_TERMS = {
    "completed",
    "done",
    "history",
    "historical",
    "archive",
    "appendix",
    "source",
    "sources",
    "audit log",
    "raw output",
}
SKIP_LINE_TERMS = {
    "source:**",
    "synthesized from",
    "status: complete",
    "[status: complete",
    "code-complete",
    "already complete",
    "was exceeded",
}


def _digest(parts: Iterable[str]) -> str:
    basis = "|".join(parts)
    return hashlib.sha256(basis.encode("utf-8")).hexdigest()[:12]


def _clean_line(line: str) -> str:
    text = re.sub(r"^\s*[-*#>\d.)\[\]\s]+", "", line).strip()
    text = re.sub(r"\s+", " ", text)
    return text


def _section_label(raw: str) -> str:
    text = raw.strip()
    if not text.startswith("#"):
        return ""
    return _clean_line(text).lower()


def _skip_line(text: str, section: str) -> bool:
    lowered = text.lower()
    if any(term in section for term in SKIP_SECTION_TERMS):
        return True
    if any(term in lowered for term in SKIP_LINE_TERMS):
        return True
    if lowered.startswith(("return ", "def ", "class ", "import ", "from ")):
        return True
    return False


def _strong_match(text: str, mode: str) -> bool:
    lowered = text.lower().strip()
    if mode == "goal":
        return lowered.startswith(("goal:", "objective:", "target:", "north star:", "outcome:"))
    if mode == "roadmap":
        return lowered.startswith(("next:", "phase:", "milestone:", "roadmap:")) or bool(re.match(r"^(phase|m\d+|l\d+|n\d+|arch-\d+)\b", lowered))
    if mode == "constraint":
        return lowered.startswith(("constraint:", "must ", "must not ", "do not ", "no exceptions", "security boundary:"))
    if mode == "gap":
        return lowered.startswith(("gap:", "blocker:", "missing:", "risk:", "not yet:", "needs:", "need:")) or "needs verification" in lowered
    if mode == "capability":
        return lowered.startswith(("capability:", "needed capability:", "planned capability:", "system:")) or "| needed capability" in lowered
    if mode == "deferred":
        return lowered.startswith(("defer:", "deferred:", "later:", "post-v", "out of scope:"))
    if mode == "success":
        return lowered.startswith(("success:", "success criteria:", "acceptance:", "done when:", "exit:"))
    return False


def _interesting_lines(
    path: Path,
    terms: set[str],
    *,
    section_terms: set[str] | None = None,
    match_mode: str = "",
    limit: int = 12,
) -> List[str]:
    try:
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return []
    out = []
    seen = set()
    section = ""
    for raw in lines:
        label = _section_label(raw)
        if label:
            section = label
            continue
        text = _clean_line(raw)
        lowered = text.lower()
        if len(text) < 12 or len(text) > 260:
            continue
        if _skip_line(text, section):
            continue
        explicit_section = bool(section_terms and any(term in section for term in section_terms))
        keyword_match = _strong_match(text, match_mode) if match_mode else any(term in lowered for term in terms)
        if (explicit_section or keyword_match) and text not in seen:
            confidence = "explicit" if explicit_section else "inferred"
            seen.add(text)
            out.append(f"{path.name} [{confidence}]: {text}")
        if len(out) >= limit:
            break
    return out


def _safe_source_paths(paths: List[str]) -> List[Path]:
    resolved = []
    for value in paths:
        path = Path(value).resolve()
        if not path.exists() or not path.is_file():
            raise AtlasUserError(
                message=f"Plan document was not found: {value}",
                next_action="Check the path, then rerun atlas project plan-intent with one or more .md/.txt/.rst files.",
                code="missing_plan_doc",
            )
        if path.suffix.lower() not in {".md", ".txt", ".rst"}:
            raise AtlasUserError(
                message=f"Plan document must be text/markdown: {value}",
                next_action="Use .md, .txt, or .rst plan files for Atlas plan-intent intake.",
                code="unsupported_plan_doc_type",
            )
        resolved.append(path)
    return resolved


def build_plan_intent_packet(paths: List[str], *, project_ref: str) -> PlanIntentPacket:
    docs = _safe_source_paths(paths)
    source_refs = [str(path) for path in docs]
    active_goals: List[str] = []
    roadmap_items: List[str] = []
    stated_constraints: List[str] = []
    known_gaps: List[str] = []
    planned_capabilities: List[str] = []
    deferred_directions: List[str] = []
    success_criteria: List[str] = []

    for path in docs:
        active_goals.extend(_interesting_lines(path, GOAL_TERMS, section_terms={"active goal", "current goal", "objective", "north star"}, match_mode="goal", limit=10))
        roadmap_items.extend(_interesting_lines(path, {"roadmap", "phase", "sprint", "milestone", "next"}, section_terms={"roadmap", "phase", "milestone", "next"}, match_mode="roadmap", limit=8))
        stated_constraints.extend(_interesting_lines(path, CONSTRAINT_TERMS, section_terms={"constraint", "boundary", "security", "cost", "governance"}, match_mode="constraint", limit=10))
        known_gaps.extend(_interesting_lines(path, GAP_TERMS, section_terms={"current gap", "known gap", "blocker", "risk", "missing"}, match_mode="gap", limit=10))
        planned_capabilities.extend(_interesting_lines(path, CAPABILITY_TERMS, section_terms={"planned capability", "capability", "system"}, match_mode="capability", limit=12))
        deferred_directions.extend(_interesting_lines(path, DEFER_TERMS, section_terms={"deferred", "later", "post-v", "out of scope"}, match_mode="deferred", limit=6))
        success_criteria.extend(_interesting_lines(path, {"acceptance", "done", "success", "complete", "ready"}, section_terms={"success criteria", "acceptance", "done when"}, match_mode="success", limit=8))

    packet = PlanIntentPacket(
        id=f"plan-{project_ref.lower().replace(' ', '-')}-{_digest(source_refs)}",
        project_ref=project_ref,
        source_refs=source_refs,
        active_goals=list(dict.fromkeys(active_goals))[:30],
        roadmap_items=list(dict.fromkeys(roadmap_items))[:25],
        stated_constraints=list(dict.fromkeys(stated_constraints))[:25],
        known_gaps=list(dict.fromkeys(known_gaps))[:30],
        planned_capabilities=list(dict.fromkeys(planned_capabilities))[:35],
        deferred_directions=list(dict.fromkeys(deferred_directions))[:15],
        success_criteria=list(dict.fromkeys(success_criteria))[:25],
        evidence_refs=[],
        scan_notes=[
            "Plan intent is extracted from curated docs and represents stated intent, not proof of implementation.",
            "Only text/markdown docs are accepted for this packet.",
            "Items marked [explicit] came from matching sections; [inferred] came from keyword context.",
            "Completed, historical, source-note, appendix, and raw-output sections are excluded.",
        ],
    )
    return packet


def save_plan_intent(packet: PlanIntentPacket) -> Dict[str, object]:
    evidence_refs = []
    for source_ref in packet.source_refs:
        path = Path(source_ref)
        evidence = Evidence(
            id=f"ev-plan-{packet.project_ref.lower().replace(' ', '-')}-{_digest([source_ref])}",
            source_type="project_plan_doc",
            source_ref=source_ref,
            summary=f"Curated plan-intent source for {packet.project_ref}: {path.name}",
            trust_tier="unverified",
            notes="Plan docs show intent and constraints, not implementation proof.",
        )
        payload = evidence.to_dict()
        payload["project_ref"] = packet.project_ref
        write_object("evidence", evidence.id, payload)
        append_ledger_record(payload)
        evidence_refs.append(evidence.id)
    packet.evidence_refs = evidence_refs
    path = write_object("plan_intent", packet.id, packet.to_dict())
    return {"id": packet.id, "path": str(path), "packet": packet.to_dict()}
