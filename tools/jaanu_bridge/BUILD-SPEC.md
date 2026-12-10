# BUILD-SPEC — Original Look builds (Jaanu Bridge)

**This is the contract for every bridge build.** Shoyeb's expectation, verbatim
sense: templates are already in the tool, output must come same-to-same as the
original template, his only job is giving the script. He REJECTED generic
empty vector stages ("amon keno, tools er moto orginal lagbe"). The offline
Draft/Quick renderer is NOT the original look and must never be shipped as a
bridge result.

## Reference method (proven: A3 v3, accepted "chole")

Reference build script: `~/workspace/stickman-motion-studio-test/a3-v3/build_v3.py`
(Jaanu's VM). Generalise it per template:

1. **Look at the preview first.** Open `style-previews/<id>.jpg` (lowercase,
   e.g. `a3.jpg`, `b6.jpg`; source on Jaanu's VM:
   `~/workspace/custom-skills/directing-stickman-videos/assets/style-previews/`).
   The preview IS the target look: rich, full-frame scene — not an empty stage.
2. **Generate scene images from the preview reference** — one rich full-frame
   scene image per script beat/shot, using the preview as style reference +
   the template's `image_prompt_style` below + the beat's action. Character
   LARGE in frame, setting/props filling the whole frame. No text in image.
3. **READ every generated image** before using it. Reject/regenerate: wrong
   clothing, wrong palette, tiny character, empty background, extra limbs,
   baked-in text/watermark, style drift from preview.
4. **Motion = sub-pixel affine zoom only:** PIL `Image.AFFINE` resample
   BICUBIC, zoom 1.02 -> 1.12 across the shot (centre crop), rendered frame
   by frame at 30fps into ffmpeg rawvideo pipe. **Never `zoompan`** (jitter).
   No idle sway, no bob, no shake, no float — character/scene holds, only
   the slow push-in moves. Hard cuts between shots.
5. **Smoothness check:** frame-diff consecutive frames (mean abs diff should
   be small and even; spikes = jitter/shake — fix before delivery). Also
   extract and READ check frames (start/middle/end) at full size.
6. **Duration follows script/voice.** One shot per narration beat; shot
   duration = that beat's voice duration. No fixed cap, no silence padding,
   no stretching voice to a preset length.
7. **Voice:** supplied voice file if given; else verified TTS voice (check it
   actually resolves — a silent/wrong-voice fallback must be stated in the
   result `voice_status`/`warnings`, never shipped silent).
8. **Captions: NO background, any template** (global locked rule below).
   Caption text = narration beat, readable, never overflowing, Bangla font
   verified on a rendered frame.
9. **Encode — Full HD by default:** 16:9 = **1920x1080**, 9:16 = **1080x1920**,
   other ratios at a 1080px short side (1:1 = 1080x1080, 4:5 = 1080x1350).
   Explicit stream mapping `-map 0:v -map 1:a` (never rely on ffmpeg default
   audio pick), libx264 `-crf 17`–`18`, `-pix_fmt yuv420p`,
   `-movflags +faststart`.
   **Verify moov before mdat** (ftyp, moov, mdat) so it plays on iPhone.
   Verify final duration + audio present (ffprobe) and READ a contact sheet
   of final frames vs the preview before completing the job.
10. **Result:** `queue/<job_id>.result.json` via watcher `complete` with
    honest `voice_status`, `image_status`, `warnings[]`, duration. If the
    look cannot be matched, say so in warnings — do not pass off draft art.

### Locked caption rule — GLOBAL, all 18 templates (Shoyeb, 2026-12-10)
**NO subtitle background in ANY template.** No pill, box, bar, band, card,
banner, dialog box or underline behind/under the caption — whatever the
template's `caption_style` name says (`ivory_pill`, `hud_box`,
`b7_pixel_dialog`, `scroll_banner`, `b1_paper_band`, ... all render bg-less;
the style name now only picks colours). A8's ivory pill is gone too.

Caption = **bold template-coloured text + contrasting outline/stroke + soft
shadow only**:
- Light scenes: dark text, thick light stroke tinted with the template bg,
  soft dark shadow.
- Dark scenes: light text, thick near-black stroke, soft black shadow
  (template glow tints allowed: A9 emerald, B7 sky, B3 bloom, B8 gold
  gradient fill with dark stroke).
- Wrap max 2 lines, font auto-shrinks to fit, gentle fade-in, centred near
  the bottom. Readable over busy artwork — verify on a rendered frame; if a
  caption is not readable, thicken stroke/shadow, never add a background.
- Example (A3, original locked case): dark brown **#2B2118** text + cream
  **#EFE3CC** stroke. Reference: A3 v3 PIL caption — HindSiliguri-SemiBold
  34px at 1280x720 design size (scale with output: ~51px at 1920x1080),
  stroke_width=3 at design size, centred ~54px from bottom, fade-in.
- Tool implementation: `slide_stage.html` `drawCaption` (colour spec table,
  no background shapes); bridge builds must match this rule in PIL/ffmpeg.

### Locked output rule — Full HD default (Shoyeb, 2026-12-10)
Default output is Full HD: 16:9 1920x1080, 9:16 1080x1920, 1:1 1080x1080,
4:5 1080x1350 (1080px short side). Encoder libx264 crf 17-18, yuv420p,
faststart (moov before mdat). Scene images generated/built at output
resolution, not upscaled from 720p. A lower-res draft is only ever an
explicit choice, never the default.

### Composition rules (all 18)
- Full-frame rich scene: background/setting/props reach every edge.
- Character large (roughly 45-75% of frame height in story templates;
  landscape/B8-style may be smaller only if preview shows that).
- One clear action/idea per shot; pose must read (sitting looks sitting,
  shocked looks shocked).
- Same character design/clothing in every shot of one video.
- No thumbnail, no "Part 1/2" text in video, no channel name burned in.

---

## A1 — Classic Black & White (Model Engine)

- **Preview reference:** `style-previews/a1.jpg` — match this look.
- **Good for:** Science concepts, personal growth, business explainers. Pure black or pure white backdrop with bold ink lines and crisp red/blue/gold visual metaphors.
- **Palette:** bg `#FFFFFF`, text `#111111`, muted `#52525B`,
  accent `#E11D48`, accent2 `#0284C7`, card bg `#F8FAFC`,
  card border `#111111` (4px, radius 18).
- **Character/clothing:** Hollow round head, plain black-ink stick body, NO clothing colour blocks; expression carries the beat.
- **Props/setting:** One bold visual-metaphor prop per scene (red/blue/gold), drawn large; pure white void is the set — but prop + character must fill the frame, never tiny in empty white.
- **Composition:** full-frame rich scene per preview; character large;
  motion preset `ken_burns_crisp`, transition `ink_wipe`,
  fx `none` — realise as smooth sub-pixel zoom + hard cuts (no sway/shake).
- **Caption:** `clean_band` — clean_band: ink bold text, soft white stroke + soft shadow, NO pill/box/background. Title font `ArchivoBlack`,
  caption font `NotoSans`. Caption font: template font_caption (Bangla text must use a Bangla-capable font, e.g. Hind Siliguri/Noto Sans Bengali — never tofu).
- **Image prompt style (base, add beat action):** "Minimalist 2D stick figure illustration on a pure flat white background, crisp uniform black ink outlines, hollow round head, vivid red and electric blue accent props, high-contrast editorial explainer metaphor, no gradients, no text."
- **Do/Don't:** Do: high-contrast editorial metaphor, selective red/blue only. Don't: gradients, grey washes, extra colours, cluttered props.

## A2 — Modern Pop (Model Engine)

- **Preview reference:** `style-previews/a2.jpg` — match this look.
- **Good for:** AI tools, tech products, colorful adventures. Crisp studio white with faint perspective grid, cyan glass UI, or vivid modern scenes with snappy motion.
- **Palette:** bg `#F8FAFC`, text `#0F172A`, muted `#475569`,
  accent `#06B6D4`, accent2 `#2563EB`, card bg `#FFFFFF`,
  card border `#06B6D4` (3px, radius 22).
- **Character/clothing:** Red beanie + yellow shirt, clean modern stick figure, friendly proportions.
- **Props/setting:** Bright white studio with faint perspective grid floor, glowing cyan holographic UI cards/panels floating beside character, modern tech props (phone, chart, robot).
- **Composition:** full-frame rich scene per preview; character large;
  motion preset `tech_parallax`, transition `slide_snap`,
  fx `cyan_glow` — realise as smooth sub-pixel zoom + hard cuts (no sway/shake).
- **Caption:** `glass_pill` — glass_pill: dark navy bold text, pale cyan-white stroke + soft shadow, NO pill/background. Title font `Nunito`,
  caption font `NotoSans`. Caption font: template font_caption (Bangla text must use a Bangla-capable font, e.g. Hind Siliguri/Noto Sans Bengali — never tofu).
- **Image prompt style (base, add beat action):** "Modern 2D minimalist stick-figure character wearing a red beanie and yellow shirt in a bright high-key white studio space with glowing cyan holographic UI cards, clean lines, smooth 2D animation look, no text."
- **Do/Don't:** Do: snappy pop-ins, cyan glow accents. Don't: dark backgrounds, hand-drawn roughness, muted colours.

## A3 — Prehistoric Cave (Model Engine)

- **Preview reference:** `style-previews/a3.jpg` — match this look.
- **Good for:** Workplace satire, dark comedy, fables. Rough hand-drawn lines, earthy cave-wall parchment textures, and broad comedic reactions.
- **Palette:** bg `#EFE3CC`, text `#2B2118`, muted `#6B543E`,
  accent `#C2410C`, accent2 `#854D0E`, card bg `#E7D6B8`,
  card border `#3B2818` (5px, radius 14).
- **Character/clothing:** Expressive white round head, spiky hair tufts, animal-hide tunic (brown with dark spots), bare stick limbs; big comedic reactions.
- **Props/setting:** FULL cave scene every shot: rough stone cave wall filling frame, campfire with logs/flames, bones, stone tools, cave paintings, warm earthy light. Character LARGE in scene (accepted A3 v3: generated cave scene images).
- **Composition:** full-frame rich scene per preview; character large;
  motion preset `comic_punch`, transition `cross_cut`,
  fx `paper_vignette` — realise as smooth sub-pixel zoom + hard cuts (no sway/shake).
- **Caption:** `parchment_bar` — parchment_bar: NO caption background (global rule) — dark brown #2B2118 bold text + cream #EFE3CC stroke + soft shadow only. Title font `Caveat`,
  caption font `NotoSans`. Caption font: template font_caption (Bangla text must use a Bangla-capable font, e.g. Hind Siliguri/Noto Sans Bengali — never tofu).
- **Image prompt style (base, add beat action):** "Rough hand-drawn 2D prehistoric cave cartoon illustration, expressive white-headed stick figure in animal-hide tunic, earthy stone wall & campfire tones, bold irregular charcoal ink lines, comedic reaction, no text."
- **Do/Don't:** Do: rough charcoal ink, parchment/earth tones, comedic face. Don't: clean vector stage, empty beige background, subtitle BG, modern props unless script joke needs one.

## A4 — Cozy Storytelling (Model Engine)

- **Preview reference:** `style-previews/a4.jpg` — match this look.
- **Good for:** Everyday feelings, relationships, coming-of-age stories. Colorful everyday settings, gentle golden light, and warm relatable gestures.
- **Palette:** bg `#FAF5EC`, text `#2D241E`, muted `#78685B`,
  accent `#EA580C`, accent2 `#0D9488`, card bg `#FFFDF9`,
  card border `#D6C5B3` (3px, radius 24).
- **Character/clothing:** White-filled round head, dark stick limbs, soft simple everyday clothing in pastel tones.
- **Props/setting:** Warm sunlit real places: cafe table, station bench, bedroom, kitchen — furniture and props fill frame, golden light, plants/windows.
- **Composition:** full-frame rich scene per preview; character large;
  motion preset `cozy_drift`, transition `soft_fade`,
  fx `warm_particles` — realise as smooth sub-pixel zoom + hard cuts (no sway/shake).
- **Caption:** `ivory_pill` — ivory_pill: warm dark bold text, ivory/bg-tinted stroke + soft shadow, NO pill/background. Title font `Nunito`,
  caption font `NotoSans`. Caption font: template font_caption (Bangla text must use a Bangla-capable font, e.g. Hind Siliguri/Noto Sans Bengali — never tofu).
- **Image prompt style (base, add beat action):** "Cozy 2D cartoon storytelling scene, minimalist white-filled character with dark stick limbs in a warm sunlit cafe, station, or bedroom, soft pastel colors, gentle lighting, emotional everyday moment, no text."
- **Do/Don't:** Do: gentle emotional staging, pastel warmth. Don't: stark white void, harsh contrast, tech UI.

## A5 — Historical Cartoon (Model Engine)

- **Preview reference:** `style-previews/a5.jpg` — match this look.
- **Good for:** World history, past civilizations, everyday life in history. Bold ink outlines, expressive round heads, and colorful cel-shaded historical settings.
- **Palette:** bg `#F5ECD7`, text `#1E1B18`, muted `#5C5146`,
  accent `#B45309`, accent2 `#991B1B`, card bg `#FDF8EC`,
  card border `#1E1B18` (4px, radius 16).
- **Character/clothing:** Round white head in authentic period costume for the era in script (tunic/robe/uniform), bold ink outline.
- **Props/setting:** Rich historical architecture backdrop filling frame: columns, old streets, palace/market/ship per script, cel-shaded colour.
- **Composition:** full-frame rich scene per preview; character large;
  motion preset `lateral_pan`, transition `wipe_right`,
  fx `warm_vignette` — realise as smooth sub-pixel zoom + hard cuts (no sway/shake).
- **Caption:** `scroll_banner` — scroll_banner: dark bold text, parchment-cream stroke + soft shadow, NO banner/background. Title font `Anton`,
  caption font `NotoSans`. Caption font: template font_caption (Bangla text must use a Bangla-capable font, e.g. Hind Siliguri/Noto Sans Bengali — never tofu).
- **Image prompt style (base, add beat action):** "Colorful cel-shaded 2D historical cartoon illustration, round white-headed stick figure in authentic period costume, bold black ink outlines, rich historical architecture backdrop, playful contrast, no text."
- **Do/Don't:** Do: costume + architecture must read as the right era. Don't: modern clothing/props, plain backdrop.

## A6 — Amber Noir (Model Engine)

- **Preview reference:** `style-previews/a6.jpg` — match this look.
- **Good for:** Thrillers with twists, what-if stories, modern fables. Warm amber highlights and deep plum shadows creating cinematic mystery.
- **Palette:** bg `#120D1A`, text `#FEF3C7`, muted `#C4B5FD`,
  accent `#F59E0B`, accent2 `#EA580C`, card bg `#1B1326`,
  card border `#F59E0B` (3px, radius 16).
- **Character/clothing:** Figure in bright orange hoodie, face lit warm against shadow.
- **Props/setting:** Night street/room: dramatic golden amber streetlight pool, deep plum-black shadows, cinematic depth, silhouetted buildings/props.
- **Composition:** full-frame rich scene per preview; character large;
  motion preset `cinematic_push`, transition `amber_dissolve`,
  fx `amber_spotlight` — realise as smooth sub-pixel zoom + hard cuts (no sway/shake).
- **Caption:** `noir_subtitle` — noir_subtitle: warm cream bold text, dark stroke + soft shadow, NO box/background. Title font `Anton`,
  caption font `NotoSans`. Caption font: template font_caption (Bangla text must use a Bangla-capable font, e.g. Hind Siliguri/Noto Sans Bengali — never tofu).
- **Image prompt style (base, add beat action):** "Amber noir 2D animated illustration, figure in bright orange hoodie standing in dramatic golden amber streetlight against deep plum-black shadows, moody atmospheric depth, cinematic framing, no text."
- **Do/Don't:** Do: chiaroscuro amber vs plum, cinematic framing. Don't: bright daylight, flat even lighting, pastel.

## A7 — Rubber Hose Animation (Model Engine)

- **Preview reference:** `style-previews/a7.jpg` — match this look.
- **Good for:** Absurd comedy, everyday fables, music-led shorts. Vintage 1930s painted sets, sage & ivory palette, and springy elastic comedy.
- **Palette:** bg `#F4EFE0`, text `#26231F`, muted `#5E5A50`,
  accent `#C84B31`, accent2 `#6B8E78`, card bg `#FAF7EE`,
  card border `#26231F` (4px, radius 28).
- **Character/clothing:** 1930s rubber-hose: white round face, two curved hair tufts, fine-line body, elastic limbs, white gloves feel.
- **Props/setting:** Vintage painted street/room set: sage-green + ivory scenery, faded red accents, old-timey props (lamp post, gramophone, brick wall).
- **Composition:** full-frame rich scene per preview; character large;
  motion preset `rubber_bounce`, transition `spring_pop`,
  fx `vintage_grain` — realise as smooth sub-pixel zoom + hard cuts (no sway/shake).
- **Caption:** `vintage_card` — vintage_card: ink bold text, ivory stroke + soft shadow, NO card/background. Title font `ArchivoBlack`,
  caption font `Nunito`. Caption font: template font_caption (Bangla text must use a Bangla-capable font, e.g. Hind Siliguri/Noto Sans Bengali — never tofu).
- **Image prompt style (base, add beat action):** "1930s rubber hose 2D animation style, fine-line stick figure with white round face and two curved hair tufts, muted sage green and ivory vintage painted street scenery with faded red accents, elastic comedy pose, no text."
- **Do/Don't:** Do: springy elastic poses, painted-set texture, muted vintage palette. Don't: neon/modern UI, photoreal, harsh black.

## A8 — Studio Ghibli (Model Engine)

- **Preview reference:** `style-previews/a8.jpg` — match this look.
- **Good for:** Journeys, everyday adventures, stories about work. Textured gouache skies, sun-warmed landscapes, and lively cel-painted movement.
- **Palette:** bg `#E9F4FB`, text `#1E293B`, muted `#475569`,
  accent `#0284C7`, accent2 `#16A34A`, card bg `#F8FCFF`,
  card border `#38BDF8` (3px, radius 22).
- **Character/clothing:** Simple flat-coloured round-headed traveller, small against landscape but clearly readable, simple clothes + bag/hat as script needs.
- **Props/setting:** Hand-painted gouache landscape filling frame: deep blue sky, towering white clouds, sunlit coast/mountains/fields, textured brushwork.
- **Composition:** full-frame rich scene per preview; character large;
  motion preset `breeze_parallax`, transition `sky_fade`,
  fx `sunbeam_particles` — realise as smooth sub-pixel zoom + hard cuts (no sway/shake).
- **Caption:** `ivory_pill` — ivory_pill: dark slate bold text, pale sky/ivory stroke + soft shadow, NO pill/background (A8 pill removed by global rule). Title font `Nunito`,
  caption font `NotoSans`. Caption font: template font_caption (Bangla text must use a Bangla-capable font, e.g. Hind Siliguri/Noto Sans Bengali — never tofu).
- **Image prompt style (base, add beat action):** "Studio Ghibli inspired hand-painted gouache background with deep blue skies, towering white clouds, sunlit coastal or mountain scenery, featuring a simple flat-colored round-headed stick figure traveler, no text."
- **Do/Don't:** Do: sky/clouds dominate, warm sunlight, painterly texture. Don't: flat vector sky, grey/urban gloom, stick-figure-on-white.

## A9 — Voxel Sandbox (Model Engine)

- **Preview reference:** `style-previews/a9.jpg` — match this look.
- **Good for:** Short adventures, building puzzles, rescue missions. Block-built 3D worlds, quick geometric motion, and glowing sandbox mechanisms.
- **Palette:** bg `#0F172A`, text `#F8FAFC`, muted `#94A3B8`,
  accent `#10B981`, accent2 `#F59E0B`, card bg `#1E293B`,
  card border `#10B981` (4px, radius 8).
- **Character/clothing:** Cube-headed white figure, square eyes, blocky body.
- **Props/setting:** Sunlit voxel/block-built world filling frame: cube terrain, block trees/house, glowing emerald/amber mechanism blocks, isometric feel.
- **Composition:** full-frame rich scene per preview; character large;
  motion preset `voxel_step`, transition `block_wipe`,
  fx `none` — realise as smooth sub-pixel zoom + hard cuts (no sway/shake).
- **Caption:** `hud_box` — hud_box: white bold text, near-black stroke + emerald-glow soft shadow, NO HUD panel/background. Title font `ArchivoBlack`,
  caption font `NotoSans`. Caption font: template font_caption (Bangla text must use a Bangla-capable font, e.g. Hind Siliguri/Noto Sans Bengali — never tofu).
- **Image prompt style (base, add beat action):** "Colorful 3D voxel sandbox illustration, cube-headed white stick figure with square eyes in a sunlit block-built world with glowing emerald/amber mechanism blocks, crisp isometric lighting, no text."
- **Do/Don't:** Do: everything built of cubes, crisp game lighting. Don't: smooth curves/organic shapes, hand-drawn ink.

## B1 — Minimal Line Art (Code Engine)

- **Preview reference:** `style-previews/b1.jpg` — match this look.
- **Good for:** Educational explainers, science, product demos. Near-white paper (#FDFDFC) with faint 64px square grid, handwritten focal headings, and progressive ink strokes.
- **Palette:** bg `#FDFDFC`, text `#191916`, muted `#4C5A69`,
  accent `#DC2626`, accent2 `#1D4ED8`, card bg `#FFFFFF`,
  card border `#191916` (2.5px, radius 14).
- **Character/clothing:** Slender black-ink stick figure, two small top hair tufts, oval eyes; approved look: character LARGE beside content cards in EVERY shot.
- **Props/setting:** Near-white paper #FDFDFC, faint square grid, hand-drawn diagram props + cards beside the character (card per key point), selective warm yellow/red marker accents.
- **Composition:** full-frame rich scene per preview; character large;
  motion preset `hand_sketch_reveal`, transition `stroke_draw`,
  fx `hand_underline_arrow` — realise as smooth sub-pixel zoom + hard cuts (no sway/shake).
- **Caption:** `b1_paper_band` — b1_paper_band: ink bold text, paper-white stroke + soft shadow, NO band/pill/underline/background. Title font `Caveat`,
  caption font `NotoSans`. Caption font: template font_caption (Bangla text must use a Bangla-capable font, e.g. Hind Siliguri/Noto Sans Bengali — never tofu).
- **Image prompt style (base, add beat action):** "Clean hand-drawn minimal line art on pure near-white paper (#FDFDFC), slender black ink stick figure with two small top hair tufts and oval eyes, selective warm yellow and red marker accents, uncluttered explainer diagram, no text."
- **Do/Don't:** Do: cards beside text every shot, progressive ink-draw feel, lots of breathing room but character+cards fill frame. Don't: idle sway/bob (locked: none), photo scenes, heavy colour fills. NOTE: B1 crypto method is separate — only when Shoyeb says B1; this spec is the template look.

## B2 — Colorful Hand-Drawn (Code Engine)

- **Preview reference:** `style-previews/b2.jpg` — match this look.
- **Good for:** Sleep, habits, everyday psychology. Warm matte paper (#F4F0E5), fine ink contours, muted sage/terracotta scenes, and bg-less bold captions (text + stroke + shadow).
- **Palette:** bg `#F4F0E5`, text `#2B2622`, muted `#6B6156`,
  accent `#C26D4A`, accent2 `#5F7A61`, card bg `#F9F6EB`,
  card border `#2B2622` (2.5px, radius 18).
- **Character/clothing:** Round head, dot eyes, fine dark ink contour body, muted clothing tones.
- **Props/setting:** Warm matte cream paper #EFE9DC world: cozy room/outdoor corner drawn in sage + terracotta, simple furniture/plants, calm negative space — scene still fills frame edges.
- **Composition:** full-frame rich scene per preview; character large;
  motion preset `gentle_float`, transition `soft_fade`,
  fx `warm_paper_margin` — realise as smooth sub-pixel zoom + hard cuts (no sway/shake).
- **Caption:** `b2_ivory_pill` — b2_ivory_pill: warm dark bold text, ivory/bg-tinted stroke + soft shadow, NO pill/background. Title font `Caveat`,
  caption font `NotoSans`. Caption font: template font_caption (Bangla text must use a Bangla-capable font, e.g. Hind Siliguri/Noto Sans Bengali — never tofu).
- **Image prompt style (base, add beat action):** "Warm matte cream paper (#EFE9DC) hand-drawn 2D illustration, uniform fine dark ink contours, muted sage green and terracotta cozy everyday room or outdoor setting, round-headed stick figure with dot eyes, calm graphic negative space, no text."
- **Do/Don't:** Do: muted sage/terracotta, calm pacing. Don't: saturated neon, black outlines too heavy, busy clutter.

## B3 — Retro TV (Code Engine)

- **Preview reference:** `style-previews/b3.jpg` — match this look.
- **Good for:** Curious facts, animal behavior, short mysteries. Dark CRT screen (#111316), luminous white-gray characters, subtle scanlines, soft bloom, and uppercase captions.
- **Palette:** bg `#111316`, text `#E9EAEA`, muted `#9CA3AF`,
  accent `#FACC15`, accent2 `#60A5FA`, card bg `#181B20`,
  card border `#D0D2D4` (3px, radius 20).
- **Character/clothing:** Luminous soft white/light-grey rounded characters with screen bloom, simple faces.
- **Props/setting:** Dark charcoal CRT screen world #111316: dim room/street shapes in grey, scanlines + soft bloom + vignette over everything.
- **Composition:** full-frame rich scene per preview; character large;
  motion preset `crt_signal`, transition `tv_channel_cut`,
  fx `crt_scanlines` — realise as smooth sub-pixel zoom + hard cuts (no sway/shake).
- **Caption:** `b3_uppercase_tv` — b3_uppercase_tv: luminous uppercase bold text, dark stroke + bloom shadow, NO box/background. Title font `NotoSans`,
  caption font `NotoSans`. Caption font: template font_caption (Bangla text must use a Bangla-capable font, e.g. Hind Siliguri/Noto Sans Bengali — never tofu).
- **Image prompt style (base, add beat action):** "Retro late-night television illustration on dark charcoal background (#111316), luminous soft white and light-gray rounded stick characters with subtle screen bloom, eerie curious mystery vibe, high contrast, no text."
- **Do/Don't:** Do: retro TV glow, eerie-curious mood. Don't: bright colours, clean modern UI, daylight.

## B4 — Survival Thriller (Code Engine)

- **Preview reference:** `style-previews/b4.jpg` — match this look.
- **Good for:** Survival rules, urban legends, disaster escapes. Stark shadow gradients, dramatic kinetic hook titles, and tense suspense zoom motion.
- **Palette:** bg `#0D1014`, text `#F8F5ED`, muted `#94A3B8`,
  accent `#DC2626`, accent2 `#EAB308`, card bg `#14181F`,
  card border `#303234` (2px, radius 10).
- **Character/clothing:** Round white head, white gloves, body mostly silhouette against light.
- **Props/setting:** Ordinary room/street at night, stark dramatic light shaft + deep shadow filling frame, thriller props (door, window, torch).
- **Composition:** full-frame rich scene per preview; character large;
  motion preset `suspense_creep`, transition `hard_cut`,
  fx `thriller_vignette` — realise as smooth sub-pixel zoom + hard cuts (no sway/shake).
- **Caption:** `b4_thriller_shadow` — b4_thriller_shadow: stark white bold text, black stroke + hard offset shadow, NO box/background. Title font `Nunito`,
  caption font `NotoSans`. Caption font: template font_caption (Bangla text must use a Bangla-capable font, e.g. Hind Siliguri/Noto Sans Bengali — never tofu).
- **Image prompt style (base, add beat action):** "Dark survival thriller 2D illustration, stark dramatic light and deep shadow in an ordinary room or street at night, round white-headed stick figure wearing white gloves, eerie suspense atmosphere, no text."
- **Do/Don't:** Do: suspense zoom feel, red/yellow accent sparingly. Don't: cozy warmth, bright even light, comedy faces.

## B5 — Avatar Explainer (Code Engine)

- **Preview reference:** `style-previews/b5.jpg` — match this look.
- **Good for:** Host-led explainers, pop culture, humorous commentary. Warm paper stage with animated corner host/avatar, bold black-and-red headlines, and punchy prop metaphors.
- **Palette:** bg `#FAF6EE`, text `#18181B`, muted `#52525B`,
  accent `#DC2626`, accent2 `#F59E0B`, card bg `#FFFFFF`,
  card border `#18181B` (3.5px, radius 18).
- **Character/clothing:** Animated presenter/host character (expressive, gesturing) + stickman metaphor figures; host is the anchor.
- **Props/setting:** Warm off-white paper stage, exaggerated visual-metaphor props beside host, bold black/red headline energy, corner-presenter framing.
- **Composition:** full-frame rich scene per preview; character large;
  motion preset `avatar_relay`, transition `slide_relay`,
  fx `corner_presenter` — realise as smooth sub-pixel zoom + hard cuts (no sway/shake).
- **Caption:** `b5_bold_explainer` — b5_bold_explainer: bold ink text, paper stroke + soft shadow, NO pill/underline/background. Title font `ArchivoBlack`,
  caption font `NotoSans`. Caption font: template font_caption (Bangla text must use a Bangla-capable font, e.g. Hind Siliguri/Noto Sans Bengali — never tofu).
- **Image prompt style (base, add beat action):** "Expressive 2D explainer cartoon on warm off-white paper, animated presenter character gesturing beside exaggerated stickman visual metaphor props, bold ink outlines and bright red highlights, no text."
- **Do/Don't:** Do: host gestures at prop/card each beat. Don't: host absent, tiny character, muted palette.

## B6 — Meme Story Animation (Code Engine)

- **Preview reference:** `style-previews/b6.jpg` — match this look.
- **Good for:** Strange history, scam stories, comedies with twists. Exaggerated meme expressions, quick punchy cuts, comic impact bursts, and bold Archivo Black outline captions.
- **Palette:** bg `#F5F2EA`, text `#141414`, muted `#57534E`,
  accent `#FACC15`, accent2 `#EF4444`, card bg `#FFFFFF`,
  card border `#141414` (4px, radius 16).
- **Character/clothing:** Loose expressive ink stickman, exaggerated meme facial reactions, simple bright clothing accent.
- **Props/setting:** Matte painted colourful street/room scene filling frame, comic impact bursts/lines at punch moments.
- **Composition:** full-frame rich scene per preview; character large;
  motion preset `meme_punch_cut`, transition `comic_burst`,
  fx `comic_impact_lines` — realise as smooth sub-pixel zoom + hard cuts (no sway/shake).
- **Caption:** `b6_meme_outline` — b6_meme_outline: bold white uppercase text, thick black outline + soft shadow, NO box/background. Title font `ArchivoBlack`,
  caption font `ArchivoBlack`. Caption font: template font_caption (Bangla text must use a Bangla-capable font, e.g. Hind Siliguri/Noto Sans Bengali — never tofu).
- **Image prompt style (base, add beat action):** "Dynamic meme-style 2D hand-drawn cartoon, loose expressive black ink lines of varying weight, funny exaggerated stickman facial reaction in matte painted colorful street scene, soft lighting, no text."
- **Do/Don't:** Do: punchy cuts, big reaction faces. Don't: calm minimal staging, thin elegant lines.

## B7 — Pixel Theater (Code Engine)

- **Preview reference:** `style-previews/b7.jpg` — match this look.
- **Good for:** Life choices, game-inspired fables, dark comedy. Crisp pixel-art theater frame, bg-less bold captions (text + stroke + shadow), and stepped arcade slide transitions.
- **Palette:** bg `#141824`, text `#F1F5F9`, muted `#94A3B8`,
  accent `#38BDF8`, accent2 `#F472B6`, card bg `#1E2436`,
  card border `#64748B` (4px, radius 4).
- **Character/clothing:** Pixel-art stickman sprite, clean silhouette, expressive pose.
- **Props/setting:** 16-bit pixel theater: moody retro game room/street, pixel furniture/props, limited rich palette, stepped edges everywhere.
- **Composition:** full-frame rich scene per preview; character large;
  motion preset `pixel_theater`, transition `curtain_wipe`,
  fx `pixel_border` — realise as smooth sub-pixel zoom + hard cuts (no sway/shake).
- **Caption:** `b7_pixel_dialog` — b7_pixel_dialog: light bold text, near-black stroke + sky-glow soft shadow, NO dialog box/background. Title font `ArchivoBlack`,
  caption font `NotoSans`. Caption font: template font_caption (Bangla text must use a Bangla-capable font, e.g. Hind Siliguri/Noto Sans Bengali — never tofu).
- **Image prompt style (base, add beat action):** "Crisp 16-bit pixel art theater scene, expressive pixel stickman character acting inside a moody retro game-inspired room or street, rich limited pixel palette, clean sprite silhouettes, no text."
- **Do/Don't:** Do: true pixel rendering (no smooth anti-aliased curves). Don't: vector smoothness, photo textures.

## B8 — Greek Mythology (Code Engine)

- **Preview reference:** `style-previews/b8.jpg` — match this look.
- **Good for:** Greek myths, legends, fables about power and fate. Hand-painted mythic stone & bronze backdrop, warm golden glow, and radial gold-ring transition wipes.
- **Palette:** bg `#1C1612`, text `#FEF3C7`, muted `#D6C5A3`,
  accent `#FACC15`, accent2 `#EA580C`, card bg `#292019`,
  card border `#D97706` (3.5px, radius 18).
- **Character/clothing:** Stylised stick-limb hero in classical Greek tunic, heroic poses.
- **Props/setting:** Hand-painted mythic scene: marble columns/temple, warm golden Mediterranean sunlight, stone/bronze textures, epic sky.
- **Composition:** full-frame rich scene per preview; character large;
  motion preset `golden_myth_wipe`, transition `radial_gold_wipe`,
  fx `golden_sparkles` — realise as smooth sub-pixel zoom + hard cuts (no sway/shake).
- **Caption:** `b8_mythic_gold` — b8_mythic_gold: gold-gradient bold text, dark stroke + soft shadow, NO box/background. Title font `Anton`,
  caption font `NotoSans`. Caption font: template font_caption (Bangla text must use a Bangla-capable font, e.g. Hind Siliguri/Noto Sans Bengali — never tofu).
- **Image prompt style (base, add beat action):** "Hand-painted 2D Greek mythology illustration, marble columns, warm golden Mediterranean sunlight, expressive stylized 2D stick-limb hero in classical tunic, epic mythic atmosphere, no text."
- **Do/Don't:** Do: golden glow, epic scale. Don't: modern props, flat white, cartoon-cute.

## B9 — Whiteboard Animation (Code Engine)

- **Preview reference:** `style-previews/b9.jpg` — match this look.
- **Good for:** Psychology, everyday habits, processes and comparisons. Pure white canvas with progressive single-pen sketch reveal, animated cursor drag, and bg-less handwritten captions (text + stroke + shadow).
- **Palette:** bg `#FFFFFF`, text `#1A1A1A`, muted `#565656`,
  accent `#DC2626`, accent2 `#374151`, card bg `#FFFFFF`,
  card border `#1A1A1A` (2px, radius 10).
- **Character/clothing:** Simple round-headed stick figures, fine organic black pen strokes.
- **Props/setting:** Pure white whiteboard: hand-drawn diagram scene (arrows, simple props, comparison sketches) drawn progressively; white is the set but drawing fills frame.
- **Composition:** full-frame rich scene per preview; character large;
  motion preset `whiteboard_pen_draw`, transition `sketch_wipe`,
  fx `pen_cursor_draw` — realise as smooth sub-pixel zoom + hard cuts (no sway/shake).
- **Caption:** `b9_gray_handwritten` — b9_gray_handwritten: dark-grey bold handwritten-style text, white stroke + soft shadow, NO box/background. Title font `Caveat`,
  caption font `Caveat`. Caption font: template font_caption (Bangla text must use a Bangla-capable font, e.g. Hind Siliguri/Noto Sans Bengali — never tofu).
- **Image prompt style (base, add beat action):** "Pure white whiteboard diagram illustration, fine organic black pen strokes, simple round-headed stick figures, clean explanatory arrows and restrained red emphasis marks, no background clutter, no text."
- **Do/Don't:** Do: single-pen sketch feel, red emphasis marks only. Don't: colour fills, photo/AI scene, heavy shadows.

---

## Draft/Quick mode (NOT this spec)
The tool's local pipeline (free API / offline) is Draft/Quick only: generic
vector stage, labelled DRAFT in UI, result and in-frame. It exists for quick
tests. Never deliver it as an Original Look / bridge result, and never
describe it to Shoyeb as the template look.
