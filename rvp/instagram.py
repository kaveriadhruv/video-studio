"""Post a finished video as an Instagram Reel (Graph API, resumable upload, no public URL needed).
Needs env IG_TOKEN (system-user token) + IG_USER_ID, or credentials/ig_token.txt + credentials/ig_user_id.txt."""
from __future__ import annotations

import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path

from .core import ROOT

API = "https://graph.facebook.com/v21.0"
RELEASE = "ig-media"


def _cred(env: str, file: str) -> str | None:
    v = os.environ.get(env)
    f = ROOT / "credentials" / file
    if not v and f.exists():
        v = f.read_text(encoding="utf-8").strip()
    return v or None


def configured() -> bool:
    return bool(_cred("IG_TOKEN", "ig_token.txt") and _cred("IG_USER_ID", "ig_user_id.txt"))


def _call(method: str, url: str, data: dict | None = None, headers: dict | None = None, body: bytes | None = None) -> dict:
    if data is not None:
        body = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Instagram API {e.code}: {e.read().decode(errors='replace')[:300]}") from None


def caption_for(meta: dict) -> str:
    tags = " ".join("#" + t.replace(" ", "") for t in meta.get("tags", [])[:8])
    desc = meta.get("description", "").split("\n\n")[0]
    return f"{meta['title']}\n\n{desc}\n\nFollow for a new story every day!\n{tags} #reels #animation"[:2150]


def post_reel(video: Path, caption: str) -> str:
    # Resumable upload is rejected for system-user tokens, so host the file briefly on a public GitHub
    # release asset and give Instagram the URL; the asset is deleted after publishing.
    import subprocess, shutil, tempfile
    token, uid = _cred("IG_TOKEN", "ig_token.txt"), _cred("IG_USER_ID", "ig_user_id.txt")
    name = f"{video.parent.name}-{int(time.time())}.mp4"
    tmp = Path(tempfile.gettempdir()) / name
    shutil.copy(video, tmp)
    repo = os.environ.get("GITHUB_REPOSITORY", "kaveriadhruv/video-studio")
    subprocess.run(["gh", "release", "view", RELEASE, "-R", repo], capture_output=True).returncode == 0 or \
        subprocess.run(["gh", "release", "create", RELEASE, "-R", repo, "--title", "Instagram media (temp)",
                        "--notes", "Temporary video hosting for Instagram Reels uploads"], check=True)
    subprocess.run(["gh", "release", "upload", RELEASE, str(tmp), "-R", repo, "--clobber"], check=True)
    url = f"https://github.com/{repo}/releases/download/{RELEASE}/{name}"
    try:
        cid = _call("POST", f"{API}/{uid}/media", {"media_type": "REELS", "video_url": url, "caption": caption,
                                                    "share_to_feed": "true", "access_token": token})["id"]
        return _finish(cid, uid, token)
    finally:
        subprocess.run(["gh", "release", "delete-asset", RELEASE, name, "-R", repo, "-y"], capture_output=True)


def _finish(cid: str, uid: str, token: str) -> str:
    for _ in range(60):  # Instagram processes the video (usually 1-3 min)
        st = _call("GET", f"{API}/{cid}?fields=status_code,status&access_token={token}")
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram processing failed: {st}")
        time.sleep(10)
    else:
        raise TimeoutError("Instagram processing timed out")
    pub = _call("POST", f"{API}/{uid}/media_publish", {"creation_id": cid, "access_token": token})
    link = _call("GET", f"{API}/{pub['id']}?fields=permalink&access_token={token}").get("permalink", "")
    return link or pub["id"]
