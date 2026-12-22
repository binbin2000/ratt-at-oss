import json
from datetime import date
from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.app import inspiration, main
from backend.app.demo import examples
from backend.app.mealie import Mealie, valid_url
from backend.app.model import Draft, Profile, Recipe, Store, rank, week

MON = date(2030, 1, 7)
AI = Recipe(
    id="ai-1",
    name="Linsgryta",
    source="ai",
    minutes=40,
    servings=4,
    ingredients=["3 dl linser"],
    steps=["Koka linserna."],
)
WEB = Recipe(
    id="web-1",
    name="Rösti",
    source="web",
    url="https://www.ica.se/recept/rosti/",
    ingredients=["1 kg potatis"],
    steps=["Riv och stek."],
)


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "demo", True)
    monkeypatch.setattr(main, "store", Store(tmp_path / "family.sqlite"))
    monkeypatch.setattr(main, "library", {r.id: r for r in examples()})
    monkeypatch.setattr(main, "client", None)
    monkeypatch.setattr(main, "key", "")
    return TestClient(main.app, headers={"X-Ratt-At-Oss": "1"})


def state(api):
    return api.get("/api/state", params={"start": str(MON)}).json()


def test_filters_and_ranking():
    profile = Profile(blocked=["lax"])
    votes = {"demo-4": {"rating": "Aldrig igen"}}
    results = rank(examples(), profile, votes, "pasta utan pesto, max 30 min", set())
    assert results[0].name == "Svamppasta med timjan"
    assert all(
        r.minutes <= 30 and r.id not in {"demo-0", "demo-1", "demo-4"} for r in results
    )
    assert rank(examples(), profile, {}, "", {"demo-0"})[-1].id == "demo-0"


def test_week_boundary():
    days = week(date(2027, 1, 1))
    assert days[0] == date(2026, 12, 28) and days[-1] == date(2027, 1, 3)


def test_profile_feedback_and_persistence(api):
    assert api.put("/api/profile", json={"likes": ["timjan"], "servings": 5}).is_success
    assert api.put(
        "/api/feedback/demo-0", json={"rating": "Aldrig igen", "comment": "Test"}
    ).is_success
    assert Store(main.store.path).profile().servings == 5
    assert state(api)["feedback"]["demo-0"]["comment"] == "Test"
    resp = api.post("/api/suggest", json={"day": str(MON)})
    assert resp.status_code == 200
    assert len(resp.json()["options"]) == 3
    assert "demo-0" not in {r["id"] for r in resp.json()["options"]}
    assert not state(api)["week"][0]["draft"]


def test_lock_and_partial_confirmation(api):
    day = str(MON)
    api.put("/api/draft", json={"day": day, "recipe_id": "demo-3"})
    api.put("/api/draft", json={"day": day, "toggle_lock": True})
    assert (
        api.put("/api/draft", json={"day": day, "recipe_id": "demo-2"}).status_code
        == 409
    )
    assert api.post("/api/suggest", json={"day": day, "whole": True}).is_success
    rows = state(api)["week"]
    assert rows[0]["draft"]["recipe"]["id"] == "demo-3"
    assert len({r["draft"]["recipe"]["id"] for r in rows}) == 7
    payload = [{"day": day, "recipe_id": "demo-3"}]
    assert not api.post("/api/save", json=payload).json()["warnings"]
    assert api.post("/api/save", json=payload).json()["warnings"]
    assert api.post("/api/suggest", json={"day": day}).status_code == 409
    assert api.post("/api/suggest", json={"day": day, "whole": True}).is_success
    rows = state(api)["week"]
    assert sum(len(row["saved"]) for row in rows) == 1
    assert rows[0]["saved"][0]["id"] == "demo-3"


def test_recheck_before_save(api):
    main.store.save_draft(MON, Draft(recipe=examples()[1]))
    api.put("/api/profile", json={"blocked": ["lax"]})
    resp = api.post("/api/save", json=[{"day": str(MON), "recipe_id": "demo-1"}])
    assert resp.json()["warnings"]
    assert not state(api)["week"][0]["saved"]


def test_mix_and_no_import_until_approved(api, monkeypatch):
    monkeypatch.setattr(main, "external", lambda *_: ([WEB, AI], []))
    api.post("/api/suggest", json={"day": str(MON), "whole": True}).raise_for_status()
    rows = state(api)["week"]
    sources = [r["draft"]["recipe"]["source"] for r in rows]
    assert [sources.count(k) for k in ["mealie", "web", "ai"]] == [5, 1, 1]
    assert not any(row["saved"] for row in rows)


def test_failed_external_service(api, monkeypatch):
    monkeypatch.setattr(main, "demo", False)
    monkeypatch.setattr(main, "key", "stub")
    monkeypatch.setattr(main, "client", Mock(meals=lambda *_: []))
    monkeypatch.setattr(
        inspiration, "response", Mock(side_effect=httpx.ReadTimeout("timeout"))
    )
    response = api.post("/api/suggest", json={"day": str(MON)}).json()
    assert len(response["warnings"]) == 2 and len(response["options"]) == 3


def test_retry_import_and_calendar_conflict(api, monkeypatch):
    mealie = Mealie("https://example.test", "test", main.store)
    calls = []

    def mock(request):
        path = request.url.path
        calls.append(path)
        if path.endswith("create/html-or-json"):
            schema = json.loads(json.loads(request.content)["data"])
            assert schema["recipeIngredient"] == AI.ingredients
            return httpx.Response(201, json="linsgryta")
        if path.endswith(("/linsgryta", "/new-id")):
            return httpx.Response(
                200,
                json={
                    "id": "new-id",
                    "name": AI.name,
                    "recipeIngredient": AI.ingredients,
                },
            )
        if request.method == "POST":
            if calls.count(path) == 3:
                return httpx.Response(503)
            assert json.loads(request.content) == {
                "date": str(MON),
                "recipeId": "new-id",
                "entryType": "dinner",
            }
            return httpx.Response(201, json={})
        return httpx.Response(200, json={"items": []})

    mealie.client = httpx.Client(
        base_url="https://example.test/api/", transport=httpx.MockTransport(mock)
    )
    monkeypatch.setattr(main, "demo", False)
    monkeypatch.setattr(main, "client", mealie)
    main.store.save_draft(MON, Draft(recipe=AI))
    payload = [{"day": str(MON), "recipe_id": AI.id}]
    assert api.post("/api/save", json=payload).json()["warnings"]
    assert main.store.draft(MON)
    assert not api.post("/api/save", json=payload).json()["warnings"]
    assert calls.count("/api/recipes/create/html-or-json") == 1
    main.store.save_draft(MON, Draft(recipe=WEB))
    monkeypatch.setattr(mealie, "meals", lambda *_: [{"date": str(MON)}])
    payload[0]["recipe_id"] = WEB.id
    assert api.post("/api/save", json=payload).json()["warnings"]
    assert "/api/recipes/create/url" not in calls


def test_web_sources_and_generated_data(monkeypatch):
    assert not valid_url("http://www.ica.se/recept/1")
    assert not valid_url("https://ica.se.evil.example/recept")
    assert not valid_url("https://ica.se@127.0.0.1/")
    monkeypatch.setattr(
        inspiration,
        "response",
        lambda *_: [
            {
                "annotations": [
                    {"type": "url_citation", "url": url}
                    for url in [WEB.url + "?utm=abc", "https://example.org"]
                ]
            }
        ],
    )
    assert inspiration.search("potatis", "stub", "model") == [WEB.url]
    monkeypatch.setattr(
        inspiration,
        "response",
        lambda *_: [
            {
                "text": AI.model_dump_json(
                    include={"name", "ingredients", "steps", "servings", "minutes"}
                )
            }
        ],
    )
    assert inspiration.generate("linser", "stub", "model").name == AI.name


def test_no_matches_leave_previous_drafts_in_place(api):
    main.store.save_draft(MON, Draft(recipe=examples()[0]))
    result = api.post(
        "/api/suggest", json={"day": str(MON), "whole": True, "prompt": "max 1 minut"}
    )
    assert result.json()["warnings"]
    assert main.store.draft(MON).recipe.id == "demo-0"
