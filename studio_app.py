"""
FastAPI Backend & Job Runner for Stickman Motion Studio.

Run:
    python studio_app.py
Then open:
    http://127.0.0.1:8765
"""

from __future__ import annotations

import base64
import json
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ai_director import (
    EDGE_VOICES,
    PROVIDER_DEFAULTS,
    generate_slide_audio_with_status,
    generate_slide_image_with_status,
    estimate_duration_seconds,
    generate_storyboard,
    get_media_duration,
    split_semantic_captions,
    test_ai_connection,
)
from github_collector import (
    DEFAULT_GITHUB_REPO,
    PREVIEWS_DIR,
    collect_from_github,
    get_template_by_id,
    load_templates,
)
from motion_renderer import RATIO_DIMENSIONS, render_motion_video
from video_ai import NO_KEY_WARNING, assemble_animated_video, download_clip, scene_image_url

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "studio_data"
SETTINGS_FILE = DATA_DIR / "settings.json"
JOBS_DIR = DATA_DIR / "jobs"
UPLOADS_DIR = DATA_DIR / "uploads"
STATIC_DIR = BASE_DIR / "static"

DATA_DIR.mkdir(parents=True, exist_ok=True)
JOBS_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
STATIC_DIR.mkdir(parents=True, exist_ok=True)
PREVIEWS_DIR.mkdir(parents=True, exist_ok=True)
(BASE_DIR / "queue" / "results").mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Stickman Motion Studio")
app.mount("/previews", StaticFiles(directory=str(PREVIEWS_DIR)), name="previews")
app.mount("/jobs", StaticFiles(directory=str(JOBS_DIR)), name="jobs")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
app.mount("/queue-files", StaticFiles(directory=str(BASE_DIR / "queue")), name="queue-files")

JOBS: dict[str, dict[str, Any]] = {}


def _load_settings() -> dict[str, Any]:
    # DEFAULT Generate mode = "Original Look - Jaanu Bridge" (bridge_enabled
    # True): Shoyeb gives script, clicks Generate, Jaanu builds the original
    # template look. The local free/offline pipeline is only the explicit
    # "Draft/Quick" mode (tool nije quick banabe, original look NA).
    default = {
        "provider": "pollinations_free",
        "api_key": "",
        "model": "",
        "base_url": "",
        "image_provider": "pollinations",
        "image_api_key": "",
        "tts_provider": "edge",
        "voice": "bn-BD-NabanitaNeural",
        "openai_tts_key": "",
        # Jaanu Bridge: click Generate -> job queued on GitHub -> Jaanu builds
        # the smooth version -> mp4 download link returns here.
        "bridge_enabled": True,
        "bridge_repo": "itsshoyeb7-eng/stickman-motion-studio",
        "bridge_token": "",
        # Pollinations video AI key (free: enter.pollinations.ai) - A1-A9
        # real animation inside the tool. Stored only in gitignored settings.
        "pollinations_api_key": "",
        "settings_version": 3,
    }
    if SETTINGS_FILE.exists():
        try:
            saved = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            merged = {**default, **saved}
            # Migrate old offline/builtin defaults to free-API click-to-generate,
            # but never wipe or override a user's own keys/choices.
            if int(saved.get("settings_version") or 0) < 2:
                if saved.get("provider", "offline") == "offline" and not saved.get("api_key"):
                    merged["provider"] = "pollinations_free"
                if saved.get("image_provider", "builtin") == "builtin" and not saved.get("image_api_key"):
                    merged["image_provider"] = "pollinations"
                if saved.get("provider") == "muse":  # removed fake provider
                    merged["provider"] = "pollinations_free"
                merged["settings_version"] = 2
            if int(merged.get("settings_version") or 0) < 3:
                # v3 migration (one time): Original Look / Jaanu Bridge becomes
                # the DEFAULT Generate mode for existing users too. Keys and
                # every other choice are preserved untouched. After this, if
                # the user explicitly picks Draft/Quick, that choice sticks
                # (settings_version stays 3, migration never re-runs).
                merged["bridge_enabled"] = True
                merged["settings_version"] = 3
            return merged
        except Exception:
            pass
    return default


def _save_settings(data: dict[str, Any]) -> dict[str, Any]:
    current = _load_settings()
    for secret in ("bridge_token", "pollinations_api_key"):
        if not data.get(secret):
            data.pop(secret, None)  # empty field = keep saved secret
    current.update(data)
    SETTINGS_FILE.write_text(json.dumps(current, indent=2), encoding="utf-8")
    return current


class CollectRequest(BaseModel):
    repo_url: str = DEFAULT_GITHUB_REPO


class SettingsPayload(BaseModel):
    provider: str = "pollinations_free"
    api_key: str = ""
    model: str = ""
    base_url: str = ""
    image_provider: str = "pollinations"
    image_api_key: str = ""
    tts_provider: str = "edge"
    voice: str = "bn-BD-NabanitaNeural"
    openai_tts_key: str = ""
    bridge_enabled: bool = True  # Original Look (Jaanu Bridge) is the default
    bridge_repo: str = "itsshoyeb7-eng/stickman-motion-studio"
    bridge_token: str = ""
    pollinations_api_key: str = ""


class GenerateRequest(BaseModel):
    topic_or_script: str
    template_id: str = "B1"
    ratio: str = "16:9"
    language: str = "auto"
    voice: str = ""
    uploaded_files: list[str] = []
    voice_file: str = ""  # uploaded narration file (supplied voice), optional
    engine_mode: str = ""  # "" = settings default, "local", or "bridge" (Jaanu)


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    html_file = STATIC_DIR / "index.html"
    return HTMLResponse(html_file.read_text(encoding="utf-8"))


@app.get("/api/templates")
def api_get_templates() -> dict[str, Any]:
    return load_templates()


@app.post("/api/templates/collect")
def api_collect_templates(req: CollectRequest) -> dict[str, Any]:
    try:
        return collect_from_github(req.repo_url, download_assets=True)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _masked_settings(s: dict[str, Any]) -> dict[str, Any]:
    masked = dict(s)
    for k in ("api_key", "image_api_key", "openai_tts_key", "bridge_token",
              "pollinations_api_key"):
        val = masked.get(k, "")
        masked[f"{k}_set"] = bool(val)
        if k in ("bridge_token", "pollinations_api_key"):
            masked[k] = ""  # never echo secrets back
    return masked


@app.get("/api/settings")
def api_get_settings() -> dict[str, Any]:
    masked = _masked_settings(_load_settings())
    return {
        "settings": masked,
        "providers": PROVIDER_DEFAULTS,
        "voices": EDGE_VOICES,
        "ratios": list(RATIO_DIMENSIONS.keys()),
        "ratio_dimensions": {k: list(v) for k, v in RATIO_DIMENSIONS.items()},  # Full HD defaults
    }


@app.post("/api/settings")
def api_save_settings(payload: SettingsPayload) -> dict[str, Any]:
    saved = _save_settings(payload.model_dump())
    return {"ok": True, "settings": _masked_settings(saved)}


@app.post("/api/settings/test")
def api_test_settings(payload: SettingsPayload) -> dict[str, Any]:
    return test_ai_connection(
        provider=payload.provider,
        api_key=payload.api_key,
        model=payload.model,
        base_url=payload.base_url,
    )


@app.post("/api/upload-photos")
async def api_upload_photos(files: list[UploadFile] = File(...)) -> dict[str, Any]:
    saved_names: list[str] = []
    for f in files:
        ext = Path(f.filename or "photo.png").suffix or ".png"
        fname = f"{uuid.uuid4().hex[:12]}{ext}"
        dest = UPLOADS_DIR / fname
        dest.write_bytes(await f.read())
        saved_names.append(fname)
    return {"files": saved_names}


@app.post("/api/upload-voice")
async def api_upload_voice(file: UploadFile = File(...)) -> dict[str, Any]:
    ext = Path(file.filename or "voice.mp3").suffix or ".mp3"
    fname = f"voice_{uuid.uuid4().hex[:12]}{ext}"
    dest = UPLOADS_DIR / fname
    dest.write_bytes(await file.read())
    try:
        dur = get_media_duration(dest)
    except Exception:
        dur = 0
    return {"file": fname, "duration": dur}


def _run_generation_job(job_id: str, req: GenerateRequest, settings: dict[str, Any]) -> None:
    job = JOBS[job_id]
    job_dir = JOBS_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    def update(pct: int, msg: str) -> None:
        job["progress"] = pct
        job["message"] = msg

    try:
        template = get_template_by_id(req.template_id)
        update(10, f"AI Director analyzing script for {template['id']} ({req.ratio})...")

        uploaded_paths = [UPLOADS_DIR / name for name in req.uploaded_files if (UPLOADS_DIR / name).exists()]
        slides, ai_used = generate_storyboard(
            topic_or_script=req.topic_or_script,
            template=template,
            ratio=req.ratio,
            language=req.language,
            provider=settings.get("provider", "offline"),
            api_key=settings.get("api_key", ""),
            model=settings.get("model", ""),
            base_url=settings.get("base_url", ""),
            has_uploaded_photos=bool(uploaded_paths),
        )

        # Resolve image provider key (reuse main LLM key if matching provider)
        img_provider = settings.get("image_provider", "builtin")
        img_key = settings.get("image_api_key", "").strip()
        if not img_key and settings.get("provider") == img_provider:
            img_key = settings.get("api_key", "").strip()

        chosen_voice = req.voice or settings.get("voice", "bn-BD-NabanitaNeural")
        tts_provider = "none" if chosen_voice == "none" else settings.get("tts_provider", "edge")

        is_a_template = template["id"].upper().startswith("A")
        video_key = (settings.get("pollinations_api_key") or "").strip()
        animated = is_a_template and bool(video_key)
        warnings: list[str] = []
        if animated:
            warnings.append(
                "Animated AI video mode: prottek scene Pollinations video AI "
                "diye tool-er bhetorei animate hoyeche (wan-2.2-fast, 480p "
                "clip Full HD-te upscale).")
        else:
            warnings.append(
                "DRAFT / QUICK mode: tool nije quick baniyeche - eta original template look NA. "
                "Original look chaile 'Original Look - Jaanu banabe' mode-e Generate koro.")
            if is_a_template:
                warnings.append(NO_KEY_WARNING)
        image_statuses: list[str] = []
        voice_status = "no_voice_selected"
        supplied_voice = UPLOADS_DIR / req.voice_file if req.voice_file else None
        supplied_dur = 0.0
        if supplied_voice and supplied_voice.exists():
            try:
                supplied_dur = get_media_duration(supplied_voice)
                voice_status = "supplied_voice_file"
            except Exception as exc:
                warnings.append(f"Supplied voice file unreadable: {exc}")
                supplied_voice = None
        timeline_cursor = 0.0
        all_captions: list[dict[str, Any]] = []
        enriched_slides: list[dict[str, Any]] = []

        for idx, slide in enumerate(slides):
            pct = 20 + int(42 * (idx / max(1, len(slides))))
            update(pct, f"Preparing slide {idx + 1}/{len(slides)}: visual + voiceover...")

            up_path = uploaded_paths[idx % len(uploaded_paths)] if uploaded_paths else None
            img_path, img_status = generate_slide_image_with_status(
                slide=slide,
                template=template,
                ratio=req.ratio,
                out_path=job_dir / f"slide_{slide['id']}_img",
                image_provider=img_provider,
                api_key=img_key,
                uploaded_path=up_path,
            )

            image_statuses.append(img_status)
            audio_path = job_dir / f"slide_{slide['id']}.mp3"
            if supplied_voice and supplied_dur > 0:
                # scale slide timings to the supplied narration by text length
                total_chars = max(1, sum(len(x["narration"]) for x in slides))
                voice_dur = supplied_dur * len(slide["narration"]) / total_chars
                if idx == 0:
                    audio_path = supplied_voice
            else:
                voice_dur, v_status = generate_slide_audio_with_status(
                    text=slide["narration"],
                    voice=chosen_voice,
                    out_mp3=audio_path,
                    tts_provider=tts_provider,
                    openai_key=settings.get("openai_tts_key", ""),
                )
                voice_status = v_status
            slide_dur = round(max(2.6, voice_dur + (0.15 if supplied_voice else 0.45)), 3)
            start_t = round(timeline_cursor, 3)
            end_t = round(start_t + slide_dur, 3)

            cues = split_semantic_captions(slide["narration"], start_t + 0.12, max(1.8, voice_dur))
            all_captions.extend(cues)

            enriched_slides.append({
                **slide,
                "start": start_t,
                "end": end_t,
                "duration": slide_dur,
                "image_path": str(img_path),
                "audio_path": str(audio_path) if audio_path.exists() else "",
            })
            timeline_cursor = end_t

        project = {
            "job_id": job_id,
            "template_id": template["id"],
            "template_name": template["name"],
            "ratio": req.ratio,
            "fps": 30,
            "duration": round(timeline_cursor, 3),
            "motion": template["motion"],
            "slides": enriched_slides,
            "captions": all_captions,
        }
        (job_dir / "project.json").write_text(json.dumps(project, indent=2, ensure_ascii=False), encoding="utf-8")

        if animated:
            # A1-A9 with Video AI key: real animation inside the tool.
            # Scene image (public Pollinations URL, same prompt+seed as the
            # local scene image) is the start frame; uploaded photos have no
            # public URL, so those scenes use text-to-video style prompt.
            width, height = RATIO_DIMENSIONS.get(req.ratio, (1920, 1080))
            clip_paths: list[Path] = []
            for idx, slide in enumerate(enriched_slides):
                update(66 + int(24 * idx / max(1, len(enriched_slides))),
                       f"Scene {idx + 1}/{len(enriched_slides)} animate hocche (Video AI)...")
                img_url = ""
                if not uploaded_paths:
                    img_url = scene_image_url(
                        (slide.get("image_prompt") or "")[:420],
                        width, height, int(slide.get("id", idx + 1)) * 97)
                clip_paths.append(download_clip(
                    slide, template, video_key,
                    job_dir / f"clip_{slide['id']}.mp4",
                    aspect_ratio=req.ratio, image_url=img_url))
            render_info = assemble_animated_video(
                project, clip_paths, job_dir, width, height, progress_cb=update)
        else:
            render_info = render_motion_video(project, job_dir, progress_cb=update)

        if voice_status.startswith("voice_failed"):
            warnings.append("Voiceover FAILED - video has no narration. " + voice_status)
        if any(st.startswith("builtin_fallback") for st in image_statuses):
            warnings.append("Free/provider image failed on some slides - builtin template art used. " + "; ".join(sorted(set(image_statuses))))
        if "fallback" in ai_used or "offline" in ai_used:
            warnings.append(f"Storyboard served by: {ai_used}")
        job["status"] = "done"
        job["progress"] = 100
        job["message"] = "Video ready!"
        job["result"] = {
            "job_id": job_id,
            "template_id": template["id"],
            "template_name": template["name"],
            "ratio": req.ratio,
            "ai_used": ai_used,
            "mode": "animated_ai_video" if animated else "draft_quick",
            "voice_status": voice_status,
            "image_status": "; ".join(sorted(set(image_statuses))) or "none",
            "warnings": warnings,
            "video_url": f"/jobs/{job_id}/film.mp4",
            "poster_url": f"/jobs/{job_id}/poster.png",
            "srt_url": f"/jobs/{job_id}/film.srt",
            "duration": render_info["duration"],
            "estimated_duration_seconds": estimate_duration_seconds(req.topic_or_script, req.language),
            "width": render_info["width"],
            "height": render_info["height"],
            "slides": [
                {
                    "id": s["id"],
                    "title": s["title"],
                    "subtitle": s["subtitle"],
                    "narration": s["narration"],
                    "scene_mode": s.get("scene_mode", "character_cards"),
                    "cards": s.get("cards", []),
                    "motion": s["motion"],
                    "duration": s["duration"],
                }
                for s in enriched_slides
            ],
        }
    except Exception as exc:
        job["status"] = "error"
        job["message"] = f"Error: {exc}"



# ---------------- Jaanu Bridge (git queue, no token) ----------------
# Tool folder is a git clone of the fork. Generate writes queue/<id>.json and
# git push-es with the PC's existing git login; Jaanu's watcher pulls, builds,
# pushes queue/<id>.result.json + queue/results/<id>.mp4; tool pulls and plays.
# No token/secret anywhere: settings.json is gitignored and never committed.
import subprocess as _sp

def _git(args: list[str], cwd: Path = BASE_DIR, timeout: int = 120) -> tuple[int, str]:
    try:
        r = _sp.run(["git", *args], cwd=str(cwd), capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).strip()
    except Exception as exc:
        return 1, str(exc)

def bridge_submit_job(job_payload: dict[str, Any], repo_dir: Path = BASE_DIR) -> None:
    qdir = repo_dir / "queue"
    qdir.mkdir(exist_ok=True)
    f = qdir / f"{job_payload['job_id']}.json"
    f.write_text(json.dumps(job_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    code, out = _git(["add", f"queue/{job_payload['job_id']}.json"], repo_dir)
    if code != 0:
        raise RuntimeError(f"git add failed: {out[:200]}")
    code, out = _git(["commit", "-m", f"bridge: queue job {job_payload['job_id']}"], repo_dir)
    if code != 0 and "nothing to commit" not in out:
        raise RuntimeError(f"git commit failed: {out[:200]}")
    code, out = _git(["push", "-u", "origin", "HEAD"], repo_dir)
    if code != 0:
        # race: someone pushed meanwhile -> fetch+rebase, retry once
        _git(["fetch"], repo_dir)
        rc, _ = _git(["rebase", "@{u}"], repo_dir)
        if rc != 0:
            _git(["rebase", "--abort"], repo_dir)
        code, out = _git(["push", "-u", "origin", "HEAD"], repo_dir)
    if code != 0:
        raise RuntimeError(
            "GitHub-e push hoyni. Prothombar hole ekbar git login lagte pare: "
            "tool folder-e terminal khule `git push` diye login kore nao, tarpor abar Generate chap dao. "
            f"({out[:220]})")

def bridge_poll_result(job_id: str, repo_dir: Path = BASE_DIR) -> dict[str, Any] | None:
    code, _out = _git(["pull", "--ff-only"], repo_dir)
    if code != 0:
        _git(["fetch"], repo_dir)
        rc, _ = _git(["rebase", "@{u}"], repo_dir)
        if rc != 0:
            _git(["rebase", "--abort"], repo_dir)
    f = repo_dir / "queue" / f"{job_id}.result.json"
    if not f.exists():
        return None
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        return None

def _run_bridge_job(job_id: str, req: GenerateRequest, settings: dict[str, Any]) -> None:
    job = JOBS[job_id]
    est = estimate_duration_seconds(req.topic_or_script, req.language)
    payload = {
        "job_id": job_id, "status": "queued",
        "mode": "original_look_jaanu_bridge",
        "build_spec": "tools/jaanu_bridge/BUILD-SPEC.md",
        "preview_reference": f"style-previews/{req.template_id.lower()}.jpg",
        "voice_file": req.voice_file or "",
        "uploaded_files": req.uploaded_files or [],
        "script": req.topic_or_script, "template_id": req.template_id,
        "ratio": req.ratio, "language": req.language,
        "voice": req.voice or settings.get("voice", ""),
        "estimated_duration_seconds": est,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    try:
        job["progress"] = 10
        job["message"] = f"Original Look: Jaanu-r kache pathano hocche (~{round(est)}s video)..."
        bridge_submit_job(payload)
        job["progress"] = 20
        job["message"] = "Queue-te geche - Jaanu original look-e banacche..."
        deadline = time.time() + 6 * 3600
        while time.time() < deadline:
            time.sleep(20)
            result = bridge_poll_result(job_id)
            if not result:
                continue
            st = result.get("status")
            if st == "building":
                job["progress"] = 50
                job["message"] = "Jaanu banacche (original look)..."
            elif st == "done":
                mp4_rel = result.get("mp4_path", "")
                video_url = result.get("download_url") or (f"/queue-files/{mp4_rel}" if mp4_rel else "")
                job["status"] = "done"; job["progress"] = 100
                job["message"] = "Video ready - Original Look (Jaanu baniyeche)!"
                job["result"] = {
                    "job_id": job_id, "template_id": req.template_id,
                    "ratio": req.ratio, "ai_used": "jaanu_bridge",
                    "mode": "original_look_jaanu_bridge",
                    "voice_status": result.get("voice_status", ""),
                    "image_status": result.get("image_status", "template_matched"),
                    "warnings": result.get("warnings", []),
                    "video_url": video_url,
                    "poster_url": result.get("poster_url", ""),
                    "srt_url": result.get("srt_url", ""),
                    "duration": result.get("duration_seconds", est),
                    "estimated_duration_seconds": est,
                    "slides": result.get("slides", []),
                }
                return
            elif st == "failed":
                job["status"] = "error"
                job["message"] = f"Jaanu build failed: {result.get('reason', 'unknown')}"
                return
        job["status"] = "error"
        job["message"] = "Bridge timeout: Jaanu has not finished yet - job stays queued on GitHub."
    except Exception as exc:
        job["status"] = "error"
        job["message"] = f"Bridge error: {exc}"

@app.post("/api/generate")
def api_generate(req: GenerateRequest) -> dict[str, Any]:
    if req.ratio not in RATIO_DIMENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported ratio: {req.ratio}")
    if not req.topic_or_script.strip():
        raise HTTPException(status_code=400, detail="Topic or script cannot be empty.")

    job_id = f"{time.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    JOBS[job_id] = {
        "job_id": job_id,
        "status": "running",
        "progress": 5,
        "message": "Starting pipeline...",
        "result": None,
    }
    settings = _load_settings()
    # Routing: explicit engine_mode wins; "" follows settings, whose default
    # (fresh install AND v3-migrated) is bridge ON = Original Look.
    # Only an explicit Draft/Quick pick ("local") runs the local pipeline.
    use_bridge = req.engine_mode == "bridge" or (req.engine_mode == "" and settings.get("bridge_enabled", True))
    # A1-A9 + Video AI key = real animation inside the tool itself,
    # whichever mode radio is picked. No key = never claim animated.
    animated = (req.template_id.upper().startswith("A")
                and bool((settings.get("pollinations_api_key") or "").strip()))
    if animated:
        use_bridge = False
    mode = ("animated_ai_video" if animated
            else "original_look_jaanu_bridge" if use_bridge else "draft_quick")
    JOBS[job_id]["mode"] = mode
    if req.template_id.upper().startswith("A") and not animated:
        JOBS[job_id]["warnings"] = [NO_KEY_WARNING]
    JOBS[job_id]["message"] = (
        "Animated: tool-er bhetorei Video AI diye scene animate hocche..." if animated
        else "Original Look: Jaanu banabe..." if use_bridge
        else "Draft/Quick: tool nije quick banacche (original look na)...")
    target = _run_bridge_job if use_bridge else _run_generation_job
    t = threading.Thread(target=target, args=(job_id, req, settings), daemon=True)
    t.start()
    return {"job_id": job_id, "mode": mode}


@app.post("/api/estimate-duration")
def api_estimate_duration(req: GenerateRequest) -> dict[str, Any]:
    est = estimate_duration_seconds(req.topic_or_script, req.language)
    return {"estimated_duration_seconds": est,
            "label": f"~{int(est // 60)}:{int(est % 60):02d} min" if est >= 60 else f"~{round(est)} sec"}


@app.get("/api/jobs/{job_id}")
def api_job_status(job_id: str) -> dict[str, Any]:
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


if __name__ == "__main__":
    # Ensure templates are preloaded on startup
    load_templates()
    print("Stickman Motion Studio running at http://127.0.0.1:8765")
    uvicorn.run(app, host="127.0.0.1", port=8765, log_level="info")
