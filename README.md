# Stickman Motion Studio

Automated stickman & photo-slide animation studio powered by GitHub frame templates (`A1`–`A9`, `B1`–`B9` from [`kaomei/stickman-video-director`](https://github.com/kaomei/stickman-video-director)), multi-provider AI script direction, Edge-TTS voiceover, 2-bone IK stickman animation, and 30fps Playwright + FFmpeg video rendering.

## Features
- **GitHub Template Collector (`github_collector.py`)**: Paste any compatible GitHub repository link to collect frame templates, animated previews, and fonts.
- **Auto Scene & In-Frame Animation Director (`ai_director.py`)**: Automatically determines scene count, animated multi-card builds, comparison splits, and character poses from your topic or script.
- **Universal AI API Support**: Connect **Muse AI**, **Google Gemini**, **OpenAI**, **Groq**, **OpenRouter**, **APIMart**, **Anthropic Claude**, **Custom OpenAI-Compatible**, or **Direct Free AI / Offline Smart Mode**.
- **30fps Motion Renderer (`motion_renderer.py` + `slide_stage.html`)**: Supports `16:9`, `9:16`, `1:1`, and `4:5` aspect ratios at **Full HD by default** (1920×1080 / 1080×1920 / 1080px short side, crf 18, faststart, yuv420p), captions with **no subtitle background in any template** (bold text + outline + soft shadow only), Bangla & English typography, 2-bone IK stickman acting, and procedural SFX + Edge-TTS audio mixing.

## Quickstart
```bash
pip install -r requirements.txt
python studio_app.py
```
Open `http://127.0.0.1:8765` in your browser (or double-click `start_studio.bat` on Windows).
