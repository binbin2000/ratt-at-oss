import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from threading import RLock
from uuid import UUID

import httpx
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import inspiration
from .demo import examples
from .mealie import Mealie
from .model import (
    Draft,
    Feedback,
    Profile,
    Recipe,
    Store,
    allowed,
    digest,
    matches,
    rank,
    week,
)

app = FastAPI(title="Rätt åt oss")
lock = RLock()
url = os.getenv("MEALIE_URL", "").strip()
token = os.getenv("MEALIE_TOKEN", "").strip()
key = os.getenv("OPENAI_API_KEY", "").strip()
model = os.getenv("OPENAI_MODEL", "gpt-5.4-mini")
demo = not url and not token
store = Store(
    Path(os.getenv("DATA_DIR", "data"))
    / ("demo.sqlite" if demo else digest(url.rstrip("/")) + ".sqlite")
)
client = Mealie(url, token, store) if url and token else None
library: dict[str, Recipe] = {}


@app.middleware("http")
async def local_only(request: Request, call_next):
    if (
        request.method not in ("GET", "HEAD")
        and request.headers.get("X-Ratt-At-Oss") != "1"
    ):
        return JSONResponse({"detail": "Begäran måste komma från appen."}, 403)
    result = await call_next(request)
    result.headers["X-Content-Type-Options"] = "nosniff"
    result.headers["X-Frame-Options"] = "DENY"
    return result


@app.exception_handler(httpx.HTTPError)
def connection_error(request, exc):
    return JSONResponse(
        {
            "detail": "Kunde inte nå Mealie. Kontrollera adress, API-nyckel och behörigheter."
        },
        502,
    )


def sync():
    if not demo and not client:
        raise HTTPException(503, "Ange både MEALIE_URL och MEALIE_TOKEN.")
    items = examples() if demo else client.library()
    library.clear()
    library.update({r.id: r for r in items})
    if demo and not store.get("started"):
        for day, r in zip(week(date.today()), items[:6]):
            store.save_draft(day, Draft(recipe=r, locked=r == items[0]))
        store.put("started", True)


def ensure_library():
    if not library:
        sync()


def bookings(start, end):
    if not demo:
        return client.meals(start, end)
    return [
        {"date": day, "recipeId": rid}
        for day, rid in store.get("calendar", {}).items()
        if str(start) <= day <= str(end)
    ]


def get_week(start):
    days = week(start)
    plans = bookings(days[0], days[-1])
    rows = []
    for day in days:
        saved = []
        for item in plans:
            if item["date"] != str(day):
                continue
            rid = item.get("recipeId")
            saved.append(
                library.get(rid)
                or Recipe(
                    id=rid or f"note-{day}",
                    name=item.get("title")
                    or (item.get("recipe") or {}).get("name")
                    or item.get("text")
                    or "Bokad middag",
                )
            )
        rows.append(
            {"date": day, "saved": saved, "draft": None if saved else store.draft(day)}
        )
    return rows


@app.get("/api/state")
def state(start: date, refresh: bool = False):
    with lock:
        if refresh:
            sync()
        else:
            ensure_library()
        profile = store.profile()
        if demo:
            profile.ready = True
        return {
            "week": get_week(start),
            "profile": profile,
            "recipes": list(library.values()),
            "feedback": store.get("feedback", {}),
            "skipped": client.skipped if client else [],
            "demo": demo,
            "ai": bool(key and not demo),
            "model": model,
        }


@app.get("/api/images/{rid}")
def image(rid: UUID):
    if not client or str(rid) not in library:
        raise HTTPException(404)
    result = client.client.get(f"media/recipes/{rid}/images/min-original.webp")
    if result.status_code != 200 or not result.headers.get(
        "content-type", ""
    ).startswith("image/"):
        raise HTTPException(404)
    return Response(
        result.content,
        media_type="image/webp",
        headers={"Cache-Control": "private, max-age=3600"},
    )


@app.put("/api/profile")
def save_profile(profile: Profile):
    with lock:
        profile.ready = True
        store.put("profile", profile.model_dump())
        return profile


@app.put("/api/feedback/{rid}")
def feedback(rid: str, value: Feedback):
    with lock:
        ensure_library()
        if rid not in library:
            raise HTTPException(404, "Receptet saknas i biblioteket.")
        current = store.get("feedback", {})
        current[rid] = value.model_dump()
        store.put("feedback", current)
        return current


class Query(BaseModel):
    day: date
    prompt: str = Field(default="", max_length=600)
    whole: bool = False


def external(profile, summary):
    extra = []
    errors = []
    if not key or demo:
        return extra, errors

    def web():
        for link in inspiration.search(summary, key, model):
            try:
                option = client.preview(link)
                if option and allowed(option, profile, {}):
                    return option
            except (httpx.HTTPError, ValueError, TypeError, KeyError):
                continue
        raise ValueError("Ingen webbsida kunde läsas")

    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = {}
        if profile.web:
            jobs["Webbrecept"] = pool.submit(web)
        if profile.ai:
            jobs["AI-recept"] = pool.submit(inspiration.generate, summary, key, model)
        for label, job in jobs.items():
            try:
                extra.append(job.result())
            except (httpx.HTTPError, KeyError, ValueError, TypeError):
                errors.append(label + " kunde inte hämtas.")
    return extra, errors


@app.post("/api/suggest")
def suggest(q: Query):
    with lock:
        ensure_library()
        profile = store.profile()
        votes = store.get("feedback", {})
        days = week(q.day)
        rows = get_week(q.day)
        targets = [
            row["date"]
            for row in rows
            if not row["saved"]
            and not (row["draft"] and row["draft"].locked)
            and (q.whole or row["date"] == q.day)
        ]
        if not targets:
            raise HTTPException(409, "Alla valda dagar är redan sparade eller låsta.")
        current = {row["date"]: row["draft"].recipe.id for row in rows if row["draft"]}
        used = {r.id for row in rows for r in row["saved"]} | {
            rid for day, rid in current.items() if day not in targets
        }
        recent = (
            {
                row.get("recipeId")
                for row in bookings(
                    days[0] - timedelta(days=profile.repeat_days),
                    days[0] - timedelta(days=1),
                )
            }
            if profile.repeat_days
            else set()
        )
        local = rank(
            [r.model_copy() for r in library.values()], profile, votes, q.prompt, recent
        )
        summary = inspiration.preferences(profile, q.prompt, library.values(), votes)
        known = list(library.values())
    extra, errors = external(profile, summary)
    fresh = []
    for r in extra:
        if (
            allowed(r, profile, votes)
            and matches(r, q.prompt)
            and not any(
                x.name.casefold() == r.name.casefold() or (r.url and x.url == r.url)
                for x in known + fresh
            )
        ):
            r.reason = (
                "Ny inspiration från webben."
                if r.source == "web"
                else "Skapat utifrån familjens önskemål."
            )
            fresh.append(r)
        else:
            errors.append("Ett nytt recept valdes bort efter kontroll av innehållet.")
    with lock:
        if store.profile() != profile or store.get("feedback", {}) != votes:
            raise HTTPException(409, "Smakprofilen ändrades. Hämta nya förslag.")
        if not q.whole:
            options = [
                r for r in local if r.id not in used and r.id != current.get(q.day)
            ] + [r for r in local if r.id in used and r.id != current.get(q.day)]
            options = options[: 3 - len(fresh)] + fresh
            for r in fresh:
                store.put("option:" + r.id, r.model_dump())
            return {"options": options, "warnings": errors}
        # Preserve drafts on days for which there is no suitable replacement.
        # Reserve a retained recipe so another day does not receive a duplicate.
        available = sum(r.id not in used for r in local) + len(fresh)
        if available < len(targets):
            for d in reversed(targets.copy()):
                if available >= len(targets):
                    break
                if d in current:
                    targets.remove(d)
                    if any(r.id == current[d] and r.id not in used for r in local):
                        available -= 1
                    used.add(current[d])
                    errors.append(f"{d} behöll sitt tidigare förslag.")
        if not targets:
            return {"options": [], "warnings": errors}
        # Distribute new recipes across the week.
        fresh = fresh[
            : max(
                (len(targets) + 2) // 3,
                len(targets) - sum(r.id not in used for r in local),
            )
        ]
        positions = [
            len(targets) * (i + 1) // (len(fresh) + 1) for i in range(len(fresh))
        ]
        new = dict(zip(positions, fresh))
        latest = get_week(q.day)
        if latest != rows:
            raise HTTPException(409, "Planeringen ändrades. Läs in veckan på nytt.")
        for i, day in enumerate(targets):
            r = new.get(i)
            if not r:
                pool = [r for r in local if r.id not in used]
                r = next(
                    (
                        x
                        for x in pool
                        if x.id != current.get(day) and x.id not in recent
                    ),
                    pool[0] if pool else None,
                )
            if not r:
                errors.append(f"{day} saknar ett ledigt förslag.")
                continue
            store.save_draft(day, Draft(recipe=r))
            used.add(r.id)
        return {"options": [], "warnings": errors}


class Change(BaseModel):
    day: date
    recipe_id: str | None = None
    toggle_lock: bool = False


@app.put("/api/draft")
def change(data: Change):
    with lock:
        ensure_library()
        if bookings(data.day, data.day):
            raise HTTPException(409, "Dagen är redan planerad.")
        draft = store.draft(data.day)
        if data.toggle_lock and draft:
            draft.locked = not draft.locked
        elif draft and draft.locked:
            raise HTTPException(409, "Lås upp dagen först.")
        elif data.recipe_id:
            r = library.get(data.recipe_id)
            if not r:
                saved = store.get("option:" + data.recipe_id)
                if not saved:
                    raise HTTPException(404, "Välj ett nytt förslag.")
                r = Recipe.model_validate(saved)
            if not allowed(r, store.profile(), store.get("feedback", {})):
                raise HTTPException(409, "Rätten passar inte längre smakprofilen.")
            draft = Draft(recipe=r)
        else:
            draft = None
        store.save_draft(data.day, draft)
        return draft


class Selection(BaseModel):
    day: date
    recipe_id: str


def save_one(item):
    day = item.day
    draft = store.draft(day)
    if not draft or draft.recipe.id != item.recipe_id:
        raise ValueError("Förslaget har ändrats. Uppdatera veckan.")
    r = draft.recipe
    profile = store.profile()
    if not allowed(r, profile, store.get("feedback", {})):
        raise ValueError("Kontrollera smakprofil och ingredienser.")
    if bookings(day, day):
        raise ValueError("Det finns redan en middag denna dag.")
    if demo:
        store.put("calendar", {**store.get("calendar", {}), str(day): r.id})
    else:
        rid = client.resolve(r)
        if r.source != "mealie" or profile.blocked:
            library[rid] = client.read(rid)
        elif rid not in library:
            raise ValueError("Receptet kan inte hittas i Mealie.")
        if not allowed(library[rid], profile, store.get("feedback", {})):
            raise ValueError("Kontrollera det importerade receptets innehåll i Mealie.")
        if bookings(day, day):
            raise ValueError("En annan middag har lagts till i Mealie.")
        client.book(day, rid)
    store.save_draft(day, None)


@app.post("/api/save")
def save(selected: list[Selection]):
    if not 1 <= len(selected) <= 7:
        raise HTTPException(422, "Välj 1–7 dagar.")
    errors = []
    with lock:
        ensure_library()
        for item in selected:
            try:
                save_one(item)
            except httpx.HTTPError:
                errors.append(
                    f"{item.day} kunde inte sparas. Kontrollera Mealie och försök igen."
                )
            except ValueError as exc:
                errors.append(f"{item.day} · {exc}")
    return {"warnings": errors}


dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
