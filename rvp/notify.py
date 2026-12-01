"""Phone push notifications via ntfy.sh (free). Topic is secret: env NTFY_TOPIC or credentials/ntfy_topic.txt."""
from __future__ import annotations

import os
import urllib.request

from .core import ROOT


def _topic() -> str | None:
    t = os.environ.get("NTFY_TOPIC")
    f = ROOT / "credentials" / "ntfy_topic.txt"
    if not t and f.exists():
        t = f.read_text(encoding="utf-8").strip()
    return t or None


def notify(title: str, message: str, click: str | None = None, priority: str = "default", tags: str = "") -> None:
    topic = _topic()
    if not topic:
        return
    headers = {"Title": title.encode("utf-8").decode("latin-1", "ignore"), "Priority": priority}
    if tags:
        headers["Tags"] = tags
    if click:
        headers["Click"] = click
    try:
        req = urllib.request.Request(f"https://ntfy.sh/{topic}", data=message.encode("utf-8"), headers=headers)
        urllib.request.urlopen(req, timeout=15).read()
    except Exception as e:  # never break the pipeline over a notification
        print("notify failed:", e)


if __name__ == "__main__":
    notify("Blocky Tales test", "Notifications are working!", tags="tada")
