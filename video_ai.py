"""Pollinations AI-video (image-to-video) for A1-A9 Model Engine templates.

Verified against https://gen.pollinations.ai/openapi.json (2026-12-10):
  GET /video/{prompt}?model=alibaba/wan-2.2-fast&duration=5&image=<url>
  - `image[0]` is the start frame; value is reference image URL(s).
  - wan-2.2-fast: start_frame+end_frame, fixed 5s, 480p, silent.
  - Auth: Authorization: Bearer <key> (key from enter.pollinations.ai).
The start-frame image must be a public URL, so the scene image is served
through Pollinations' own image endpoint with the same prompt+seed used for
the local scene image. Uploaded local photos cannot be referenced this way;
those scenes fall back to text-to-video with the template style prompt.
"""

from __future__ import annotations

import subprocess
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

VIDEO_MODEL = "alibaba/wan-2.2-fast"
VIDEO_ENDPOINT = "https://gen.pollinations.ai/video"
IMAGE_ENDPOINT = "https://image.pollinations.ai/prompt"
CLIP_SECONDS = 5  # wan-2.2-fast is fixed 5s

NO_KEY_WARNING = (
    "A template-er ashol animation-er jonno Video AI Key lagbe (free): "
    "https://enter.pollinations.ai theke free account khule key niye "
    "Settings-e 'Video AI Key' ghore bosao. Key chara eta draft fallback - "
    "animated hobe na."
)


def scene_image_url(prompt: str, width: int, height: int, seed: int) -> str:
    """Public start-frame URL: same prompt+seed as the local scene image."""
    q = urllib.parse.urlencode(
        {"width": width, "height": height, "seed": seed, "nologo": "true"}
    )
    return f"{IMAGE_ENDPOINT}/{urllib.parse.quote(prompt, safe='')}?{q}"


def build_video_request(
    prompt: str,
    api_key: str,
    image_url: str = "",
    aspect_ratio: str = "16:9",
    duration: int = CLIP_SECONDS,
    model: str = VIDEO_MODEL,
) -> urllib.request.Request:
    params: dict[str, Any] = {"model": model, "duration": duration}
    if image_url:
        params["image"] = image_url
    else:
        params["aspectRatio"] = aspect_ratio
    url = f"{VIDEO_ENDPOINT}/{urllib.parse.quote(prompt, safe='')}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, method="GET")
    req.add_header("Authorization", f"Bearer {api_key}")
    req.add_header("User-Agent", "StickmanMotionStudio/1.0")
    return req


def animation_prompt(slide: dict[str, Any], template: dict[str, Any]) -> str:
    style = template.get("motion", {}).get("image_prompt_style", "")
    scene = slide.get("image_prompt") or slide.get("title", "")
    return (
        f"{style} Animated scene: {scene} "
        "The character moves naturally and performs the action with real "
        "limb movement, smooth continuous animation, same character and "
        "same art style throughout, no text, no watermark, no camera shake."
    ).strip()


def download_clip(
    slide: dict[str, Any],
    template: dict[str, Any],
    api_key: str,
    out_path: Path,
    aspect_ratio: str = "16:9",
    image_url: str = "",
    opener: Callable[..., Any] | None = None,
    timeout: int = 600,
) -> Path:
    req = build_video_request(
        animation_prompt(slide, template), api_key,
        image_url=image_url, aspect_ratio=aspect_ratio,
    )
    open_fn = opener or urllib.request.urlopen
    try:
        with open_fn(req, timeout=timeout) as resp:
            data = resp.read()
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:300]
        raise RuntimeError(
            f"Pollinations video HTTP {exc.code}: {body} "
            "(key/credit check koro: enter.pollinations.ai)"
        ) from exc
    if len(data) < 10000 or data[4:8] not in (b"ftyp", b"moov", b"mdat", b"free", b"skip"):
        raise RuntimeError(
            f"Pollinations video response is not an MP4 ({len(data)} bytes): "
            + data[:200].decode("utf-8", errors="replace")
        )
    out_path.write_bytes(data)
    return out_path


# ---------------- assembly: clips + voice + bg-less captions ----------------

def _caption_png(text: str, width: int, out: Path) -> Path:
    """Bold caption, dark outline + soft shadow, NO background (locked rule)."""
    from PIL import Image, ImageDraw, ImageFont, ImageFilter

    font = None
    for cand in (
        "/usr/share/fonts/truetype/hind-siliguri/HindSiliguri-Bold.ttf",
        "C:/Windows/Fonts/NirmalaB.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
    ):
        if Path(cand).exists():
            font = ImageFont.truetype(cand, max(28, width // 36))
            break
    if font is None:
        font = ImageFont.load_default()
    img = Image.new("RGBA", (width, max(90, width // 12)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # wrap to <=2 lines
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if d.textlength(trial, font=font) > width * 0.86 and cur:
            lines.append(cur)
            cur = w
        else:
            cur = trial
    if cur:
        lines.append(cur)
    lines = lines[:2]
    line_h = font.size + 10 if hasattr(font, "size") else 40
    y = img.height - line_h * len(lines) - 14
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    for ln in lines:
        x = (width - d.textlength(ln, font=font)) / 2
        sd.text((x + 3, y + 4), ln, font=font, fill=(0, 0, 0, 170),
                stroke_width=6, stroke_fill=(0, 0, 0, 170))
        y += line_h
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(4)))
    d = ImageDraw.Draw(img)
    y = img.height - line_h * len(lines) - 14
    for ln in lines:
        x = (width - d.textlength(ln, font=font)) / 2
        d.text((x, y), ln, font=font, fill=(255, 255, 255, 255),
               stroke_width=6, stroke_fill=(20, 14, 8, 255))
        y += line_h
    img.save(out)
    return out


def assemble_animated_video(
    project: dict[str, Any],
    clip_paths: list[Path],
    output_dir: Path,
    width: int,
    height: int,
    progress_cb: Callable[[int, str], None] | None = None,
) -> dict[str, Any]:
    """Trim/loop each AI clip to its slide voice timing, concat, burn
    bg-less captions, mix voice, Full HD faststart yuv420p, explicit -map."""
    output_dir.mkdir(parents=True, exist_ok=True)
    slides = project["slides"]
    total = float(project["duration"])
    fps = int(project.get("fps", 30))

    inputs: list[str] = []
    filters: list[str] = []
    for i, (slide, clip) in enumerate(zip(slides, clip_paths)):
        inputs += ["-stream_loop", "-1", "-i", str(clip)]
        filters.append(
            f"[{i}:v]trim=duration={slide['duration']:.3f},setpts=PTS-STARTPTS,"
            f"scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},fps={fps},format=yuv420p[v{i}]"
        )
    concat_in = "".join(f"[v{i}]" for i in range(len(slides)))
    filters.append(f"{concat_in}concat=n={len(slides)}:v=1:a=0[vcat]")

    # caption overlays (bg-less PNGs, timed)
    cap_inputs: list[str] = []
    cur = "[vcat]"
    for j, cue in enumerate(project.get("captions", [])):
        png = _caption_png(cue["text"], width, output_dir / f"cap_{j}.png")
        idx = len(slides) + j
        cap_inputs += ["-i", str(png)]
        nxt = f"[vc{j}]"
        filters.append(
            f"{cur}[{idx}:v]overlay=(W-w)/2:H-h-24:"
            f"enable='between(t,{cue['start']:.3f},{cue['end']:.3f})'{nxt}"
        )
        cur = nxt
    filters.append(f"{cur}null[vout]")

    # voice mix (segments delayed to slide starts, loudnorm)
    voice_segs = [s for s in slides if s.get("audio_path") and Path(s["audio_path"]).exists()]
    voice_inputs: list[str] = []
    base = len(slides) + len(project.get("captions", []))
    if voice_segs:
        mix = []
        for k, seg in enumerate(voice_segs):
            voice_inputs += ["-i", str(seg["audio_path"])]
            delay = int(round((seg["start"] + 0.12) * 1000))
            filters.append(f"[{base + k}:a]adelay={delay}|{delay}[a{k}]")
            mix.append(f"[a{k}]")
        filters.append(
            f"{''.join(mix)}amix=inputs={len(mix)}:normalize=0:duration=longest,"
            "loudnorm=I=-16:TP=-1.5:LRA=11,alimiter=limit=0.97[aout]"
        )
    else:
        voice_inputs = ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
        filters.append(f"[{base}:a]atrim=duration={total:.3f}[aout]")

    final = output_dir / "film.mp4"
    if progress_cb:
        progress_cb(92, "AI clips jora diye voice+caption bosano hocche...")
    cmd = (
        ["ffmpeg", "-y", "-v", "error"] + inputs + cap_inputs + voice_inputs
        + ["-filter_complex", ";".join(filters),
           "-map", "[vout]", "-map", "[aout]",
           "-c:v", "libx264", "-preset", "fast", "-crf", "18",
           "-pix_fmt", "yuv420p", "-r", str(fps),
           "-c:a", "aac", "-b:a", "192k",
           "-t", f"{total:.3f}", "-movflags", "+faststart", str(final)]
    )
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"Animated assembly failed: {r.stderr[-600:]}")

    # poster from first clip
    poster = output_dir / "poster.png"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(final), "-ss", "0.8",
         "-frames:v", "1", str(poster)], check=False,
    )
    from motion_renderer import write_srt
    write_srt(project.get("captions", []), output_dir / "film.srt")
    return {
        "video_path": str(final), "poster_path": str(poster),
        "srt_path": str(output_dir / "film.srt"),
        "width": width, "height": height, "fps": fps,
        "duration": round(total, 2),
    }
