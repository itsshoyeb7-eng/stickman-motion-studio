"""
30fps Motion Slide Video Renderer for Stickman Motion Studio.

Renders slide_stage.html deterministically frame-by-frame in Playwright (Edge/Chromium),
pipes frames straight to FFmpeg, synthesizes action SFX, mixes narration audio, and
exports MP4 + SRT captions.
"""

from __future__ import annotations

import base64
import json
import math
import mimetypes
import struct
import subprocess
import time
import wave
from pathlib import Path
from typing import Any, Callable

from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
STAGE_TEMPLATE = BASE_DIR / "slide_stage.html"
FONTS_DIR = BASE_DIR / "studio_data" / "fonts"

# Full HD by default (Shoyeb rule): 1920x1080 / 1080x1920, other ratios at
# a 1080px short side. The stage scales its authored design space up to
# these dimensions, so composition is unchanged, just crisper.
RATIO_DIMENSIONS: dict[str, tuple[int, int]] = {
    "16:9": (1920, 1080),
    "9:16": (1080, 1920),
    "1:1": (1080, 1080),
    "4:5": (1080, 1350),
}


def _file_to_data_uri(path: Path) -> str:
    mime, _ = mimetypes.guess_type(str(path))
    if not mime:
        mime = "image/svg+xml" if path.suffix.lower() == ".svg" else "image/png"
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _build_font_faces_css() -> str:
    font_map = [
        ("Caveat", FONTS_DIR / "Caveat.ttf"),
        ("Nunito", FONTS_DIR / "Nunito.ttf"),
        ("ArchivoBlack", FONTS_DIR / "ArchivoBlack.ttf"),
        ("Anton", FONTS_DIR / "Anton.ttf"),
        ("NotoSans", FONTS_DIR / "NotoSans.ttf"),
        ("Kalpurush", BASE_DIR / "kalpurush.ttf"),
    ]
    blocks: list[str] = []
    for family, fpath in font_map:
        if fpath.exists() and fpath.stat().st_size > 1000:
            uri = f"file:///{fpath.resolve().as_posix()}"
            blocks.append(
                f"@font-face {{ font-family: '{family}'; src: url('{uri}') format('truetype'); font-display: block; }}"
            )
    return "\n  ".join(blocks)


def synthesize_sfx_wav(sfx_events: list[dict[str, Any]], duration: float, out_wav: Path) -> Path:
    """
    Procedural Foley SFX synthesizer (whoosh, paper, tap, chime, pop, jingle)
    modeled on kaomei/stickman-video-director's autopilot-render.mjs.
    """
    rate = 44100
    total_samples = max(1, int(math.ceil(duration * rate)))
    buf = [0.0] * total_samples
    seed = 8731

    def next_noise() -> float:
        nonlocal seed
        seed = (seed * 1664525 + 1013904223) & 0xFFFFFFFF
        return (seed / 4294967296.0) * 2.0 - 1.0

    for ev in sfx_events:
        kind = ev.get("kind", "pop")
        t0 = float(ev.get("time", 0.0))
        gain = float(ev.get("gain", 0.10))
        length = 0.52 if kind == "jingle" else (0.55 if kind == "chime" else (0.24 if kind == "paper" else 0.14))
        start_idx = max(0, int(t0 * rate))
        end_idx = min(total_samples, start_idx + int(length * rate))

        for idx in range(start_idx, end_idx):
            dt = (idx - start_idx) / rate
            env = math.exp(-dt * (8.0 if kind == "chime" else 22.0))
            if kind == "paper":
                # multi-pole smoothed noise: no hissy raw white noise
                lp = getattr(synthesize_sfx_wav, "_lp", 0.0)
                for _ in range(4):
                    lp += 0.18 * (next_noise() - lp)
                synthesize_sfx_wav._lp = lp
                val = lp * 1.6
            elif kind == "tap":
                lp = getattr(synthesize_sfx_wav, "_lp", 0.0)
                for _ in range(4):
                    lp += 0.25 * (next_noise() - lp)
                synthesize_sfx_wav._lp = lp
                val = lp * 1.2 + math.sin(dt * 2 * math.pi * 170.0) * 0.45
            elif kind == "chime":
                val = math.sin(2 * math.pi * 880.0 * dt) * 0.65 + math.sin(2 * math.pi * 1320.0 * dt) * 0.25
            elif kind == "jingle":
                val = 0.0
                for delay, freq in ((0.0, 2460.0), (0.085, 3110.0), (0.21, 2080.0)):
                    q = dt - delay
                    if q >= 0:
                        val += (
                            math.sin(2 * math.pi * freq * q) * 0.55
                            + math.sin(2 * math.pi * freq * 1.73 * q) * 0.25
                        ) * math.exp(-q * 18.0)
                env = 1.0
            else:  # pop / whoosh
                freq = max(120.0, 520.0 - 950.0 * dt)
                val = math.sin(2 * math.pi * freq * dt)
            buf[idx] += val * env * gain

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        pcm = bytearray(total_samples * 2)
        for i, s in enumerate(buf):
            clamped = max(-1.0, min(1.0, s))
            struct.pack_into("<h", pcm, i * 2, int(clamped * 32767))
        wf.writeframes(bytes(pcm))
    return out_wav


def _format_srt_time(seconds: float) -> str:
    ms = max(0, int(round(seconds * 1000)))
    hh = ms // 3600000
    mm = (ms // 60000) % 60
    ss = (ms // 1000) % 60
    rem = ms % 1000
    return f"{hh:02d}:{mm:02d}:{ss:02d},{rem:03d}"


def write_srt(captions: list[dict[str, Any]], srt_path: Path) -> None:
    lines: list[str] = []
    for idx, cue in enumerate(captions, start=1):
        lines.append(f"{idx}")
        lines.append(f"{_format_srt_time(cue['start'])} --> {_format_srt_time(cue['end'])}")
        lines.append(cue["text"])
        lines.append("")
    srt_path.write_text("\n".join(lines), encoding="utf-8")


def render_motion_video(
    project: dict[str, Any],
    output_dir: Path,
    progress_cb: Callable[[int, str], None] | None = None,
) -> dict[str, Any]:
    """
    Render complete animated MP4 video + SRT captions + poster thumbnail.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    ratio = project.get("ratio", "16:9")
    width, height = RATIO_DIMENSIONS.get(ratio, (1920, 1080))
    fps = int(project.get("fps", 30))
    total_duration = float(project["duration"])
    total_frames = max(1, int(math.ceil(total_duration * fps)))

    # Prepare stage HTML with embedded data URIs for images
    slides_for_stage = []
    for s in project["slides"]:
        img_path = Path(s["image_path"])
        slides_for_stage.append({
            "id": s["id"],
            "title": s["title"],
            "subtitle": s.get("subtitle", ""),
            "start": s["start"],
            "end": s["end"],
            "motion": s.get("motion", "ken_burns_in"),
            "scene_mode": s.get("scene_mode", "character_cards"),
            "cards": s.get("cards", []),
            "stickman_pose": s.get("stickman_pose", "explaining"),
            "image_data_uri": _file_to_data_uri(img_path),
        })

    stage_config = {
        "template_id": project["template_id"],
        "ratio": ratio,
        "width": width,
        "height": height,
        "fps": fps,
        "duration": total_duration,
        "motion": project["motion"],
        "slides": slides_for_stage,
        "captions": project["captions"],
    }

    html_src = STAGE_TEMPLATE.read_text(encoding="utf-8")
    html_src = html_src.replace("__FONT_FACES__", _build_font_faces_css())
    html_src = html_src.replace("__PROJECT_JSON__", json.dumps(stage_config, ensure_ascii=False))
    stage_html_path = output_dir / "stage.html"
    stage_html_path.write_text(html_src, encoding="utf-8")

    # 1. Build combined audio track (voiceover segments + SFX)
    if progress_cb:
        progress_cb(65, "Synthesizing voiceover & SFX audio...")

    sfx_wav = output_dir / "sfx.wav"
    sfx_events = [
        {"time": s["start"], "kind": s.get("sfx", "pop"), "gain": 0.10}
        for s in project["slides"]
    ]
    synthesize_sfx_wav(sfx_events, total_duration, sfx_wav)

    mixed_audio = output_dir / "mixed_audio.m4a"
    audio_segments = [s for s in project["slides"] if s.get("audio_path") and Path(s["audio_path"]).exists()]

    if audio_segments:
        ff_args = ["ffmpeg", "-y", "-v", "error", "-i", str(sfx_wav)]
        filter_parts: list[str] = ["[0:a]volume=0.5[sfx]"]
        mix_inputs = ["[sfx]"]
        for i, seg in enumerate(audio_segments, start=1):
            ff_args.extend(["-i", str(seg["audio_path"])])
            delay_ms = int(round((seg["start"] + 0.12) * 1000))
            filter_parts.append(f"[{i}:a]adelay={delay_ms}|{delay_ms}[v{i}]")
            mix_inputs.append(f"[v{i}]")
        filter_parts.append(
            f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:normalize=0:duration=longest,loudnorm=I=-16:TP=-1.5:LRA=11,alimiter=limit=0.97[aout]"
        )
        ff_args.extend([
            "-filter_complex",
            ";".join(filter_parts),
            "-map",
            "[aout]",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-t",
            f"{total_duration:.3f}",
            str(mixed_audio),
        ])
        subprocess.run(ff_args, check=True)
    else:
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-i",
                str(sfx_wav),
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-t",
                f"{total_duration:.3f}",
                str(mixed_audio),
            ],
            check=True,
        )

    # 2. Render video frames via Playwright -> FFmpeg pipe
    silent_mp4 = output_dir / "silent_video.mp4"
    final_mp4 = output_dir / "film.mp4"
    poster_png = output_dir / "poster.png"
    srt_path = output_dir / "film.srt"

    if progress_cb:
        progress_cb(72, f"Rendering {total_frames} animation frames ({width}x{height} @ {fps}fps)...")

    ffmpeg_cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-f",
        "image2pipe",
        "-vcodec",
        "mjpeg",
        "-framerate",
        str(fps),
        "-i",
        "pipe:0",
        # JPEG frames are full-range; convert to limited range so the
        # output is true yuv420p (not yuvj420p) for phone/player compat.
        "-vf",
        "scale=in_range=pc:out_range=tv",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        str(silent_mp4),
    ]

    with sync_playwright() as p:
        # Edge is only present on some machines; fall back to Playwright's
        # bundled Chromium so rendering works on Linux/macOS too.
        try:
            browser = p.chromium.launch(channel="msedge")
        except Exception:
            browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
        page.goto(f"file:///{stage_html_path.resolve().as_posix()}")
        page.wait_for_function("() => window.__assetsReady === true", timeout=15000)

        # Save poster thumbnail at ~0.8s
        page.evaluate("window.renderFrame(0.8)")
        page.screenshot(path=str(poster_png))

        proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        assert proc.stdin is not None
        try:
            last_report = time.monotonic()
            for frame_idx in range(total_frames):
                t = frame_idx / fps
                page.evaluate(f"window.renderFrame({t:.5f})")
                jpg_bytes = page.screenshot(type="jpeg", quality=92)
                proc.stdin.write(jpg_bytes)

                if progress_cb and (time.monotonic() - last_report > 0.6 or frame_idx == total_frames - 1):
                    pct = 72 + int(22 * ((frame_idx + 1) / total_frames))
                    progress_cb(pct, f"Rendering frame {frame_idx + 1}/{total_frames}...")
                    last_report = time.monotonic()

            proc.stdin.close()
            stderr_bytes = proc.stderr.read() if proc.stderr else b""
            ret = proc.wait()
            if ret != 0:
                raise RuntimeError(f"FFmpeg video encode failed: {stderr_bytes.decode('utf-8', errors='replace')}")
        except Exception:
            proc.kill()
            raise
        finally:
            browser.close()

    # 3. Mux video + mixed audio
    if progress_cb:
        progress_cb(96, "Muxing final video & SRT captions...")

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(silent_mp4),
            "-i",
            str(mixed_audio),
            "-map",
            "0:v",
            "-map",
            "1:a",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            "-movflags",
            "+faststart",
            str(final_mp4),
        ],
        check=True,
    )

    write_srt(project["captions"], srt_path)

    return {
        "video_path": str(final_mp4),
        "poster_path": str(poster_png),
        "srt_path": str(srt_path),
        "width": width,
        "height": height,
        "fps": fps,
        "duration": round(total_duration, 2),
        "frames": total_frames,
    }
