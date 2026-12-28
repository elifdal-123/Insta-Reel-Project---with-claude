import json
from types import SimpleNamespace

import pytest

from reels import cli, common, instagram, recipes, render, video, voice


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    monkeypatch.setattr(common, "LEDGER", tmp_path / "ledger.json")
    monkeypatch.setattr(common, "ENV_FILE", tmp_path / ".env")
    for name in ("FAL_KEY", "IG_USER_ID", "IG_ACCESS_TOKEN", "IG_TOKEN_DATE"):
        monkeypatch.delenv(name, raising=False)
    c = common.config()
    c["video"]["clip_model"] = "kling-3.0-pro"
    return c


def test_library():
    rs = recipes.load()
    assert len({r["id"] for r in rs}) == len(rs)
    for a, b in zip(rs, rs[1:]):
        assert a["cuisine"] != b["cuisine"]
    for r in rs:
        text = recipes.caption(r, ["a", "b", "c"])
        assert text.startswith("🤖 AI-generated video") and recipes.DISCLOSURE in text
        assert text.count("#") == 5


@pytest.mark.parametrize("bad", ["I cooked this", "A tested recipe", "It tastes great", "from our kitchen"])
def test_false_claims_are_blocked(bad):
    r = json.loads(json.dumps(recipes.load()[0]))
    r["shots"][2]["say"] = bad
    with pytest.raises(common.Stop):
        recipes.check(r)


def test_lengths_and_captions(cfg):
    lengths = voice.shot_lengths([(None, 2.0)] * 7, cfg)
    assert 30 <= sum(lengths) <= 31
    with pytest.raises(common.Stop):
        voice.shot_lengths([(None, 7.0)] * 7, cfg)
    r = recipes.load()[0]
    ass = render.subtitles(r, [(None, 2.0)] * 7, lengths)
    assert "Label,AI-generated video" in ass
    for s in r["shots"]:
        assert " ".join(render.chunks(s["say"])) == s["say"]


class FakeFal:
    """Stands in for the fal_client package."""
    class FalClientHTTPError(Exception):
        status_code = 422

    def __init__(self):
        self.sent, self.fail = [], None

    def submit(self, model, arguments):
        self.sent.append((model, arguments))
        return SimpleNamespace(request_id=f"r{len(self.sent)}")

    def result(self, model, request_id):
        if request_id == self.fail:
            raise self.FalClientHTTPError("rejected")
        url = f"https://x/{request_id}"
        return {"video": {"url": url}} if "kling" in model else {"images": [{"url": url}]}


@pytest.fixture
def fal(cfg, tmp_path, monkeypatch):
    monkeypatch.setenv("FAL_KEY", "k")
    monkeypatch.setattr(video.requests, "get", lambda *a, **k: SimpleNamespace(
        content=b"mp4", raise_for_status=lambda: None))
    f = video.Fal(tmp_path / "work", cfg)
    f.fal = FakeFal()
    return f


def test_paid_requests_happen_once_and_redo_only_repeats_named_shots(fal):
    r, lengths = recipes.load()[0], [4.4] * 7
    cost = fal.missing_cost(lengths)
    assert cost == pytest.approx(7 * 0.08 + 7 * 4 * 0.112)
    fal.clips(r, lengths)
    assert len(fal.fal.sent) == 14 and fal.jobs["spent"] == pytest.approx(cost)
    assert fal.fal.sent[3][1]["image_urls"] == ["https://x/r1", "https://x/r3"]
    assert fal.fal.sent[7][1]["duration"] == "4"
    fal.clips(r, lengths)
    assert len(fal.fal.sent) == 14
    assert fal.complete()
    fal.forget([3])
    assert not fal.complete()
    fal.clips(r, lengths)
    assert len(fal.fal.sent) == 16
    fal.forget([3], stills=False)
    fal.clips(r, lengths, "kling-2.6-pro")
    model, args = fal.fal.sent[-1]
    assert len(fal.fal.sent) == 17 and "v2.6" in model
    assert args["duration"] == "5" and "cfg_scale" not in args and args["generate_audio"] is False
    with pytest.raises(common.Stop, match="Unknown"):
        fal.clips(r, lengths, "nope")


def test_failed_clip_resumes_without_repaying_the_rest(fal):
    r, lengths = recipes.load()[0], [4.4] * 7
    fal.fal.fail = "r9"
    with pytest.raises(common.Stop):
        fal.clips(r, lengths)
    fal.clips(r, lengths)
    assert len(fal.fal.sent) == 15


def test_clips_wait_until_the_pictures_are_approved(fal, cfg, monkeypatch, tmp_path):
    ledger = []
    monkeypatch.setattr(cli, "read_ledger", lambda: list(ledger))
    monkeypatch.setattr(cli, "write_ledger", lambda e: ledger.__setitem__(slice(None), e))
    monkeypatch.setattr(cli, "OUTPUT", tmp_path / "out")
    monkeypatch.setattr(cli.video, "Fal", lambda *a: fal)
    monkeypatch.setattr(cli.video, "stills_sheet", lambda *a: None)
    monkeypatch.setattr(cli.voice, "speak", lambda *a: [(None, 3.8)] * 7)
    for f in ("render", "contact_sheet"):
        monkeypatch.setattr(cli.render, f, lambda *a: None)
    monkeypatch.setattr(cli.render, "check", lambda *a: 30.0)
    (tmp_path / "out" / "ethiopia-misir-wat").mkdir(parents=True)
    fal.host = lambda path: f"https://h/{path.name}"
    models = lambda: ["clip" if "kling" in m else "still" for m, _ in fal.fal.sent]

    cli.make(cfg)
    assert ledger[0]["status"] == "stills" and models() == ["still"] * 7
    cli.approve(cfg, "ethiopia-misir-wat")
    assert ledger[0]["status"] == "draft" and models().count("clip") == 7
    with pytest.raises(common.Stop, match="already made"):
        cli.make(cfg, "ethiopia-misir-wat")
    cli.make(cfg, "ethiopia-misir-wat", redo_clips=[2])
    assert ledger[0]["status"] == "draft" and models().count("still") == 7
    cli.make(cfg, "ethiopia-misir-wat", redo=[4])
    assert ledger[0]["status"] == "stills" and models().count("clip") == 8
    cli.approve(cfg, "ethiopia-misir-wat")
    assert ledger[0]["status"] == "draft" and models().count("clip") == 9


def test_budget_blocks_before_spending(fal, cfg, monkeypatch):
    monkeypatch.setattr(cli, "read_ledger", lambda: [])
    cfg["budget"]["max_per_reel"] = 1
    with pytest.raises(common.Stop, match="max_per_reel"):
        cli._check_budget(fal, [4.4] * 7, cfg)
    assert fal.fal.sent == []


class FakeInstagram:
    def __init__(self, labelled=True, status="FINISHED", boom=False):
        self.calls, self.labelled, self.status, self.boom = [], labelled, status, boom

    def __call__(self, method, url, timeout, params=None, data=None):
        self.calls.append((method, url, params or data))
        if url.endswith("/media_publish"):
            if self.boom:
                raise instagram.requests.ConnectionError(url + "?access_token=SECRET")
            body = {"id": "m1"}
        elif url.endswith("/media"):
            body = {"id": "box"}
        elif url.endswith("/box"):
            body = {"status_code": self.status}
        else:
            body = {"permalink": "https://p", "is_ai_generated": self.labelled}
        return SimpleNamespace(ok=True, json=lambda: body)


@pytest.fixture
def ready(cfg, monkeypatch):
    monkeypatch.setenv("IG_ACCESS_TOKEN", "SECRET")
    monkeypatch.setenv("IG_USER_ID", "42")
    common.write_json(common.LEDGER, [
        {"recipe": r["id"], "status": s, "made": "2026-01-01", "cost": 4, "video_url": "https://v"}
        for r, s in zip(recipes.load(), ["draft", "approved", "approved"])])
    monkeypatch.setattr(cli, "read_ledger", lambda: json.loads(common.LEDGER.read_text()))
    monkeypatch.setattr(cli, "write_ledger", lambda e: common.write_json(common.LEDGER, e))

    def use(server):
        monkeypatch.setattr(instagram.requests, "request", server)
        return server
    return use


def statuses():
    return [e["status"] for e in json.loads(common.LEDGER.read_text())]


def test_publish_labels_and_posts_one_per_day_skipping_drafts(ready, cfg):
    server = ready(FakeInstagram())
    cli.publish(cfg)
    sent = server.calls[0][2]
    assert sent["is_ai_generated"] == "true" and sent["media_type"] == "REELS"
    assert recipes.DISCLOSURE in sent["caption"]
    assert statuses() == ["draft", "published", "approved"]
    n = len(server.calls)
    cli.publish(cfg)
    assert len(server.calls) == n


def test_missing_label_is_reported(ready, cfg):
    ready(FakeInstagram(labelled=False))
    with pytest.raises(common.Stop, match="AI label"):
        cli.publish(cfg)


def test_interrupted_post_is_never_repeated_and_token_stays_hidden(ready, cfg):
    ready(FakeInstagram(boom=True))
    with pytest.raises(common.Stop) as e:
        cli.publish(cfg)
    assert "SECRET" not in str(e.value)
    assert statuses() == ["draft", "publishing", "approved"]
    with pytest.raises(common.Stop, match="interrupted"):
        cli.publish(cfg)


def test_rejected_video_stays_approved(ready, cfg):
    ready(FakeInstagram(status="ERROR"))
    with pytest.raises(common.Stop, match="could not process"):
        cli.publish(cfg)
    assert statuses() == ["draft", "approved", "approved"]


def test_env_file_updates_in_place(cfg):
    common.ENV_FILE.write_text("FAL_KEY=a\nIG_ACCESS_TOKEN=old\n")
    common.save_env({"IG_ACCESS_TOKEN": "new", "IG_TOKEN_DATE": "2027-01-01"})
    assert common.ENV_FILE.read_text() == "FAL_KEY=a\nIG_ACCESS_TOKEN=new\nIG_TOKEN_DATE=2027-01-01\n"
