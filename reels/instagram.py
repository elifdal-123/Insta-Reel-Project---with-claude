"""Posts a finished Reel through Instagram's official API, always with the AI label."""
import datetime as dt
import os
import time

import requests

from .common import Stop, key, load_env, save_env

HOST = "https://graph.instagram.com"


def call(method, path, token, **params):
    params["access_token"] = token
    try:
        r = requests.request(method, f"{HOST}/{path}", timeout=60,
                             **({"params": params} if method == "GET" else {"data": params}))
        body = r.json()
    except (requests.RequestException, ValueError) as e:
        # the address contains the token, so never show the original error
        raise Stop(f"Could not reach Instagram ({type(e).__name__}).") from None
    if not r.ok or "error" in body:
        message = str(body.get("error", body)).replace(token, "[hidden]")
        raise Stop(f"Instagram refused the request: {message}")
    return body


def publish(video_url, caption, cfg, before_publish, wait=10):
    """Returns (media id, details). before_publish() runs just before the post goes live."""
    token, user = key("IG_ACCESS_TOKEN"), key("IG_USER_ID")
    v = cfg["instagram"]["api_version"]
    box = call("POST", f"{v}/{user}/media", token, media_type="REELS", video_url=video_url,
               caption=caption, share_to_feed="true", is_ai_generated="true")["id"]
    for _ in range(60):
        status = call("GET", f"{v}/{box}", token, fields="status_code,status")
        if status["status_code"] == "FINISHED":
            break
        if status["status_code"] in ("ERROR", "EXPIRED"):
            raise Stop(f"Instagram could not process the video: {status.get('status')}")
        time.sleep(wait)
    else:
        raise Stop("Instagram was still processing the video after 10 minutes. Nothing was posted.")
    before_publish()
    return call("POST", f"{v}/{user}/media_publish", token, creation_id=box)["id"]


def details(media_id, cfg):
    return call("GET", f"{cfg['instagram']['api_version']}/{media_id}", key("IG_ACCESS_TOKEN"),
                fields="permalink,is_ai_generated")


def account(cfg):
    return call("GET", f"{cfg['instagram']['api_version']}/me", key("IG_ACCESS_TOKEN"),
                fields="user_id,username")


def refresh_token():
    body = call("GET", "refresh_access_token", key("IG_ACCESS_TOKEN"), grant_type="ig_refresh_token")
    save_env({"IG_ACCESS_TOKEN": body["access_token"], "IG_TOKEN_DATE": dt.date.today().isoformat()})


def token_age():
    """Days since the token was made, or None if unknown. Tokens stop working after 60."""
    load_env()
    try:
        return (dt.date.today() - dt.date.fromisoformat(os.environ.get("IG_TOKEN_DATE", ""))).days
    except ValueError:
        return None
