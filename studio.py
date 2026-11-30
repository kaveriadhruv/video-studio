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
    elif a.cmd == "cloud-run":  # GitHub Actions: render the next unrendered episode
        import datetime
        for sp in sorted((ROOT / "scripts").glob("*.json")):
            ep = json.loads(sp.read_text(encoding="utf-8"))
            st = ROOT / "status" / f"{ep['id']}.json"
            if st.exists() or "shots" not in ep:
                continue
            out = render(sp)
            info = {"rendered": datetime.datetime.utcnow().isoformat() + "Z"}
            if (ROOT / "credentials" / "token.json").exists():
                from rvp.youtube import upload
                info["youtube"] = upload(out)
            st.write_text(json.dumps(info, indent=2))
            break
        else:
            print("Nothing to render")


if __name__ == "__main__":
    main()
