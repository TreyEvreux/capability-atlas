"""Read-only GitHub/repo metadata adapter."""

from __future__ import annotations

import json
import urllib.request
from typing import Any, Dict, List
from urllib.parse import quote, urlparse

from atlas.research.adapters.base import SourceCandidate, candidate_id
from atlas.research.source_fetch import MAX_FETCH_BYTES, TIMEOUT_SECONDS, _SafeRedirectHandler
from atlas.research.source_intelligence import source_intelligence
from atlas.security.url_policy import validate_external_url


DEPENDENCY_MANIFEST_NAMES = {
    "package.json",
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "pyproject.toml",
    "requirements.txt",
    "requirements-dev.txt",
    "requirements.lock",
    "requirements-dev.lock",
    "poetry.lock",
    "uv.lock",
    "pipfile",
    "pipfile.lock",
    "cargo.toml",
    "cargo.lock",
    "go.mod",
    "go.sum",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "gemfile",
    "gemfile.lock",
    "composer.json",
    "composer.lock",
}

SECURITY_FILE_NAMES = {
    "security.md",
    ".github/dependabot.yml",
    ".github/dependabot.yaml",
    ".github/codeql/codeql-config.yml",
    ".github/codeql/codeql-config.yaml",
}


def _fetch_github_json(api_url: str) -> Dict[str, Any]:
    policy = validate_external_url(api_url)
    if not policy.ok:
        return {
            "ok": False,
            "status": None,
            "data": {},
            "error": policy.error,
            "security": policy.security(),
        }
    request = urllib.request.Request(
        policy.normalized_url,
        headers={
            "User-Agent": "CapabilityAtlas/0.1 (+local research; read-only GitHub metadata)",
            "Accept": "application/vnd.github+json",
        },
    )
    try:
        opener = urllib.request.build_opener(_SafeRedirectHandler)
        with opener.open(request, timeout=TIMEOUT_SECONDS) as response:
            status = getattr(response, "status", None)
            raw = response.read(MAX_FETCH_BYTES + 1)
    except Exception as exc:
        return {
            "ok": False,
            "status": None,
            "data": {},
            "error": str(exc),
            "security": {"grade": "unknown", "risk_flags": [], "matched_patterns": [], "note": "Metadata fetch failed."},
        }
    if len(raw) > MAX_FETCH_BYTES:
        return {
            "ok": False,
            "status": status,
            "data": {},
            "error": "metadata response exceeded fetch limit",
            "security": {"grade": "unknown", "risk_flags": ["metadata_response_too_large"], "matched_patterns": []},
        }
    try:
        data = json.loads(raw.decode("utf-8", errors="replace"))
    except json.JSONDecodeError as exc:
        return {
            "ok": False,
            "status": status,
            "data": {},
            "error": f"metadata response was not JSON: {exc}",
            "security": {"grade": "unknown", "risk_flags": ["metadata_not_json"], "matched_patterns": []},
        }
    return {
        "ok": True,
        "status": status,
        "data": data,
        "error": "",
        "security": {"grade": "low", "risk_flags": [], "matched_patterns": []},
    }


def _fetch_github_repo_metadata(owner: str, repo: str) -> Dict[str, Any]:
    return _fetch_github_json(f"https://api.github.com/repos/{owner}/{repo}")


def _fetch_github_tree(owner: str, repo: str, ref: str) -> Dict[str, Any]:
    safe_ref = quote(ref or "HEAD", safe="")
    return _fetch_github_json(f"https://api.github.com/repos/{owner}/{repo}/git/trees/{safe_ref}?recursive=1")


def _fetch_github_contents(owner: str, repo: str, path: str, ref: str) -> Dict[str, Any]:
    safe_path = quote(path.strip("/"), safe="/")
    suffix = f"/{safe_path}" if safe_path else ""
    safe_ref = quote(ref or "HEAD", safe="")
    return _fetch_github_json(f"https://api.github.com/repos/{owner}/{repo}/contents{suffix}?ref={safe_ref}")


def _path_name(path: str) -> str:
    return path.replace("\\", "/").strip("/").split("/")[-1].lower()


def _ecosystems_for_manifests(paths: List[str]) -> List[str]:
    ecosystems = set()
    for path in paths:
        name = _path_name(path)
        if name in {"package.json", "package-lock.json", "pnpm-lock.yaml", "yarn.lock"}:
            ecosystems.add("node")
        if name in {"pyproject.toml", "requirements.txt", "requirements-dev.txt", "poetry.lock", "uv.lock", "pipfile", "pipfile.lock"}:
            ecosystems.add("python")
        if name in {"cargo.toml", "cargo.lock"}:
            ecosystems.add("rust")
        if name in {"go.mod", "go.sum"}:
            ecosystems.add("go")
        if name in {"pom.xml", "build.gradle", "build.gradle.kts"}:
            ecosystems.add("jvm")
        if name in {"gemfile", "gemfile.lock"}:
            ecosystems.add("ruby")
        if name in {"composer.json", "composer.lock"}:
            ecosystems.add("php")
    return sorted(ecosystems)


def _surface_from_paths(
    file_paths: List[str],
    *,
    fetch_ok: bool,
    status: Any,
    error: str = "",
    truncated: bool = False,
    total_tree_items: int | None = None,
    inspection_scope: str = "unknown",
) -> Dict[str, Any]:
    lower_paths = {path.lower(): path for path in file_paths}
    manifest_paths = [
        path
        for path in file_paths
        if _path_name(path) in DEPENDENCY_MANIFEST_NAMES
    ]
    test_files = [
        path for path in file_paths
        if (
            path.lower().startswith(("test/", "tests/"))
            or "/tests/" in path.lower()
            or "/test/" in path.lower()
            or "__tests__" in path.lower()
            or _path_name(path).startswith("test_")
            or _path_name(path).endswith("_test.py")
            or _path_name(path).endswith(".test.ts")
            or _path_name(path).endswith(".test.js")
            or _path_name(path).endswith(".spec.ts")
            or _path_name(path).endswith(".spec.js")
        )
    ]
    ci_files = [
        path for path in file_paths
        if (
            path.lower().startswith(".github/workflows/")
            or path.lower() in {".travis.yml", "azure-pipelines.yml", "circle.yml"}
            or path.lower().startswith(".circleci/")
        )
    ]
    security_files = [
        original
        for lower, original in lower_paths.items()
        if lower in SECURITY_FILE_NAMES
    ]
    docs_files = [
        path for path in file_paths
        if (
            _path_name(path) in {"readme.md", "readme.rst", "readme.txt", "mkdocs.yml"}
            or path.lower().startswith(("docs/", "doc/"))
        )
    ]
    return {
        "tree_fetch_ok": bool(fetch_ok),
        "tree_status": status,
        "tree_error": error,
        "tree_truncated": bool(truncated),
        "inspection_scope": inspection_scope,
        "total_tree_items": total_tree_items if total_tree_items is not None else len(file_paths),
        "total_files": len(file_paths),
        "sample_files": file_paths[:40],
        "dependency_manifests": manifest_paths[:40],
        "package_ecosystems": _ecosystems_for_manifests(manifest_paths),
        "test_files_count": len(test_files),
        "test_file_samples": test_files[:25],
        "ci_files": ci_files[:25],
        "security_files": security_files[:25],
        "docs_files": docs_files[:25],
        "has_readme": any(_path_name(path) in {"readme.md", "readme.rst", "readme.txt"} for path in docs_files),
        "has_tests": bool(test_files),
        "has_ci": bool(ci_files),
        "has_security_policy": any(_path_name(path) == "security.md" for path in security_files),
        "has_dependabot": any("dependabot." in path.lower() for path in security_files),
    }


def _analyze_tree(tree_result: Dict[str, Any]) -> Dict[str, Any]:
    data = tree_result.get("data") or {}
    tree = data.get("tree") if isinstance(data.get("tree"), list) else []
    file_paths = [
        str(item.get("path") or "")
        for item in tree
        if isinstance(item, dict) and item.get("type") == "blob" and item.get("path")
    ]
    return _surface_from_paths(
        file_paths,
        fetch_ok=bool(tree_result.get("ok")),
        status=tree_result.get("status"),
        error=str(tree_result.get("error", "")),
        truncated=bool(data.get("truncated")),
        total_tree_items=len(tree),
        inspection_scope="recursive_tree",
    )


def _analyze_contents_results(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    file_paths: List[str] = []
    statuses = []
    errors = []
    for result in results:
        statuses.append(result.get("status"))
        if not result.get("ok"):
            errors.append(str(result.get("error") or "unknown content listing failure"))
            continue
        data = result.get("data")
        entries = data if isinstance(data, list) else [data] if isinstance(data, dict) else []
        for item in entries:
            if not isinstance(item, dict):
                continue
            item_type = item.get("type")
            item_path = str(item.get("path") or "")
            if item_type == "file" and item_path:
                file_paths.append(item_path)
            elif item_type == "dir" and item_path.lower() in {"tests", "test", "docs", "doc"}:
                file_paths.append(f"{item_path}/")
    return _surface_from_paths(
        list(dict.fromkeys(file_paths)),
        fetch_ok=bool(file_paths),
        status=next((status for status in statuses if status is not None), None),
        error="; ".join(errors),
        truncated=False,
        inspection_scope="bounded_contents_fallback",
    )


def _fetch_github_file_surface(owner: str, repo: str, ref: str) -> Dict[str, Any]:
    tree_result = _fetch_github_tree(owner, repo, ref)
    tree_surface = _analyze_tree(tree_result)
    if tree_surface.get("tree_fetch_ok"):
        return tree_surface

    fallback_paths = ["", ".github", ".github/workflows", "tests", "test", "docs", "doc"]
    fallback_results = [
        _fetch_github_contents(owner, repo, path, ref)
        for path in fallback_paths
    ]
    fallback_surface = _analyze_contents_results(fallback_results)
    fallback_surface["recursive_tree_error"] = tree_surface.get("tree_error")
    fallback_surface["recursive_tree_status"] = tree_surface.get("tree_status")
    fallback_surface["recursive_tree_fetch_ok"] = False
    return fallback_surface


def _file_surface_fetch_error(file_surface: Dict[str, Any]) -> str:
    return str(
        file_surface.get("tree_error")
        or file_surface.get("recursive_tree_error")
        or "unknown file surface metadata failure"
    )


def inspect_github_url(url: str) -> dict:
    parsed = urlparse(url)
    parts = [part for part in parsed.path.split("/") if part]
    policy = validate_external_url(url)
    if parsed.hostname not in {"github.com", "www.github.com"} or len(parts) < 2:
        return SourceCandidate(
            id=candidate_id(url),
            source_type="github",
            source_ref=url,
            title="Invalid GitHub repository URL",
            policy={"ok": False, "risk_flags": ["not_github_repo_url"]},
            missing_proof=["Provide a github.com/owner/repo URL."],
        ).to_dict()

    owner, repo = parts[0], parts[1]
    fetched = _fetch_github_repo_metadata(owner, repo)
    data = fetched.get("data") or {}
    default_branch = data.get("default_branch") or "HEAD"
    file_surface = _fetch_github_file_surface(owner, repo, str(default_branch)) if fetched.get("ok") else {
        "tree_fetch_ok": False,
        "tree_status": None,
        "tree_error": "repo metadata unavailable; file surface was not requested",
        "tree_truncated": False,
        "inspection_scope": "not_requested",
        "total_tree_items": 0,
        "total_files": 0,
        "sample_files": [],
        "dependency_manifests": [],
        "package_ecosystems": [],
        "test_files_count": 0,
        "test_file_samples": [],
        "ci_files": [],
        "security_files": [],
        "docs_files": [],
        "has_readme": False,
        "has_tests": False,
        "has_ci": False,
        "has_security_policy": False,
        "has_dependabot": False,
    }
    license_data = data.get("license") if isinstance(data.get("license"), dict) else {}
    license_value = license_data.get("spdx_id") or license_data.get("key") or "unknown"
    risk_flags = list(policy.risk_flags)
    risk_flags.extend((fetched.get("security") or {}).get("risk_flags") or [])
    if data.get("archived"):
        risk_flags.append("github_repo_archived")
    if data.get("disabled"):
        risk_flags.append("github_repo_disabled")
    if file_surface.get("tree_truncated"):
        risk_flags.append("github_tree_truncated")
    missing_proof = [
        "No source-review copy/adapt surface has been approved.",
        "No files were cloned, imported, installed, or executed.",
    ]
    if file_surface.get("dependency_manifests"):
        missing_proof.append("Dependency manifests were found but vulnerabilities have not been audited.")
    else:
        missing_proof.append("Dependency manifests were not observed or could not be inspected.")
    if not file_surface.get("has_tests"):
        missing_proof.append("Test surface was not observed or could not be inspected.")
    if not file_surface.get("tree_fetch_ok"):
        missing_proof.append(f"GitHub file surface metadata fetch failed: {_file_surface_fetch_error(file_surface)}")
    elif file_surface.get("recursive_tree_fetch_ok") is False:
        missing_proof.append(
            f"Recursive GitHub tree metadata fetch fell back to bounded contents: {_file_surface_fetch_error(file_surface)}"
        )
    if license_value == "unknown":
        missing_proof.append("License has not been verified.")
    if not fetched.get("ok"):
        missing_proof.append(f"GitHub API metadata fetch failed: {fetched.get('error')}")

    candidate = SourceCandidate(
        id=candidate_id(url),
        source_type="github",
        source_ref=url,
        title=f"{owner}/{repo}",
        excerpt="Read-only GitHub repository metadata candidate. No clone, install, or execution performed.",
        metadata={
            "owner": owner,
            "repo": repo,
            "html_url": f"https://github.com/{owner}/{repo}",
            "description": data.get("description") or "",
            "language": data.get("language") or "",
            "topics": data.get("topics") or [],
            "stars": data.get("stargazers_count"),
            "forks": data.get("forks_count"),
            "watchers": data.get("watchers_count"),
            "open_issues_count": data.get("open_issues_count"),
            "default_branch": default_branch,
            "created_at": data.get("created_at"),
            "updated_at": data.get("updated_at"),
            "pushed_at": data.get("pushed_at"),
            "archived": data.get("archived"),
            "disabled": data.get("disabled"),
            "private": data.get("private"),
            "is_template": data.get("is_template"),
            "has_readme": file_surface.get("has_readme"),
            "license": license_value,
            "dependency_security": "manifests_found_not_audited" if file_surface.get("dependency_manifests") else "unknown",
            "file_surface": file_surface,
            "metadata_status": fetched.get("status"),
            "metadata_fetch_ok": bool(fetched.get("ok")),
        },
        policy={
            "ok": policy.ok,
            "risk_flags": risk_flags,
            "error": policy.error or fetched.get("error", ""),
            "clone_performed": False,
            "execution_performed": False,
            "install_performed": False,
            "api_metadata_performed": bool(fetched.get("ok")),
            "tree_metadata_performed": bool(file_surface.get("tree_fetch_ok")),
        },
        missing_proof=missing_proof,
    ).to_dict()
    intelligence = source_intelligence(candidate)
    candidate["intelligence"] = intelligence
    candidate["recommended_reuse_tier"] = intelligence["recommended_reuse_tier"]
    return candidate
