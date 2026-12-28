"""Voiceover with Kokoro, a free open-source voice that runs on this computer."""
import hashlib
import re

import numpy as np
import requests
import soundfile as sf

from .common import ROOT, Stop

BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
FILES = {
    "kokoro-v1.0.int8.onnx": "6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb",
    "voices-v1.0.bin": "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
}


def _model_files():
    folder = ROOT / "models"
    folder.mkdir(exist_ok=True)
    paths = []
    for name, sha in FILES.items():
        path = folder / name
        if not path.exists():
            print(f"Downloading voice file {name} (first run only)...")
            data = requests.get(BASE + name, timeout=600)
            data.raise_for_status()
            if hashlib.sha256(data.content).hexdigest() != sha:
                raise Stop(f"{name} did not download correctly. Please run the command again.")
            path.write_bytes(data.content)
        paths.append(str(path))
    return paths


def speak(recipe, cfg, folder):
    """Write one wav per shot. Returns [(path, seconds)]."""
    from kokoro_onnx import Kokoro

    engine = Kokoro(*_model_files())
    out = []
    for n, shot in enumerate(recipe["shots"], 1):
        text = shot["say"]
        for written, spoken in cfg["voice"]["say_as"].items():
            text = re.sub(re.escape(written), spoken, text, flags=re.I)
        audio, rate = engine.create(
            text, voice=cfg["voice"]["name"], speed=cfg["voice"]["speed"], lang="en-us"
        )
        loud = np.flatnonzero(np.abs(audio) > 0.01)  # cut the silence around the words
        audio = audio[max(0, loud[0] - rate // 20): loud[-1] + rate // 10]
        path = folder / f"voice{n}.wav"
        sf.write(path, audio, rate)
        out.append((path, len(audio) / rate))
    return out


def shot_lengths(voices, cfg):
    """Seconds for each shot: long enough for its line, and 30-45 s in total."""
    lengths = [max(3.2, seconds + 0.6) for _, seconds in voices]
    lengths[-1] += 0.8  # let the finished plate linger
    low, high = cfg["length"]["min"] + 0.5, cfg["length"]["max"]
    if sum(lengths) < low:
        # lengthen the shortest shots first: even pacing, and fewer long clips to buy
        level = next(v for v in (3 + i / 100 for i in range(300))
                     if sum(max(x, v) for x in lengths) >= low)
        lengths = [max(x, level) for x in lengths]
    if sum(lengths) > high:
        raise Stop(f"The narration needs {sum(lengths):.0f} s; the limit is {high} s. Shorten the 'say' lines.")
    return [round(x * 30) / 30 for x in lengths]  # whole frames at 30 fps
