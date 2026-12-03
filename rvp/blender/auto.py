"""Turn a plain cinematic shot (text + image prompt + motion) into a "blender" block, so daily episodes written
for the AI pipeline render in 3D without changes. A hand-written "blender" block always wins."""
from __future__ import annotations

import re


def _has(text, *words):
    return any(re.search(r"\b" + w, text) for w in words)


SCENES = [  # first match wins
    ("spaceship", ("spaceship", "space ship", "cockpit", "starship")),
    ("space", ("outer space", "in space", "moon surface", "on the moon", "planet", "asteroid", "galaxy")),
    ("sky", ("above the clouds", "in the sky", "on a cloud", "floating island", "sky high")),
    ("castle", ("castle", "throne", "palace", "king's hall", "queen's hall", "dungeon")),
    ("hospital", ("hospital", "doctor's office", "clinic", "nurse")),
    ("lab", ("laboratory", "\\blab\\b", "science room", "experiment", "inventor")),
    ("library", ("library", "bookshelves", "books everywhere")),
    ("bakery", ("bakery", "bake shop", "pastry shop", "cookie shop", "display case", "shop counter", "store counter", "shop\\b")),
    ("kitchen", ("kitchen", "stove", "fridge", "cooking")),
    ("living_room", ("living room", "sofa", "couch", "lounge", "tv room")),
    ("classroom", ("classroom", "blackboard", "chalkboard", "class presentation")),
    ("beach", ("beach", "sand castle", "ocean", "seaside", "ocean waves")),
    ("desert", ("desert", "cactus", "dunes", "sahara")),
    ("snow", ("snow", "winter", "snowman", "ice", "frozen", "blizzard")),
    ("rooftop", ("rooftop", "roof top", "on the roof", "skyline")),
    ("park", ("park\\b", "playground", "swing", "picnic", "pond")),
    ("street", ("doorstep", "front door", "neighbo", "street", "sidewalk")),
    ("stage", ("stage", "concert", "talent show", "auditorium", "microphone", "spotlight", "trophy", "award")),
    ("bus", ("school bus", "bus")),
    ("fair", ("fair", "carnival", "amusement", "ferris", "festival")),
    ("camp", ("tent", "campfire", "camping", "campsite")),
    ("bedroom", ("bedroom", "bed\\b", "under the bed", "pillow", "his room", "her room", "my room", "home at night")),
    ("forest", ("forest", "woods", "jungle", "trail\b", "hiking", "campfire")),
    ("school", ("school", "classroom", "class presentation", "hallway", "locker", "cafeteria", "library", "gym")),
    ("forest", ("forest", "woods", "tree", "jungle", "trail", "hike", "hiking", "mountain", "cave", "river", "lake")),
    ("town", ("street", "town", "city", "park", "neighbo", "village", "shop", "market", "house", "outside", "road")),
]
ACTIONS = [
    ("sing_loud", ("sing\\w* (extremely |very )?loud", "shout", "scream", "yell", "roar")),
    ("sing", ("sing", "song", "microphone")),
    ("hug", ("hug", "embrac")),
    ("sleepwalk", ("sleepwalk", "sleep-walk", "eyes closed", "arms stretched out")),
    ("sleep", ("asleep", "sleeping", "snoring", "nap")),
    ("sneak", ("sneak", "tiptoe", "creep")),
    ("peek", ("peek", "peeking", "hiding behind", "hid behind", "crouch")),
    ("gasp", ("gasp", "shocked", "jaw drop")),
    ("think", ("question mark", "thinking", "puzzled", "scratching", "wondering")),
    ("laugh", ("laugh", "giggl")),
    ("dance", ("danc",)),
    ("float", ("float", "flying", "fly", "levitat", "drift")),
    ("fall", ("fall", "falling", "trip", "slip")),
    ("sit", ("sitting", "sits", "seated")),
    ("carry", ("carry", "carrying", "holding a tray", "holding a box")),
    ("push", ("push", "pushing")),
    ("stir", ("stir", "mixing")),
    ("sprinkle", ("sprinkl", "pouring", "scatter")),
    ("place", ("placing", "puts down", "putting down", "leaves a")),
    ("eat", ("eating", "munch", "bite")),
    ("cry", ("cry", "crying", "tears", "sob")),
    ("thumbs_up", ("thumbs up",)),
    ("explain", ("explain", "telling", "talking to")),
    ("cheer", ("cheer", "celebrat", "jump\\w* for joy", "trophy", "confetti", "victory", "win")),
    ("jump", ("jump", "leap", "bounce", "hop")),
    ("run", ("run", "running", "chase", "racing", "sprint", "flee", "rush")),
    ("walk", ("walk", "hike", "hiking", "follow", "march", "wander", "explor", "enter", "arriv", "head\\w* ")),
    ("wave", ("wave", "waving", "greet", "hello", "goodbye")),
    ("point", ("point", "discover", "notice", "find")),
    ("clap", ("clap", "applau")),
    ("cover_ears", ("cover\\w* (its|his|her|their) ears", "hiding")),
    ("scared", ("scared", "afraid", "terrif", "panic", "fright", "nervous", "worried", "shiver", "trembl")),
    ("sad", ("sad", "cry", "crying", "tear", "lonely", "upset", "banned", "disappoint")),
    ("look_around", ("look\\w* around", "search", "lost", "confus", "wonder")),
    ("brave", ("brave", "determin", "deep breath", "stand\\w* up", "confident", "ready")),
]
MOODS = [("scared", ("scared", "afraid", "terrif", "worried", "nervous", "panic")), ("sad", ("sad", "cry", "upset", "lonely")),
         ("surprised", ("surpris", "shock", "amaz", "gasp", "wow")), ("determined", ("determin", "brave", "serious", "angry")),
         ("proud", ("proud", "trophy", "hero", "win", "smil\\w* proudly"))]
HOLD = [("mic", ("microphone", "\\bmic\\b")), ("phone", ("phone",)), ("flashlight", ("flashlight", "torch")),
        ("trophy", ("trophy", "award", "medal")), ("sign", ("holding a sign", "sign that says")), ("magnifier", ("magnifying",)),
        ("key", ("\\bkey\\b",)), ("wand", ("wand",)), ("tray_cookies", ("tray of cookies", "cookie tray", "tray")),
        ("cookie", ("a cookie", "single cookie")), ("book", ("book",)), ("gift", ("gift", "present")), ("broom", ("broom",)),
        ("flour_bag", ("bag of flour", "flour bag", "from a bag")), ("mixing_bowl", ("bowl",)), ("cake", ("cake",)),
        ("umbrella", ("umbrella",)), ("potion", ("potion",)), ("map", ("map\\b",)), ("camera", ("camera",))]
SCENE_PROPS = [  # words in a prompt -> props placed in the scene
    ("cookie_jar", ("cookie jar",)), ("cookie_pile", ("pile of cookies", "cookies tumbling", "cookies everywhere")),
    ("cookies_plate", ("cookie plate", "plate of cookies")), ("clock", ("clock",)), ("oven", ("oven",)),
    ("flour_floor", ("flour on the floor", "flour across", "flour all over", "in the flour", "floury")),
    ("footprints", ("footprint",)), ("tracks", ("wheel track", "tracks")), ("door", ("door",)), ("table", ("table",)),
    ("bed", ("\\bbed\\b",)), ("cat", ("\\bcat\\b", "kitten")), ("rocket", ("rocket",)), ("ufo", ("ufo", "flying saucer")),
    ("treasure_chest", ("treasure",)), ("portal", ("portal",)), ("crystal", ("crystal",)), ("ghost", ("ghost",)),
    ("balloons", ("balloon",)), ("gift", ("gifts", "presents")), ("cake", ("birthday cake",)), ("car", ("\\bcar\\b",)),
    ("bike", ("bike", "bicycle")), ("boat", ("boat",)), ("snowman", ("snowman",)), ("tree", ("\\btree\\b",)),
    ("thank_you_note", ("thank-you", "thank you card", "note")), ("doorstep", ("doorstep",)), ("cookie_cart", ("cart",)),
    ("telescope", ("telescope",)), ("rainbow", ("rainbow",)), ("star", ("wishing star", "shooting star")),
    ("sparkles", ("sparkl", "magic dust", "glitter")), ("flour_cloud", ("flour puff", "cloud of flour")),
    ("lock_icon", ("lock icon", "padlock")), ("robot", ("robot",)), ("planet", ("planet",)), ("moon", ("moon\\b",)),
]
CAMERA = {"zoom_in": "dolly_in", "zoom_out": "dolly_out", "pan_left": "orbit_left", "pan_right": "orbit_right",
          "pan_up": "crane_up", "pan_down": "crane_down"}
GROUP = ("kids", "children", "students", "class", "group", "friends", "crowd", "everyone", "team", "classmates", "people",
         "townspeople", "townsfolk", "villagers", "audience", "everybody", "fans", "neighbors")
ADULTS = ("parents", "adults", "rescue", "rescuers", "firefighters", "police", "teachers", "family")


def auto_block(ep: dict, i: int) -> dict:
    s = ep["shots"][i]
    prompt = s.get("prompt", "")
    keys = [k for k in ep.get("characters", {}) if "{" + k + "}" in prompt]
    text = (prompt + " " + s.get("text", "")).lower()
    p = prompt.lower()
    scene = next((n for n, ws in SCENES if _has(p, *ws)), None)
    if not scene:  # inherit from the previous shot for continuity
        prev = ep["shots"][i - 1].get("_auto") if i else None
        scene = prev["scene"] if prev else "town"
    b = {"scene": scene}
    if _has(p, "night", "dark", "moon", "midnight", "stars"):
        b["time"] = "night"
    elif _has(p, "sunset", "evening", "dusk"):
        b["time"] = "sunset"
    elif _has(p, "sunrise", "dawn", "morning"):
        b["time"] = "sunrise"
    elif i and ep["shots"][i - 1].get("_auto", {}).get("time") == "night" and scene == ep["shots"][i - 1]["_auto"]["scene"]:
        b["time"] = "night"
    if _has(p, "fog", "mist", "smoke"):
        b["fog"] = 0.03
        if _has(p, "push\\w* the fog away", "fog clear", "clears the fog"):
            b["fog"] = [0.05, 0.004]
    action = next((n for n, ws in ACTIONS if _has(text if n not in ("walk", "point") else p, *ws)), None)
    mood = next((n for n, ws in MOODS if _has(p, *ws)), "happy")
    hold = next((n for n, ws in HOLD if _has(p, *ws)), None)
    if not keys and hold and ep.get("characters") and not _has(p, *GROUP):
        keys = [next(iter(ep["characters"]))]  # "a hand holding a phone" -> the main character holding it
        prompt = prompt + " {" + keys[0] + "}"
    clauses = re.split(r",| while | as | and (?=\{)", p)
    cast = {}
    n = len(keys)
    for j, k in enumerate(keys):
        cl = next((c for c in clauses if "{" + k + "}" in c), p)
        act = next((nm for nm, ws in ACTIONS if _has(cl, *ws)), None) if n > 1 else action
        hd = next((nm for nm, ws in HOLD if _has(cl, *ws)), None) if n > 1 else hold
        if hd == "sign":
            act = "idle"
        a = {"action": act or ("talk" if j == 0 else "idle"), "mood": next((nm for nm, ws in MOODS if _has(cl, *ws)), "determined" if hd == "sign" else "happy")}
        if n > 1:
            a["at"] = [(j - (n - 1) / 2) * 2.2, 0]
            a["face"] = 20 if j < (n - 1) / 2 else -20
        if hd:
            a["hold"] = hd
        if action in ("walk", "run"):
            a["move"] = [0, -3.0] if action == "walk" else [0, -5.0]
            a["at"] = [a.get("at", [0, 0])[0], 3.0]
        cast[k] = a
    m = re.search(r"speech bubble (?:saying |that says )?['\"]?([A-Za-z !?,.']{3,40}?)['\"]?(?:,|$| while| and )", prompt)
    if m and keys:  # who speaks: the character named right before "speech bubble", else the first one
        who = next((k for k in keys if prompt.find("{" + k + "}") < m.start()), keys[0])
        cast[who]["say"] = m.group(1).strip().upper()
    for k in keys:  # robots don't walk on legs
        if "robot" in ep.get("characters", {}).get(k, "").lower() and cast[k]["action"] in ("sneak", "walk", "run", "gasp", "sing", "brave", "scared", "sprinkle", "peek"):
            cast[k]["action"] = "idle"
        if "robot" in ep.get("characters", {}).get(k, "").lower() and _has(p, "belly door open", "opening its belly", "opening his belly"):
            cast[k]["action"] = "place_in_belly" if _has(p, "placing", "putting") else "open_belly"
    if action == "hug" and n == 1:
        cast[keys[0]]["face"] = "back"
    if _has(p, "dog", "puppy") and "dog" not in cast:
        hide = _has(p, "hid", "under")
        dog = {"action": "hide" if hide else ("run" if action == "run" else "idle"), "at": [1.6 if n or hide else 0, 0.25 if n or hide else 0]}
        cast["dog"] = dog
        if hide and not n:  # low shot of the dog under the bed
            b.update(shot="low", distance=0.75, target_z=-0.6, angle=-15, focus="dog", camera="push_low")
    b["cast"] = cast
    extras = []
    hugs = action == "hug" and _has(p, *GROUP) and _has(p, *ADULTS)
    if hugs:  # kids hugging grown-ups: pairs facing each other
        extras = [{"n": 3, "seed": 77, "action": "hug", "mood": "happy", "at": [0, 1.0], "spread": [2.6, 0], "formation": "line", "face": "back"},
                  {"n": 3, "seed": 9, "kind": "adult", "action": "hug", "mood": "happy", "at": [0, 1.7], "spread": [2.6, 0], "formation": "line", "face": 0}]
    elif _has(p, *[w for w in GROUP if not (w == "team" and _has(p, *ADULTS))]):
        g = {"n": 4, "seed": 77, "action": action if action in ("walk", "run", "scared", "cheer", "clap", "look_around", "jump") else "idle",
             "mood": mood, "at": [0, 2.0], "spread": [2.4, 0.8]}
        if action in ("walk", "run"):
            g.update(move=[0, -3.0], at=[0, 5.0], formation="file", spread=[0.6, 1.4])
        if hold in ("flashlight",):
            g["hold"] = hold
        extras.append(g)
    if _has(p, *ADULTS) and not hugs:
        g = {"n": 3 if not _has(p, "parents") else 2, "seed": 9, "kind": "adult",
             "action": "run" if _has(p, "running", "run") else ("hug" if _has(p, "hug") else "clap"), "mood": mood,
             "at": [2.6, 1.2], "spread": [0.8, 0.4]}
        if _has(p, "rescue", "firefighter"):
            g.update(outfit="rescue", hold="flashlight", formation="line", at=[0, 7], spread=[2.4, 1], move=[0, -5.0])
        extras.append(g)
    if extras:
        b["extras"] = extras
    props = []
    if _has(p, "bird"):
        props.append("birds")
    if _has(p, "confetti", "celebrat"):
        props.append("confetti")
    if _has(p, "sound wave", "shockwave") and keys:
        props.append({"type": "sound_waves", "from": keys[0]})
    if _has(p, "glow\\w* path", "path of light"):
        props.append("glow_path")
    if _has(p, "campfire", "bonfire"):
        props.append("campfire")
    if b.get("time") == "night" and scene in ("camp", "town", "forest"):
        props.append("stars")
    xs = [-2.6, 2.6, -1.4, 1.4, 0.0]
    for nm, ws in SCENE_PROPS:
        if _has(p, *ws) and nm not in keys and len(props) < 5 and not (nm == "robot" and any("robot" in (ep["characters"].get(k, "")) for k in keys)):
            if any((a or {}).get("hold") == nm for a in cast.values()):
                continue
            k = len(props)
            pr = {"type": nm, "at": [xs[k % 5], 1.6]}
            if nm == "clock":
                pr.update(at=[0, 4.3], z=3.6, time="12:00" if _has(p, "twelve", "midnight", "12") else "9:00")
            elif nm in ("footprints", "tracks"):
                pr.update(at=[1.5, -1.0], to=[-1.5, 3.0])
            elif nm in ("flour_floor",):
                pr.update(at=[0, 0.8], size=2.5)
            elif nm == "cookie_pile":
                pr.update(at=[0, -0.4])
            props.append(pr)
    if props:
        b["props"] = props
    if hold == "sign":
        m = re.search(r"says? ['\"]?([a-z !]+?)['\"]?(,|$| while| and )", p)
        if m:
            b["sign_text"] = m.group(1).strip().upper().replace(" ", "\n", 1)
    # camera
    b.setdefault("camera", CAMERA.get(s.get("motion", ""), ["orbit_left", "static", "orbit_right", "dolly_in"][i % 4]))
    if "shot" in b:
        pass
    elif _has(p, "close-up", "close up", "closeup"):
        b["shot"] = "close"
    elif _has(p, "wide", "landscape", "aerial", "group of", "whole", "line of") or (not cast and extras) or not (cast or extras):
        b["shot"] = "wide"
    else:
        b["shot"] = "medium"
    if not cast and not extras:
        b["shot"] = "xwide"
        b["target"] = [0, 6]
        b["camera"] = "crane_down" if b["camera"] == "static" else b["camera"]
    if hugs:
        b["angle"] = 40
    if keys and "shot" in b and b.get("focus") != "dog":
        b["focus"] = keys[0]
    if n > 1:
        b["distance"] = 1.45
        b.pop("focus", None)  # frame the whole group
    if keys and hold == "phone" and b["shot"] == "close":
        b.update(distance=1.15, target_z=-0.4, target_dx=-0.2)
    if keys:
        if re.search(r"\b(i|i'm|my|me)\b", s.get("text", "").lower()) and action in (None, "talk", "sing", "sing_loud", "cheer", "brave", "point", "wave"):
            b["speaker"] = keys[0]
    if s.get("shake"):
        b["shake"] = 0.1
    s["_auto"] = b
    return b
