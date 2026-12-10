# Jaanu Bridge — Original Look (DEFAULT Generate mode)

Shoyeb's deal: **script dao, Generate chap dao, original template look-e video
pao.** Templates are already in the tool; output must be same-to-same as the
original template preview. Generic empty vector stages were REJECTED
("amon keno, tools er moto orginal lagbe") — that look is Draft/Quick only.

## Two modes (UI wording is locked to this meaning)

| Mode | UI label | Who builds | Look |
|---|---|---|---|
| **Original Look (DEFAULT)** | ⭐ Original Look — Jaanu banabe | Jaanu, via this bridge | Original template look, per `BUILD-SPEC.md` |
| Draft / Quick | ⚡ Draft / Quick — tool nije quick banabe | Tool itself, locally (free API / offline) | Generic draft, labelled DRAFT — **not** original look |

Defaults: fresh install AND existing users (settings v3 migration, one-time)
get `bridge_enabled: true`. Keys and other settings are preserved by the
migration. If Shoyeb explicitly picks Draft/Quick afterwards, that choice
sticks — the migration never re-runs (settings_version stays 3).
`POST /api/generate` with no `engine_mode` follows settings (= bridge);
the UI always sends `engine_mode` explicitly (`bridge` | `local`) and the
response/job/result carry `mode: original_look_jaanu_bridge | draft_quick`.

## Transport (no token needed)

Plain git using existing logins on both sides. The tool folder is a clone of
the fork (`itsshoyeb7-eng/stickman-motion-studio`); Generate writes
`queue/<job_id>.json`, commits and pushes with his PC's git credentials;
Jaanu's VM pulls, builds, pushes result + mp4
(`queue/results/<job_id>.mp4`, must be <90MB or use a release/link URL);
the tool polls (`git pull`) and plays it. First time only: if git asks to
log in, run `git push` once in the tool folder and log in — after that
Generate just works. `settings.json` is gitignored and never committed.

Known limit: uploaded voice/photo files are named in the job
(`voice_file`, `uploaded_files`) but the files themselves are NOT yet
transferred through the queue — Jaanu must flag that in `warnings` and use
verified TTS / generated scenes instead, never silently pretend.

## Job schema (queue/<job_id>.json)

`job_id, status=queued, mode=original_look_jaanu_bridge,
build_spec=tools/jaanu_bridge/BUILD-SPEC.md,
preview_reference=style-previews/<id>.jpg, script, template_id, ratio,
language, voice, voice_file, uploaded_files[],
estimated_duration_seconds, created_at`

## Result schema (queue/<job_id>.result.json)

`job_id, status=building|done|failed, download_url, mp4_path,
duration_seconds, voice_status, image_status, warnings[], slides[]`
(failed: `reason`)

## Build rules for Jaanu — read BUILD-SPEC.md, it is the contract

`tools/jaanu_bridge/BUILD-SPEC.md` has the per-template spec for ALL 18
templates (preview reference, palette, caption style, character/clothing,
props/setting, composition, do/don't) generated from
`github_collector.py` profiles. Headlines:

- Scene images generated from the template preview reference, rich
  full-frame scene, character large. Builtin generic art is NOT acceptable
  for bridge builds. READ every generated image; reject style drift.
- Captions: NO subtitle background in ANY template (global locked rule) —
  bold template-coloured text + contrasting outline/stroke + soft shadow
  only; no pill/box/bar/band/card/dialog box/underline, whatever the
  `caption_style` name says. (A3 example: `#2B2118` text + `#EFE3CC` stroke.)
- Output: Full HD by default — 16:9 1920x1080, 9:16 1080x1920, other ratios
  1080px short side; libx264 crf 17-18, yuv420p, faststart.
- Motion: sub-pixel affine zoom 1.02 -> 1.12 only; never zoompan jitter;
  no idle sway/bob/shake. Frame-diff smoothness check before delivery.
- Duration follows script/voice length. No fixed cap, no silence padding.
- Voice: supplied voice if given, else verified TTS; failure stated in result.
- Encode: Full HD (above), explicit `-map 0:v -map 1:a`, crf 17-18, yuv420p, faststart; verify
  moov before mdat (iPhone playback).
- Reference build: `~/workspace/stickman-motion-studio-test/a3-v3/build_v3.py`
  (A3 v3, accepted "chole").

## Watcher (Jaanu's VM)

```
python3 tools/jaanu_bridge/watcher.py --repo ~/workspace/stickman-motion-studio --pull list
python3 tools/jaanu_bridge/watcher.py --repo . claim <job_id> --push
python3 tools/jaanu_bridge/watcher.py --repo . complete <job_id> --mp4 <file.mp4> --duration 62 --push
python3 tools/jaanu_bridge/watcher.py --repo . fail <job_id> --reason "..." --push
```

Idempotent: jobs with a result file are skipped on claim.
