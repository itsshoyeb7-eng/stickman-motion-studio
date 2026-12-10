"""
AI Storyboard Director, Multi-Provider API Connector, Slide Photo Generator & TTS Pipeline.

Features:
- Auto-decides number of scenes & in-frame animated cards based on script + selected template (no manual slide count needed!)
- Supports Gemini (with auto model fallback), OpenAI, Groq, OpenRouter, Claude, Muse AI, APIMart, Direct Free AI (Pollinations), Custom OpenAI-Compatible, and Smart Offline Splitter
- Supports User Uploaded Photos, Gemini Image, OpenAI Image, Pollinations AI, and Built-in Stickman Artwork
- Edge TTS (Bangla & English), OpenAI TTS, or Silent mode
"""

from __future__ import annotations

import asyncio
import base64
import json
import math
import re
import ssl
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

EDGE_VOICES = [
    {"id": "bn-BD-NabanitaNeural", "label": "Bangla Female (Nabanita)", "lang": "bn"},
    {"id": "bn-BD-PradeepNeural", "label": "Bangla Male (Pradeep)", "lang": "bn"},
    {"id": "bn-IN-TanishaaNeural", "label": "Bangla IN Female (Tanishaa)", "lang": "bn"},
    {"id": "bn-IN-BashkarNeural", "label": "Bangla IN Male (Bashkar)", "lang": "bn"},
    {"id": "en-US-BrianNeural", "label": "English US Male (Brian - B4/B9 Style)", "lang": "en"},
    {"id": "en-US-AndrewNeural", "label": "English US Male (Andrew)", "lang": "en"},
    {"id": "en-US-AvaNeural", "label": "English US Female (Ava)", "lang": "en"},
    {"id": "en-GB-RyanNeural", "label": "English UK Male (Ryan - B1 Style)", "lang": "en"},
    {"id": "en-GB-SoniaNeural", "label": "English UK Female (Sonia)", "lang": "en"},
    {"id": "none", "label": "No Voiceover (Visuals + SFX Only)", "lang": "any"},
]

PROVIDER_DEFAULTS = {
    "pollinations_free": {
        "base_url": "https://text.pollinations.ai",
        "model": "openai",
        "label": "Direct Free AI (No Key Needed)",
    },
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "model": "gemini-2.5-flash",
        "label": "Google Gemini API",
    },
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "label": "OpenAI API",
    },
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "model": "llama-3.3-70b-versatile",
        "label": "Groq API",
    },
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "model": "google/gemini-2.0-flash-001",
        "label": "OpenRouter API",
    },
    "apimart": {
        "base_url": "https://api.apimart.ai/v1",
        "model": "gpt-4o-mini",
        "label": "APIMart (Repo Partner)",
    },
    "anthropic": {
        "base_url": "https://api.anthropic.com/v1",
        "model": "claude-3-5-sonnet-latest",
        "label": "Anthropic Claude API",
    },
    "custom": {
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "label": "Custom OpenAI-Compatible API",
    },
    "offline": {
        "base_url": "",
        "model": "builtin",
        "label": "Built-in Smart Splitter (Offline)",
    },
}


def _http_post_json(url: str, headers: dict[str, str], payload: dict[str, Any], timeout: int = 45) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json", "User-Agent": "StickmanMotionStudio/2.0", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_text = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code}: {err_text[:400]}") from e
    except urllib.error.URLError:
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            return json.loads(resp.read().decode("utf-8"))


def _http_get_bytes(url: str, timeout: int = 35) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "StickmanMotionStudio/2.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except urllib.error.URLError:
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            return resp.read()


def estimate_duration_seconds(text: str, language: str = "auto") -> float:
    """Video length follows the script: ~2.4 words/sec narration pace.
    Actual slide timing comes from real voice segment lengths at build time;
    this estimate is for UI/job display only. No padding to a target."""
    words = len([w for w in re.split(r"\s+", text.strip()) if w])
    if words == 0:
        return 0.0
    return round(words / 2.4, 1)


def detect_language(text: str) -> str:
    if re.search(r"[\u0980-\u09FF]", text):
        return "bn"
    return "en"


def call_llm(
    prompt: str,
    provider: str,
    api_key: str,
    model: str = "",
    base_url: str = "",
) -> str:
    provider = (provider or "offline").lower().strip()
    defaults = PROVIDER_DEFAULTS.get(provider, PROVIDER_DEFAULTS["custom"])
    model = (model or defaults["model"]).strip()
    base_url = (base_url or defaults["base_url"]).rstrip("/")

    if provider == "pollinations_free":
        url = f"{base_url}/openai"
        resp = _http_post_json(
            url,
            headers={},
            payload={
                "model": model or "openai",
                "messages": [
                    {"role": "system", "content": "You are a Stickman Video Director. Return strictly valid JSON only."},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.7,
            },
            timeout=45,
        )
        return resp["choices"][0]["message"]["content"]

    if provider == "offline" or not api_key.strip():
        raise ValueError("No API key provided")

    if provider == "gemini":
        candidates_models = [model] + [m for m in ("gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash") if m != model]
        last_err: Exception | None = None
        for mname in candidates_models:
            try:
                url = f"{base_url}/models/{mname}:generateContent?key={urllib.parse.quote(api_key.strip())}"
                resp = _http_post_json(
                    url,
                    headers={},
                    payload={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"temperature": 0.7},
                    },
                )
                candidates = resp.get("candidates", [])
                if not candidates:
                    raise RuntimeError(f"Gemini returned no candidates: {resp}")
                parts = candidates[0].get("content", {}).get("parts", [])
                return "".join(p.get("text", "") for p in parts)
            except Exception as exc:
                last_err = exc
        raise RuntimeError(f"Gemini failed: {last_err}")

    if provider == "anthropic":
        url = f"{base_url}/messages"
        resp = _http_post_json(
            url,
            headers={
                "x-api-key": api_key.strip(),
                "anthropic-version": "2023-06-01",
            },
            payload={
                "model": model,
                "max_tokens": 3500,
                "messages": [{"role": "user", "content": prompt}],
            },
        )
        blocks = resp.get("content", [])
        return "".join(b.get("text", "") for b in blocks if b.get("type") == "text")

    # OpenAI / Groq / OpenRouter / APIMart / Custom OpenAI-compatible
    url = base_url if base_url.endswith("/chat/completions") else f"{base_url}/chat/completions"
    resp = _http_post_json(
        url,
        headers={"Authorization": f"Bearer {api_key.strip()}"},
        payload={
            "model": model,
            "messages": [
                {"role": "system", "content": "You are a Stickman Video Director. Return strictly valid JSON only."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.7,
        },
    )
    choices = resp.get("choices", [])
    if not choices:
        raise RuntimeError(f"API returned no choices: {resp}")
    return choices[0]["message"]["content"]


def test_ai_connection(provider: str, api_key: str, model: str = "", base_url: str = "") -> dict[str, Any]:
    if provider == "offline":
        return {"ok": True, "message": "Offline smart script director is ready (no key needed)."}
    if provider != "pollinations_free" and not api_key.strip():
        return {"ok": False, "message": "API Key is empty. Or switch to Direct Free AI / Offline mode."}
    try:
        out = call_llm(
            'Reply with exact JSON: {"status":"connected"}',
            provider=provider,
            api_key=api_key,
            model=model,
            base_url=base_url,
        )
        return {"ok": True, "message": f"Connected ({provider}): {out[:120]}"}
    except Exception as exc:
        return {"ok": False, "message": str(exc)}


def _extract_json_array_or_obj(raw: str) -> Any:
    cleaned = raw.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except Exception:
        match = re.search(r"(\{[\s\S]*\}|\[[\s\S]*\])", cleaned)
        if match:
            return json.loads(match.group(1))
        raise


def _auto_scene_guidance(text: str, template: dict[str, Any]) -> tuple[int, str]:
    """
    Determine optimal scene count & composition style automatically from
    the script/topic + selected GitHub template (A1..B9), removing manual guessing.
    """
    tid = template.get("id", "B1").upper()
    sentences = [s.strip() for s in re.split(r"\n+|(?<=[।.!?])\s+", text.strip()) if s.strip()]
    word_count = len(text.split())

    if word_count <= 20 and len(sentences) <= 2:
        # Short topic prompt -> full 5-stage narrative arc (Hook -> Myth -> Secret -> Action -> Payoff)
        target = 4 if tid in ("B4", "B6") else 5
    elif len(sentences) <= 4:
        target = max(2, len(sentences))
    else:
        # Group long scripts cleanly into natural beats
        if tid in ("B4", "B6"):
            target = min(120, max(4, math.ceil(len(sentences) / 1.5)))
        elif tid in ("B1", "B2", "B5", "B9"):
            target = min(120, max(3, math.ceil(len(sentences) / 2.0)))
        else:
            target = min(120, max(3, math.ceil(len(sentences) / 2.0)))

    if tid in ("B1", "B5", "B9", "A1", "A2"):
        pref_mode = "Prefer 'character_cards' and 'comparison_split' where an animated stickman character acts inside the same frame while 2-3 explanatory cards & arrows draw sequentially."
    elif tid in ("B2", "B3", "B4", "B6", "B7", "B8"):
        pref_mode = "Mix 'photo_character' (animated stickman reacting inside an illustrated scene) and 'character_cards' (in-frame animated prop/callout cards) to advance the story."
    else:
        pref_mode = "Mix 'photo_character' and 'character_cards' so both animated stickman acting and animated scene cards work together."

    return target, pref_mode


def _offline_storyboard(
    topic_or_script: str,
    template: dict[str, Any],
    language: str = "auto",
    has_uploaded_photos: bool = False,
) -> list[dict[str, Any]]:
    text = topic_or_script.strip()
    if language == "auto":
        language = detect_language(text)

    tid = template.get("id", "B1").upper()
    target_count, _ = _auto_scene_guidance(text, template)
    blocks = [b.strip() for b in re.split(r"\n{2,}|(?<=[।.!?])\s+", text) if b.strip()]
    style_prompt = template.get("motion", {}).get("image_prompt_style", "")
    sfx_default = template.get("motion", {}).get("sfx_theme", "pop")

    if len(blocks) <= 1 and len(text.split()) <= 20:
        topic = text or "Time Management"
        if language == "bn":
            story = [
                {
                    "title": f"{topic}",
                    "subtitle": "শুরুতেই চমক",
                    "narration": f"আপনি কি জানেন {topic} কীভাবে আপনার পুরো জীবন বদলে দিতে পারে? চলুন আসল সত্যটা দেখি।",
                    "pose": "shocked",
                    "scene_mode": "photo_character" if has_uploaded_photos else "character_cards",
                    "cards": [
                        {"badge": "হুক", "title": "৯০% মানুষ ভুল করে", "icon": "alert"},
                        {"badge": "লক্ষ্য", "title": "সঠিক কৌশল শিখুন", "icon": "bulb"},
                    ],
                },
                {
                    "title": "আসল সমস্যা কোথায়?",
                    "subtitle": "ভুল ধারণা vs বাস্তবতা",
                    "narration": f"বেশিরভাগ সময় আমরা {topic}-কে কঠিন ভাবি, অথচ ভুল পদ্ধতিই আমাদের পেছনে টেনে রাখে।",
                    "pose": "thinking",
                    "scene_mode": "comparison_split",
                    "cards": [
                        {"badge": "আগে", "title": "অতিরিক্ত চাপ ও দ্বিধা", "icon": "x"},
                        {"badge": "এখন", "title": "সহজ ও স্পষ্ট পরিকল্পনা", "icon": "check"},
                    ],
                },
                {
                    "title": "গোপন কৌশল ৩টি",
                    "subtitle": "ভেতরের মেকানিজম",
                    "narration": f"{topic}-এ সফল হতে হলে প্রতিদিন ছোট লক্ষ্য, ধারাবাহিকতা আর সঠিক ফোকাস ধরে রাখতে হয়।",
                    "pose": "explaining",
                    "scene_mode": "character_cards",
                    "cards": [
                        {"badge": "ধাপ ১", "title": "স্পষ্ট লক্ষ্য নির্ধারণ", "icon": "target"},
                        {"badge": "ধাপ ২", "title": "প্রতিদিন ১৫ মিনিট চর্চা", "icon": "clock"},
                        {"badge": "ধাপ ৩", "title": "ফলাফল যাচাই", "icon": "target"},
                    ],
                },
                {
                    "title": "সফলতা আপনার হাতে!",
                    "subtitle": "আজ থেকেই শুরু",
                    "narration": f"তাই আর দেরি নয়—আজ থেকেই {topic} শুরু করুন এবং আপনার অভিজ্ঞতা কমেন্টে জানান!",
                    "pose": "celebrating",
                    "scene_mode": "photo_character",
                    "cards": [
                        {"badge": "ফলাফল", "title": "স্থায়ী উন্নতি ও সাফল্য", "icon": "trophy"},
                    ],
                },
            ]
        else:
            story = [
                {
                    "title": f"{topic}",
                    "subtitle": "The Hidden Hook",
                    "narration": f"Have you ever wondered why {topic} changes everything once you look closer?",
                    "pose": "shocked",
                    "scene_mode": "photo_character" if has_uploaded_photos else "character_cards",
                    "cards": [
                        {"badge": "MYTH", "title": "What everyone assumes", "icon": "alert"},
                        {"badge": "REALITY", "title": "The hidden leverage", "icon": "bulb"},
                    ],
                },
                {
                    "title": "Before vs After",
                    "subtitle": "Breaking The Pattern",
                    "narration": f"Most people overcomplicate {topic} and burn out before momentum even starts.",
                    "pose": "thinking",
                    "scene_mode": "comparison_split",
                    "cards": [
                        {"badge": "OLD WAY", "title": "Scattered effort", "icon": "x"},
                        {"badge": "NEW WAY", "title": "Focused system", "icon": "check"},
                    ],
                },
                {
                    "title": "The 3-Step System",
                    "subtitle": "How It Actually Works",
                    "narration": f"When you break {topic} into clear daily steps, small actions compound fast.",
                    "pose": "explaining",
                    "scene_mode": "character_cards",
                    "cards": [
                        {"badge": "STEP 1", "title": "Clear Trigger", "icon": "target"},
                        {"badge": "STEP 2", "title": "Tiny Daily Action", "icon": "clock"},
                        {"badge": "STEP 3", "title": "Compound Payoff", "icon": "target"},
                    ],
                },
                {
                    "title": "Your Next Move",
                    "subtitle": "Start Small Today",
                    "narration": f"Try one small shift with {topic} today and watch the difference unfold.",
                    "pose": "celebrating",
                    "scene_mode": "photo_character",
                    "cards": [
                        {"badge": "RESULT", "title": "Unstoppable Momentum", "icon": "trophy"},
                    ],
                },
            ]

        motions = ["ken_burns_in", "pan_right", "ken_burns_out", "zoom_punch"]
        slides = []
        for idx, item in enumerate(story[:target_count], start=1):
            slides.append({
                "id": idx,
                "title": item["title"],
                "subtitle": item["subtitle"],
                "narration": item["narration"],
                "scene_mode": "photo_character" if has_uploaded_photos else item["scene_mode"],
                "cards": item["cards"],
                "image_prompt": f"{style_prompt} Scene illustrating: {item['title']} - {item['subtitle']}.",
                "motion": motions[(idx - 1) % len(motions)],
                "sfx": sfx_default,
                "stickman_pose": item["pose"],
            })
        return slides

    # Multi-sentence script: group into natural beats
    chunk_size = max(1, math.ceil(len(blocks) / target_count))
    grouped = [" ".join(blocks[i : i + chunk_size]) for i in range(0, len(blocks), chunk_size)]
    poses = ["shocked", "thinking", "explaining", "pointing", "celebrating"]
    motions = ["ken_burns_in", "pan_right", "ken_burns_out", "pan_left", "zoom_punch"]
    modes = (
        ["photo_character"]
        if has_uploaded_photos
        else (["character_cards", "comparison_split", "photo_character"] if tid.startswith("B") else ["photo_character", "character_cards"])
    )

    slides = []
    for idx, chunk in enumerate(grouped, start=1):
        words = chunk.split()
        title = " ".join(words[:5]).rstrip(".,!?।")
        if len(words) > 5:
            title += "..."
        # Extract 2 short phrases from chunk for in-frame animated cards
        mid = max(1, len(words) // 2)
        c1 = " ".join(words[:min(5, mid)]).rstrip(".,!?।")
        c2 = " ".join(words[mid:min(len(words), mid + 5)]).rstrip(".,!?।")
        cards = [{"badge": f"#{idx}.1", "title": c1 or title, "icon": "bulb"}]
        if c2:
            cards.append({"badge": f"#{idx}.2", "title": c2, "icon": "target"})

        slides.append({
            "id": idx,
            "title": title,
            "subtitle": f"{template['id']} · {template['name']}",
            "narration": chunk,
            "scene_mode": modes[(idx - 1) % len(modes)],
            "cards": cards,
            "image_prompt": f"{style_prompt} Visual metaphor for: {chunk[:150]}",
            "motion": motions[(idx - 1) % len(motions)],
            "sfx": sfx_default,
            "stickman_pose": poses[(idx - 1) % len(poses)],
        })
    return slides


def generate_storyboard(
    topic_or_script: str,
    template: dict[str, Any],
    ratio: str = "16:9",
    language: str = "auto",
    provider: str = "offline",
    api_key: str = "",
    model: str = "",
    base_url: str = "",
    has_uploaded_photos: bool = False,
) -> tuple[list[dict[str, Any]], str]:
    """
    Returns (slides, note_about_provider_used).
    AI automatically decides the optimal scene count and in-frame animated cards.
    If the primary AI API fails, cleanly falls back to Free AI / Offline Director.
    """
    text = topic_or_script.strip()
    if not text:
        raise ValueError("Please enter a topic or script.")

    lang = detect_language(text) if language == "auto" else language
    lang_name = "Bengali (Bangla)" if lang == "bn" else "English"

    if provider == "offline" or (provider != "pollinations_free" and not api_key.strip()):
        return _offline_storyboard(text, template, language=lang, has_uploaded_photos=has_uploaded_photos), "Smart Built-in Director"

    suggested_count, mode_guidance = _auto_scene_guidance(text, template)
    style_desc = template.get("short_desc", "")
    style_prompt = template.get("motion", {}).get("image_prompt_style", "")

    prompt = f"""You are directing a stickman animated video in style {template['id']} ({template['name']}).
Style Spec: {style_desc}
Image Prompt Prefix: {style_prompt}
Aspect Ratio: {ratio}
Output Language for text/narration/cards: {lang_name}

Decide the natural number of scenes (around {suggested_count} scenes, min 3, no fixed cap - long scripts get more scenes; never truncate the script) based on the user's input.
IMPORTANT: Do NOT just make static photo slides! Inside each frame, combine animated stickman character acting with animated cards/diagrams when appropriate.
{mode_guidance}
{"Note: User uploaded real photos, so prefer 'photo_character' mode where their photos animate alongside the stickman character." if has_uploaded_photos else ""}

User Topic / Script:
\"\"\"
{text}
\"\"\"

Return strictly valid JSON:
{{
  "scenes": [
    {{
      "id": 1,
      "title": "Short punchy heading (3-6 words in {lang_name})",
      "subtitle": "2-4 word tag in {lang_name}",
      "narration": "1-2 natural spoken sentences in {lang_name} (preserve user's script meaning if full script was given)",
      "scene_mode": "character_cards" | "comparison_split" | "photo_character",
      "cards": [
        {{"badge": "SHORT TAG", "title": "Key concept 2-5 words in {lang_name}", "icon": "bulb" | "chart" | "clock" | "target" | "check" | "x" | "alert" | "trophy"}}
      ],
      "image_prompt": "English visual scene prompt starting with Image Prompt Prefix (no text inside image)",
      "motion": "ken_burns_in" | "ken_burns_out" | "pan_left" | "pan_right" | "zoom_punch",
      "sfx": "pop" | "paper" | "tap" | "chime" | "whoosh" | "jingle",
      "stickman_pose": "explaining" | "thinking" | "celebrating" | "shocked" | "pointing"
    }}
  ]
}}"""

    used_label = provider
    raw = ""
    try:
        raw = call_llm(prompt, provider=provider, api_key=api_key, model=model, base_url=base_url)
    except Exception as primary_err:
        # Automatic fallback to Direct Free AI (Pollinations) then Built-in Smart Director
        try:
            raw = call_llm(prompt, provider="pollinations_free", api_key="", model="openai", base_url="")
            used_label = f"pollinations_free (fallback after {provider} error: {str(primary_err)[:60]})"
        except Exception:
            return (
                _offline_storyboard(text, template, language=lang, has_uploaded_photos=has_uploaded_photos),
                f"builtin_fallback (after {provider} error: {str(primary_err)[:60]})",
            )

    try:
        parsed = _extract_json_array_or_obj(raw)
        raw_scenes = parsed.get("scenes", parsed.get("slides", parsed)) if isinstance(parsed, dict) else parsed
        if not isinstance(raw_scenes, list) or not raw_scenes:
            raise ValueError("Empty scenes")
    except Exception:
        return _offline_storyboard(text, template, language=lang, has_uploaded_photos=has_uploaded_photos), f"{used_label} -> offline_parse_fallback"

    normalized: list[dict[str, Any]] = []
    for i, s in enumerate(raw_scenes[:120], start=1):
        cards = s.get("cards") if isinstance(s.get("cards"), list) else []
        clean_cards = [
            {
                "badge": str(c.get("badge") or f"#{i}.{ci + 1}")[:18],
                "title": str(c.get("title") or s.get("title") or "")[:48],
                "icon": str(c.get("icon") or "bulb"),
            }
            for ci, c in enumerate(cards[:3])
            if isinstance(c, dict)
        ]
        if not clean_cards:
            clean_cards = [{"badge": f"#{i}", "title": str(s.get("subtitle") or s.get("title") or f"Point {i}"), "icon": "bulb"}]

        normalized.append({
            "id": i,
            "title": str(s.get("title") or f"Scene {i}"),
            "subtitle": str(s.get("subtitle") or ""),
            "narration": str(s.get("narration") or s.get("title") or ""),
            "scene_mode": "photo_character" if has_uploaded_photos else str(s.get("scene_mode") or "character_cards"),
            "cards": clean_cards,
            "image_prompt": str(s.get("image_prompt") or f"{style_prompt} Scene {i}"),
            "motion": str(s.get("motion") or "ken_burns_in"),
            "sfx": str(s.get("sfx") or template.get("motion", {}).get("sfx_theme", "pop")),
            "stickman_pose": str(s.get("stickman_pose") or "explaining"),
        })
    return normalized, used_label


def _ratio_to_image_dims(ratio: str) -> tuple[int, int]:
    return {
        "16:9": (1920, 1080),
        "9:16": (1080, 1920),
        "1:1": (1080, 1080),
        "4:5": (1080, 1350),
    }.get(ratio, (1920, 1080))



def _template_scene_svg(tid: str, w: int, h: int, m: dict[str, Any]) -> str:
    """Offline backdrop that actually resembles each template (no generic chart/arrow props)."""
    accent = m.get("accent", "#DC2626"); accent2 = m.get("accent2", "#0284C7")
    ink = m.get("text_color", "#191916"); card = m.get("card_bg", "#FFFFFF")
    gy = h * 0.82
    if tid == "A3":  # cave: walls, stalactites, tunnel, campfire, hay bed
        return f"""<rect width="100%" height="100%" fill="#E7D6B8"/>
        <path d="M0,0 H{w} V{h*0.16} L{w*0.86},{h*0.05} L{w*0.72},{h*0.18} L{w*0.58},{h*0.06} L{w*0.42},{h*0.17} L{w*0.28},{h*0.05} L{w*0.14},{h*0.16} L0,{h*0.07} Z" fill="#8A6B48"/>
        <path d="M{w*0.80},{gy} V{h*0.30} Q{w*0.90},{h*0.16} {w},{h*0.30} V{gy} Z" fill="#2B2118"/>
        <rect y="{gy}" width="{w}" height="{h-gy}" fill="#C9A876"/>
        <ellipse cx="{w*0.30}" cy="{gy+8}" rx="{w*0.13}" ry="{h*0.035}" fill="#D9B96A"/>
        <g stroke="#854D0E" stroke-width="7" stroke-linecap="round"><line x1="{w*0.10}" y1="{gy+6}" x2="{w*0.17}" y2="{gy-8}"/><line x1="{w*0.17}" y1="{gy+6}" x2="{w*0.10}" y2="{gy-8}"/></g>
        <path d="M{w*0.135},{gy-58} Q{w*0.10},{gy-24} {w*0.135},{gy-10} Q{w*0.17},{gy-24} {w*0.135},{gy-58}" fill="#F97316"/>
        <path d="M{w*0.135},{gy-38} Q{w*0.115},{gy-18} {w*0.135},{gy-10} Q{w*0.155},{gy-18} {w*0.135},{gy-38}" fill="#FACC15"/>
        <circle cx="{w*0.07}" cy="{gy+16}" r="13" fill="#8A6B48"/><circle cx="{w*0.66}" cy="{gy+20}" r="17" fill="#8A6B48"/>"""
    if tid == "A8":  # ghibli sky
        return f"""<rect width="100%" height="100%" fill="#BFE3F7"/>
        <g fill="#FFFFFF"><ellipse cx="{w*0.18}" cy="{h*0.18}" rx="{w*0.13}" ry="{h*0.07}"/><ellipse cx="{w*0.78}" cy="{h*0.14}" rx="{w*0.16}" ry="{h*0.08}"/><ellipse cx="{w*0.55}" cy="{h*0.26}" rx="{w*0.10}" ry="{h*0.05}"/></g>
        <path d="M0,{gy} Q{w*0.3},{h*0.60} {w*0.55},{gy} T{w},{gy} V{h} H0 Z" fill="#7FB069"/>
        <circle cx="{w*0.88}" cy="{h*0.16}" r="{h*0.055}" fill="#FDE68A"/>"""
    if tid == "A9":  # voxel blocks
        blocks = "".join(f'<rect x="{w*x}" y="{gy-h*hh}" width="{w*0.09}" height="{h*hh}" fill="{c}" stroke="#0F172A" stroke-width="3"/>'
                         for x, hh, c in [(0.04,0.22,"#10B981"),(0.14,0.34,"#059669"),(0.78,0.28,"#F59E0B"),(0.88,0.18,"#10B981")])
        return f'<rect y="{gy}" width="{w}" height="{h-gy}" fill="#14532D"/>{blocks}'
    if tid == "B8":  # greek columns
        cols = "".join(f'<g fill="#E7DCC8" stroke="#854D0E" stroke-width="3"><rect x="{w*x}" y="{h*0.18}" width="{w*0.045}" height="{gy-h*0.18}"/><rect x="{w*x-8}" y="{h*0.14}" width="{w*0.045+16}" height="{h*0.04}"/></g>'
                       for x in (0.06,0.16,0.80,0.90))
        return f'<rect width="100%" height="100%" fill="#3A2A1A"/><circle cx="{w*0.5}" cy="{h*0.2}" r="{h*0.09}" fill="#FACC15" opacity="0.85"/><rect y="{gy}" width="{w}" height="{h-gy}" fill="#292019"/>{cols}'
    if tid == "A6":  # streetlight
        return f"""<rect width="100%" height="100%" fill="#120D1A"/>
        <path d="M{w*0.78},{h*0.08} L{w*0.30},{gy} H{w*0.96} Z" fill="#F59E0B" opacity="0.20"/>
        <line x1="{w*0.80}" y1="{gy}" x2="{w*0.80}" y2="{h*0.10}" stroke="#F59E0B" stroke-width="6"/>
        <circle cx="{w*0.80}" cy="{h*0.10}" r="16" fill="#FDE68A"/><rect y="{gy}" width="{w}" height="{h-gy}" fill="#1B1326"/>"""
    if tid == "A5":  # historical building
        return f"""<rect width="100%" height="100%" fill="#F5ECD7"/>
        <g fill="#D9B96A" stroke="{ink}" stroke-width="3"><rect x="{w*0.06}" y="{h*0.34}" width="{w*0.20}" height="{gy-h*0.34}"/><path d="M{w*0.04},{h*0.34} L{w*0.16},{h*0.18} L{w*0.28},{h*0.34} Z" fill="#991B1B"/>
        <rect x="{w*0.76}" y="{h*0.28}" width="{w*0.16}" height="{gy-h*0.28}"/><path d="M{w*0.74},{h*0.28} L{w*0.84},{h*0.14} L{w*0.94},{h*0.28} Z" fill="#991B1B"/></g>
        <rect y="{gy}" width="{w}" height="{h-gy}" fill="#C9A876"/>"""
    if tid in ("A4", "B2"):  # cozy room: window + plant + rug
        return f"""<rect x="{w*0.07}" y="{h*0.16}" width="{w*0.15}" height="{h*0.26}" rx="14" fill="#FDE68A" stroke="{accent}" stroke-width="4"/>
        <line x1="{w*0.145}" y1="{h*0.16}" x2="{w*0.145}" y2="{h*0.42}" stroke="{accent}" stroke-width="3"/>
        <ellipse cx="{w*0.5}" cy="{gy+16}" rx="{w*0.30}" ry="{h*0.045}" fill="{accent}" opacity="0.18"/>
        <path d="M{w*0.86},{gy} q-24,-70 6,-104 M{w*0.86},{gy} q26,-64 54,-84 M{w*0.86},{gy} v-96" stroke="{accent2}" stroke-width="6" fill="none" stroke-linecap="round"/>
        <path d="M{w*0.825},{gy} h{w*0.07} l-8,{h*0.07} h-{w*0.054} Z" fill="{accent}"/>"""
    if tid == "A7" or tid == "B6":  # street
        return f"""<g fill="{card}" stroke="{ink}" stroke-width="3"><rect x="{w*0.04}" y="{h*0.30}" width="{w*0.16}" height="{gy-h*0.30}"/><rect x="{w*0.82}" y="{h*0.24}" width="{w*0.14}" height="{gy-h*0.24}"/></g>
        <rect y="{gy}" width="{w}" height="{h-gy}" fill="{accent2}" opacity="0.35"/>
        <circle cx="{w*0.88}" cy="{h*0.14}" r="{h*0.05}" fill="#FACC15" stroke="{ink}" stroke-width="3"/>"""
    if tid == "B7":  # pixel theater
        px = "".join(f'<rect x="{w*x}" y="{h*y}" width="18" height="18" fill="{c}"/>'
                     for x,y,c in [(0.08,0.2,"#38BDF8"),(0.12,0.28,"#F472B6"),(0.86,0.2,"#F472B6"),(0.82,0.3,"#38BDF8"),(0.5,0.12,"#FACC15")])
        return f'<rect width="100%" height="100%" fill="#141824"/><rect y="{gy}" width="{w}" height="{h-gy}" fill="#1E2436"/>{px}<rect x="0" width="{w*0.05}" height="{h}" fill="#7F1D1D"/><rect x="{w*0.95}" width="{w*0.05}" height="{h}" fill="#7F1D1D"/>'
    if tid == "B3":  # retro tv glow
        return f'<rect width="100%" height="100%" fill="#111316"/><ellipse cx="{w*0.5}" cy="{h*0.48}" rx="{w*0.34}" ry="{h*0.36}" fill="#E9EAEA" opacity="0.07"/><rect y="{gy}" width="{w}" height="{h-gy}" fill="#181B20"/>'
    if tid == "B4":  # thriller shadow door light
        return f'<rect width="100%" height="100%" fill="#0D1014"/><path d="M{w*0.78},{h*0.12} H{w*0.92} V{gy} H{w*0.78} Z" fill="#F8F5ED" opacity="0.16"/><rect y="{gy}" width="{w}" height="{h-gy}" fill="#14181F"/>'
    if tid == "A2":  # studio UI cards (tech template: UI is on-topic)
        return f"""<g fill="#FFFFFF" stroke="{accent}" stroke-width="3"><rect x="{w*0.06}" y="{h*0.18}" width="{w*0.17}" height="{h*0.20}" rx="16"/><rect x="{w*0.78}" y="{h*0.22}" width="{w*0.15}" height="{h*0.16}" rx="16"/></g>
        <circle cx="{w*0.145}" cy="{h*0.28}" r="20" fill="{accent}" opacity="0.5"/><rect x="{w*0.81}" y="{h*0.28}" width="{w*0.09}" height="10" rx="5" fill="{accent2}" opacity="0.6"/>"""
    if tid == "A1":  # bold metaphor: red sun / blue wave
        return f'<circle cx="{w*0.84}" cy="{h*0.20}" r="{h*0.09}" fill="{accent}"/><path d="M0,{gy+10} Q{w*0.2},{gy-26} {w*0.4},{gy+10} T{w*0.8},{gy+10} T{w*1.2},{gy+10}" fill="none" stroke="{accent2}" stroke-width="8"/>'
    if tid == "B5":  # stage spotlight
        return f'<path d="M{w*0.5},0 L{w*0.22},{gy} H{w*0.78} Z" fill="{accent2}" opacity="0.14"/><rect y="{gy}" width="{w}" height="{h-gy}" fill="{ink}" opacity="0.08"/>'
    # B1 / B9 paper: faint grid + one red emphasis circle (diagram templates)
    grid = "".join(f'<line x1="{x}" y1="0" x2="{x}" y2="{h}" stroke="{ink}" stroke-width="1" opacity="0.05"/>' for x in range(64, w, 64))
    return f'{grid}<circle cx="{w*0.80}" cy="{h*0.26}" r="{h*0.085}" fill="none" stroke="{accent}" stroke-width="5"/>'

def build_procedural_stickman_svg(slide: dict[str, Any], template: dict[str, Any], width: int, height: int) -> str:
    """Create crisp style-authentic vector stickman + prop artwork as backdrop."""
    m = template.get("motion", {})
    tid = template.get("id", "B1")
    bg = m.get("bg", "#FDFDFC")
    ink = m.get("text_color", "#191916")
    accent = m.get("accent", "#DC2626")
    accent2 = m.get("accent2", "#0284C7")
    pose = slide.get("stickman_pose", "explaining")

    dark_bg = bg.lower() in ("#111316", "#0d1014", "#120d1a", "#141824", "#0f172a", "#1c1612")
    head_fill = bg if tid == "A1" else ("#FDFBF7" if not dark_bg else "#E9EAEA")
    cx = width * 0.5
    cy = height * 0.54
    scale = min(width, height) / 620.0

    if pose == "celebrating":
        l_arm, r_arm = "M 0 -55 L -62 -115", "M 0 -55 L 62 -115"
        mouth = f'<path d="M -14 -115 Q 0 -98 14 -115" fill="none" stroke="{ink}" stroke-width="4" stroke-linecap="round"/>'
    elif pose == "shocked":
        l_arm, r_arm = "M 0 -55 L -52 -85 L -34 -120", "M 0 -55 L 52 -85 L 34 -120"
        mouth = f'<ellipse cx="0" cy="-110" rx="8" ry="11" fill="{ink}"/>'
    elif pose == "thinking":
        l_arm, r_arm = "M 0 -55 L -48 -15 L -28 20", "M 0 -55 L 44 -70 L 18 -100"
        mouth = f'<line x1="-10" y1="-110" x2="10" y2="-112" stroke="{ink}" stroke-width="4" stroke-linecap="round"/>'
    elif pose == "pointing":
        l_arm, r_arm = "M 0 -55 L -48 -20", "M 0 -55 L 78 -78"
        mouth = f'<path d="M -12 -113 Q 0 -103 12 -113" fill="none" stroke="{ink}" stroke-width="4" stroke-linecap="round"/>'
    else:
        l_arm, r_arm = "M 0 -55 L -58 -35 L -42 -68", "M 0 -55 L 64 -48"
        mouth = f'<path d="M -11 -113 Q 0 -104 11 -113" fill="none" stroke="{ink}" stroke-width="4" stroke-linecap="round"/>'

    scene = _template_scene_svg(tid, width, height, m)
    extra_char = ""
    if tid == "A3":
        extra_char = f'<path d="M -30 -146 L -40 -172 L -18 -158 L -12 -182 L 0 -162 L 12 -184 L 18 -160 L 36 -174 L 30 -144" fill="none" stroke="{ink}" stroke-width="4" stroke-linecap="round"/>'
    elif tid in ("B1", "A7"):
        extra_char = f'<path d="M -8 -164 Q -18 -188 -2 -184 M 4 -165 Q 14 -192 22 -178" fill="none" stroke="{ink}" stroke-width="3.5" stroke-linecap="round"/>'
    elif tid == "A2":
        extra_char = f'<path d="M -34 -140 C -36 -178, 36 -178, 34 -140 Z" fill="#EF4444" stroke="{ink}" stroke-width="3.5"/>'
    elif tid == "A6":
        extra_char = f'<path d="M -36 -138 C -38 -176, 38 -176, 36 -138 L 24 -146 C 18 -164, -18 -164, -24 -146 Z" fill="#F97316" stroke="{ink}" stroke-width="3"/>'
    elif tid == "B4":
        extra_char = f'<circle cx="-48" cy="-20" r="9" fill="#FFFFFF" stroke="{ink}" stroke-width="3"/><circle cx="64" cy="-48" r="9" fill="#FFFFFF" stroke="{ink}" stroke-width="3"/>'

    head_shape = (
        f'<rect x="-34" y="-164" width="68" height="68" rx="6" fill="{head_fill}" stroke="{ink}" stroke-width="4.5"/>'
        if tid in ("A9", "B7")
        else f'<circle cx="0" cy="-130" r="36" fill="{head_fill}" stroke="{ink}" stroke-width="4.5"/>'
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <rect width="100%" height="100%" fill="{bg}"/>
  {scene}
  <ellipse cx="{cx}" cy="{cy + 95 * scale}" rx="{110 * scale}" ry="{16 * scale}" fill="{ink}" opacity="0.10"/>
  <g transform="translate({cx}, {cy}) scale({scale * 1.15})">
    {('<path d="M -20 -88 L 20 -88 L 26 22 L -26 22 Z" fill="#B45309" stroke="'+ink+'" stroke-width="3.5"/><circle cx="-9" cy="-52" r="5" fill="#451A03"/><circle cx="10" cy="-30" r="4.5" fill="#451A03"/><circle cx="-4" cy="-8" r="4" fill="#451A03"/>' if tid=="A3" else '<path d="M -20 -88 L 20 -88 L 26 22 L -26 22 Z" fill="#991B1B" stroke="'+ink+'" stroke-width="3.5"/>' if tid=="A5" else '<path d="M -20 -88 L 20 -88 L 26 22 L -26 22 Z" fill="#FEF3C7" stroke="'+ink+'" stroke-width="3.5"/>' if tid=="B8" else '<path d="M 0 -92 L 0 5" stroke="'+ink+'" stroke-width="5.5" stroke-linecap="round"/>')}
    <path d="M 0 5 L -34 78 M 0 5 L 34 78" stroke="{ink}" stroke-width="5.5" stroke-linecap="round"/>
    <path d="{l_arm} M {r_arm}" fill="none" stroke="{ink}" stroke-width="5.5" stroke-linecap="round"/>
    {head_shape}
    <ellipse cx="-11" cy="-134" rx="3.5" ry="5.5" fill="{ink}"/>
    <ellipse cx="11" cy="-134" rx="3.5" ry="5.5" fill="{ink}"/>
    {mouth}
    {extra_char}
  </g>
</svg>"""


def generate_slide_image_with_status(
    slide: dict[str, Any],
    template: dict[str, Any],
    ratio: str,
    out_path: Path,
    image_provider: str = "builtin",
    api_key: str = "",
    uploaded_path: Path | None = None,
) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if uploaded_path and uploaded_path.exists():
        out_path.write_bytes(uploaded_path.read_bytes())
        return out_path, "uploaded_photo"

    w, h = _ratio_to_image_dims(ratio)
    prompt = slide.get("image_prompt", "Minimalist stick figure illustration")
    provider = (image_provider or "builtin").lower().strip()
    last_err = ""

    if provider == "gemini" and api_key.strip():
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash-exp-image-generation:generateContent?key={urllib.parse.quote(api_key.strip())}"
            resp = _http_post_json(
                url,
                headers={},
                payload={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"responseModalities": ["IMAGE", "TEXT"]},
                },
                timeout=60,
            )
            for cand in resp.get("candidates", []):
                for part in cand.get("content", {}).get("parts", []):
                    inline = part.get("inlineData")
                    if inline and inline.get("data"):
                        png_path = out_path.with_suffix(".png")
                        png_path.write_bytes(base64.b64decode(inline["data"]))
                        return png_path, f"{provider}_image"
        except Exception as exc:
            last_err = str(exc)[:160]

    if provider in ("openai", "apimart") and api_key.strip():
        try:
            size = "1536x1024" if ratio == "16:9" else ("1024x1536" if ratio == "9:16" else "1024x1024")
            base = PROVIDER_DEFAULTS.get(provider, {}).get("base_url", "https://api.openai.com/v1").rstrip("/")
            resp = _http_post_json(
                f"{base}/images/generations",
                headers={"Authorization": f"Bearer {api_key.strip()}"},
                payload={"model": "gpt-image-1" if provider == "openai" else "dall-e-3", "prompt": prompt, "size": size, "n": 1},
                timeout=75,
            )
            item = resp.get("data", [{}])[0]
            if item.get("b64_json"):
                png_path = out_path.with_suffix(".png")
                png_path.write_bytes(base64.b64decode(item["b64_json"]))
                return png_path, f"{provider}_image"
            if item.get("url"):
                png_path = out_path.with_suffix(".png")
                png_path.write_bytes(_http_get_bytes(item["url"], timeout=45))
                return png_path, f"{provider}_image"
        except Exception as exc:
            last_err = str(exc)[:160]

    if provider == "pollinations":
      for attempt in range(2):
        try:
            encoded = urllib.parse.quote(prompt[:420])
            url = f"https://image.pollinations.ai/prompt/{encoded}?width={w}&height={h}&nologo=true&seed={slide.get('id', 1) * 97 + attempt * 131}"
            data = _http_get_bytes(url, timeout=60)
            if len(data) > 5000 and (data[:3] == b"\xff\xd8\xff" or data[:8] == b"\x89PNG\r\n\x1a\n"):
                jpg_path = out_path.with_suffix(".jpg")
                jpg_path.write_bytes(data)
                return jpg_path, "pollinations_free_image"
            last_err = "free image endpoint returned non-image data"
        except Exception as exc:
            last_err = str(exc)[:160]

    svg_path = out_path.with_suffix(".svg")
    svg_path.write_text(build_procedural_stickman_svg(slide, template, w, h), encoding="utf-8")
    status = "builtin_template_art" if provider in ("builtin", "") else f"builtin_fallback_after_{provider}_error: {last_err}"
    return svg_path, status


def generate_slide_image(slide, template, ratio, out_path, image_provider="builtin", api_key="", uploaded_path=None):
    path, _status = generate_slide_image_with_status(slide, template, ratio, out_path, image_provider, api_key, uploaded_path)
    return path


async def _edge_tts_to_file(text: str, voice: str, mp3_path: Path) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(str(mp3_path))


def get_media_duration(file_path: Path) -> float:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(file_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return float(res.stdout.strip())


def generate_slide_audio_with_status(
    text: str,
    voice: str,
    out_mp3: Path,
    tts_provider: str = "edge",
    openai_key: str = "",
) -> float:
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    clean_text = text.strip()
    if not clean_text or voice == "none" or tts_provider == "none":
        # duration still follows the script even without voice
        return max(2.2, estimate_duration_seconds(clean_text)), "no_voice_selected"

    if tts_provider == "openai" and openai_key.strip():
        try:
            body = json.dumps({"model": "tts-1", "input": clean_text, "voice": voice or "alloy"}).encode("utf-8")
            req = urllib.request.Request(
                "https://api.openai.com/v1/audio/speech",
                data=body,
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {openai_key.strip()}"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=45) as resp:
                out_mp3.write_bytes(resp.read())
            return get_media_duration(out_mp3), "openai_tts"
        except Exception as exc:
            last_err = str(exc)[:160]

    last_err = ""
    chosen_voice = voice if voice and voice != "none" else (
        "bn-BD-NabanitaNeural" if detect_language(clean_text) == "bn" else "en-US-BrianNeural"
    )
    tts_text = re.sub(r"\s+", " ", clean_text).strip(" \t\r\n.,!?।")
    if not tts_text:
        return 4.0

    for attempt in range(3):
        try:
            asyncio.run(_edge_tts_to_file(tts_text, chosen_voice, out_mp3))
            if out_mp3.exists() and out_mp3.stat().st_size > 200:
                return get_media_duration(out_mp3), f"edge_tts:{chosen_voice}"
        except Exception as exc:
            last_err = str(exc)[:200]
            if out_mp3.exists():
                out_mp3.unlink(missing_ok=True)
            if attempt == 1 and chosen_voice != "en-US-BrianNeural" and detect_language(tts_text) != "bn":
                chosen_voice = "en-US-BrianNeural"

    # Explicit fallback: caller must surface this, never silent
    est_words = max(4, len(tts_text.split()))
    return round(max(3.2, min(12.0, est_words * 0.42)), 2), f"voice_failed_no_audio: {last_err or 'TTS unreachable'}"


def generate_slide_audio(text, voice, out_mp3, tts_provider="edge", openai_key=""):
    dur, _status = generate_slide_audio_with_status(text, voice, out_mp3, tts_provider, openai_key)
    return dur


def split_semantic_captions(narration: str, start_time: float, duration: float) -> list[dict[str, Any]]:
    """Split a scene's narration into crisp single-line semantic captions."""
    text = re.sub(r"\s+", " ", narration).strip()
    if not text:
        return []

    words = text.split(" ")
    phrases: list[str] = []
    cur: list[str] = []
    for w in words:
        cur.append(w)
        char_len = sum(len(x) + 1 for x in cur)
        ends_clause = w.endswith((",", ".", "!", "?", "।", ";", "—", ":"))
        if len(cur) >= 7 or char_len >= 42 or (ends_clause and len(cur) >= 3):
            phrases.append(" ".join(cur))
            cur = []
    if cur:
        if len(cur) == 1 and phrases:
            phrases[-1] += " " + cur[0]
        else:
            phrases.append(" ".join(cur))

    total_chars = max(1, sum(len(p) for p in phrases))
    cues: list[dict[str, Any]] = []
    cursor = start_time
    for p in phrases:
        seg_dur = duration * (len(p) / total_chars)
        cues.append({
            "start": round(cursor, 3),
            "end": round(cursor + seg_dur, 3),
            "text": p,
        })
        cursor += seg_dur
    if cues:
        cues[-1]["end"] = round(start_time + duration, 3)
    return cues
