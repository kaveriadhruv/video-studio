"""CLI for the video pipeline.

  python studio.py render scripts/ep001.json        render one episode
  python studio.py render-all                        render every script not yet rendered
  python studio.py upload output/ep001 [--privacy unlisted]
  python studio.py whoami                            check YouTube login
  python studio.py status                            list episodes and their state
  python studio.py blender scripts/ep005_blender.json [--shots 0-3]   3D Blender render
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


def cfg_blender_daily() -> bool:
    from rvp.core import load_config
    return bool(load_config().get("blender", {}).get("daily", False))


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render"); r.add_argument("script"); r.add_argument("--placeholder", action="store_true")
    ra = sub.add_parser("render-all"); ra.add_argument("--placeholder", action="store_true")
    u = sub.add_parser("upload"); u.add_argument("out_dir"); u.add_argument("--privacy")
    bl = sub.add_parser("blender"); bl.add_argument("script"); bl.add_argument("--shots"); bl.add_argument("--clips-only", action="store_true")
    sub.add_parser("whoami"); sub.add_parser("status"); sub.add_parser("cloud-run"); sub.add_parser("stats")
    a = ap.parse_args()

    if a.cmd == "render":
        render(Path(a.script), a.placeholder)
    elif a.cmd == "render-all":
        for sp in sorted((ROOT / "scripts").glob("*.json")):
            ep = json.loads(sp.read_text(encoding="utf-8"))
            if not (ROOT / "output" / ep["id"] / "video.mp4").exists():
                render(sp, a.placeholder)
    elif a.cmd == "blender":  # 3D renderer; --shots 0-3 or k/m renders a subset (parallel cloud jobs)
        from rvp.blender import render_blender
        render_blender(Path(a.script), a.shots, a.clips_only)
    elif a.cmd == "upload":
        from rvp.youtube import upload
        upload(Path(a.out_dir), a.privacy)
    elif a.cmd == "whoami":
        from rvp.youtube import whoami
        whoami()
    elif a.cmd == "status":
        status()
    elif a.cmd == "stats":  # weekly: YouTube stats per episode -> status/stats.md
        import datetime
        from rvp.youtube import get_service
        yt, rows = get_service(), []
        for st in sorted((ROOT / "status").glob("ep*.json")):
            d = json.loads(st.read_text())
            if not d.get("youtube"):
                continue
            vid = d["youtube"].rsplit("/", 1)[-1]
            it = yt.videos().list(part="statistics,snippet,status", id=vid).execute().get("items", [])
            if not it:
                continue
            s_, sn = it[0]["statistics"], it[0]["snippet"]
            days = (datetime.datetime.utcnow() - datetime.datetime.fromisoformat(sn["publishedAt"].rstrip("Z"))).days
            rows.append((st.stem, sn["title"], it[0]["status"]["privacyStatus"], days, int(s_.get("viewCount", 0)),
                         int(s_.get("likeCount", 0)), int(s_.get("commentCount", 0))))
        rows.sort(key=lambda r: -r[4])
        md = ["# YouTube stats (" + datetime.date.today().isoformat() + ")", "",
              "| ep | title | privacy | days live | views | likes | comments |", "|---|---|---|---|---|---|---|"]
        md += [f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]} | {r[5]} | {r[6]} |" for r in rows]
        text = chr(10).join(md) + chr(10)
        (ROOT / "status" / "stats.md").write_text(text, encoding="utf-8")
        print(text)
    elif a.cmd == "cloud-run":  # GitHub Actions: render, check, upload, verify the next unfinished episode
        import datetime
        from rvp.verify import check_video, check_youtube
        for sp in sorted((ROOT / "scripts").glob("*.json")):
            ep = json.loads(sp.read_text(encoding="utf-8"))
            st = ROOT / "status" / f"{ep['id']}.json"
            if ep.get("renderer") == "blender" and not cfg_blender_daily():
                continue  # 3D renderer is opt-in for the daily run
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
