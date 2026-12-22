import json

import httpx

from .mealie import DOMAINS, valid_url
from .model import Recipe, digest


def response(body, key, model):
    result = (
        httpx.post(
            "https://api.openai.com/v1/responses",
            headers={"Authorization": "Bearer " + key},
            json={"model": model, "store": False, **body},
            timeout=65,
        )
        .raise_for_status()
        .json()
    )
    if result.get("status") != "completed":
        raise ValueError("Ofullständigt AI-svar")
    return [
        part
        for out in result["output"]
        if out["type"] == "message"
        for part in out["content"]
        if part["type"] == "output_text"
    ]


def preferences(profile, prompt, library=(), feedback=None):
    feedback = feedback or {}
    favorites = [
        r.name
        for r in library
        if r.favorite
        or r.id in profile.favorites
        or feedback.get(r.id, {}).get("rating") == "Favorit"
    ]
    return json.dumps(
        {
            "gillar": profile.likes,
            "favoriträtter": favorites[:8],
            "undvik": profile.dislikes,
            "uteslut": profile.blocked,
            "portioner": profile.servings,
            "önskemål": prompt,
        },
        ensure_ascii=False,
    )


def search(summary, key, model):
    parts = response(
        {
            "input": "Hitta tre olika svenska middagsrecept som passar dessa önskemål. Citera en direktlänk per recept. "
            + summary,
            "tools": [{"type": "web_search", "filters": {"allowed_domains": DOMAINS}}],
            "tool_choice": "required",
        },
        key,
        model,
    )
    urls = []
    for part in parts:
        for note in part.get("annotations", []):
            if note.get("type") == "url_citation":
                url = note["url"].split("?")[0].split("#")[0]
                if valid_url(url) and url not in urls:
                    urls.append(url)
    return urls[:3]


def generate(summary, key, model):
    strings = {"type": "array", "items": {"type": "string"}}
    fields = {
        "name": {"type": "string"},
        "ingredients": strings,
        "steps": strings,
        "servings": {"type": "integer"},
        "minutes": {"type": "integer"},
    }
    output = {
        "type": "json_schema",
        "name": "middag",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": fields,
            "required": list(fields),
            "additionalProperties": False,
        },
    }
    parts = response(
        {
            "instructions": "Skapa ett komplett svenskt middagsrecept med mängder, svenska måttenheter och tydliga steg. Följ önskemålen. Ange total tid i minuter.",
            "input": summary,
            "text": {"format": output},
        },
        key,
        model,
    )
    if not parts:
        raise ValueError("Inget recept")
    data = json.loads(parts[0]["text"])
    r = Recipe(id="ai-" + digest(json.dumps(data, sort_keys=True)), source="ai", **data)
    if not (
        r.name.strip()
        and r.steps
        and r.ingredients
        and r.servings > 0
        and r.minutes > 0
    ):
        raise ValueError("Ofullständigt recept")
    return r
