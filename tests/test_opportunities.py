from pathlib import Path

from atlas.store.opportunities import load_opportunities, save_opportunities, upsert_opportunities


def test_opportunity_registry_round_trip(tmp_path: Path):
    path = tmp_path / "opportunities.json"
    payload = {
        "version": 1,
        "updated_at_utc": "2026-06-01T00:00:00Z",
        "opportunities": [{"id": "b"}, {"id": "a"}],
    }

    save_opportunities(payload, path)
    loaded = load_opportunities(path)

    assert [item["id"] for item in loaded["opportunities"]] == ["a", "b"]


def test_upsert_opportunities(tmp_path: Path):
    path = tmp_path / "opportunities.json"

    result = upsert_opportunities([{"id": "opp-1", "title": "One"}], path=path)

    assert result == {"upserted": 1, "total": 1}
    assert load_opportunities(path)["opportunities"][0]["title"] == "One"
