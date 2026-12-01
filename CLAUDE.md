# Video Studio — notes for Claude

Claude produces this channel's videos: writes episodes, renders, uploads (private), reports. User wants very short replies.

## Rules
- NEVER mention the name of the game platform this art style resembles (or its currency) in titles, narration, captions, tags or descriptions. Visual style is generic "blocky online game avatar".
- 50–90 s vertical 9:16 (1080x1920), 16–26 shots, ~140–240 words. Simple, clear, original story (don't copy reference/ videos), hooky first line, satisfying ending + a question for viewers.
- ROTATE GENRES (never the same genre two days in a row; check the [genre] tags in stories.md): hero/underdog, comedy twist, "what if" world (strange rule of a town/world), mystery with a twist, wholesome friendship/family, mild spooky (teen-safe, no gore), sci-fi/fantasy adventure, lesson/moral. Keep it teen-friendly: no violence, romance or swearing.
- Show the user the script (plain summary) and get approval before generating (interactive sessions only; the daily cloud agent publishes directly, videos upload as private for review).
- NO REPEATS: before writing, read stories.md and every scripts/*.json. The new story's premise, superpower/gimmick, twist and title must be clearly different from all of them. Vary setting, characters, names and voice too. Append a one-line summary of each new story to stories.md.
- All output is 1080x1920 (1080p vertical). Never change config.yaml short_size.

- GROWTH: if growth.md exists, read it before writing and follow its guidance (themes, title style, series to continue) while still obeying all rules above.

## Current format: cinematic (`"shots"` in scripts/epNNN.json, see ep004.json)
- 16–26 shots, one narration line each; `characters` descriptions are injected via `{key}` in prompts; `style` prefix shared.
- Render: `python studio.py render scripts/epNNN.json` → images (Hugging Face FLUX free, ~15/day; falls back to Kaggle free GPU, max 2 sessions, user is dhruvkaveria) → motion + narrator + 1-word captions.
- Images cache in output/epNNN/images — rerun render to resume.
- Upload: `python studio.py upload output/epNNN` (private by default; YouTube OAuth not set up yet).

## Code map
rvp/cine.py (cinematic) · rvp/hf_gen.py · rvp/kaggle_gen.py + kaggle_*_template.py · rvp/core.py (captions, dispatch) · rvp/youtube.py · older modes: rvp/anim.py, characters.py, scenes.py
Secrets in credentials/ — never print or commit.
