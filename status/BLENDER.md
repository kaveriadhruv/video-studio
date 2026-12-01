# Blender 3D renderer — status (branch claude/blender-3d-1468fe)

**Works**
- `rvp/blender/`: headless Blender 4.5 builds blocky characters from the `characters` text, 9 sets
  (stage, school, bedroom, town, forest/trail/camp, bus, fair), day/sunset/sunrise/night, animated fog,
  18 actions (walk, jump, sing, wave, hug...), lip flaps on narration timing, camera orbits/dollies/cranes.
- Eevee, 1080x1920, 30 fps; reuses edge-tts narration + word captions; opt-in via `"renderer": "blender"`.
- Test episode `scripts/tests/ep005_blender.json`; preview stills of all 15 shots look clean and consistent.
- Cloud: `.github/workflows/blender-3d.yml` (8 parallel free runners, never uploads). Daily pipeline untouched
  (`make-videos` push trigger limited to main; daily run skips blender episodes unless `blender.daily: true`).

**In progress**
- Full local render + first cloud run of ep005_blender (timing + final video pending).

**Left**
- Quality comparison vs AI version; decide whether to enable for the daily run.
