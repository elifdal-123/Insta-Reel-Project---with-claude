"""The recipe library, its checks, and the Instagram post text."""
import re

import yaml

from .common import ROOT, Stop

DISCLOSURE = (
    "This video and voice are AI-generated. The dish was not really cooked, "
    "and this recipe has not been tested."
)
LABEL = "AI-generated video"

# Wording that would suggest a person cooked, tasted or tested the dish.
CLAIMS = re.compile(
    r"\b(I|we|I've|we've) (cooked|made|tested|tried|tasted|love)\b"
    r"|\b(my|our) (\w+ )?(kitchen|recipe|grandma|grandmother|mother|mum|mom|family)\b"
    r"|\b(tested|tried[- ]and[- ]true|foolproof|homemade by|real footage|taste[sd])\b"
    r"|\b(delicious|yummy|tasty|mouth-?watering|best ever)\b",
    re.I,
)


def load():
    recipes = yaml.safe_load((ROOT / "recipes" / "library.yaml").read_text("utf-8"))
    for r in recipes:
        check(r)
    return recipes


def check(r):
    texts = [r["dish"], r["about"], *r["ingredients"], *r["steps"]]
    for shot in r["shots"]:
        texts += [shot["see"], shot["do"], shot["say"]]
    for text in texts:
        if not isinstance(text, str):
            raise Stop(f"{r['id']}: put quotes around this line in library.yaml: {text}")
        if m := CLAIMS.search(text):
            raise Stop(f"{r['id']}: '{m[0]}' suggests the dish was really cooked or tasted: {text}")
    if len(r["shots"]) != 7:
        raise Stop(f"{r['id']}: needs exactly 7 shots")
    caption(r, [])


def get(recipe_id):
    for r in load():
        if r["id"] == recipe_id:
            return r
    raise Stop(f"No recipe called '{recipe_id}' in recipes/library.yaml")


def next_unused(ledger):
    used = {e["recipe"] for e in ledger}
    return next((r for r in load() if r["id"] not in used), None)


def caption(r, hashtags):
    tags = [re.sub(r"\W", "", t) for t in (r["cuisine"] + "food", r["dish"])]
    text = "\n".join([
        f"🤖 AI-generated video | {r['dish']} ({r['cuisine']})",
        r["about"],
        "",
        DISCLOSURE,
        "",
        f"Serves {r['serves']} · about {r['minutes']} minutes",
        "",
        "INGREDIENTS",
        *(f"• {i}" for i in r["ingredients"]),
        "",
        "METHOD",
        *(f"{n}. {s}" for n, s in enumerate(r["steps"], 1)),
        "",
        f"Allergens: {r['allergens']}. Always check labels.",
        "",
        " ".join("#" + t.lower() for t in [*tags, *hashtags]),
    ])
    if len(text) > 2200:
        raise Stop(f"{r['id']}: post text is {len(text)} characters; Instagram's limit is 2200")
    return text
