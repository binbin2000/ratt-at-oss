import json
import re
import sqlite3
from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


class Recipe(BaseModel):
    id: str
    name: str
    source: Literal["mealie", "web", "ai"] = "mealie"
    ingredients: list[str] = []
    steps: list[str] = []
    tags: list[str] = []
    minutes: int = 0
    servings: int = 0
    image: str = ""
    url: str = ""
    favorite: bool = False
    rating: float = 0
    reason: str = ""


class Profile(BaseModel):
    likes: list[str] = []
    dislikes: list[str] = []
    blocked: list[str] = []
    favorites: list[str] = []
    servings: int = Field(default=4, ge=1, le=50)
    web: bool = True
    ai: bool = True
    repeat_days: int = Field(default=14, ge=0, le=90)
    ready: bool = False


class Feedback(BaseModel):
    rating: Literal["Favorit", "Gott", "Sådär", "Aldrig igen"]
    comment: str = Field(default="", max_length=500)


class Draft(BaseModel):
    recipe: Recipe
    locked: bool = False


def digest(value):
    return sha256(value.encode()).hexdigest()[:24]


def week(start: date):
    monday = start - timedelta(days=start.weekday())
    return [monday + timedelta(days=i) for i in range(7)]


def terms(text):
    return set(re.findall(r"[a-zåäö]{3,}", text.casefold())) - {
        "med",
        "och",
        "till",
        "för",
        "jag",
        "har",
        "vill",
        "som",
        "något",
        "gärna",
        "minuter",
        "under",
        "max",
        "min",
        "ska",
        "kan",
        "att",
        "utan",
        "inte",
        "det",
        "på",
        "hemma",
        "ett",
        "lite",
        "ha",
    }


def allowed(recipe, profile, feedback):
    if feedback.get(recipe.id, {}).get("rating") == "Aldrig igen":
        return False
    text = " ".join(
        [recipe.name, *recipe.ingredients, *recipe.tags, *recipe.steps]
    ).casefold()
    return not profile.blocked or (
        bool(recipe.ingredients)
        and not any(b.casefold() in text for b in profile.blocked if b.strip())
    )


def matches(recipe, request):
    limit = re.search(r"(\d+)\s*min", request.casefold())
    if limit and not 0 < recipe.minutes <= int(limit[1]):
        return False
    text = " ".join([recipe.name, *recipe.ingredients, *recipe.tags]).casefold()
    return not any(
        x in text
        for x in re.findall(
            r"(?:utan|inte|ingen|inget|inga|undvik)\s+([a-zåäö]+)", request.casefold()
        )
    )


def rank(recipes, profile, feedback, prompt, recent):
    loved = set(profile.favorites) | {
        r.id
        for r in recipes
        if r.favorite
        or r.rating >= 4
        or feedback.get(r.id, {}).get("rating") == "Favorit"
    }
    shared = set()
    for r in recipes:
        if r.id in loved:
            shared |= terms(" ".join([r.name, *r.tags]))

    def score(r):
        text = " ".join([r.name, *r.tags, *r.ingredients]).casefold()
        wants = sorted(t for t in terms(prompt) if t in text)
        likes = [t for t in profile.likes if t.casefold() in text]
        similar = sorted(terms(" ".join([r.name, *r.tags])) & shared)
        rating = feedback.get(r.id, {}).get("rating")
        points = {"Favorit": 10, "Gott": 5, "Sådär": -10}.get(
            rating, 8 if r.id in loved else r.rating
        )
        points += 30 * len(wants) + 4 * len(likes) + min(4, len(similar))
        points -= 9 * sum(t.casefold() in text for t in profile.dislikes)
        reason = "Ett alternativ för att variera veckans middagar."
        if similar:
            reason = "Påminner om era favoriter med " + ", ".join(similar[:2]) + "."
        if r.id in loved:
            reason = "En av era favoriter."
        if likes:
            reason = "Passar er smak för " + ", ".join(likes[:3]) + "."
        if wants:
            reason = "Matchar önskemålet om " + ", ".join(wants[:3]) + "."
        r.reason = reason
        return (r.id not in recent, points)

    return sorted(
        (r for r in recipes if allowed(r, profile, feedback) and matches(r, prompt)),
        key=score,
        reverse=True,
    )


class Store:
    """One local household. Each operation commits independently for import recovery."""

    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with sqlite3.connect(path) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )

    def get(self, key, default=None):
        with sqlite3.connect(self.path) as db:
            row = db.execute(
                "SELECT value FROM state WHERE key=?", (str(key),)
            ).fetchone()
        return json.loads(row[0]) if row else default

    def put(self, key, value):
        with sqlite3.connect(self.path) as db:
            db.execute(
                "INSERT OR REPLACE INTO state VALUES(?,?)",
                (str(key), json.dumps(value, ensure_ascii=False)),
            )

    def profile(self):
        return Profile.model_validate(self.get("profile", {}))

    def draft(self, day):
        value = self.get("draft:" + str(day))
        return Draft.model_validate(value) if value else None

    def save_draft(self, day, draft):
        self.put("draft:" + str(day), draft.model_dump() if draft else None)
