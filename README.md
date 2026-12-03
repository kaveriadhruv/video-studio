# Video Studio

Fully automatic animated blocky-style story Shorts: **dialogue script → a voice per character → lip-synced blocky cartoon characters in generated scenes → karaoke captions → YouTube upload.** No recording or footage needed.

```
scripts/epXXX.json  ──►  python studio.py render  ──►  output/epXXX/{video.mp4, thumbnail.jpg, metadata.json}
                                                         │
                                       python studio.py upload output/epXXX  ──►  YouTube (private by default)
```

Tools used: `edge-tts` (free Microsoft neural voices with word timings), `ffmpeg` + libass (cropping, captions, mixing), Pillow (thumbnails), YouTube Data API v3 (uploads).

## Daily workflow

1. **Scripts** – ask Claude: *"write 5 new story scripts"*. They land in `scripts/` as JSON.
2. **Render** – `python studio.py render-all`
3. **Review** – watch `output/epXXX/video.mp4`.
4. **Upload** – `python studio.py upload output/epXXX` (uploads as **private**; flip to public in YouTube Studio, or pass `--privacy public`).
5. `python studio.py status` shows every episode's state.

To schedule a video, add `"publish_at": "2026-12-05T15:00:00Z"` to its script JSON before rendering.

## Optional: gameplay-footage mode

Scripts with a plain `narration` field (no `beats`) use the older mode: narration over your own gameplay recordings from `footage/`.

Only use footage **you record yourself** – reuploading other people's gameplay gets channels struck.

1. Install OBS: `winget install OBSProject.OBSStudio`
2. Add source **Game Capture** → your game. Output: 1920×1080, 30/60 fps, MP4.
3. Play "satisfying" games where nothing needs explaining: obbies, parkour, tower of hell, running/jumping games. Hide your username/chat.
4. Record 10–20 minute sessions; put the files in `footage/`.

Optional: royalty-free music (YouTube Audio Library) in `music/`.

## YouTube setup (one-time, you must do this part yourself)

1. **Create the channel** at youtube.com → profile → *Create a channel* (use a brand account so it's not tied to your personal name).
2. **Verify the phone number** at youtube.com/verify (needed for custom thumbnails and longer videos).
3. **Google Cloud credentials**:
   - console.cloud.google.com → create project "video-studio"
   - *APIs & Services → Library* → enable **YouTube Data API v3**
   - *OAuth consent screen* → External → add your own Google account as a **Test user**
   - *Credentials → Create credentials → OAuth client ID → Desktop app* → download JSON
   - save it as `credentials/client_secret.json`
4. Run `python studio.py whoami` – a browser opens, you sign in and approve. Token is saved to `credentials/token.json` (never share this folder).

Notes: the default API quota allows ~6 uploads/day. Apps in "Testing" mode need re-login every 7 days; publish the consent screen to avoid that. Videos uploaded through an unverified API project may be locked to private until Google audits the project – if so, set them public manually in Studio.

## Script format (animated)

See `scripts/ep001.json` for a full example. Fields per beat:

| field | meaning |
|---|---|
| `speaker` | a cast key, or `narrator` |
| `text` | the spoken line |
| `on_stage` | who is visible (carries over to later beats; new arrivals walk in) |
| `scene` | `park` `bedroom` `obby` `city` `night` `school` (carries over) |
| `emotion` | `happy` `neutral` `sad` `crying` `angry` `shocked` `smug` `laugh` |
| `action` | `talk` `idle` `wave` `point` `shrug` `jump` `celebrate` `shocked` `sad` `angry` `dance` `laugh` `walk` |
| `others` | reactions of the other characters: `{"mia": {"emotion": "sad", "action": "sad"}}` |
| `zoom` | `true` = dramatic camera punch-in |
| `thumb` | `true` = use this moment for the thumbnail |

Cast options: `name`, `skin`, `shirt`, `pants`, `accent`, `hair` (`short` `spiky` `long` `bob` `bun` `none`), `hair_color`, `hat` (`cap` `beanie` `crown` `headphones` `tophat`), `hat_color`, `shirt_style` (`plain` `stripe` `hoodie` `star`), `voice` (`{"name": "en-US-AnaNeural", "rate": "+5%"}`; list voices with `python -m edge_tts --list-voices`).

## Things to know about growing the channel

- YouTube demonetizes "mass-produced / repetitive" content. Keep stories original, vary voices and footage, and mix in videos you play and commentate yourself.
- The audience is young: keep it clean, and leave "made for kids" off only if the content is genuinely aimed at teens+.

## 3D Blender renderer (default for daily episodes)

Episodes are rendered as real 3D animation with Blender (free): procedurally built blocky characters that walk,
jump, wave, sing and talk (mouth flaps on the narration's word timings), bright stylized sets, fog, and camera
orbits/dollies. Characters look identical in every shot; the camera never clips through scenery. Code: `rvp/blender/`
(`build.py` runs inside Blender, `__init__.py` drives it, `auto.py` converts plain shots, `review.py` checks frames).

**Default:** `video.renderer: blender` in `config.yaml`. A script can opt out with `"renderer": "ai"`. If Blender fails
3 runs in a row (`blender.max_attempts`), that episode falls back to the AI image pipeline. Episodes already started on
the AI pipeline before the switch keep using it.

**Scene specs (recommended):** each shot can carry a structured `"scene"` (set, time, props with positions, each
character's action/mood/held item/speech bubble, camera, on-screen `label`, colour `grade`, optional AI `backdrop`)
using the fixed vocabulary in [rvp/blender/LIBRARY.md](rvp/blender/LIBRARY.md): 26 sets, 120+ props, 45 actions,
12 moods, costumes, robots/dogs. Example: `scripts/tests/ep007_blender.json`.

**Daily scripts without specs still work:** shots without a `"blender"` block get one automatically from their `prompt` text
(scene, time of day, fog, who is in it, action, mood, props, camera). Hand-written `"blender"` blocks (below) look
better, especially for fantasy elements that can't be built automatically.

**Sound** (`rvp/audio.py`): newer edge-tts voices, cleaned narration, free procedural background music (cheerful by day,
soft at night, ducked under the voice), synthesized effects (whoosh on scene changes, rumble on shakes, pops for
confetti, chimes, bird flutter), loudness-normalised to -14 LUFS with true peak <= -2 dBTP. No licensed audio.

**Checks:** besides the usual video check, every frame is reviewed for blank/blocked frames and pops inside shots
(`metadata.json` → `review`, reported as warnings).

**Run locally:** install Blender 4.5 LTS (or set `BLENDER_BIN`), then
`python studio.py blender scripts/tests/ep005_blender.json` (`--shots 0-3` renders a subset; clips cache in
`output/<id>/blender/`). A weak laptop GPU takes ~1 h at 40 % size (`BLENDER_PERCENT=40`).

**Cloud:** `make-videos.yml` runs `plan` → one free runner per shot (up to 20 in parallel, Eevee on software OpenGL,
~18 s/frame, 20–60 min per shot; finished shots are cached between runs) → the usual render/check/upload/ntfy job.
Pushes to `claude/blender-3d-*` branches run a dry-run test on `scripts/tests/ep005_auto.json`: no upload, no status
commit. `blender-3d.yml` renders `scripts/tests/ep005_blender.json` (hand-written 3D blocks) as an artifact.

**Per-shot `"blender"` block** (characters come from the episode's `characters` text: colours, hoodie, skirt, glasses,
ponytail, curly, cap, etc.; override with `"blender_cast": {"lily": {"shirt": "#7c3aed"}}`):

| field | values |
|---|---|
| `scene` | `stage` `school` `bedroom` `town` `forest` `trail` `camp` `bus` `fair` |
| `time` / `fog` | `day` `sunset` `sunrise` `night`; fog density, or `[start, end]` to animate it (e.g. fog clearing) |
| `cast` | `{"lily": {"action": "walk", "at": [x, y], "move": [dx, dy], "face": "left"/"back"/deg, "mood": "...", "hold": "..."}}` |
| `action` | `idle` `talk` `walk` `hike` `run` `jump` `cheer` `wave` `point` `sing` `sing_loud` `sad` `scared` `look_around` `brave` `hug` `clap` `cover_ears`; dog: `idle` `walk` `run` `hide` |
| `mood` | `happy` `proud` `sad` `scared` `surprised` `determined` |
| `hold` | `mic` `phone` `flashlight` `trophy` `sign` (text via `sign_text`) |
| `extras` | crowds: `[{"n": 5, "seed": 77, "kind": "kid"/"adult", "outfit": "rescue", "action": "walk", "at": [x, y], "spread": [sx, sy], "formation": "cluster"/"line"/"file", "move": [dx, dy]}]` (same seed = same kids every shot) |
| `props` | `birds` `sound_waves` `confetti` `glow_path` `campfire` `rescue_lights` `stars` |
| camera | `shot`: `close` `medium` `wide` `xwide` `low` `high`; `camera`: `static` `orbit_left` `orbit_right` `orbit_wide` `dolly_in` `dolly_out` `pan_left` `pan_right` `crane_up` `crane_down` `push_low`; `focus` (cast key), `distance`, `angle`, `target`, `target_z`, `shake` |
| `speaker` | cast key whose mouth moves with the narration |
