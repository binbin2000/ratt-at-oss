import json
from datetime import date
from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.app import inspiration, main
from backend.app.demo import examples
from backend.app.mealie import Mealie, minutes, valid_url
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


def dish(name, minutes=20):
    return Recipe(id=name, name=name, ingredients=["salt"], minutes=minutes)


def names(prompt, *recipes):
    return [r.name for r in rank(list(recipes), Profile(), {}, prompt, set())]


@pytest.mark.parametrize(
    "prompt, expected",
    [
        ("utan svamp och lök", {"Pasta", "Ostpaj"}),
        ("utan svamp, lök och ost", {"Pasta"}),
        ("utan svamp eller lök, max 30 min", {"Pasta", "Ostpaj"}),
        ("utan svamp och gärna lök", {"Löksoppa", "Pasta", "Ostpaj"}),
        ("utan svamp och inte lök", {"Pasta", "Ostpaj"}),
        ("utan svamp, gärna pasta och ost", {"Löksoppa", "Pasta", "Ostpaj"}),
        ("vill inte ha svamp", {"Löksoppa", "Pasta", "Ostpaj"}),
    ],
)
def test_exclusion_lists(prompt, expected):
    dishes = [dish(n) for n in ("Svampgryta", "Löksoppa", "Pasta", "Ostpaj")]
    assert set(names(prompt, *dishes)) == expected


def test_exclusion_skips_filler_words_and_keeps_wishes():
    assert names("inte för stark", dish("Gryta för alla"), dish("Stark gryta")) == [
        "Gryta för alla"
    ]
    results = rank(
        [dish("Ostpaj"), dish("Löksoppa")],
        Profile(),
        {},
        "utan svamp och gärna lök",
        set(),
    )
    assert results[0].name == "Löksoppa"
    assert results[0].reason == "Matchar önskemålet om lök."


@pytest.mark.parametrize(
    "prompt, limit",
    [
        ("max 30 min", 30),
        ("max 1 timme", 60),
        ("högst en timme", 60),
        ("max 1,5 h", 90),
        ("max 1 timme och 15 minuter", 75),
        ("max en halvtimme", 30),
        ("max en och en halv timme", 90),
        ("max 1 timme, gärna 30 min", 60),
    ],
)
def test_time_limits(prompt, limit):
    assert names(prompt, dish("A", limit), dish("B", limit + 1)) == ["A"]


def test_quantities_are_not_time_limits():
    assert names("2 hamburgare och 2 timjankvistar", dish("A", 240)) == ["A"]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("1,5 h", 90),
        ("1.5 timmar", 90),
        ("PT1H30M", 90),
        ("PT45M", 45),
        ("1 hour 30 minutes", 90),
        ("1 timme", 60),
        ("40 min", 40),
        (None, 0),
    ],
)
def test_recipe_minutes(text, expected):
    assert minutes(text) == expected


def connect(store, handler):
    mealie = Mealie("https://example.test", "test", store)
    mealie.client = httpx.Client(
        base_url="https://example.test/api/", transport=httpx.MockTransport(handler)
    )
    return mealie


def test_deleted_import_is_imported_again(tmp_path):
    store = Store(tmp_path / "family.sqlite")
    existing = {}
    created = []

    def handler(request):
        path = request.url.path
        if request.method == "POST":
            created.append(path)
            rid = f"id-{len(created)}"
            existing[rid] = existing["linsgryta"] = {"id": rid, "name": AI.name}
            return httpx.Response(201, json="linsgryta")
        if path == "/api/recipes":
            return httpx.Response(200, json={"items": []})
        found = existing.get(path.rsplit("/", 1)[1])
        return httpx.Response(200, json=found) if found else httpx.Response(404)

    mealie = connect(store, handler)
    assert mealie.resolve(AI) == "id-1"
    # Renaming a recipe changes its slug and must not cause a second import.
    del existing["linsgryta"]
    assert mealie.resolve(AI) == "id-1"
    assert len(created) == 1
    existing.clear()
    assert mealie.resolve(AI) == "id-2"
    assert len(created) == 2


def test_temporary_error_keeps_import_reference(tmp_path):
    store = Store(tmp_path / "family.sqlite")
    store.put("import:" + AI.id, "linsgryta")
    mealie = connect(store, lambda _: httpx.Response(503))
    with pytest.raises(httpx.HTTPStatusError):
        mealie.resolve(AI)
    assert store.get("import:" + AI.id) == "linsgryta"


def library_handler(status):
    def handler(request):
        path = request.url.path
        if path == "/api/recipes":
            rows = [
                {"id": s, "slug": s, "name": s, "updatedAt": "1"}
                for s in ("ok", "bad")
            ]
            return httpx.Response(200, json={"items": rows})
        if path.endswith("/ok"):
            return httpx.Response(
                200, json={"id": "ok", "name": "ok", "totalTime": "1,5 h"}
            )
        if path.endswith("/bad"):
            return httpx.Response(status, json={"unexpected": True})
        return httpx.Response(200, json={"ratings": []})

    return handler


@pytest.mark.parametrize("status", [200, 404, 500])
def test_unreadable_recipe_is_skipped_and_reported(tmp_path, monkeypatch, api, status):
    mealie = connect(Store(tmp_path / "m.sqlite"), library_handler(status))
    assert [r.id for r in mealie.library()] == ["ok"]
    assert mealie.skipped == ["bad"]
    monkeypatch.setattr(main, "demo", False)
    monkeypatch.setattr(main, "client", mealie)
    monkeypatch.setattr(mealie, "meals", lambda *_: [])
    assert state(api)["skipped"] == ["bad"]


@pytest.mark.parametrize("status", [401, 403, 503])
def test_connection_problems_still_stop_sync(tmp_path, status):
    mealie = connect(Store(tmp_path / "m.sqlite"), library_handler(status))
    with pytest.raises(httpx.HTTPStatusError):
        mealie.library()


def test_details_cached_by_older_version_are_read_again(tmp_path):
    store = Store(tmp_path / "m.sqlite")
    old = Recipe(id="ok", name="ok", minutes=300)
    store.put("detail:ok", ["1", old.model_dump()])
    mealie = connect(store, library_handler(404))
    assert mealie.library()[0].minutes == 90
