"""CLI for the video pipeline.

  python studio.py render scripts/ep001.json        render one episode
  python studio.py render-all                        render every script not yet rendered
  python studio.py upload output/ep001 [--privacy unlisted]
  python studio.py whoami                            check YouTube login
  python studio.py status                            list episodes and their state
  python studio.py blender scripts/tests/ep005_blender.json [--shots 0-3]   3D Blender render
"""
import argparse
import os
import sys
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


def next_episode():
    """The script the cloud run should make next (FORCE_SCRIPT overrides, for branch tests)."""
    import os
    if os.environ.get("FORCE_SCRIPT"):
        return (ROOT / os.environ["FORCE_SCRIPT"]).resolve()
    for sp in sorted((ROOT / "scripts").glob("*.json")):
        ep = json.loads(sp.read_text(encoding="utf-8"))
        st = ROOT / "status" / f"{ep['id']}.json"
        d = json.loads(st.read_text()) if st.exists() else {}
        if "shots" in ep and not (d.get("done") or "youtube" in d):
            return sp
    return None


def dry_run() -> bool:
    """Never upload from branches (cloud tests) or when NO_UPLOAD is set."""
    import os
    ref = os.environ.get("GITHUB_REF_NAME")
    return bool(os.environ.get("NO_UPLOAD")) or (ref is not None and ref != "main")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render"); r.add_argument("script"); r.add_argument("--placeholder", action="store_true")
    ra = sub.add_parser("render-all"); ra.add_argument("--placeholder", action="store_true")
    u = sub.add_parser("upload"); u.add_argument("out_dir"); u.add_argument("--privacy")
    bl = sub.add_parser("blender"); bl.add_argument("script"); bl.add_argument("--shots"); bl.add_argument("--clips-only", action="store_true")
    sub.add_parser("whoami"); sub.add_parser("status"); sub.add_parser("cloud-run"); sub.add_parser("stats")
    sub.add_parser("plan")
    li = sub.add_parser("lint"); li.add_argument("script")
    sub.add_parser("ig-sync")
    a = ap.parse_args()

    if a.cmd == "ig-sync":  # post a Reel for each video the user has made public on YouTube
        from rvp import instagram
        from rvp.notify import notify
        if not instagram.configured():
            sys.exit(print("Instagram not configured") or 0)
        from rvp.youtube import get_service
        yt = get_service()
        for sf in sorted((ROOT / "status").glob("ep*.json")):
            d = json.loads(sf.read_text(encoding="utf-8"))
            if not d.get("done") or not d.get("youtube") or d.get("instagram"):
                continue
            vid = d["youtube"].rsplit("/", 1)[-1]
            it = yt.videos().list(part="status", id=vid).execute().get("items", [])
            if not it or it[0]["status"]["privacyStatus"] != "public":
                continue
            video = ROOT / "output" / sf.stem / "video.mp4"
            if not video.exists() and d.get("run_id"):
                import subprocess
                subprocess.run(["gh", "run", "download", d["run_id"], "-n", d["artifact"], "-D", str(ROOT / "dl")], check=False)
                found = list((ROOT / "dl").rglob(f"{sf.stem}/video.mp4"))
                video = found[0] if found else video
            if not video.exists():
                print(f"{sf.stem}: public, but video file not found; skipping"); continue
            ep = json.loads((ROOT / "scripts" / f"{sf.stem}.json").read_text(encoding="utf-8"))
            from rvp.core import load_config
            cfg = load_config()
            meta = {"title": ep["title"], "description": ep.get("description", ""), "tags": ep.get("tags", []) + cfg["channel"]["default_tags"]}
            try:
                d["instagram"] = instagram.post_reel(video, instagram.caption_for(meta))
                notify(f"Posted on Instagram: {sf.stem}", ep["title"], click=d["instagram"] if d["instagram"].startswith("http") else None, tags="camera")
            except Exception as e:
                d["instagram_error"] = str(e)[:300]
                notify(f"Instagram problem: {sf.stem}", str(e)[:200], priority="high", tags="warning")
            sf.write_text(json.dumps(d, indent=2))
            print(sf.stem, d.get("instagram") or d.get("instagram_error"))
    elif a.cmd == "lint":  # viral-format checker the writer must pass before committing
        from rvp.lint import lint
        probs = lint(a.script)
        print("OK" if not probs else "FIX:\n- " + "\n- ".join(probs))
        sys.exit(1 if probs else 0)
    elif a.cmd == "render":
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
    elif a.cmd == "plan":  # GitHub Actions: which episode is next, and does it need the parallel Blender jobs?
        from rvp.core import uses_blender
        sp = next_episode()
        ep = json.loads(sp.read_text(encoding="utf-8")) if sp else {}
        out = {"script": str(sp.relative_to(ROOT)).replace("\\", "/") if sp else "", "id": ep.get("id", ""),
               "blender": str(bool(sp) and uses_blender(ep)).lower()}
        print(out)
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                f.write("".join(f"{k}={v}\n" for k, v in out.items()))
    elif a.cmd == "cloud-run":  # GitHub Actions: render, check, upload, verify the next unfinished episode
        import datetime
        from rvp.verify import check_video, check_youtube
        from rvp.notify import notify
        for sp in [p for p in [next_episode()] if p]:
            ep = json.loads(sp.read_text(encoding="utf-8"))
            st = ROOT / "status" / f"{ep['id']}.json"
            out = render(sp)
            info = json.loads(st.read_text()) if st.exists() else {}  # keep earlier notes (e.g. blender_failed)
            info.update({"time": datetime.datetime.utcnow().isoformat() + "Z", "title": ep["title"],
                         "renderer": json.loads((out / "metadata.json").read_text()).get("renderer", "ai")})
            info["checks"] = check_video(out / "video.mp4", ROOT / "status" / f"{ep['id']}_frames.jpg")
            rv = json.loads((out / "metadata.json").read_text()).get("review")
            if rv:  # 3D frame-by-frame review: reported, not blocking
                info["checks"]["warnings"] = rv["problems"]
            if info["checks"]["problems"]:
                info["done"] = False
                st.write_text(json.dumps(info, indent=2))
                notify(f"Problem: {ep['id']}", f"{ep['title']}\nQuality check failed: {', '.join(info['checks']['problems'])}",
                       priority="high", tags="warning")
                raise SystemExit(f"Quality check failed: {info['checks']['problems']}")
            if dry_run():
                info["done"] = False
                info["note"] = "dry run: not uploaded"
                print(json.dumps(info, indent=2))
                notify(f"Test render OK: {ep['id']}", f"{ep['title']}\n{info['renderer']} render passed checks (not uploaded).",
                       tags="white_check_mark")
                break
            if ep.get("hold_for_review"):  # re-made video: Dhruv approves before any upload
                info["done"], info["held"] = True, True
                if os.environ.get("GITHUB_RUN_ID"):
                    info["run_id"], info["artifact"] = os.environ["GITHUB_RUN_ID"], f"videos-{os.environ.get('GITHUB_RUN_NUMBER')}"
                st.write_text(json.dumps(info, indent=2))
                notify(f"Ready for review: {ep['id']}", f"{ep['title']} - rendered, NOT uploaded. Waiting for your approval.", tags="eyes")
                break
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
            if os.environ.get("GITHUB_RUN_ID"):  # lets ig-sync fetch this video later
                info["run_id"], info["artifact"] = os.environ["GITHUB_RUN_ID"], f"videos-{os.environ.get('GITHUB_RUN_NUMBER')}"
                st.write_text(json.dumps(info, indent=2))
            if info["done"]:
                vid = info["youtube"].rsplit("/", 1)[-1]
                notify(f"Video ready: {ep['id']}", f"{ep['title']}\nUploaded as private. Tap to review and publish.",
                       click=f"https://studio.youtube.com/video/{vid}/edit", tags="clapper")
            else:
                notify(f"Problem: {ep['id']}", f"{ep['title']}\nUpload/YouTube check failed.", priority="high", tags="warning")
                raise SystemExit("YouTube verification failed")
            break
        else:
            print("Nothing to render")


if __name__ == "__main__":
    main()
