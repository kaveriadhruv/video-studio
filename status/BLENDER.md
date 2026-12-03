# Blender 3D renderer — status (branch claude/blender-3d-1468fe)

**Works**
- `rvp/blender/`: headless Blender 4.5 builds blocky characters from the `characters` text, 9 sets, day/sunset/
  sunrise/night, animated fog, 18 actions, lip flaps on narration timing, camera orbits/dollies/cranes.
- Camera never clips through scenery (set pieces on the camera path are hidden automatically).
- `rvp/blender/auto.py`: plain daily "shots" (prompt text) get 3D blocks automatically; hand-written
  `"blender"` blocks give better results (fantasy elements can't be auto-built).
- Audio (`rvp/audio.py`): Multilingual edge-tts voices, cleaned narration, free procedural music (day/night moods,
  ducked under voice), synthesized SFX (whoosh, pop, chime, rumble, flutter, sparkle), -14 LUFS, peak <= -2 dBTP.
- Frame-by-frame review (`rvp/blender/review.py`): flags flat/blocked frames and jumps inside shots; cut sheets.
- Daily: `video.renderer: blender` is the default. make-videos = plan -> up to 20 parallel shot jobs (~20-60 min)
  -> existing render/check/upload/ntfy job. Retries 3 times, then falls back to the AI pipeline.
  Episodes already started on the AI pipeline keep using it.
- Branch pushes run a dry-run test (scripts/tests/ep005_auto.json): never uploads, never records status.

- Merged into main (f35b97a); ep007 was the first daily Blender video.
- Since then on this branch: rings face the camera behind the head (no edge-on rings over faces), pop-only glitch
  detector, captions never cross a cut, lens-blocking set pieces hidden, frame-exact cuts (ep007's "jumps" were real
  cuts drifting ~1 frame per shot, also nudging video vs narration).

- Story-telling upgrade (ep007 feedback): structured `"scene"` spec per shot with a fixed vocabulary
  (`rvp/blender/LIBRARY.md`): 26 sets (bakery, kitchen, classroom, living room, lab, library, hospital, castle,
  spaceship, street, park, beach, desert, snow, rooftop, sky, space, ...), 120+ props, 45 actions, 12 moods,
  costumes, robot and dog characters, speech/thought bubbles, on-screen labels, colour grades (flashback),
  optional AI backdrop. Older scripts are auto-mapped from their prompts. Camera auto-widens so all cast fit.
- Per-shot clip reuse: only shots whose spec or builder code changed re-render.
- Test: `scripts/tests/ep007_blender.json` (the approved v2 ep007 script).

**In progress**: final cloud render of ep007_blender + dry run.
