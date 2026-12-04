# Video Studio — notes for Claude

Claude produces this channel's videos: writes episodes, renders, uploads (private), reports. User wants very short replies.

## Rules
- NEVER mention the name of the game platform this art style resembles (or its currency) in titles, narration, captions, tags or descriptions. Visual style is generic "blocky online game avatar".
- 35–45 s vertical 9:16 (1080x1920), 12–16 shots, ~90–120 words (short = watched to the end + replayed). Simple, clear, original story (don't copy reference/ videos).
- VIRAL FORMAT (user-approved):
  - HOOK in the first second: shot 1 is the most shocking/curious moment (start in the middle of the action, e.g. the robot caught with 500 cookies), and its narration is a punchy hook line. Shot 1's scene gets a big `label` hook text, 2–5 words + 1 emoji (e.g. "He stole 500 cookies 😱"). Then rewind: "It all started when...".
  - LOOP ending: the last line flows back into the first line, so the video replays seamlessly (e.g. last line "...and that's why my robot..." → first line "...stole 500 cookies!"). Keep the viewer question in the description/pinned text instead of the last line when it would break the loop.
  - CURIOSITY TITLE: under 60 chars, makes people need the answer ("My Robot Stole 500 Cookies... For A Reason"). No clickbait that the video doesn't deliver.
  - SERIES: about every 3rd episode, bring back a recurring cast (Nia the kid detective + Bolt the robot) in a new case; mention "Case #N" in the title. Other episodes use new characters.
  - Fast pace: no line over ~10 words, something changes on screen every shot.
- STORY CLARITY (most important; the user rejected a confusing script). A viewer must understand the whole story from the narration alone, on one watch:
  - One main character, one goal, one problem. At most 2 other named characters. Introduce the hero by name in shot 1–2.
  - Clear three-act shape: setup (problem stated plainly by shot 3) → attempts/escalation → twist/solution → ending. Every line follows from the previous one (cause → effect). No time jumps or scene changes without saying so ("That night...", "Next morning...").
  - Every line is a concrete, visible action or a plain fact. No vague or teasing lines ("Something big was happening!"), no unexplained hints, no inside jokes.
  - The twist must be set up earlier and explained in one plain sentence when revealed; the ending must clearly answer the opening question (e.g. where did the cookies go, and why).
  - STRONG TWIST, never lame: surprising but fair. It flips what the viewer believed (the helper was the culprit, the "monster" was protecting them, the rule existed for a hidden reason). Banned: "it was all a dream", "it was a cat/dog/wind", random luck, magic appearing from nowhere, or a twist the viewer could guess by shot 3. Brainstorm 5 twists, pick the one that makes a viewer say "whoa, I didn't see that coming" yet fits every earlier clue.
  - Simple words (age 10), max ~12 words per line, no tongue-twisters. Each line must make sense out loud.
  - Each shot's prompt must show exactly what its line says (the same objects, place and action), so picture and words match.
  - Before saving: re-read the narration alone as a first-time 10-year-old viewer. If any line raises "wait, why?/who?/what?", rewrite it. Cut lines that don't move the story.
- ROTATE GENRES (never the same genre two days in a row; hero/underdog at most once per 7 days; check the [genre] tags in stories.md and prefer the genre used least recently): hero/underdog, comedy twist, "what if" world (strange rule of a town/world), mystery with a twist, wholesome friendship/family, mild spooky (teen-safe, no gore), sci-fi/fantasy adventure, lesson/moral. Keep it teen-friendly: no violence, romance or swearing.
- Show the user the script (plain summary) and get approval before generating (interactive sessions only; the daily cloud agent publishes directly, videos upload as private for review).
- SCRIPT CHECK (mandatory): after writing scripts/epNNN.json run `python studio.py lint scripts/epNNN.json`. If it prints FIX, rewrite the script and run it again until it prints OK (max 5 tries). Never commit a script that fails the check.
- NO REPEATS: before writing, read stories.md and every scripts/*.json. The new story's premise, superpower/gimmick, twist and title must be clearly different from all of them. Vary setting, characters, names and voice too. Append a one-line summary of each new story to stories.md.
- All output is 1080x1920 (1080p vertical). Never change config.yaml short_size.

- GROWTH: if growth.md exists, read it before writing and follow its guidance (themes, title style, series to continue) while still obeying all rules above.

## Current format: Blender 3D (default renderer, `video.renderer: blender` in config.yaml)
- 12–16 shots, one narration line each (`"shots"` in scripts/epNNN.json). Each shot has `text`, `prompt` (AI fallback) AND a `"scene"` spec built ONLY from words in rvp/blender/LIBRARY.md (set, props, cast with action/mood/hold, speech/thought bubbles, labels, camera). Example: scripts/tests/ep007_blender.json. Read LIBRARY.md before writing.
- Every scene must SHOW its narration line: the right set, the props the line mentions, characters doing the action. Pick story settings/props that exist in the library; if something truly isn't there, use the optional AI backdrop described in LIBRARY.md.
- Characters must be buildable as blocky avatars, robots or dogs (see LIBRARY.md); describe outfits/colors in `characters`.
- Cloud: make-videos.yml renders each shot on its own runner, falls back to the AI pipeline after 3 Blender failures.

## AI fallback pipeline (cinematic images)
- `characters` descriptions are injected via `{key}` in prompts; `style` prefix shared.
- Render: `python studio.py render scripts/epNNN.json` → images (Hugging Face FLUX free, ~15/day; falls back to Kaggle free GPU, max 2 sessions, user is dhruvkaveria) → motion + narrator + 1-word captions.
- Images cache in output/epNNN/images — rerun render to resume.
- Upload: `python studio.py upload output/epNNN` (private by default).

## Mobile / cloud sessions (user runs everything from the Claude phone app)
No credentials/ here; all secrets live in GitHub Actions secrets. Don't run renders/uploads yourself; let Actions do it.
- Make a video: write scripts/epNNN.json + stories.md line, commit, push to main → `.github/workflows/make-videos.yml` renders, checks, uploads private (also runs every 20 min).
- Status: read status/REVIEW.md (hourly checker), status/epNNN.json (`done`, youtube link, problems), status/stats.md (views), growth.md. Run logs: `gh run list` / `gh run view` if gh is available.
- Retry a stuck episode: delete its `first_attempt`/problem fields in status/epNNN.json (or the file) and push.
- Publishing/making public is done by the user in the YouTube Studio app.
- Blender 3D is live on main (merged with user approval). Code in rvp/blender/, vocabulary in rvp/blender/LIBRARY.md.
- Reply in 1–3 short lines; user reads on a phone.

## Code map
rvp/cine.py (cinematic) · rvp/hf_gen.py · rvp/kaggle_gen.py + kaggle_*_template.py · rvp/core.py (captions, dispatch) · rvp/youtube.py · older modes: rvp/anim.py, characters.py, scenes.py
Secrets in credentials/ — never print or commit.
