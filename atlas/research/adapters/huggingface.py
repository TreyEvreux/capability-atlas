"""Read-only Hugging Face Hub metadata adapter."""

from __future__ import annotations

import json
import urllib.request
from typing import Any, Dict, List, Tuple
from urllib.parse import quote, urlparse

from atlas.research.adapters.base import SourceCandidate, candidate_id
from atlas.research.source_fetch import MAX_FETCH_BYTES, TIMEOUT_SECONDS, _SafeRedirectHandler
from atlas.research.source_intelligence import source_intelligence
from atlas.security.url_policy import validate_external_url


HF_HOSTS = {"huggingface.co", "www.huggingface.co"}
STOP_PATH_PARTS = {"blob", "tree", "resolve", "discussions", "commit", "settings"}
PICKLE_OR_BINARY_SUFFIXES = (".bin", ".pt", ".pth", ".ckpt", ".pkl", ".pickle")
CODE_SUFFIXES = (".py", ".ipynb", ".sh", ".ps1", ".bat", ".cmd")


def _repo_from_url(url: str) -> Tuple[str, str, List[str]]:
    parsed = urlparse(url)
    parts = [part for part in parsed.path.split("/") if part]
    if parsed.hostname not in HF_HOSTS:
        return "", "", ["not_huggingface_url"]
    if not parts:
        return "", "", ["missing_huggingface_repo"]

    repo_type = "model"
    if parts[0] in {"datasets", "spaces"}:
        repo_type = "dataset" if parts[0] == "datasets" else "space"
        parts = parts[1:]

    repo_parts: List[str] = []
    for part in parts:
        if part in STOP_PATH_PARTS:
            break
        repo_parts.append(part)
        if len(repo_parts) == 2:
            break

    if not repo_parts:
        return repo_type, "", ["missing_huggingface_repo"]
    return repo_type, "/".join(repo_parts), []


def _api_url(repo_type: str, repo_id: str) -> str:
    api_collection = {
        "model": "models",
        "dataset": "datasets",
        "space": "spaces",
    }[repo_type]
    safe_repo_id = "/".join(quote(part, safe="") for part in repo_id.split("/"))
    return f"https://huggingface.co/api/{api_collection}/{safe_repo_id}"


def _fetch_hf_json(api_url: str) -> Dict[str, Any]:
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
            "User-Agent": "CapabilityAtlas/0.1 (+local research; read-only Hugging Face metadata)",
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


def _license_from(data: Dict[str, Any]) -> str:
    card = data.get("cardData") if isinstance(data.get("cardData"), dict) else {}
    license_value = card.get("license")
    if isinstance(license_value, list):
        license_value = ", ".join(str(item) for item in license_value if item)
    if license_value:
        return str(license_value)
    for tag in data.get("tags") or []:
        tag_text = str(tag)
        if tag_text.startswith("license:"):
            return tag_text.split(":", 1)[1]
    return "unknown"


def _file_signals(data: Dict[str, Any]) -> Dict[str, Any]:
    siblings = data.get("siblings") or []
    filenames = [
        str(item.get("rfilename"))
        for item in siblings
        if isinstance(item, dict) and item.get("rfilename")
    ]
    code_files = [name for name in filenames if name.lower().endswith(CODE_SUFFIXES)]
    binary_weight_files = [name for name in filenames if name.lower().endswith(PICKLE_OR_BINARY_SUFFIXES)]
    return {
        "siblings_count": len(filenames),
        "has_readme": any(name.lower() == "readme.md" for name in filenames),
        "code_files": code_files[:25],
        "binary_weight_files": binary_weight_files[:25],
        "uses_safetensors": bool(data.get("safetensors")) or any(name.lower().endswith(".safetensors") for name in filenames),
    }


def _review_signals(repo_type: str, data: Dict[str, Any], license_value: str, file_signals: Dict[str, Any]) -> Dict[str, Any]:
    risks: List[str] = []
    positives: List[str] = []
    missing: List[str] = []

    if license_value == "unknown":
        missing.append("License was not present in fetched metadata.")
    else:
        positives.append(f"License metadata present: {license_value}.")

    if data.get("gated") or data.get("private"):
        risks.append("gated_or_private_repo")
    if repo_type == "model" and file_signals["binary_weight_files"]:
        risks.append("binary_or_pickle_weight_files_require_safe_loading_review")
    if repo_type == "model" and not file_signals["uses_safetensors"]:
        missing.append("Safetensors usage was not observed in metadata or listed files.")
    if file_signals["code_files"]:
        risks.append("repo_contains_code_files")
    if not file_signals["has_readme"]:
        missing.append("README/model card was not observed in listed files.")

    if data.get("downloads") is not None:
        positives.append(f"Download count observed: {data.get('downloads')}.")
    if data.get("likes") is not None:
        positives.append(f"Like count observed: {data.get('likes')}.")

    return {
        "positive_signals": positives,
        "risk_flags": risks,
        "missing_proof": missing,
    }


def inspect_huggingface_url(url: str) -> dict:
    policy = validate_external_url(url)
    repo_type, repo_id, parse_errors = _repo_from_url(url)
    if parse_errors:
        return SourceCandidate(
            id=candidate_id(url),
            source_type="huggingface",
            source_ref=url,
            title="Invalid Hugging Face Hub URL",
            policy={"ok": False, "risk_flags": parse_errors, "error": "; ".join(parse_errors)},
            missing_proof=["Provide a huggingface.co model, dataset, or Space URL."],
        ).to_dict()

    api_url = _api_url(repo_type, repo_id)
    fetched = _fetch_hf_json(api_url)
    data = fetched.get("data") or {}
    license_value = _license_from(data)
    file_signals = _file_signals(data)
    review_signals = _review_signals(repo_type, data, license_value, file_signals)
    metadata_failed = not fetched.get("ok")

    missing_proof = [
        "No model, dataset, or Space files were downloaded.",
        "No code or model artifact was executed.",
        "Claims, benchmarks, and fit still need source review before adoption.",
    ]
    missing_proof.extend(review_signals["missing_proof"])
    if metadata_failed:
        missing_proof.append(f"Hugging Face API metadata fetch failed: {fetched.get('error')}")

    risk_flags = list(policy.risk_flags)
    risk_flags.extend((fetched.get("security") or {}).get("risk_flags") or [])
    risk_flags.extend(review_signals["risk_flags"])

    title = str(data.get("modelId") or data.get("id") or repo_id)
    tags = [str(tag) for tag in (data.get("tags") or [])]
    candidate = SourceCandidate(
        id=candidate_id(url),
        source_type=f"huggingface_{repo_type}",
        source_ref=url,
        title=title,
        excerpt=f"Read-only Hugging Face {repo_type} metadata candidate. No download, inference, import, or execution performed.",
        metadata={
            "repo_type": repo_type,
            "repo_id": repo_id,
            "hf_url": f"https://huggingface.co/{'datasets/' if repo_type == 'dataset' else 'spaces/' if repo_type == 'space' else ''}{repo_id}",
            "api_url": api_url,
            "author": data.get("author") or (repo_id.split("/", 1)[0] if "/" in repo_id else ""),
            "pipeline_tag": data.get("pipeline_tag"),
            "library_name": data.get("library_name"),
            "license": license_value,
            "downloads": data.get("downloads"),
            "likes": data.get("likes"),
            "last_modified": data.get("lastModified"),
            "created_at": data.get("createdAt"),
            "gated": data.get("gated"),
            "private": data.get("private"),
            "disabled": data.get("disabled"),
            "tags": tags[:40],
            **file_signals,
            "metadata_status": fetched.get("status"),
            "metadata_fetch_ok": bool(fetched.get("ok")),
        },
        policy={
            "ok": policy.ok and not parse_errors,
            "risk_flags": risk_flags,
            "error": policy.error or fetched.get("error", ""),
            "download_performed": False,
            "inference_performed": False,
            "execution_performed": False,
            "install_performed": False,
        },
        recommended_reuse_tier="reference_only",
        missing_proof=missing_proof,
    ).to_dict()
    intelligence = source_intelligence(candidate)
    candidate["intelligence"] = intelligence
    candidate["recommended_reuse_tier"] = intelligence["recommended_reuse_tier"]
    return candidate
