"""Golden query evaluation for Atlas search."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from atlas.store.query import search


DEFAULT_GOLDEN_QUERIES = [
    {
        "id": "source-review",
        "query": "source review reuse grading",
        "expected": [{"kind": "capability", "id": "cap-source-review"}],
    },
    {
        "id": "decision-packet",
        "query": "durable workflow engine persistent research",
        "expected": [{"kind": "decision_packet", "id": "dp-defer-durable-workflow-engine-p0"}],
    },
    {
        "id": "inventory",
        "query": "internal repository inventory",
        "expected": [{"kind": "capability", "id": "cap-internal-inventory"}],
    },
    {
        "id": "opportunity-routing",
        "query": "opportunity routing research fit briefs",
        "expected": [{"kind": "capability", "id": "cap-opportunity-routing"}],
    },
]


def run_golden_queries(*, limit: int = 10, queries: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    cases = queries or DEFAULT_GOLDEN_QUERIES
    results = []
    passed = 0
    for case in cases:
        found = search(str(case["query"]), limit=limit)
        found_pairs = {(item.get("kind"), item.get("id")) for item in found}
        expected = case.get("expected", [])
        missing = [
            item for item in expected
            if (item.get("kind"), item.get("id")) not in found_pairs
        ]
        ok = not missing
        if ok:
            passed += 1
        results.append({
            "id": case.get("id"),
            "query": case.get("query"),
            "passed": ok,
            "expected": expected,
            "missing": missing,
            "top_results": found[:5],
        })
    return {
        "total": len(cases),
        "passed": passed,
        "failed": len(cases) - passed,
        "success": passed == len(cases),
        "results": results,
    }
