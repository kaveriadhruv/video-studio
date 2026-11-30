"""CLI for the video pipeline.

  python studio.py render scripts/ep001.json        render one episode
  python studio.py render-all                        render every script not yet rendered
  python studio.py upload output/ep001 [--privacy unlisted]
  python studio.py whoami                            check YouTube login
  python studio.py status                            list episodes and their state
"""
import argparse
import json
from pathlib import Path

from rvp.core import ROOT, render


def status() -> None:
    for sp in sorted((ROOT / "scripts").glob("*.json")):
        ep = json.loads(sp.read_text(encoding="utf-8"))
        od = ROOT / "output" / ep["id"]
        st = "script"
        if (od / "video.mp4").exists():
            m = json.loads((od / "metadata.json").read_text())
            st = "rendered (PLACEHOLDER bg)" if m.get("placeholder_background") else "rendered"
        if (od / "uploaded.json").exists():
            st = "uploaded " + json.loads((od / "uploaded.json").read_text())["url"]
        print(f"{ep['id']:<10} {ep.get('format','short'):<6} {st:<40} {ep['title']}")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render"); r.add_argument("script"); r.add_argument("--placeholder", action="store_true")
    ra = sub.add_parser("render-all"); ra.add_argument("--placeholder", action="store_true")
    u = sub.add_parser("upload"); u.add_argument("out_dir"); u.add_argument("--privacy")
    sub.add_parser("whoami"); sub.add_parser("status"); sub.add_parser("cloud-run")
    a = ap.parse_args()

    if a.cmd == "render":
        render(Path(a.script), a.placeholder)
    elif a.cmd == "render-all":
        for sp in sorted((ROOT / "scripts").glob("*.json")):
            ep = json.loads(sp.read_text(encoding="utf-8"))
            if not (ROOT / "output" / ep["id"] / "video.mp4").exists():
                render(sp, a.placeholder)
    elif a.cmd == "upload":
        from rvp.youtube import upload
        upload(Path(a.out_dir), a.privacy)
    elif a.cmd == "whoami":
        from rvp.youtube import whoami
        whoami()
    elif a.cmd == "status":
        status()
    elif a.cmd == "cloud-run":  # GitHub Actions: render, check, upload, verify the next unfinished episode
        import datetime
        from rvp.verify import check_video, check_youtube
        for sp in sorted((ROOT / "scripts").glob("*.json")):
            ep = json.loads(sp.read_text(encoding="utf-8"))
            st = ROOT / "status" / f"{ep['id']}.json"
            if "shots" not in ep or (st.exists() and (json.loads(st.read_text()).get("done") or "youtube" in json.loads(st.read_text()))):
                continue
            out = render(sp)
            info = {"time": datetime.datetime.utcnow().isoformat() + "Z", "title": ep["title"]}
            info["checks"] = check_video(out / "video.mp4", ROOT / "status" / f"{ep['id']}_frames.jpg")
            if info["checks"]["problems"]:
                info["done"] = False
                st.write_text(json.dumps(info, indent=2))
                raise SystemExit(f"Quality check failed: {info['checks']['problems']}")
            if (ROOT / "credentials" / "token.json").exists():
                from rvp.youtube import upload
                url = upload(out)
                info["youtube"] = url
                info["youtube_check"] = check_youtube(url.rsplit("/", 1)[-1])
                info["done"] = bool(info["youtube_check"]["ok"])
            else:
                info["done"] = False
                info["note"] = "no YouTube credentials"
            st.write_text(json.dumps(info, indent=2))
            print(json.dumps(info, indent=2))
            if not info["done"]:
                raise SystemExit("YouTube verification failed")
            break
        else:
            print("Nothing to render")


if __name__ == "__main__":
    main()
