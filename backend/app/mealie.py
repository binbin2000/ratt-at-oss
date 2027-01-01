import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from html import unescape
from urllib.parse import quote, urlsplit

import httpx

from .model import Recipe, digest, durations

log = logging.getLogger(__name__)
# Increase when recipe() changes, so that cached details are read again.
DETAIL_VERSION = 2
DOMAINS = ["ica.se", "arla.se", "koket.se"]


def valid_url(url):
    try:
        parts = urlsplit(url)
        return (
            parts.scheme == "https"
            and parts.netloc in {host for d in DOMAINS for host in (d, "www." + d)}
            and "\\" not in url
        )
    except ValueError:
        return False


def clean(value):
    return unescape(re.sub("<[^>]+>", "", str(value or ""))).strip()


def minutes(value):
    return sum(durations(str(value or "")))


def steps(items):
    result = []
    for item in items if isinstance(items, list) else [items]:
        if isinstance(item, dict) and item.get("itemListElement"):
            result.extend(steps(item["itemListElement"]))
        else:
            text = clean(item.get("text") if isinstance(item, dict) else item)
            if text:
                result.append(text)
    return result


def ingredient(item):
    if isinstance(item, str):
        return clean(item)
    return clean(
        item.get("display")
        or item.get("originalText")
        or " ".join(
            str(x)
            for x in [
                item.get("quantity"),
                (item.get("unit") or {}).get("name"),
                (item.get("food") or {}).get("name"),
                item.get("note"),
            ]
            if x
        )
    )


def recipe(data, url=""):
    web = bool(url)
    image = data.get("image")
    if isinstance(image, list):
        image = next(iter(image), None)
    if isinstance(image, dict):
        image = image.get("url")
    if not web and image:
        image = f"/api/images/{data['id']}"
    elif not str(image).startswith("https://"):
        image = ""
    servings = re.search(
        r"\d+", str(data.get("recipeServings") or data.get("recipeYield"))
    )
    return Recipe(
        id="web-" + digest(url) if web else data["id"],
        source="web" if web else "mealie",
        image=image,
        name=clean(data["name"]),
        url=url or data.get("orgURL") or "",
        ingredients=list(
            filter(None, map(ingredient, data.get("recipeIngredient") or []))
        ),
        steps=steps(data.get("recipeInstructions") or []),
        servings=int(servings[0]) if servings else 0,
        minutes=(data.get("totalTimeSeconds") or 0) // 60
        or minutes(data.get("totalTime")),
        tags=[
            x["name"]
            for key in ("tags", "recipeCategory")
            for x in data.get(key) or []
            if isinstance(x, dict)
        ],
        rating=data.get("rating") or 0,
    )


def schema(r):
    obj = {
        "@context": "https://schema.org",
        "@type": "Recipe",
        "name": r.name,
        "recipeIngredient": r.ingredients,
        "recipeInstructions": [{"@type": "HowToStep", "text": s} for s in r.steps],
        "recipeYield": f"{r.servings} portioner",
        "totalTime": f"PT{r.minutes}M",
        "description": "AI-skapat recept från Rätt åt oss",
    }
    return {"data": json.dumps(obj, ensure_ascii=False)}


class Mealie:
    def __init__(self, url, token, store):
        self.store = store
        self.skipped: list[str] = []
        self.client = httpx.Client(
            base_url=url.rstrip("/") + "/api/",
            headers={"Authorization": "Bearer " + token},
            timeout=20,
        )

    def call(self, path, body=None, **params):
        res = (
            self.client.post(path, json=body)
            if body is not None
            else self.client.get(path, params=params)
        )
        return res.raise_for_status().json()

    def pages(self, path, **params):
        page = 1
        while True:
            result = self.call(path, page=page, perPage=100, **params)
            yield from result["items"]
            if not result.get("next") or not result["items"]:
                return
            page += 1

    def details(self, summary):
        key = "detail:" + summary["id"]
        stamp = summary.get("updatedAt") or summary.get("dateUpdated")
        version = [stamp, DETAIL_VERSION]
        saved = self.store.get(key)
        if saved and stamp and saved[0] == version:
            return Recipe.model_validate(saved[1])
        result = recipe(self.call("recipes/" + quote(summary["slug"], safe="")))
        self.store.put(key, [version, result.model_dump()])
        return result

    def readable(self, summary):
        """Return None for a broken recipe, but let connection problems through."""
        try:
            return self.details(summary)
        except httpx.HTTPStatusError as e:
            if e.response.status_code not in (404, 500):
                raise
            error = e
        except (AttributeError, KeyError, TypeError, ValueError) as e:
            error = e
        log.warning("Skipped recipe %s: %r", summary["id"], error)
        return None

    def library(self):
        items = list(self.pages("recipes"))
        with ThreadPoolExecutor(max_workers=5) as pool:
            results = list(pool.map(self.readable, items))
        recipes = [r for r in results if r]
        self.skipped = [
            item.get("name") or item["id"] for item, r in zip(items, results) if not r
        ]
        by_id = {r.id: r for r in recipes}
        for path in ("ratings", "favorites"):
            try:
                ratings = self.call("users/self/" + path)["ratings"]
            except httpx.HTTPStatusError as e:
                if e.response.status_code in (403, 404):
                    continue
                raise
            for row in ratings:
                if r := by_id.get(row["recipeId"]):
                    r.favorite = r.favorite or row["isFavorite"]
                    r.rating = row.get("rating") or r.rating
        return recipes

    def meals(self, start: date, end: date):
        return [
            item
            for item in self.pages(
                "households/mealplans",
                start_date=start.isoformat(),
                end_date=end.isoformat(),
            )
            if item["entryType"] == "dinner"
            and not item.get("endDate")
            and start.isoformat() <= item["date"] <= end.isoformat()
        ]

    def preview(self, url):
        if not valid_url(url):
            return None
        data = self.call("recipes/test-scrape-url", {"url": url, "useOpenAI": False})
        if isinstance(data, dict) and data.get("name"):
            r = recipe(data, url)
            if r.ingredients and r.steps:
                return r
        return None

    def read(self, rid):
        return recipe(self.call("recipes/" + quote(rid, safe="")))

    def resolve(self, r):
        if r.source == "mealie":
            return r.id
        key = "import:" + r.id
        reference = self.store.get(key)
        if reference:
            try:
                return self.imported(key, reference)
            except httpx.HTTPStatusError as e:
                if e.response.status_code != 404:
                    raise
            # The recipe has been deleted in Mealie.
            self.store.put(key, None)
        for row in self.pages("recipes"):
            if r.url and (row.get("orgURL") or "").rstrip("/") == r.url.rstrip("/"):
                return row["id"]
            if row["name"].casefold() == r.name.casefold():
                raise ValueError(
                    "En rätt med samma namn finns redan. Välj den från Mealie eller kontrollera receptet där."
                )
        if r.source == "web" and valid_url(r.url):
            slug = self.call("recipes/create/url", {"url": r.url})
        elif r.source == "ai":
            slug = self.call("recipes/create/html-or-json", schema(r))
        else:
            raise ValueError("Okänd receptkälla.")
        self.store.put(key, slug)
        return self.imported(key, slug)

    def imported(self, key, reference):
        rid = self.call("recipes/" + quote(reference, safe=""))["id"]
        # The id still works if the recipe is renamed, unlike the slug.
        if rid != reference:
            self.store.put(key, rid)
        return rid

    def book(self, day, recipe_id):
        self.call(
            "households/mealplans",
            {"date": day.isoformat(), "entryType": "dinner", "recipeId": recipe_id},
        )
