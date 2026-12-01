"""YouTube Data API v3 upload (OAuth, installed-app flow)."""
from __future__ import annotations

import json
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from .core import ROOT, load_config

SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"]


def get_service():
    cfg = load_config()["upload"]
    secret, token = ROOT / cfg["client_secret"], ROOT / cfg["token"]
    creds = Credentials.from_authorized_user_file(str(token), SCOPES) if token.exists() else None
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not secret.exists():
                raise SystemExit(f"Missing {secret}. Follow 'YouTube setup' in README.md first.")
            creds = InstalledAppFlow.from_client_secrets_file(str(secret), SCOPES).run_local_server(port=0)
        token.parent.mkdir(exist_ok=True)
        token.write_text(creds.to_json(), encoding="utf-8")
    return build("youtube", "v3", credentials=creds)


def whoami() -> None:
    yt = get_service()
    for ch in yt.channels().list(part="snippet,statistics", mine=True).execute().get("items", []):
        print(f"Channel: {ch['snippet']['title']} | subs={ch['statistics'].get('subscriberCount')} "
              f"| videos={ch['statistics'].get('videoCount')} | id={ch['id']}")


def upload(out_dir: Path, privacy: str | None = None) -> str:
    cfg = load_config()["upload"]
    meta = json.loads((out_dir / "metadata.json").read_text(encoding="utf-8"))
    log = out_dir / "uploaded.json"
    if log.exists():
        raise SystemExit(f"Already uploaded: {json.loads(log.read_text())['url']}")
    if meta.get("placeholder_background"):
        raise SystemExit("This render used the placeholder background (no footage). Re-render with footage first.")

    status = {"privacyStatus": privacy or cfg["privacy"], "selfDeclaredMadeForKids": cfg["made_for_kids"]}
    if meta.get("publish_at"):  # scheduled publish requires private
        status.update(privacyStatus="private", publishAt=meta["publish_at"])
    title = meta["title"]
    if meta["format"] == "short" and "#shorts" not in title.lower() and len(title) < 92:
        title += " #shorts"
    import re as _re
    extra = [ "#" + _re.sub(r"[^A-Za-z0-9]", "", t) for t in meta["tags"][:2] if t ]
    desc = meta["description"].rstrip() + ("\n" + " ".join(extra) if extra else "")
    body = {"snippet": {"title": title, "description": desc, "tags": meta["tags"],
                        "categoryId": cfg["category_id"]}, "status": status}

    yt = get_service()
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(out_dir / "video.mp4"), chunksize=-1, resumable=True))
    resp = None
    while resp is None:
        st, resp = req.next_chunk()
        if st:
            print(f"  uploading {int(st.progress() * 100)}%")
    vid = resp["id"]
    url = f"https://youtu.be/{vid}"
    if meta["format"] == "long" and (out_dir / "thumbnail.jpg").exists():
        try:
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(out_dir / "thumbnail.jpg"))).execute()
        except Exception as e:  # custom thumbnails need a phone-verified channel
            print(f"  thumbnail skipped: {e}")
    log.write_text(json.dumps({"id": vid, "url": url, "privacy": status["privacyStatus"]}, indent=2))
    print(f"Uploaded ({status['privacyStatus']}): {url}")
    return url
