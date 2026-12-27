"""Commands: status, preview, make, approve, publish, daily, check-keys, refresh-token."""
import argparse
import os
import sys

from . import instagram, recipes, render, video, voice
from .common import OUTPUT, WORK, Stop, config, load_env, read_ledger, today, write_ledger


def _entry(ledger, recipe_id):
    for e in ledger:
        if e["recipe"] == recipe_id:
            return e
    raise Stop(f"'{recipe_id}' has not been made yet.")


def _build(recipe, cfg, fal=None, redo=()):
    """Make the video file. Without fal it uses free placeholder pictures."""
    name = recipe["id"] if fal else recipe["id"] + "-preview"
    folder = fal.folder if fal else WORK / name
    folder.mkdir(parents=True, exist_ok=True)
    print(f"{recipe['dish']} ({recipe['cuisine']})\n  voiceover")
    voices = voice.speak(recipe, cfg, folder)
    lengths = voice.shot_lengths(voices, cfg)
    if fal:
        fal.forget(redo)
        _check_budget(fal, lengths, cfg)
        visuals = fal.clips(recipe, lengths)
    else:
        visuals = video.placeholders(recipe, folder)
    print("  editing")
    out = OUTPUT / name
    render.render(recipe, visuals, voices, lengths, folder, out / "reel.mp4")
    seconds = render.check(out / "reel.mp4", cfg)
    render.contact_sheet(out / "reel.mp4", lengths, out / "contact-sheet.jpg")
    (out / "caption.txt").write_text(recipes.caption(recipe, cfg["page"]["hashtags"]), "utf-8")
    stills, clips = video.estimate(lengths, cfg)
    print(f"  {seconds:.1f} s, saved in output/{name}")
    if not fal:
        print(f"  the real version would cost about ${sum(stills) + sum(clips):.2f}")
    return out


def _check_budget(fal, lengths, cfg):
    b, cost = cfg["budget"], fal.missing_cost(lengths)
    reel_total = fal.jobs["spent"] + cost
    others = sum(e["cost"] for e in read_ledger()
                 if e["made"][:7] == today(cfg)[:7] and e["recipe"] != fal.folder.name)
    print(f"  about ${cost:.2f} still to spend on this Reel")
    if reel_total > b["max_per_reel"]:
        raise Stop(f"This Reel would reach ${reel_total:.2f}, over max_per_reel in config.yaml.")
    if others + reel_total > b["max_per_month"]:
        raise Stop(f"This month would reach ${others + reel_total:.2f}, over max_per_month in config.yaml.")


def preview(cfg, recipe_id=None):
    recipe = recipes.get(recipe_id) if recipe_id else recipes.next_unused(read_ledger())
    if not recipe:
        raise Stop("Every recipe has been used. Name one, or add more to recipes/library.yaml.")
    return _build(recipe, cfg)


def make(cfg, recipe_id=None, redo=()):
    ledger = read_ledger()
    recipe = recipes.get(recipe_id) if recipe_id else recipes.next_unused(ledger)
    if not recipe:
        raise Stop("Every recipe has been used. Add more to recipes/library.yaml.")
    old = next((e for e in ledger if e["recipe"] == recipe["id"]), None)
    if old and old["status"] in ("publishing", "published"):
        raise Stop(f"{recipe['dish']} has already been posted.")
    fal = video.Fal(WORK / recipe["id"], cfg)
    if old and not redo and fal.complete():  # an interrupted redo may carry on
        raise Stop(f"{recipe['dish']} is already made. Use --redo with shot numbers to change shots.")
    out = _build(recipe, cfg, fal, redo)
    entry = {"recipe": recipe["id"], "made": today(cfg), "cost": fal.jobs["spent"],
             "status": "draft" if cfg["page"]["require_approval"] else "approved",
             "video_url": fal.host(out / "reel.mp4")}
    ledger = [e for e in ledger if e is not old] + [entry]
    write_ledger(ledger)
    print(f"  watch it: {entry['video_url']}")
    if entry["status"] == "draft":
        print(f"  then approve it: python -m reels approve {recipe['id']}")


def approve(cfg, recipe_id):
    ledger = read_ledger()
    entry = _entry(ledger, recipe_id)
    if entry["status"] != "draft":
        raise Stop(f"{recipe_id} is '{entry['status']}', so there is nothing to approve.")
    entry["status"] = "approved"
    write_ledger(ledger)
    print(f"Approved: {recipe_id}")


def publish(cfg):
    ledger = read_ledger()
    stuck = [e["recipe"] for e in ledger if e["status"] == "publishing"]
    if stuck:
        raise Stop(f"{stuck[0]} was interrupted while posting. Look at your Instagram page, then set its "
                   "status in ledger.json to 'published' if it is there, or 'approved' if it is not.")
    if any(e.get("published") == today(cfg) for e in ledger):
        print("Today's Reel is already posted.")
        return
    entry = next((e for e in ledger if e["status"] == "approved"), None)
    if not entry:
        raise Stop("No approved Reel is waiting, so nothing was posted today.")
    recipe = recipes.get(entry["recipe"])

    def going_live():
        entry["status"] = "publishing"
        write_ledger(ledger)

    media = instagram.publish(entry["video_url"], recipes.caption(recipe, cfg["page"]["hashtags"]),
                              cfg, going_live)
    entry.update(status="published", published=today(cfg), media_id=media)
    write_ledger(ledger)
    info = instagram.details(media, cfg)
    print(f"Posted {recipe['dish']}: {info.get('permalink')}")
    if info.get("is_ai_generated") is not True:
        raise Stop("The Reel is live, but Instagram did not confirm its AI label. "
                   "Open the post and check that it shows 'AI info'; delete the post if it does not.")


def daily(cfg):
    """Post today's Reel, then make the next ones. One failing part does not block the other."""
    problems = []
    for job in (publish, _fill_buffer, _token_reminder):
        try:
            job(cfg)
        except Stop as e:
            problems.append(str(e))
    if problems:
        raise Stop("\n".join(problems))


def _fill_buffer(cfg):
    while sum(e["status"] in ("draft", "approved") for e in read_ledger()) < cfg["page"]["buffer"]:
        make(cfg)


def _token_reminder(cfg):
    age = instagram.token_age()
    if age is not None and age >= 45:
        raise Stop(f"Your Instagram token is {age} days old and stops working at 60. "
                   "Renew it: docs/SETUP.md, 'Every 45 days'.")


def status(cfg):
    ledger = read_ledger()
    for e in ledger:
        print(f"{e['status']:<10} {e['recipe']}  ${e['cost']:.2f}  {e.get('published', '')}")
    left = [r["id"] for r in recipes.load() if r["id"] not in {e["recipe"] for e in ledger}]
    print(f"Recipes left: {len(left)}" + (f" (next: {left[0]})" if left else ""))
    load_env()
    for name in ("FAL_KEY", "IG_USER_ID", "IG_ACCESS_TOKEN"):
        print(f"{name}: {'set' if os.environ.get(name) else 'missing'}")


def check_keys(cfg):
    me = instagram.account(cfg)
    print(f"Instagram works: @{me['username']}. IG_USER_ID should be {me['user_id']}")


def main():
    p = argparse.ArgumentParser(prog="python -m reels")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="what is made, posted and missing")
    c = sub.add_parser("preview", help="free test video with placeholder pictures")
    c.add_argument("recipe", nargs="?")
    c = sub.add_parser("make", help="make a real Reel (costs money)")
    c.add_argument("recipe", nargs="?")
    c.add_argument("--redo", default="", help="shot numbers to make again, e.g. 3,5")
    c = sub.add_parser("approve", help="allow a finished Reel to be posted")
    c.add_argument("recipe")
    sub.add_parser("publish", help="post the next approved Reel now")
    sub.add_parser("daily", help="post today's Reel and make the next ones")
    sub.add_parser("check-keys", help="test the Instagram connection without posting")
    sub.add_parser("refresh-token", help="renew the Instagram token in .env")
    a = p.parse_args()
    try:
        cfg = config()
        if a.command == "make":
            redo = [int(x) for x in a.redo.split(",") if x.strip()]
            if any(not 1 <= n <= 7 for n in redo):
                raise Stop("Shot numbers go from 1 to 7.")
            make(cfg, a.recipe, redo)
        elif a.command == "refresh-token":
            instagram.refresh_token()
            print("Renewed for 60 days and saved in .env")
        else:
            args = [a.recipe] if hasattr(a, "recipe") else []
            {"status": status, "preview": preview, "approve": approve, "publish": publish,
             "daily": daily, "check-keys": check_keys}[a.command](cfg, *args)
    except Stop as e:
        sys.exit(f"STOPPED: {e}")
