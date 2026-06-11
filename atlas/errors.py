"""User-facing Atlas errors.

These exceptions are for expected operator problems, not programmer bugs. The
CLI catches them and prints next steps instead of raw tracebacks.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class AtlasUserError(Exception):
    message: str
    next_action: str = ""
    code: str = "atlas_user_error"

    def __str__(self) -> str:
        return self.message

    def to_dict(self) -> dict[str, object]:
        payload = {"success": False, "error": self.message, "code": self.code}
        if self.next_action:
            payload["next_action"] = self.next_action
        return payload


class MissingProjectRealityError(AtlasUserError):
    def __init__(self, project_ref: str) -> None:
        super().__init__(
            message=f"No project reality packet exists for project_ref={project_ref}.",
            next_action=(
                "Run: atlas adapter inspector <inspector-artifact-dir> "
                f"--project-ref {project_ref} --save"
            ),
            code="missing_project_reality",
        )


class MissingPlanIntentError(AtlasUserError):
    def __init__(self, project_ref: str) -> None:
        super().__init__(
            message=f"No plan intent packet exists for project_ref={project_ref}.",
            next_action=(
                "Run: atlas project plan-intent <plan-doc.md> "
                f"--project-ref {project_ref} --save"
            ),
            code="missing_plan_intent",
        )


class MissingInspectorArtifactError(AtlasUserError):
    def __init__(self, artifact_dir: str) -> None:
        super().__init__(
            message=f"Inspector artifact directory was not found: {artifact_dir}",
            next_action="Run Inspector for the target project, then pass its artifact directory to Atlas.",
            code="missing_inspector_artifacts",
        )


class MissingSourceCandidatesError(AtlasUserError):
    def __init__(self, project_ref: str) -> None:
        super().__init__(
            message=f"No saved source candidates exist for project_ref={project_ref}.",
            next_action=(
                "Add governed candidates first, for example: atlas adapter github <repo-url> "
                f"--project-ref {project_ref} --save"
            ),
            code="missing_source_candidates",
        )
