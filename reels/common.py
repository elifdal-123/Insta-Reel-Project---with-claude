"""Paths, settings, keys and the ledger of what has been made and posted."""
import datetime as dt
import json
import os
import re
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
OUTPUT = ROOT / "output"
ENV_FILE = ROOT / ".env"
LEDGER = ROOT / "ledger.json"


class Stop(Exception):
    """A problem to show the user in plain words, without a traceback."""


def config():
    return yaml.safe_load((ROOT / "config.yaml").read_text("utf-8"))


def load_env():
    if not ENV_FILE.exists():
        return
    for line in ENV_FILE.read_text("utf-8").splitlines():
        m = re.match(r"\s*([A-Z_]+)\s*=\s*(.*?)\s*$", line)
        if m and m[2]:
            os.environ[m[1]] = m[2].strip("\"'")


def key(name):
    load_env()
    value = os.environ.get(name, "")
    if not value:
        raise Stop(f"{name} is missing. Follow docs/SETUP.md and put it in the .env file.")
    return value


def save_env(values):
    text = ENV_FILE.read_text("utf-8") if ENV_FILE.exists() else ""
    for name, value in values.items():
        line = f"{name}={value}"
        text, n = re.subn(rf"(?m)^{name}=.*$", lambda _: line, text)
        if not n:
            text = text.rstrip("\n") + f"\n{line}\n"
    ENV_FILE.write_text(text, "utf-8")
    ENV_FILE.chmod(0o600)


def today(cfg):
    return dt.datetime.now(ZoneInfo(cfg["page"]["timezone"])).date().isoformat()


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", "utf-8")
    tmp.replace(path)


def read_ledger():
    """List of {recipe, status, made, cost, video_url, ...}.

    status: stills (pictures await approval) -> draft -> approved -> publishing -> published
    """
    return json.loads(LEDGER.read_text("utf-8")) if LEDGER.exists() else []


def write_ledger(entries):
    write_json(LEDGER, entries)
