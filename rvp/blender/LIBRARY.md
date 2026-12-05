# 3D scene library (fixed vocabulary for `"scene"` specs)

Every shot in `scripts/epNNN.json` should carry a structured `"scene"` so the 3D renderer shows exactly what the
narration says. Use **only** the words below; anything else is ignored. Shots without a `"scene"` get one guessed
from their `prompt` (worse). The picture must tell the story on its own: put the key object of the line in frame.

```json
{"text": "That night, I sprinkled flour all over the bakery floor.",
 "scene": {"set": "bakery", "time": "night", "label": "That night",
           "props": [{"type": "flour_floor", "at": [0.4, 0.4], "size": 2.4}, {"type": "flour_bag", "at": [1.6, 0.2]}],
           "cast": {"nia": {"action": "sprinkle", "mood": "happy", "at": [-0.6, 0.6], "face": 30}},
           "speaker": "nia", "focus": "nia", "shot": "medium", "camera": "crane_down"}}
```

Full example: `scripts/tests/ep007_blender.json`.

## Coordinates
Metres on the floor. `x` = left(-)/right(+) as seen by the camera, `y` = towards the back (+). The camera looks from
the front (negative y). Keep the action within x -3..3, y -1..3. Characters are ~2.6 m tall (adults 3 m), robots 2.4 m.
Room back walls stand at y = 4.6 (wall props: `"at": [x, 4.3]`, `"z"` = height).

## `set` (location)
- Interiors: `bakery` (`shop_name`, `empty_case`, `oven_on`, `furnish`), `kitchen`, `classroom` (`board_text`,
  `clock`), `living_room`, `lab`, `library`, `hospital`, `castle`, `spaceship`, `bedroom`, `school` (hallway), `stage`
  (`banner`).
- Exteriors: `street` (houses + doorsteps), `town`, `park`, `forest`, `trail`, `camp`, `bus`, `fair`, `beach`,
  `desert`, `snow` (`snowing`), `rooftop`, `sky` (standing on a cloud), `space` (moon surface).

## `time`, `fog`, look
- `time`: `day` `sunrise` `sunset` `night` (night stays bright and readable: storybook blue).
- `fog`: density like `0.03`, or `[start, end]` to animate (e.g. `[0.05, 0.004]` = fog clears).
- prop `tilt`: degrees to tip a prop over (e.g. a fallen tree `"tilt": 75`); `rot` turns it around.
- `label`: short on-screen text at the top for this shot (`"Midnight"`, `"Clue 1"`, `"One week later"`).
- `grade`: `flashback` `sepia` `dream` `warm` `cool` `bw`.
- `backdrop`: optional text prompt for an AI-painted background behind the 3D set, only for places not in the list
  (free Hugging Face quota is small: use at most 2 per episode).

## `cast` (characters from the episode's `characters`)
Each: `action`, `mood`, `at` [x, y], `face` (`camera`/`left`/`right`/`back`/degrees/[x, y] to face a point), optional
`move` [dx, dy] (walks there during the shot), `hold`, `say` (speech bubble text, max ~5 words), `bubble` (`?`, `!`,
`Zzz`, `...`), `z` (raise/lower, e.g. -1.2 to sit inside a giant jar), `hat_off` (hat flies off), `door`
(`open`, robots).

**Character types** come from the description: people (default), `dog`, `robot` (wheels, glowing eyes, belly door).
Costume words in the description are built automatically: `chef hat`, `detective cap`, `wizard hat`, `top hat`,
`party hat`, `cowboy hat`, `beanie`, `crown`, `space helmet`, `cap`, `helmet`, `glasses`, `sunglasses`, `apron`,
`cape`, `scarf`, `bow tie`, `trench coat`, `hoodie`, `skirt`, `backpack`, hair `ponytail` `bun` `long` `spiky`
`curly` `afro`, `bald`, `beard`, plus colours (`red hoodie`, `brown skin`, ...).

**`action`** (people): `idle` `talk` `explain` `walk` `run` `hike` `sneak` `tiptoe` `sleepwalk` `jump` `cheer` `dance`
`wave` `point` `thumbs_up` `clap` `hug` `carry` `push` `sit` `hide` `crouch` `peek` `fall` `float` `gasp` `scared`
`sad` `cry` `laugh` `think` (`?` bubble) `scratch_head` `shrug` `look_around` `look_up` `brave` `sing` `sing_loud`
`eat` `stir` `sprinkle` `place` `sleep` `cover_ears`.
Robots: `idle` `talk` `explain` `wave` `cheer` `hand`/`give` `point` `carry` `nod` `salute` `open_belly`
`place_in_belly` `close_belly` `spill`. Dogs: `idle` `walk` `run` `hide`.

**`mood`**: `happy` `proud` `sad` `scared` `surprised` `determined` `angry` `sleepy` (eyes shut) `blush` (pink cheeks)
`laughing` `confused`.

**`hold`** (in hand; big ones are carried with both arms): `mic` `phone` `flashlight` `trophy` `sign` (`sign_text`),
`magnifier` `key` `wand` `book` `cookie` `apple` `cupcake` `ice_cream` `broom` `hammer` `camera` `umbrella` `potion`
`gem` `crown` `star` …, carried: `tray_cookies` `plate` `cake` `gift` `crate` `flour_bag` `mixing_bowl` `pizza`
`laptop` `map` `treasure_chest` `cookie_jar`.

## `props` (scene objects)
Each: `{"type": ..., "at": [x, y], "z": height, "rot": degrees, "scale": 1.0}` plus extras.
- Food: `cookie` `cookies_plate` (`count`) `tray_cookies` `cookie_jar` (`empty`, `text`) `cookie_pile` (`count`)
  `cake` `cupcake` `bread` `donut` `pizza` `apple` `milk` `ice_cream` `mixing_bowl` `flour_bag` `flour_cloud`
  `flour_floor` (`size`) `candy`.
- Furniture: `table` `chair` `sofa` `bed` `shelf` (`items`) `bookshelf` `desk` `counter` (`w`) `display_case` (`w`,
  `empty`) `oven` (`glow`) `fridge` `stove` `door` (`locked`) `window` `clock` (`time` "12:00", `size`) `lamp` `tv`
  `rug` `plant` `crate` `barrel` `bench` `cookie_cart` (`text`) `mailbox` `fence` `doorstep` (`plate`) `lamp_post`.
- Signs: `sign` (`text`) `wall_sign` (`text`) `arrow` `banner` (`text`) `poster` (`text`) `thank_you_note` (`text`)
  `lock_icon`.
- Tools/things: `broom` `magnifier` `ladder` `bucket` `shovel` `laptop` `book` `magic_book` `umbrella` `camera`
  `map` `key` `hammer` `telescope` `balloons` `gift` `trophy` `skateboard`.
- Trails: `footprints` (`at` → `to`, `count`, `color`) `tracks` (wheel tracks, `at` → `to`).
- Vehicles: `car` `bike` `rocket` `boat` `plane` `ufo`.
- Animals (static): `cat` `bird` `fish` `bunny` `owl` `duck`.
- Magic/fantasy: `wand` `crystal` `treasure_chest` (`open`) `potion` `star` `crown` `portal` `gem` `ghost` (friendly)
  `robot` (static) `sparkles` `rainbow`.
- Nature: `tree` `pine` (`snow`) `palm` `rock` `flowers` `bush` `cactus` `snowman` `campfire` `cloud` `sun` `moon`
  `planet` `snowfall` `pond` `swing` `house`.
- Effects: `birds` `sound_waves` (`from`) `confetti` `glow_path` `rescue_lights` `stars`.

## Camera
- `shot`: `close` (head and shoulders) `medium` (full body) `wide` `xwide` `low` `high` (looks down at the floor).
- `camera`: `static` `orbit_left` `orbit_right` `orbit_wide` `dolly_in` `dolly_out` `pan_left` `pan_right`
  `crane_up` `crane_down` `push_low`.
- `focus` (a cast key), `target` [x, y] (look at a spot, e.g. a wall clock), `target_z` (+ up / - down), `distance`
  (× default), `angle` (degrees around), `shake` (e.g. 0.08), `tight` (don't auto-widen).
- With several characters the camera widens automatically so everybody is in frame.
- `speaker`: cast key whose mouth moves with the narration (first-person narrator on screen).
