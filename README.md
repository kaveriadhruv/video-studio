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
