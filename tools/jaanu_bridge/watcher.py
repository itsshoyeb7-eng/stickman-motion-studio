#!/usr/bin/env python3
"""Jaanu Bridge watcher (runs on Jaanu's VM against a local clone of the fork).

The tool (Shoyeb's PC) queues jobs as queue/<job_id>.json on GitHub.
Jaanu's agent polls, builds the smooth template version, uploads the mp4
(release asset or file URL), then writes queue/<job_id>.result.json.
This script only lists / claims / completes jobs - the building itself is
done by the Jaanu agent following README.md in this folder.
No secrets here: git push uses the clone's own credentials.
"""
from __future__ import annotations
import argparse, json, shutil, subprocess, sys
from pathlib import Path

def queue_dir(repo: Path) -> Path:
    return repo / "queue"

def load_jobs(repo: Path) -> list[dict]:
    jobs = []
    for f in sorted(queue_dir(repo).glob("*.json")):
        if f.name.endswith(".result.json") or f.name.endswith(".claim.json"):
            continue
        try:
            job = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        job["_file"] = f.name
        job["_has_result"] = (queue_dir(repo) / f"{job.get('job_id','')}.result.json").exists()
        job["_claimed"] = (queue_dir(repo) / f"{job.get('job_id','')}.claim.json").exists()
        jobs.append(job)
    return jobs

def write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

def git_push(repo: Path, message: str) -> None:
    subprocess.run(["git", "-C", str(repo), "add", "queue/"], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-m", message], check=False)
    subprocess.run(["git", "-C", str(repo), "push", "-u", "origin", "HEAD"], check=True)

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".", help="local clone of itsshoyeb7-eng/stickman-motion-studio")
    ap.add_argument("--pull", action="store_true")
    ap.add_argument("--push", action="store_true", help="commit+push queue changes")
    sub = ap.add_subparsers(dest="cmd", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--push", action="store_true")
    sub.add_parser("list", parents=[common])
    c = sub.add_parser("claim", parents=[common]); c.add_argument("job_id")
    d = sub.add_parser("complete", parents=[common]); d.add_argument("job_id")
    d.add_argument("--url", default=""); d.add_argument("--mp4", default="", help="local mp4 to commit into queue/results/ (<90MB)")
    d.add_argument("--duration", type=float, default=0)
    d.add_argument("--voice-status", default=""); d.add_argument("--image-status", default="template_matched")
    f = sub.add_parser("fail", parents=[common]); f.add_argument("job_id"); f.add_argument("--reason", required=True)
    args = ap.parse_args()
    repo = Path(args.repo).resolve()
    if args.pull:
        subprocess.run(["git", "-C", str(repo), "pull", "--ff-only"], check=False)
    q = queue_dir(repo); q.mkdir(exist_ok=True)

    if args.cmd == "list":
        for j in load_jobs(repo):
            state = "done" if j["_has_result"] else ("building" if j["_claimed"] else "queued")
            print(f"{j.get('job_id')}  {state}  {j.get('template_id')}  {j.get('ratio')}  "
                  f"~{j.get('estimated_duration_seconds','?')}s  {str(j.get('script',''))[:60]!r}")
        return 0
    if args.cmd == "claim":
        result = q / f"{args.job_id}.result.json"
        if result.exists():
            print("already has result, skip"); return 0
        write_json(q / f"{args.job_id}.claim.json", {"job_id": args.job_id, "status": "building"})
        write_json(result, {"job_id": args.job_id, "status": "building"})
        print(f"claimed {args.job_id}")
    elif args.cmd == "complete":
        mp4_rel = ""
        if args.mp4:
            src = Path(args.mp4)
            if src.stat().st_size > 90 * 1024 * 1024:
                print("mp4 >90MB: upload as release/link and pass --url instead", file=sys.stderr); return 1
            dest_dir = q / "results"; dest_dir.mkdir(exist_ok=True)
            shutil.copyfile(src, dest_dir / f"{args.job_id}.mp4")
            mp4_rel = f"results/{args.job_id}.mp4"
        write_json(q / f"{args.job_id}.result.json", {
            "job_id": args.job_id, "status": "done", "download_url": args.url, "mp4_path": mp4_rel,
            "duration_seconds": args.duration, "voice_status": args.voice_status,
            "image_status": args.image_status, "warnings": [], "slides": []})
        print(f"completed {args.job_id}")
    elif args.cmd == "fail":
        write_json(q / f"{args.job_id}.result.json",
                   {"job_id": args.job_id, "status": "failed", "reason": args.reason})
        print(f"failed {args.job_id}")
    if args.push:
        git_push(repo, f"bridge: {args.cmd} {getattr(args,'job_id','')}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
