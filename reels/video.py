"""Pictures and clips: real ones from fal.ai, or free placeholders for previews."""
import json
import textwrap

import requests
from PIL import Image, ImageDraw, ImageFont

from .common import ROOT, Stop, key, write_json

KITCHEN = (
    "Photorealistic vertical food photography, close-up, 50mm lens, shallow depth of field, "
    "soft daylight from a window on the left, pale oak countertop, blurred white tiled wall. "
    "Natural food texture and colour, realistic portions. "
    "A flat black induction hob is set into the countertop; any pot or pan that is cooking stands "
    "on it, never on bare wood. "
    "Show hands only when the scene mentions hands or someone holding a tool. They belong to one adult in plain grey linen sleeves, with natural "
    "anatomy and five fingers each. No face, no text, no logos, no packaging, no watermark."
)
MOTION = (
    "Realistic documentary cooking footage, natural speed, one continuous action, camera "
    "steady unless stated. Food keeps its shape and quantity. Nothing new appears."
)
NEGATIVE = (
    "extra fingers, deformed hands, extra hands, morphing food, objects appearing or vanishing, "
    "floating utensils, text, subtitles, logo, face, cartoon, plastic look, blur"
)


def still_prompt(recipe, n):
    shot = recipe["shots"][n - 1]
    text = f"{KITCHEN} Scene: {shot['see']}."
    if n > 1:
        text += (
            " The reference images show earlier moments of the same cooking session. Keep the same "
            f"kitchen, light, colours, ingredients and hands. Main cookware: {recipe['dishware']}. "
            "Compose a new picture of this scene; do not copy the reference layout. "
            "If food is cooking here, the pot or pan stands on the black glass induction hob, whose "
            "edge and cooking-zone rings are clearly visible around its base, even if the reference "
            "images show no hob or show the pot on wood."
        )
    return text


def clip_model(cfg, name=None):
    models = cfg["video"]["clip_models"]
    name = name or cfg["video"]["clip_model"]
    if name not in models:
        raise Stop(f"Unknown video model '{name}'. Choose one of: {', '.join(models)}")
    return models[name]


def clip_seconds(length, model, cfg):
    """The shortest clip on sale that covers the shot, allowing a slight slowdown."""
    for seconds in model["seconds"]:
        if seconds * cfg["video"]["max_slowdown"] >= length - 1e-6:
            return seconds
    raise Stop(f"No clip on sale is long enough for a {length:.1f} s shot.")


def estimate(lengths, cfg, model_name=None):
    v, model = cfg["video"], clip_model(cfg, model_name)
    rate = model["price_second_with_audio" if v["native_audio"] else "price_second"]
    stills = [v["price_still"]] * len(lengths)
    clips = [clip_seconds(x, model, cfg) * rate for x in lengths]
    return stills, clips


class Fal:
    """Remembers every paid request on disk, so a crash never pays twice."""

    def __init__(self, folder, cfg):
        import os
        os.environ["FAL_KEY"] = key("FAL_KEY")
        import fal_client
        self.fal = fal_client
        self.cfg = cfg
        self.folder = folder
        self.path = folder / "paid.json"
        self.jobs = json.loads(self.path.read_text()) if self.path.exists() else {"spent": 0}

    def save(self):
        write_json(self.path, self.jobs)

    def forget(self, shots, stills=True):
        """Drop these shots so they are generated (and paid for) again."""
        for n in shots:
            if stills:
                self.jobs.pop(f"still{n}", None)
            self.jobs.pop(f"clip{n}", None)
            (self.folder / f"clip{n}.mp4").unlink(missing_ok=True)
        self.save()

    def complete(self):
        return all(f"clip{n}" in self.jobs for n in range(1, 8))

    def missing_cost(self, lengths, model_name=None):
        stills, clips = estimate(lengths, self.cfg, model_name)
        return sum(
            price
            for kind, prices in (("still", stills), ("clip", clips))
            for n, price in enumerate(prices, 1)
            if f"{kind}{n}" not in self.jobs
        )

    def _submit(self, name, model, arguments, price):
        if name in self.jobs:
            return
        handle = self.fal.submit(model, arguments=arguments)
        self.jobs[name] = {"model": model, "id": handle.request_id}
        self.jobs["spent"] = round(self.jobs["spent"] + price, 4)
        self.save()

    def _finish(self, name, pick):
        job = self.jobs[name]
        if "url" not in job:
            try:
                job["url"] = pick(self.fal.result(job["model"], job["id"]))
            except self.fal.FalClientHTTPError as e:
                if e.status_code < 500 and e.status_code not in (401, 403, 408, 429):
                    del self.jobs[name]  # rejected for good: next run may try again
                    self.save()
                raise Stop(f"fal.ai could not make {name}: {e}") from None
            self.save()
        return job["url"]

    def stills(self, recipe):
        v = self.cfg["video"]
        urls = []
        for n in range(1, 8):
            args = {"prompt": still_prompt(recipe, n), "aspect_ratio": "9:16",
                    "resolution": "1K", "num_images": 1}
            model = v["still_model"]
            if n > 1:  # first still + previous still keep the kitchen and food consistent
                model = v["still_edit_model"]
                args["image_urls"] = list(dict.fromkeys([urls[0], urls[-1]]))
            print(f"  still {n}/7")
            self._submit(f"still{n}", model, args, v["price_still"])
            urls.append(self._finish(f"still{n}", lambda r: r["images"][0]["url"]))
        return urls

    def clips(self, recipe, lengths, model_name=None):
        urls = self.stills(recipe)
        model = clip_model(self.cfg, model_name)
        _, prices = estimate(lengths, self.cfg, model_name)
        for n, url in enumerate(urls, 1):
            self._submit(f"clip{n}", model["endpoint"], {
                "prompt": f"{recipe['shots'][n - 1]['do']}. {MOTION}",
                "start_image_url": url,
                "duration": str(clip_seconds(lengths[n - 1], model, self.cfg)),
                "generate_audio": self.cfg["video"]["native_audio"],
                "negative_prompt": NEGATIVE,
                **model["extra"],
            }, prices[n - 1])
        paths = []
        for n in range(1, 8):
            print(f"  clip {n}/7")
            url = self._finish(f"clip{n}", lambda r: r["video"]["url"])
            path = self.folder / f"clip{n}.mp4"
            if not path.exists():
                download(url, path)
            paths.append(path)
        return paths

    def host(self, path):
        """Public link for review, and for Instagram to fetch the video from."""
        return self.fal.upload_file(path, lifecycle=self.fal.StorageSettings(expires_in="30d"))


def download(url, path):
    data = requests.get(url, timeout=300)
    data.raise_for_status()
    part = path.with_suffix(".part")
    part.write_bytes(data.content)
    part.replace(path)


def stills_sheet(urls, folder, out):
    """All 7 stills in one numbered picture, to approve before buying clips."""
    font = ImageFont.truetype(str(ROOT / "assets/fonts/Inter-Bold.otf"), 60)
    sheet = Image.new("RGB", (4 * 548 - 8, 2 * 968 - 8))
    for i, url in enumerate(urls):
        path = folder / f"still{i + 1}.png"
        download(url, path)
        with Image.open(path) as im:
            sheet.paste(im.convert("RGB").resize((540, 960)), (i % 4 * 548, i // 4 * 968))
        ImageDraw.Draw(sheet).text((i % 4 * 548 + 24, i // 4 * 968 + 16), str(i + 1), font=font,
                                   fill="white", stroke_width=5, stroke_fill="black")
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=88)


def placeholders(recipe, folder):
    """Plain cards that describe each shot. Free, and never publishable."""
    bold = str(ROOT / "assets/fonts/Inter-Bold.otf")
    big, small = ImageFont.truetype(bold, 60), ImageFont.truetype(bold, 44)
    colours = ["#5b3a29", "#3d4f3a", "#6b3b2e", "#3a4a5a", "#5a4630", "#4a3550", "#2f5150"]
    paths = []
    for n, shot in enumerate(recipe["shots"], 1):
        im = Image.new("RGB", (1080, 1920), colours[n - 1])
        d = ImageDraw.Draw(im)
        d.text((90, 520), f"PLACEHOLDER  {n}/7", font=big, fill="#ffd27a")
        d.multiline_text((90, 640), textwrap.fill(shot["see"], 38), font=small, fill="white", spacing=14)
        d.multiline_text((90, 1060), textwrap.fill("Motion: " + shot["do"], 38), font=small,
                         fill="#cfe3ff", spacing=14)
        path = folder / f"card{n}.png"
        im.save(path)
        paths.append(path)
    return paths
