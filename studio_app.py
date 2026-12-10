"""
FastAPI Backend & Job Runner for Stickman Motion Studio.

Run:
    python studio_app.py
Then open:
    http://127.0.0.1:8765
"""

from __future__ import annotations

import json
import threading
import time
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
    generate_slide_audio,
    generate_slide_image,
    generate_storyboard,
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

app = FastAPI(title="Stickman Motion Studio")
app.mount("/previews", StaticFiles(directory=str(PREVIEWS_DIR)), name="previews")
app.mount("/jobs", StaticFiles(directory=str(JOBS_DIR)), name="jobs")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

JOBS: dict[str, dict[str, Any]] = {}


def _load_settings() -> dict[str, Any]:
    default = {
        "provider": "offline",
        "api_key": "",
        "model": "",
        "base_url": "",
        "image_provider": "builtin",
        "image_api_key": "",
        "tts_provider": "edge",
        "voice": "bn-BD-NabanitaNeural",
        "openai_tts_key": "",
    }
    if SETTINGS_FILE.exists():
        try:
            saved = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            return {**default, **saved}
        except Exception:
            pass
    return default


def _save_settings(data: dict[str, Any]) -> dict[str, Any]:
    current = _load_settings()
    current.update(data)
    SETTINGS_FILE.write_text(json.dumps(current, indent=2), encoding="utf-8")
    return current


class CollectRequest(BaseModel):
    repo_url: str = DEFAULT_GITHUB_REPO


class SettingsPayload(BaseModel):
    provider: str = "offline"
    api_key: str = ""
    model: str = ""
    base_url: str = ""
    image_provider: str = "builtin"
    image_api_key: str = ""
    tts_provider: str = "edge"
    voice: str = "bn-BD-NabanitaNeural"
    openai_tts_key: str = ""


class GenerateRequest(BaseModel):
    topic_or_script: str
    template_id: str = "B1"
    ratio: str = "16:9"
    language: str = "auto"
    voice: str = ""
    uploaded_files: list[str] = []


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


@app.get("/api/settings")
def api_get_settings() -> dict[str, Any]:
    s = _load_settings()
    masked = dict(s)
    for k in ("api_key", "image_api_key", "openai_tts_key"):
        val = masked.get(k, "")
        masked[f"{k}_set"] = bool(val)
        masked[k] = val
    return {
        "settings": masked,
        "providers": PROVIDER_DEFAULTS,
        "voices": EDGE_VOICES,
        "ratios": list(RATIO_DIMENSIONS.keys()),
    }


@app.post("/api/settings")
def api_save_settings(payload: SettingsPayload) -> dict[str, Any]:
    saved = _save_settings(payload.model_dump())
    return {"ok": True, "settings": saved}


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

        timeline_cursor = 0.0
        all_captions: list[dict[str, Any]] = []
        enriched_slides: list[dict[str, Any]] = []

        for idx, slide in enumerate(slides):
            pct = 20 + int(42 * (idx / max(1, len(slides))))
            update(pct, f"Preparing slide {idx + 1}/{len(slides)}: visual + voiceover...")

            up_path = uploaded_paths[idx % len(uploaded_paths)] if uploaded_paths else None
            img_path = generate_slide_image(
                slide=slide,
                template=template,
                ratio=req.ratio,
                out_path=job_dir / f"slide_{slide['id']}_img",
                image_provider=img_provider,
                api_key=img_key,
                uploaded_path=up_path,
            )

            audio_path = job_dir / f"slide_{slide['id']}.mp3"
            voice_dur = generate_slide_audio(
                text=slide["narration"],
                voice=chosen_voice,
                out_mp3=audio_path,
                tts_provider=tts_provider,
                openai_key=settings.get("openai_tts_key", ""),
            )
            slide_dur = round(max(2.6, voice_dur + 0.45), 3)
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

        render_info = render_motion_video(project, job_dir, progress_cb=update)

        job["status"] = "done"
        job["progress"] = 100
        job["message"] = "Video ready!"
        job["result"] = {
            "job_id": job_id,
            "template_id": template["id"],
            "template_name": template["name"],
            "ratio": req.ratio,
            "ai_used": ai_used,
            "video_url": f"/jobs/{job_id}/film.mp4",
            "poster_url": f"/jobs/{job_id}/poster.png",
            "srt_url": f"/jobs/{job_id}/film.srt",
            "duration": render_info["duration"],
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
    t = threading.Thread(target=_run_generation_job, args=(job_id, req, settings), daemon=True)
    t.start()
    return {"job_id": job_id}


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
