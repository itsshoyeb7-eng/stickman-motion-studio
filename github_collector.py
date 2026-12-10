"""
GitHub Template Collector for Stickman Motion Studio.

Fetches template definitions, animated GIF previews, thumbnails, fonts, and
motion-slide profiles from a GitHub repository (such as
https://github.com/kaomei/stickman-video-director) and persists them into
studio_data/templates.json.
"""

from __future__ import annotations

import json
import os
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "studio_data"
PREVIEWS_DIR = DATA_DIR / "previews"
FONTS_DIR = DATA_DIR / "fonts"
TEMPLATES_FILE = DATA_DIR / "templates.json"

DEFAULT_GITHUB_REPO = "https://github.com/kaomei/stickman-video-director"

# Pre-defined authentic visual & motion-slide DNA derived from kaomei/stickman-video-director
STYLE_MOTION_PROFILES: dict[str, dict[str, Any]] = {
    "A1": {
        "engine": "A",
        "name": "Classic Black & White",
        "short_desc": "Pure black or pure white backdrop with bold ink lines and crisp red/blue/gold visual metaphors.",
        "good_for": "Science concepts, personal growth, business explainers",
        "bg": "#FFFFFF",
        "text_color": "#111111",
        "muted_color": "#52525B",
        "accent": "#E11D48",
        "accent2": "#0284C7",
        "card_bg": "#F8FAFC",
        "card_border": "#111111",
        "border_width": 4,
        "border_radius": 18,
        "grid": False,
        "font_title": "ArchivoBlack",
        "font_caption": "NotoSans",
        "caption_style": "clean_band",
        "motion_preset": "ken_burns_crisp",
        "transition": "ink_wipe",
        "fx": "none",
        "sfx_theme": "pop",
        "image_prompt_style": "Minimalist 2D stick figure illustration on a pure flat white background, crisp uniform black ink outlines, hollow round head, vivid red and electric blue accent props, high-contrast editorial explainer metaphor, no gradients, no text.",
    },
    "A2": {
        "engine": "A",
        "name": "Modern Pop",
        "short_desc": "Crisp studio white with faint perspective grid, cyan glass UI, or vivid modern scenes with snappy motion.",
        "good_for": "AI tools, tech products, colorful adventures",
        "bg": "#F8FAFC",
        "text_color": "#0F172A",
        "muted_color": "#475569",
        "accent": "#06B6D4",
        "accent2": "#2563EB",
        "card_bg": "#FFFFFF",
        "card_border": "#06B6D4",
        "border_width": 3,
        "border_radius": 22,
        "grid": True,
        "grid_color": "rgba(6, 182, 212, 0.10)",
        "font_title": "Nunito",
        "font_caption": "NotoSans",
        "caption_style": "glass_pill",
        "motion_preset": "tech_parallax",
        "transition": "slide_snap",
        "fx": "cyan_glow",
        "sfx_theme": "chime",
        "image_prompt_style": "Modern 2D minimalist stick-figure character wearing a red beanie and yellow shirt in a bright high-key white studio space with glowing cyan holographic UI cards, clean lines, smooth 2D animation look, no text.",
    },
    "A3": {
        "engine": "A",
        "name": "Prehistoric Cave",
        "short_desc": "Rough hand-drawn lines, earthy cave-wall parchment textures, and broad comedic reactions.",
        "good_for": "Workplace satire, dark comedy, fables",
        "bg": "#EFE3CC",
        "text_color": "#2B2118",
        "muted_color": "#6B543E",
        "accent": "#C2410C",
        "accent2": "#854D0E",
        "card_bg": "#E7D6B8",
        "card_border": "#3B2818",
        "border_width": 5,
        "border_radius": 14,
        "grid": False,
        "font_title": "Caveat",
        "font_caption": "NotoSans",
        "caption_style": "parchment_bar",
        "motion_preset": "comic_punch",
        "transition": "cross_cut",
        "fx": "paper_vignette",
        "sfx_theme": "tap",
        "image_prompt_style": "Rough hand-drawn 2D prehistoric cave cartoon illustration, expressive white-headed stick figure in animal-hide tunic, earthy stone wall & campfire tones, bold irregular charcoal ink lines, comedic reaction, no text.",
    },
    "A4": {
        "engine": "A",
        "name": "Cozy Storytelling",
        "short_desc": "Colorful everyday settings, gentle golden light, and warm relatable gestures.",
        "good_for": "Everyday feelings, relationships, coming-of-age stories",
        "bg": "#FAF5EC",
        "text_color": "#2D241E",
        "muted_color": "#78685B",
        "accent": "#EA580C",
        "accent2": "#0D9488",
        "card_bg": "#FFFDF9",
        "card_border": "#D6C5B3",
        "border_width": 3,
        "border_radius": 24,
        "grid": False,
        "font_title": "Nunito",
        "font_caption": "NotoSans",
        "caption_style": "ivory_pill",
        "motion_preset": "cozy_drift",
        "transition": "soft_fade",
        "fx": "warm_particles",
        "sfx_theme": "paper",
        "image_prompt_style": "Cozy 2D cartoon storytelling scene, minimalist white-filled character with dark stick limbs in a warm sunlit cafe, station, or bedroom, soft pastel colors, gentle lighting, emotional everyday moment, no text.",
    },
    "A5": {
        "engine": "A",
        "name": "Historical Cartoon",
        "short_desc": "Bold ink outlines, expressive round heads, and colorful cel-shaded historical settings.",
        "good_for": "World history, past civilizations, everyday life in history",
        "bg": "#F5ECD7",
        "text_color": "#1E1B18",
        "muted_color": "#5C5146",
        "accent": "#B45309",
        "accent2": "#991B1B",
        "card_bg": "#FDF8EC",
        "card_border": "#1E1B18",
        "border_width": 4,
        "border_radius": 16,
        "grid": False,
        "font_title": "Anton",
        "font_caption": "NotoSans",
        "caption_style": "scroll_banner",
        "motion_preset": "lateral_pan",
        "transition": "wipe_right",
        "fx": "warm_vignette",
        "sfx_theme": "paper",
        "image_prompt_style": "Colorful cel-shaded 2D historical cartoon illustration, round white-headed stick figure in authentic period costume, bold black ink outlines, rich historical architecture backdrop, playful contrast, no text.",
    },
    "A6": {
        "engine": "A",
        "name": "Amber Noir",
        "short_desc": "Warm amber highlights and deep plum shadows creating cinematic mystery.",
        "good_for": "Thrillers with twists, what-if stories, modern fables",
        "bg": "#120D1A",
        "text_color": "#FEF3C7",
        "muted_color": "#C4B5FD",
        "accent": "#F59E0B",
        "accent2": "#EA580C",
        "card_bg": "#1B1326",
        "card_border": "#F59E0B",
        "border_width": 3,
        "border_radius": 16,
        "grid": False,
        "font_title": "Anton",
        "font_caption": "NotoSans",
        "caption_style": "noir_subtitle",
        "motion_preset": "cinematic_push",
        "transition": "amber_dissolve",
        "fx": "amber_spotlight",
        "sfx_theme": "whoosh",
        "image_prompt_style": "Amber noir 2D animated illustration, figure in bright orange hoodie standing in dramatic golden amber streetlight against deep plum-black shadows, moody atmospheric depth, cinematic framing, no text.",
    },
    "A7": {
        "engine": "A",
        "name": "Rubber Hose Animation",
        "short_desc": "Vintage 1930s painted sets, sage & ivory palette, and springy elastic comedy.",
        "good_for": "Absurd comedy, everyday fables, music-led shorts",
        "bg": "#F4EFE0",
        "text_color": "#26231F",
        "muted_color": "#5E5A50",
        "accent": "#C84B31",
        "accent2": "#6B8E78",
        "card_bg": "#FAF7EE",
        "card_border": "#26231F",
        "border_width": 4,
        "border_radius": 28,
        "grid": False,
        "font_title": "ArchivoBlack",
        "font_caption": "Nunito",
        "caption_style": "vintage_card",
        "motion_preset": "rubber_bounce",
        "transition": "spring_pop",
        "fx": "vintage_grain",
        "sfx_theme": "jingle",
        "image_prompt_style": "1930s rubber hose 2D animation style, fine-line stick figure with white round face and two curved hair tufts, muted sage green and ivory vintage painted street scenery with faded red accents, elastic comedy pose, no text.",
    },
    "A8": {
        "engine": "A",
        "name": "Studio Ghibli",
        "short_desc": "Textured gouache skies, sun-warmed landscapes, and lively cel-painted movement.",
        "good_for": "Journeys, everyday adventures, stories about work",
        "bg": "#E9F4FB",
        "text_color": "#1E293B",
        "muted_color": "#475569",
        "accent": "#0284C7",
        "accent2": "#16A34A",
        "card_bg": "#F8FCFF",
        "card_border": "#38BDF8",
        "border_width": 3,
        "border_radius": 22,
        "grid": False,
        "font_title": "Nunito",
        "font_caption": "NotoSans",
        "caption_style": "ivory_pill",
        "motion_preset": "breeze_parallax",
        "transition": "sky_fade",
        "fx": "sunbeam_particles",
        "sfx_theme": "chime",
        "image_prompt_style": "Studio Ghibli inspired hand-painted gouache background with deep blue skies, towering white clouds, sunlit coastal or mountain scenery, featuring a simple flat-colored round-headed stick figure traveler, no text.",
    },
    "A9": {
        "engine": "A",
        "name": "Voxel Sandbox",
        "short_desc": "Block-built 3D worlds, quick geometric motion, and glowing sandbox mechanisms.",
        "good_for": "Short adventures, building puzzles, rescue missions",
        "bg": "#0F172A",
        "text_color": "#F8FAFC",
        "muted_color": "#94A3B8",
        "accent": "#10B981",
        "accent2": "#F59E0B",
        "card_bg": "#1E293B",
        "card_border": "#10B981",
        "border_width": 4,
        "border_radius": 8,
        "grid": True,
        "grid_color": "rgba(16, 185, 129, 0.08)",
        "font_title": "ArchivoBlack",
        "font_caption": "NotoSans",
        "caption_style": "hud_box",
        "motion_preset": "voxel_step",
        "transition": "block_wipe",
        "fx": "none",
        "sfx_theme": "tap",
        "image_prompt_style": "Colorful 3D voxel sandbox illustration, cube-headed white stick figure with square eyes in a sunlit block-built world with glowing emerald/amber mechanism blocks, crisp isometric lighting, no text.",
    },
    "B1": {
        "engine": "B",
        "name": "Minimal Line Art",
        "short_desc": "Near-white paper (#FDFDFC) with faint 64px square grid, handwritten focal headings, and progressive ink strokes.",
        "good_for": "Educational explainers, science, product demos",
        "bg": "#FDFDFC",
        "text_color": "#191916",
        "muted_color": "#4C5A69",
        "accent": "#DC2626",
        "accent2": "#1D4ED8",
        "card_bg": "#FFFFFF",
        "card_border": "#191916",
        "border_width": 2.5,
        "border_radius": 14,
        "grid": True,
        "grid_color": "rgba(76, 90, 105, 0.055)",
        "font_title": "Caveat",
        "font_caption": "NotoSans",
        "caption_style": "b1_paper_band",
        "motion_preset": "hand_sketch_reveal",
        "transition": "stroke_draw",
        "fx": "hand_underline_arrow",
        "sfx_theme": "paper",
        "image_prompt_style": "Clean hand-drawn minimal line art on pure near-white paper (#FDFDFC), slender black ink stick figure with two small top hair tufts and oval eyes, selective warm yellow and red marker accents, uncluttered explainer diagram, no text.",
    },
    "B2": {
        "engine": "B",
        "name": "Colorful Hand-Drawn",
        "short_desc": "Warm matte paper (#F4F0E5), fine ink contours, muted sage/terracotta scenes, and compact ivory caption pills.",
        "good_for": "Sleep, habits, everyday psychology",
        "bg": "#F4F0E5",
        "text_color": "#2B2622",
        "muted_color": "#6B6156",
        "accent": "#C26D4A",
        "accent2": "#5F7A61",
        "card_bg": "#F9F6EB",
        "card_border": "#2B2622",
        "border_width": 2.5,
        "border_radius": 18,
        "grid": False,
        "font_title": "Caveat",
        "font_caption": "NotoSans",
        "caption_style": "b2_ivory_pill",
        "motion_preset": "gentle_float",
        "transition": "soft_fade",
        "fx": "warm_paper_margin",
        "sfx_theme": "paper",
        "image_prompt_style": "Warm matte cream paper (#EFE9DC) hand-drawn 2D illustration, uniform fine dark ink contours, muted sage green and terracotta cozy everyday room or outdoor setting, round-headed stick figure with dot eyes, calm graphic negative space, no text.",
    },
    "B3": {
        "engine": "B",
        "name": "Retro TV",
        "short_desc": "Dark CRT screen (#111316), luminous white-gray characters, subtle scanlines, soft bloom, and uppercase captions.",
        "good_for": "Curious facts, animal behavior, short mysteries",
        "bg": "#111316",
        "text_color": "#E9EAEA",
        "muted_color": "#9CA3AF",
        "accent": "#FACC15",
        "accent2": "#60A5FA",
        "card_bg": "#181B20",
        "card_border": "#D0D2D4",
        "border_width": 3,
        "border_radius": 20,
        "grid": False,
        "font_title": "NotoSans",
        "font_caption": "NotoSans",
        "caption_style": "b3_uppercase_tv",
        "motion_preset": "crt_signal",
        "transition": "tv_channel_cut",
        "fx": "crt_scanlines",
        "sfx_theme": "tap",
        "image_prompt_style": "Retro late-night television illustration on dark charcoal background (#111316), luminous soft white and light-gray rounded stick characters with subtle screen bloom, eerie curious mystery vibe, high contrast, no text.",
    },
    "B4": {
        "engine": "B",
        "name": "Survival Thriller",
        "short_desc": "Stark shadow gradients, dramatic kinetic hook titles, and tense suspense zoom motion.",
        "good_for": "Survival rules, urban legends, disaster escapes",
        "bg": "#0D1014",
        "text_color": "#F8F5ED",
        "muted_color": "#94A3B8",
        "accent": "#DC2626",
        "accent2": "#EAB308",
        "card_bg": "#14181F",
        "card_border": "#303234",
        "border_width": 2,
        "border_radius": 10,
        "grid": False,
        "font_title": "Nunito",
        "font_caption": "NotoSans",
        "caption_style": "b4_thriller_shadow",
        "motion_preset": "suspense_creep",
        "transition": "hard_cut",
        "fx": "thriller_vignette",
        "sfx_theme": "whoosh",
        "image_prompt_style": "Dark survival thriller 2D illustration, stark dramatic light and deep shadow in an ordinary room or street at night, round white-headed stick figure wearing white gloves, eerie suspense atmosphere, no text.",
    },
    "B5": {
        "engine": "B",
        "name": "Avatar Explainer",
        "short_desc": "Warm paper stage with animated corner host/avatar, bold black-and-red headlines, and punchy prop metaphors.",
        "good_for": "Host-led explainers, pop culture, humorous commentary",
        "bg": "#FAF6EE",
        "text_color": "#18181B",
        "muted_color": "#52525B",
        "accent": "#DC2626",
        "accent2": "#F59E0B",
        "card_bg": "#FFFFFF",
        "card_border": "#18181B",
        "border_width": 3.5,
        "border_radius": 18,
        "grid": False,
        "font_title": "ArchivoBlack",
        "font_caption": "NotoSans",
        "caption_style": "b5_bold_explainer",
        "motion_preset": "avatar_relay",
        "transition": "slide_relay",
        "fx": "corner_presenter",
        "sfx_theme": "pop",
        "image_prompt_style": "Expressive 2D explainer cartoon on warm off-white paper, animated presenter character gesturing beside exaggerated stickman visual metaphor props, bold ink outlines and bright red highlights, no text.",
    },
    "B6": {
        "engine": "B",
        "name": "Meme Story Animation",
        "short_desc": "Exaggerated meme expressions, quick punchy cuts, comic impact bursts, and bold Archivo Black outline captions.",
        "good_for": "Strange history, scam stories, comedies with twists",
        "bg": "#F5F2EA",
        "text_color": "#141414",
        "muted_color": "#57534E",
        "accent": "#FACC15",
        "accent2": "#EF4444",
        "card_bg": "#FFFFFF",
        "card_border": "#141414",
        "border_width": 4,
        "border_radius": 16,
        "grid": False,
        "font_title": "ArchivoBlack",
        "font_caption": "ArchivoBlack",
        "caption_style": "b6_meme_outline",
        "motion_preset": "meme_punch_cut",
        "transition": "comic_burst",
        "fx": "comic_impact_lines",
        "sfx_theme": "jingle",
        "image_prompt_style": "Dynamic meme-style 2D hand-drawn cartoon, loose expressive black ink lines of varying weight, funny exaggerated stickman facial reaction in matte painted colorful street scene, soft lighting, no text.",
    },
    "B7": {
        "engine": "B",
        "name": "Pixel Theater",
        "short_desc": "Crisp pixel-art theater frame, retro RPG dialog captions, and stepped arcade slide transitions.",
        "good_for": "Life choices, game-inspired fables, dark comedy",
        "bg": "#141824",
        "text_color": "#F1F5F9",
        "muted_color": "#94A3B8",
        "accent": "#38BDF8",
        "accent2": "#F472B6",
        "card_bg": "#1E2436",
        "card_border": "#64748B",
        "border_width": 4,
        "border_radius": 4,
        "grid": False,
        "font_title": "ArchivoBlack",
        "font_caption": "NotoSans",
        "caption_style": "b7_pixel_dialog",
        "motion_preset": "pixel_theater",
        "transition": "curtain_wipe",
        "fx": "pixel_border",
        "sfx_theme": "tap",
        "image_prompt_style": "Crisp 16-bit pixel art theater scene, expressive pixel stickman character acting inside a moody retro game-inspired room or street, rich limited pixel palette, clean sprite silhouettes, no text.",
    },
    "B8": {
        "engine": "B",
        "name": "Greek Mythology",
        "short_desc": "Hand-painted mythic stone & bronze backdrop, warm golden glow, and radial gold-ring transition wipes.",
        "good_for": "Greek myths, legends, fables about power and fate",
        "bg": "#1C1612",
        "text_color": "#FEF3C7",
        "muted_color": "#D6C5A3",
        "accent": "#FACC15",
        "accent2": "#EA580C",
        "card_bg": "#292019",
        "card_border": "#D97706",
        "border_width": 3.5,
        "border_radius": 18,
        "grid": False,
        "font_title": "Anton",
        "font_caption": "NotoSans",
        "caption_style": "b8_mythic_gold",
        "motion_preset": "golden_myth_wipe",
        "transition": "radial_gold_wipe",
        "fx": "golden_sparkles",
        "sfx_theme": "chime",
        "image_prompt_style": "Hand-painted 2D Greek mythology illustration, marble columns, warm golden Mediterranean sunlight, expressive stylized 2D stick-limb hero in classical tunic, epic mythic atmosphere, no text.",
    },
    "B9": {
        "engine": "B",
        "name": "Whiteboard Animation",
        "short_desc": "Pure white canvas with progressive single-pen sketch reveal, animated cursor drag, and clean gray handwritten captions.",
        "good_for": "Psychology, everyday habits, processes and comparisons",
        "bg": "#FFFFFF",
        "text_color": "#1A1A1A",
        "muted_color": "#565656",
        "accent": "#DC2626",
        "accent2": "#374151",
        "card_bg": "#FFFFFF",
        "card_border": "#1A1A1A",
        "border_width": 2,
        "border_radius": 10,
        "grid": False,
        "font_title": "Caveat",
        "font_caption": "Caveat",
        "caption_style": "b9_gray_handwritten",
        "motion_preset": "whiteboard_pen_draw",
        "transition": "sketch_wipe",
        "fx": "pen_cursor_draw",
        "sfx_theme": "tap",
        "image_prompt_style": "Pure white whiteboard diagram illustration, fine organic black pen strokes, simple round-headed stick figures, clean explanatory arrows and restrained red emphasis marks, no background clutter, no text.",
    },
}


def _ssl_context() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    return ctx


def _http_get_bytes(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "StickmanMotionStudio/1.0",
            "Accept": "application/vnd.github+json, */*",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as resp:
            return resp.read()
    except urllib.error.URLError:
        # Retry with unverified SSL only if local cert store rejects GitHub CDN/proxy
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            return resp.read()


def _http_get_json(url: str, timeout: int = 20) -> Any:
    return json.loads(_http_get_bytes(url, timeout=timeout).decode("utf-8"))


def parse_github_url(url: str) -> tuple[str, str]:
    url = url.strip().rstrip("/")
    if url.endswith(".git"):
        url = url[:-4]
    if re.match(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", url):
        owner, repo = url.split("/", 1)
        return owner, repo
    parsed = urllib.parse.urlparse(url)
    parts = [p for p in parsed.path.split("/") if p]
    if len(parts) >= 2:
        return parts[0], parts[1]
    raise ValueError(f"Invalid GitHub repository URL: {url}")


def _download_file(url: str, dest: Path, force: bool = False) -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0 and not force:
        return True
    try:
        data = _http_get_bytes(url, timeout=25)
        dest.write_bytes(data)
        return True
    except Exception:
        return False


def _parse_style_selection_md(md_text: str) -> dict[str, dict[str, str]]:
    parsed: dict[str, dict[str, str]] = {}
    for line in md_text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) >= 6 and re.match(r"^[AB]\d+$", cells[0]):
            tid = cells[0].upper()
            parsed[tid] = {
                "id": tid,
                "engine": tid[0],
                "name": cells[1],
                "name_zh": cells[2],
                "short_desc": cells[3],
                "good_for": cells[5] if len(cells) > 5 else "",
            }
    return parsed


def _parse_readme_previews(readme_text: str) -> dict[str, dict[str, str]]:
    """Extract style IDs, titles, and animated GIF preview URLs from README.md."""
    results: dict[str, dict[str, str]] = {}
    # Match hero table cells like: <b>A1-</b><strong>Classic Black & White</strong> ... <img src="...">
    cell_pattern = re.compile(
        r"<b>([AB]\d+)-?</b>\s*<strong>([^<]+)</strong>.*?<img\s+src=\"([^\"]+)\"",
        re.IGNORECASE | re.DOTALL,
    )
    for match in cell_pattern.finditer(readme_text):
        tid = match.group(1).upper()
        name = match.group(2).strip()
        gif_url = match.group(3).strip()
        results[tid] = {"name": name, "gif_url": gif_url}

    # Also scan sections like ### A1: Classic Black & White ... <img src="...gif">
    sec_pattern = re.compile(
        r"###\s+([AB]\d+):\s*([^\n]+)(.*?)(?=\n###\s+[AB]\d+:|\Z)",
        re.DOTALL,
    )
    for match in sec_pattern.finditer(readme_text):
        tid = match.group(1).upper()
        name = match.group(2).strip()
        block = match.group(3)
        gifs = re.findall(r'<img\s+src="([^"]+\.gif)"', block)
        if tid not in results:
            results[tid] = {"name": name, "gif_url": gifs[0] if gifs else ""}
        elif not results[tid].get("gif_url") and gifs:
            results[tid]["gif_url"] = gifs[0]
        if gifs:
            results[tid]["all_gifs"] = gifs
    return results


def _bundled_preview_thumb(template_id: str) -> str:
    """Return /previews/<id>.jpg if the bundled original preview ships in repo."""
    tid = (template_id or "").strip().lower()
    if tid and (PREVIEWS_DIR / f"{tid}.jpg").exists():
        return f"/previews/{tid}.jpg"
    return ""


def _patch_bundled_previews(data: dict[str, Any]) -> dict[str, Any]:
    for t in data.get("templates", []) or []:
        bundled = _bundled_preview_thumb(str(t.get("id", "")))
        if bundled:
            t["preview_thumb"] = bundled
    return data


def collect_from_github(repo_url: str = DEFAULT_GITHUB_REPO, download_assets: bool = True) -> dict[str, Any]:
    """
    Collect all templates, preview GIFs/thumbnails, and bundled fonts from a GitHub repo.
    Works specifically for kaomei/stickman-video-director AND generically for other GitHub repos.
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEWS_DIR.mkdir(parents=True, exist_ok=True)
    FONTS_DIR.mkdir(parents=True, exist_ok=True)

    owner, repo = parse_github_url(repo_url)
    repo_info = _http_get_json(f"https://api.github.com/repos/{owner}/{repo}")
    branch = repo_info.get("default_branch", "main")
    tree_resp = _http_get_json(
        f"https://api.github.com/repos/{owner}/{repo}/git/trees/{branch}?recursive=1"
    )
    tree_items = tree_resp.get("tree", [])
    paths = [item["path"] for item in tree_items if item.get("type") == "blob"]

    def raw_url(rel_path: str) -> str:
        return f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{rel_path}"

    # 1. Fetch README.md
    readme_text = ""
    for candidate in ["README.md", "README.en.md", "readme.md"]:
        if candidate in paths:
            readme_text = _http_get_bytes(raw_url(candidate)).decode("utf-8", errors="replace")
            break

    # 2. Fetch style-selection.md if present
    style_table: dict[str, dict[str, str]] = {}
    for p in paths:
        if p.endswith("style-selection.md"):
            md = _http_get_bytes(raw_url(p)).decode("utf-8", errors="replace")
            style_table = _parse_style_selection_md(md)
            break

    readme_previews = _parse_readme_previews(readme_text)

    # 3. Download bundled .ttf fonts from repo
    downloaded_fonts: list[str] = []
    if download_assets:
        for p in paths:
            if p.lower().endswith((".ttf", ".otf")) and "/fonts/" in p.lower():
                fname = Path(p).name
                if _download_file(raw_url(p), FONTS_DIR / fname):
                    downloaded_fonts.append(fname)

    # 4. Build template catalog (A1-A9, B1-B9 or generic repo templates)
    discovered_ids = sorted(
        set(style_table.keys()) | set(readme_previews.keys()),
        key=lambda x: (x[0], int(x[1:]) if x[1:].isdigit() else 99),
    )

    templates: list[dict[str, Any]] = []
    if discovered_ids:
        for tid in discovered_ids:
            base_profile = dict(STYLE_MOTION_PROFILES.get(tid, STYLE_MOTION_PROFILES["B1"]))
            st = style_table.get(tid, {})
            rp = readme_previews.get(tid, {})
            resolved_name = st.get("name") or rp.get("name") or base_profile.get("name", tid)
            if "coming soon" in resolved_name.lower() and tid not in STYLE_MOTION_PROFILES:
                continue

            # Find static jpg thumbnail in repo
            thumb_repo_path = next(
                (p for p in paths if p.lower().endswith(f"/{tid.lower()}.jpg")),
                None,
            )
            local_thumb = _bundled_preview_thumb(tid)
            if not local_thumb and download_assets and thumb_repo_path:
                dest_jpg = PREVIEWS_DIR / f"{tid.lower()}.jpg"
                if _download_file(raw_url(thumb_repo_path), dest_jpg):
                    local_thumb = f"/previews/{tid.lower()}.jpg"

            gif_url = rp.get("gif_url", "")
            local_gif = ""
            if download_assets and gif_url:
                dest_gif = PREVIEWS_DIR / f"{tid.lower()}.gif"
                if _download_file(gif_url, dest_gif):
                    local_gif = f"/previews/{tid.lower()}.gif"

            tpl = {
                "id": tid,
                "engine": tid[0],
                "engine_label": "A · Model Engine" if tid.startswith("A") else "B · Code Engine",
                "name": st.get("name") or rp.get("name") or base_profile.get("name", tid),
                "short_desc": st.get("short_desc") or base_profile.get("short_desc", ""),
                "good_for": st.get("good_for") or base_profile.get("good_for", ""),
                "preview_gif": local_gif or gif_url,
                "preview_thumb": local_thumb or (raw_url(thumb_repo_path) if thumb_repo_path else ""),
                "source_repo": f"https://github.com/{owner}/{repo}",
                "motion": {
                    "bg": base_profile["bg"],
                    "text_color": base_profile["text_color"],
                    "muted_color": base_profile["muted_color"],
                    "accent": base_profile["accent"],
                    "accent2": base_profile["accent2"],
                    "card_bg": base_profile["card_bg"],
                    "card_border": base_profile["card_border"],
                    "border_width": base_profile["border_width"],
                    "border_radius": base_profile["border_radius"],
                    "grid": base_profile.get("grid", False),
                    "grid_color": base_profile.get("grid_color", "rgba(76,90,105,0.05)"),
                    "font_title": base_profile["font_title"],
                    "font_caption": base_profile["font_caption"],
                    "caption_style": base_profile["caption_style"],
                    "motion_preset": base_profile["motion_preset"],
                    "transition": base_profile["transition"],
                    "fx": base_profile["fx"],
                    "sfx_theme": base_profile["sfx_theme"],
                    "image_prompt_style": base_profile["image_prompt_style"],
                },
            }
            templates.append(tpl)
    else:
        # Generic GitHub repository template collector (JSON / HTML / YAML / MD template files)
        candidate_files = [
            p for p in paths
            if any(k in p.lower() for k in ("template", "style", "preset", "frame", "theme"))
            and p.lower().endswith((".json", ".html", ".md"))
        ][:24]
        for idx, rel in enumerate(candidate_files, start=1):
            tid = f"T{idx}"
            stem = Path(rel).stem
            fallback_profile = STYLE_MOTION_PROFILES["B1"] if idx % 2 else STYLE_MOTION_PROFILES["A2"]
            raw_content = _http_get_bytes(raw_url(rel)).decode("utf-8", errors="replace")[:3000]
            meta: dict[str, Any] = {}
            if rel.lower().endswith(".json"):
                try:
                    meta = json.loads(raw_content)
                except Exception:
                    meta = {}
            templates.append({
                "id": meta.get("id", tid),
                "engine": "C",
                "engine_label": "GitHub Custom Template",
                "name": meta.get("name", stem.replace("-", " ").replace("_", " ").title()),
                "short_desc": meta.get("description", f"Imported from {rel}"),
                "good_for": meta.get("good_for", "Photo slide animation"),
                "preview_gif": "",
                "preview_thumb": "",
                "source_repo": f"https://github.com/{owner}/{repo}",
                "source_file": rel,
                "motion": {**fallback_profile, **(meta.get("motion", {}) if isinstance(meta.get("motion"), dict) else {})},
            })

    payload = {
        "repo_url": f"https://github.com/{owner}/{repo}",
        "owner": owner,
        "repo": repo,
        "branch": branch,
        "count": len(templates),
        "fonts": downloaded_fonts,
        "templates": templates,
    }
    TEMPLATES_FILE.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return payload


def load_templates() -> dict[str, Any]:
    if TEMPLATES_FILE.exists():
        try:
            data = json.loads(TEMPLATES_FILE.read_text(encoding="utf-8"))
            if data.get("templates"):
                return _patch_bundled_previews(data)
        except Exception:
            pass
    return collect_from_github(DEFAULT_GITHUB_REPO, download_assets=True)


def get_template_by_id(template_id: str) -> dict[str, Any]:
    data = load_templates()
    tid = template_id.strip().upper()
    for t in data.get("templates", []):
        if t["id"].upper() == tid:
            return t
    # Fallback to built-in profile if not found
    if tid in STYLE_MOTION_PROFILES:
        prof = STYLE_MOTION_PROFILES[tid]
        return {
            "id": tid,
            "engine": prof["engine"],
            "engine_label": f"{prof['engine']} · Engine",
            "name": prof["name"],
            "short_desc": prof["short_desc"],
            "good_for": prof["good_for"],
            "preview_gif": "",
            "preview_thumb": _bundled_preview_thumb(tid),
            "motion": prof,
        }
    return data["templates"][0]


if __name__ == "__main__":
    result = collect_from_github(DEFAULT_GITHUB_REPO, download_assets=True)
    print(f"Collected {result['count']} templates from {result['repo_url']}")
    print("IDs:", [t["id"] for t in result["templates"]])
    print("Fonts:", result["fonts"])
