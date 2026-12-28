"""Joins clips, voice, captions and the AI label into one 1080x1920 Reel."""
import json
import subprocess

from .common import ROOT, Stop
from .recipes import LABEL

LEAD = 0.2  # seconds between a cut and its first word

HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV
Style: Caption,Inter,70,&H00FFFFFF,&H00101010,&H00000000,1,1,6,0,2,110,110,520
Style: Title,Inter,92,&H00FFFFFF,&H00101010,&H00000000,1,1,6,0,8,90,90,330
Style: Label,Inter,34,&H00FFFFFF,&H60000000,&H60000000,1,3,12,0,7,60,60,240

[Events]
Format: Layer, Start, End, Style, Text
"""


def run(*cmd):
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if p.returncode:
        raise Stop(f"{cmd[0]} failed:\n{p.stderr[-1500:]}")
    return p.stdout


def _time(s):
    cs = round(s * 100)
    return f"{cs // 360000}:{cs // 6000 % 60:02}:{cs // 100 % 60:02}.{cs % 100:02}"


def chunks(text, limit=24):
    """Split a line into short captions, breaking after punctuation when possible."""
    out, cur = [], ""
    for word in text.split():
        if cur and (len(cur) + 1 + len(word) > limit or cur[-1] in ".,:"):
            out.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    return out + [cur]


def subtitles(recipe, voices, lengths):
    total, start = sum(lengths), 0
    lines = [("Label", 0, total, LABEL),
             ("Title", 0, lengths[0], rf"{recipe['dish']}\N{{\fs54}}{recipe['cuisine']}"),
             ("Title", total - lengths[-1], total, r"{\fs54}Full recipe in the caption")]
    for shot, (_, spoken), length in zip(recipe["shots"], voices, lengths):
        parts = chunks(shot["say"])
        weight = sum(len(p) + 3 for p in parts)
        at = start + LEAD
        for p in parts:
            end = at + spoken * (len(p) + 3) / weight
            lines.append(("Caption", at, end, p))
            at = end
        start += length
    return HEADER + "".join(
        f"Dialogue: 0,{_time(a)},{_time(b)},{style},{text}\n" for style, a, b, text in lines
    )


def probe(path):
    return json.loads(run("ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path))


def render(recipe, visuals, voices, lengths, folder, out, max_slowdown=1.0):
    (folder / "captions.ass").write_text(subtitles(recipe, voices, lengths), "utf-8")
    inputs, graph, n = [], [], len(visuals)
    native = visuals[0].suffix == ".mp4" and all(
        any(s["codec_type"] == "audio" for s in probe(v)["streams"]) for v in visuals)
    for i, (path, length) in enumerate(zip(visuals, lengths)):
        slow = 1.0
        if path.suffix == ".png":
            inputs += ["-loop", "1", "-framerate", "30"]
        else:  # stretch a clip that is slightly short; beyond that its last frame is held
            seconds = float(next(s for s in probe(path)["streams"] if s["codec_type"] == "video")["duration"])
            slow = min(max(length / seconds, 1.0), max_slowdown)
        inputs += ["-i", path]
        graph.append(
            f"[{i}:v]setpts={slow:.5f}*PTS,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,"
            f"tpad=stop_mode=clone:stop_duration=2,trim=duration={length:.4f},setpts=PTS-STARTPTS,"
            f"setsar=1,format=yuv420p[v{i}]")
        graph.append(
            f"[{i}:a]atempo={1 / slow:.5f},aresample=48000,aformat=channel_layouts=mono,apad,atrim=duration={length:.4f},"
            f"asetpts=PTS-STARTPTS[n{i}]" if native else
            f"anullsrc=r=48000:cl=mono,atrim=duration={length:.4f}[n{i}]")
    for i, ((path, _), length) in enumerate(zip(voices, lengths)):
        inputs += ["-i", path]
        graph.append(f"[{n + i}:a]aresample=48000,adelay={int(LEAD * 1000)},apad,"
                     f"atrim=duration={length:.4f},asetpts=PTS-STARTPTS[s{i}]")
    esc = lambda p: str(p).replace("\\", "/").replace(":", r"\:").replace("'", r"\'")
    graph += [
        "".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[joined]",
        f"[joined]ass='{esc(folder / 'captions.ass')}':fontsdir='{esc(ROOT / 'assets/fonts')}'[v]",
        "".join(f"[s{i}]" for i in range(n)) + f"concat=n={n}:v=0:a=1[voice]",
        "".join(f"[n{i}]" for i in range(n)) + f"concat=n={n}:v=0:a=1,volume=0.35[native]",
        "[voice][native]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]",
    ]
    out.parent.mkdir(parents=True, exist_ok=True)
    run("ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(graph),
        "-map", "[v]", "-map", "[a]", "-t", f"{sum(lengths):.4f}",
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-maxrate", "15M", "-bufsize", "30M",
        "-bf", "0", "-g", "60", "-flags", "+cgop", "-c:a", "aac", "-b:a", "128k", "-ac", "2",
        "-movflags", "+faststart", "-use_editlist", "0", out)


def check(path, cfg):
    """Stop if the file does not fit Instagram's Reel requirements or our own length."""
    info = probe(path)
    video = next(s for s in info["streams"] if s["codec_type"] == "video")
    audio = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    seconds = float(info["format"]["duration"])
    problems = []
    if (video["width"], video["height"]) != (1080, 1920):
        problems.append("not 1080x1920")
    if video["codec_name"] != "h264" or not audio or audio["codec_name"] != "aac":
        problems.append("wrong format")
    if not cfg["length"]["min"] <= seconds <= cfg["length"]["max"] + 0.2:
        problems.append(f"{seconds:.1f} s long")
    if int(info["format"]["size"]) > 300_000_000:
        problems.append("over 300 MB")
    if problems:
        raise Stop(f"{path.name} failed its check: {', '.join(problems)}")
    return seconds


def contact_sheet(video, lengths, out):
    """One picture with the start, middle and end of every shot, for spotting bad hands."""
    picks, at = [], 0
    for x in lengths:
        picks += [round((at + x * f) * 30) for f in (0.1, 0.5, 0.9)]
        at += x
    select = "+".join(f"eq(n,{p})" for p in picks)
    run("ffmpeg", "-y", "-v", "error", "-i", video, "-vf",
        f"select='{select}',scale=300:-1,tile=6x4:padding=6", "-fps_mode", "passthrough",
        "-frames:v", "1", "-update", "1", out)
