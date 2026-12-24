# /// script
# requires-python = "==3.13.*"
# dependencies = ["kokoro-onnx==0.6.1", "pillow>=11", "imageio-ffmpeg>=0.6"]
# ///
"""Turn a topic or a script into an animated video with a voice.

uv run animate.py start     tells Claude which questions to ask you
uv run animate.py story topic, british man, cartoons, tall, short, music
                            tells Claude how to write story.json
uv run animate.py check     checks story.json and shows you its words
uv run animate.py make      makes the video
uv run animate.py make own pictures, british man
                            makes it again with other choices

Chrome or Edge draws the cartoons in a hidden window, picture by picture. The voice
is Kokoro. Both run on this computer; nothing is uploaded.
"""

import http.server
import json
import re
import subprocess
import sys
import tempfile
import threading
import unicodedata
import wave
from collections.abc import Mapping
from itertools import pairwise
from pathlib import Path
from typing import override

HERE = Path(__file__).resolve().parent
# Installed, all files lie together. In the repository they belong to other examples.
for folder in (HERE.parent / "narrated-video", HERE.parent / "video-maker"):
    sys.path.append(str(folder))

import narrate  # noqa: E402
import numpy as np  # noqa: E402
import save  # noqa: E402

type Json = str | int | float | bool | list[Json] | dict[str, Json] | None

COMMAND = f'uv run "{Path(__file__).resolve()}"'
STAGE = next(
    page
    for page in (HERE / "index.html", HERE.parent / "video-maker/index.html")
    if page.is_file()
)
# Width and height of the drawn stage, its first visible line, and how far the sun and
# the clouds move down.
VIEWS = {
    "tall": (720, 1280, 0, 0),
    "wide": (1440, 810, 410, 110),
    "square": (1080, 1080, 190, 0),
}
CAPTIONS = {"tall": 0.27, "wide": 0.93, "square": 0.93}
SCENES = {"short": 7, "long": 14}
MOST_SCENES = 16  # More drawings than this overwhelm a small model.
MOODS = ("happy", "calm", "exciting", "sad", "mystery")
PLACES = (
    "city, street, park, forest, farm, mountains, desert, beach, sea, underwater, "
    "snow, space, moon, home, kitchen, office, school, shop"
)
DRAWN = r"cartoon|draw|animat"
OWN = r"\b(?:own|my|photos?|pictures?|images?|clips?)\b"
WORKERS = 3
PEOPLE = {"person", "man", "woman", "boy", "girl", "child", "people", "human", "farmer"}
PEOPLE |= {"teacher", "worker", "baker", "chef", "doctor", "friend", "king", "queen"}
ALSO = {
    "tortoise": "\U0001f422",
    "bunny": "\U0001f407",
    "hare": "\U0001f407",
    "lion": "\U0001f981",
    "house": "\U0001f3e0",
    "home": "\U0001f3e0",
    "car": "\U0001f697",
    "plane": "\u2708\ufe0f",
    "boat": "\u26f5",
    "ship": "\U0001f6a2",
    "tree": "\U0001f333",
    "plant": "\U0001fab4",
    "flower": "\U0001f33c",
    "coffee": "\u2615",
    "cup": "\u2615",
    "bean": "\U0001fad8",
    "sun": "\u2600\ufe0f",
    "moon": "\U0001f319",
    "star": "\u2b50",
    "heart": "\u2764\ufe0f",
    "book": "\U0001f4d6",
    "money": "\U0001f4b0",
    "phone": "\U0001f4f1",
    "computer": "\U0001f4bb",
    "ball": "\u26bd",
    "flag": "\U0001f3c1",
    "castle": "\U0001f3f0",
    "apple": "\U0001f34e",
    "shop": "\U0001f3ea",
    "food": "\U0001f372",
    "water": "\U0001f4a7",
}
MIN_SCRIPT = 20  # Fewer words are a topic, not a script.
TRUSTED = "found-file"
NO_PICTURES = "none-at-start"
UNUSABLE = (".heic", ".heif", ".avif", ".gif", ".tiff", ".bmp", ".svg")

QUESTIONS = """NEXT STEP: send the user this message with all 5 questions, word for word. Then stop.
---
To make your video, I need five answers:

1. {topic}
2. Voiceover: American woman, American man, British woman, British man, or no voice?
3. Pictures: cartoons that I draw, your own photos and clips, or both? {media}
4. Shape: tall (Shorts, Reels, TikTok), wide (YouTube) or square?
5. Length: short (about 30 seconds) or long (up to 1 minute)? Your own script can be longer. With music or no music?

Please answer everything in one message.
---
FOR CLAUDE ONLY: never answer these questions yourself. Later, when the user has answered,
run ONE of these two commands with the Bash tool. Replace only the words in capitals.
If the user gave an idea or facts, and you will write the story:
  {command} story topic VOICE PICTURES SHAPE LENGTH MUSIC
If the user has a finished script that the voice must read out word for word:
  {command} story script VOICE PICTURES SHAPE LENGTH MUSIC
VOICE     american woman, american man, british woman, british man or no voice
PICTURES  cartoons, own or both
SHAPE     tall, wide or square
LENGTH    short or long
MUSIC     music or no music
Pass on what the user said, not your own choice. Leave out what the user left out."""
NEED_PICTURES = """NEXT STEP: tell the user this, then stop and wait:
---
I found no photos or clips in this folder: {folder}{other}
Please copy your pictures (JPG, PNG, WEBP) or clips (MP4) into it and say "ready". Or say
"cartoons", and I will draw them.
---
FOR CLAUDE ONLY: when the user says ready, run the same command again. For cartoons, run
it again with the word cartoons in place of own or both."""
AGAIN = """FOR CLAUDE ONLY: tell the user the name of the video and which pictures it shows. If the
user then wants other pictures, another voice, shape or music, do not search the folder.
Run this at once with only what changes, for example:
  {command} make own pictures
  {command} make cartoons, british woman, wide, no music"""
ASK_TOPIC = (
    "What is the video about? Give me a topic and the facts that must be in it, "
    "or paste your own finished script."
)
FOUND_SCRIPT = (
    'I found a script in {name}, from "{first}" to "{last}" '
    "Use it, or give me a new topic?"
)
SAVE = """NEXT STEP: save the finished script of the user, word for word, with the Write tool as
"{script}"
Do not correct, shorten or add anything. Then run the same command again."""
FORMAT = """{{
  "title": "At most 4 words",
  "music": "happy",
  "scenes": [
    {{{say}
      "place": "park", "time": "day", "weather": "clear",
      "things": [
        {{ "what": "EMOJI", "at": "left", "to": "right", "size": "big", "action": "bounce" }},
        {{ "what": "ANOTHER EMOJI", "at": "right", "size": "medium", "action": "still" }}
      ] }}
  ]
}}"""
STORY = """NEXT STEP: write the {what}. Use the Write tool once to save this file:
"{target}"
It is JSON with exactly {count} scenes in this format:
{format}

music     happy, calm, exciting, sad or mystery
place     {places}
time      day, sunset, night          weather   clear, clouds, rain, storm, snow
things    2 to 4 for each scene: they show what the voice says in that scene
what      person, or ONE emoji character (never a word). Only a person has a colour: "#e53935"
at, to    left, middle, right. Leave out "to" if it stays in place
size      small, medium, big, huge    level     sky for birds, planes and hearts
action    person: stand, walk, run, wave, jump, cheer, sad, dance, sit
          emoji: still, bounce, spin, float, grow, shake, fall
holds     an emoji in a person's hand     says      2 or 3 words in a speech bubble

{plan}
Use at least 3 different places. The main character is in every scene, with the
same emoji or the same colour.
{rules}
Then run: {command} check"""
OWN_WORDS = """The voice says the user's own script. The program adds the words by itself, so draw
what fits, in this order:
{scenes}"""
NEW_WORDS = """"say" is what the voice says in that scene: at least 15 words, in one or two sentences.
Good: "Every morning the little fox walked to the river, but today the water was gone."
Scene 1 makes people curious. The other scenes tell one story, or explain the topic step
by step. The last scene is a clear ending."""
TRUTH = """The words are only for the viewers: never mention scenes, files, instructions, the voice or
the narrator.
Use the facts of the user exactly. Never invent numbers, dates, names of real people,
quotes or experts."""
APPROVE = """FOR CLAUDE ONLY: your whole reply now is the message between the lines, with the title, all {count} numbered
lines and the question. The user has not seen the story yet. Copy it, then stop and
wait. Show no command.
---
"{title}", about {seconds} seconds

{lines}

Please check the facts. Shall I make the video, or do you want to change something?
---
Only after the user says yes, run this with the Bash tool and a timeout of 600000:
  {command} make
If the user wants a change, change only that in "{target}" with the Edit tool, and run:
  {command} check"""
GO = """NEXT STEP: run this with the Bash tool and a timeout of 600000:
  {command} make"""

DRIVER = """<script>
tick = () => {};
(async () => {
  let send = (path, body) => fetch(path, { method: 'POST', body });
  try {
    let job = await (await fetch('/job')).json(), worker = Number(new URLSearchParams(location.search).get('n'));
    let [wide, high, top, sky] = job.view, zoom = job.width / wide;
    canvas.width = job.width; canvas.height = job.height; WIDE = wide; SKY = sky;
    SPOT = { left: wide * 0.21, middle: wide / 2, center: wide / 2, right: wide * 0.79 };
    let onePlace = drawPlace, oneWeather = drawWeather;
    let tiles = paint => { for (copy = 0; copy * 720 < wide; copy++) { ctx.save(); ctx.translate(copy * 720, 0); ctx.beginPath(); ctx.rect(-1, 0, 722, 1280); ctx.clip(); paint(copy); ctx.restore(); } copy = 0; };
    // A wide stage is the same place twice; outside, the second half is mirrored so that the hills meet.
    drawPlace = (place, time, weather, s) => tiles(n => { if (n % 2 && !INSIDE[place]) { ctx.translate(720, 0); ctx.scale(-1, 1); } onePlace(place, time, weather, s); });
    drawWeather = (weather, s) => tiles(() => oneWeather(weather, s));
    let title = (text, s) => {
      let lines = wrapText(text, wide > 720 ? 84 : 76, wide * 0.86), size = wide > 720 ? 84 : 76, a = Math.min(1, s * 2) * Math.min(1, Math.max(0, 3.2 - s) * 2);
      ctx.save(); ctx.globalAlpha = a; ctx.lineJoin = 'round'; ctx.strokeStyle = 'rgba(0,0,0,0.75)'; ctx.lineWidth = 16; ctx.fillStyle = '#ffe082'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      lines.forEach((line, i) => { let y = top + 95 + i * size * 1.15; ctx.font = 'bold ' + size + 'px sans-serif'; ctx.strokeText(line, wide / 2, y); ctx.fillText(line, wide / 2, y); }); ctx.restore();
    };
    for (let [n, scene] of job.scenes.entries()) {
      if (n % job.workers != worker || !scene.things) continue;
      let parts = [];
      for (let i = 0; i < scene.frames; i++) {
        ctx.setTransform(zoom, 0, 0, zoom, 0, -top * zoom); ctx.globalAlpha = 1; ctx.shadowBlur = 0;
        drawScene(scene, i / job.fps);
        if (n == 0) title(job.title, i / job.fps);
        parts.push(await new Promise(done => canvas.toBlob(done, 'image/jpeg', 0.93)));
        if (parts.length == 30 || i == scene.frames - 1) { await send('/frames/' + n, new Blob(parts)); parts = []; }
      }
      await send('/end/' + n);
    }
    if (worker == 0 && job.music) {
      let now = 0; audio = new OfflineAudioContext(1, Math.ceil(job.seconds * job.rate), job.rate);
      Object.defineProperty(audio, 'state', { value: 'running' }); Object.defineProperty(audio, 'currentTime', { get: () => now });
      speakers = audio.createGain(); speakers.connect(audio.destination); nextStep = 0; lastTime = 0;
      for (; now < job.seconds; now += 0.1) playMusic(job.music, now, job.seconds, true);
      await send('/music', (await audio.startRendering()).getChannelData(0));
    }
    await send('/done');
  } catch (e) { await send('/problem', String(e && e.stack || e)); }
})();
</script>"""


class StoryError(Exception):
    """A mistake in story.json that Claude has to correct."""


def note_path(folder: Path) -> Path:
    """Where the choices of the user for this folder are remembered."""
    name = re.sub(r"\W+", "-", str(folder)).strip("-")[-120:]
    return narrate.CACHE / "animated" / f"{name}.txt"


def write_note(folder: Path, text: str) -> None:
    note = note_path(folder)
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text(text, encoding="utf-8")


def read_choices(folder: Path) -> str:
    note = note_path(folder)
    return note.read_text(encoding="utf-8") if note.is_file() else ""


def shape_of(choices: str) -> str:
    named = next((name for name in VIEWS if name in choices), "")
    if not named and "youtube" in choices and "short" not in choices:
        return "wide"
    return named or "tall"


def length_of(choices: str) -> str:
    longer = r"\blong|\b(?:1|2|3|one|two|three|a)[ -]*min|\b(?:60|90|120)\b"
    return "long" if re.search(longer, choices) else "short"


def pictures_of(choices: str, media: list[Path]) -> str:
    """cartoons, own or both."""
    if not media:
        return "cartoons"
    if "both" in choices or "mix" in choices:
        return "both"
    drawn, own = re.search(DRAWN, choices), re.search(OWN, choices)
    if drawn and own:
        return "both"
    if own:
        return "own"
    return "cartoons" if drawn else "both"


def settle(new: str, old: str, media: list[Path]) -> str:
    """The choices in fixed words. What is said now counts more than what was said."""

    def latest(pattern: str) -> str:
        return new if re.search(pattern, new) else old

    kind = [
        word for word in ("topic", "script", TRUSTED) if word in f"{old} {new}".split()
    ]
    if "script" in new.split() and "topic" in kind:
        kind.remove("topic")
    voice = voice_of(
        latest(r"voice|narrat|text only|american|british|\b(?:wo)?man\b|male")
    )
    spoken = next(
        (" ".join(k) for k, v in narrate.VOICES.items() if v == voice), "no voice"
    )
    pictures = pictures_of(latest(rf"both|mix|{DRAWN}|{OWN}"), media)
    if NO_PICTURES in old and media and "both" not in new:
        pictures = "own"  # Copied in after the question: the user wants to see them.
    sound = latest(r"music|" + "|".join(MOODS))
    mood = next((name for name in MOODS if name in sound), "music")
    if re.search(r"\b(?:no|without) music|music (?:no|off)\b", sound):
        mood = "no music"
    shape = shape_of(latest("|".join(VIEWS) + "|short|reel|tiktok|youtube"))
    length = length_of(latest(r"short|long|min|sec|\d"))
    return ", ".join([*kind, spoken, pictures, shape, length, mood])


def voice_of(choices: str) -> str | None:
    if re.search(r"\b(?:no|without)(?: a)? (?:voice|narrat)|text only", choices):
        return None
    words = set(re.findall(r"[a-z]+", choices))
    accent = "british" if words & {"british", "uk"} else "american"
    return narrate.VOICES[accent, "man" if words & {"man", "male"} else "woman"]


def script_scenes(folder: Path, choices: str) -> list[str]:
    """The user's own script, cut into scenes; empty when there is none."""
    script = narrate.find_script(folder)
    if re.search(r"\btopic\b", choices) or not script.is_file():
        return []
    sentences = narrate.read_script(script)[0]
    certain = re.search(r"\bscript\b", choices)
    if not certain and len(" ".join(sentences).split()) < MIN_SCRIPT:
        return []  # A topic that was saved by mistake.
    scenes: list[str] = []
    for sentence in sentences:
        if scenes and len(scenes[-1].split()) < 7:
            scenes[-1] += f" {sentence}"
        else:
            scenes.append(sentence)
    if len(scenes) > MOST_SCENES:
        size = len(scenes) / MOST_SCENES
        cuts = [round(n * size) for n in range(MOST_SCENES + 1)]
        scenes = [" ".join(scenes[a:b]) for a, b in pairwise(cuts)]
    return scenes


def spread_pictures(
    folder: Path, count: int, media: list[Path], pictures: str
) -> dict[int, str]:
    """Which scenes show a file of the user, counted from 0."""
    if pictures == "cartoons":
        return {}
    if pictures == "own":
        shown = [media[n * len(media) // count] for n in range(count)]
        if len(media) > count:
            shown = media[:count]
    else:  # Every second scene, so that cartoons and pictures take turns.
        shown = media[: count // 2]
    places = range(count) if pictures == "own" else range(1, count, 2)
    # From the folder: a picture may lie in a folder inside it.
    return {
        n: str(path.relative_to(folder)) for n, path in zip(places, shown, strict=False)
    }


def scene_count(folder: Path, choices: str) -> int:
    return len(script_scenes(folder, choices)) or SCENES[length_of(choices)]


# Men, women, children and people at work are drawn as whole people.
FACES = "\U0001f466\U0001f467\U0001f468\U0001f469\U0001f474\U0001f475\U0001f9d1\U0001f9d2\U0001f9d3"
# Whole animals look better in a scene than their heads.
BODIES = dict(
    zip(
        "\U0001f430\U0001f436\U0001f431\U0001f42f\U0001f42e\U0001f437\U0001f435\U0001f434"
        "\U0001f42d\U0001f432",
        "\U0001f407\U0001f415\U0001f408\U0001f405\U0001f404\U0001f416\U0001f412\U0001f40e"
        "\U0001f401\U0001f409",
        strict=True,
    )
)


def to_emoji(what: str) -> str:
    """Small models write "dragon" where an emoji belongs."""
    word = what.strip()
    if word in BODIES:
        return BODIES[word]
    if word and word[0] in FACES:
        return "person"
    if not re.search(r"[a-zA-Z]", word):
        return word
    name = re.sub(r"[^a-z ]", " ", word.lower()).split()
    if PEOPLE & set(name):
        return "person"
    if drawn := re.search(r"[\u2600-\u27bf\U0001f300-\U0001faff]", word):
        return drawn[0]
    # The last word counts most: a "green dragon" is a dragon.
    for one in (" ".join(name), *reversed(name)):
        for form in dict.fromkeys((one, one.removesuffix("s"))):
            if form in ALSO:
                return ALSO[form]
            for full in (form, f"{form} face", f"{form} symbol"):
                try:
                    found = unicodedata.lookup(full.upper())
                except KeyError:
                    continue
                if ord(found) >= 0x1F300:
                    return found
    return ""


def keep_apart(things: list[Json]) -> None:
    """Nobody walks to a place where somebody else already stands."""
    spots = ("middle", "right", "left")
    taken: set[tuple[bool, str]] = set()
    moving: list[dict[str, Json]] = []
    for thing in things:
        if not isinstance(thing, dict):
            continue
        for key in ("at", "to"):
            if key in thing and thing[key] not in spots:
                thing[key] = "middle"
        start, end = str(thing.get("at") or "middle"), thing.get("to")
        if end in spots and end != start:
            moving.append(thing)
        else:
            thing.pop("to", None)
            sky = thing.get("level") == "sky"
            free = [spot for spot in (start, *spots) if (sky, spot) not in taken]
            thing["at"] = free[0] if free else start
            taken.add((sky, free[0] if free else start))
    for thing in moving:
        sky, start = thing.get("level") == "sky", str(thing.get("at") or "middle")
        wanted = str(thing["to"])
        free = [spot for spot in (wanted, *spots) if (sky, spot) not in taken]
        end = free[0] if free else wanted
        taken.add((sky, end))
        if end == start:
            del thing["to"]
        else:
            thing["to"] = end


def parse_story(text: str) -> dict[str, Json]:
    """Read JSON, and forgive what small models often add to it."""
    text = re.sub(r"^\s*```\w*\s*|\s*```\s*$", "", text)
    text = re.sub(r",(\s*[}\]])", r"\1", text)
    try:
        story: Json = json.loads(text)
    except json.JSONDecodeError as error:
        lines = text.splitlines()
        line = lines[error.lineno - 1].strip() if error.lineno <= len(lines) else ""
        raise StoryError(
            f"story.json is not correct JSON: {error.msg} in line {error.lineno}: {line}"
        ) from error
    if isinstance(story, list):
        story = {"scenes": story}
    if not isinstance(story, dict) or not isinstance(story.get("scenes"), list):
        raise StoryError('story.json needs a list called "scenes".')
    return story


def load_story(folder: Path, choices: str) -> tuple[str, str, list[dict[str, Json]]]:
    """Title, music and complete scenes, or a StoryError that says what to fix."""
    target = folder / "story.json"
    if not target.is_file():
        raise StoryError("there is no story.json yet.")
    story = parse_story(target.read_text(encoding="utf-8-sig"))
    found = story["scenes"]
    scenes = (
        [s for s in found if isinstance(s, dict)] if isinstance(found, list) else []
    )
    own = script_scenes(folder, choices)
    if own and len(scenes) != len(own):
        raise StoryError(
            f"story.json has {len(scenes)} scenes, but the script needs {len(own)}."
        )
    needed = SCENES[length_of(choices)]
    if not own and len(scenes) < needed * 0.8:
        raise StoryError(
            f"story.json has only {len(scenes)} scenes. "
            f"Write {needed - len(scenes)} more scenes, before the last one."
        )
    media = narrate.find_media(folder)
    shown = spread_pictures(folder, len(scenes), media, pictures_of(choices, media))
    seen: dict[str, int] = {}
    for number, scene in enumerate(scenes):
        if own:
            scene["say"] = own[number]
        say = scene.get("say")
        if not isinstance(say, str) or not re.search(r"\w", say):
            raise StoryError(f'scene {number + 1} has no "say".')
        if re.search(
            r"story\.json|EMOJI|\bJSON\b|at least 15 words|One sentence of", say
        ):
            raise StoryError(f"scene {number + 1} repeats the instructions: {say}")
        scene["say"] = re.sub(r"\s+", " ", say).strip()
        for extra in ("kind", "caption", "title", "file", "text"):
            scene.pop(extra, None)
        if number in shown:
            scene["picture"] = shown[number]
            continue
        scene.pop("picture", None)
        things = scene.get("things")
        kept: list[Json] = []
        for thing in things if isinstance(things, list) else []:
            if isinstance(thing, dict) and thing.get("what") not in (None, "", "EMOJI"):
                if says := thing.pop("says", None):
                    thing["say"] = says
                thing["what"] = to_emoji(str(thing["what"]))
                if thing["what"]:
                    kept.append(thing)
        if not kept:
            raise StoryError(f'scene {number + 1} has no "things" with an emoji.')
        keep_apart(kept)
        scene["things"] = kept
        place = str(scene.get("place") or "park")
        scene["visit"] = seen.get(place, 0)
        seen[place] = seen.get(place, 0) + 1
    title, music = story.get("title"), str(story.get("music") or "").lower()
    return (
        title if isinstance(title, str) else "",
        music if music in MOODS else "happy",
        scenes,
    )


def start(folder: Path) -> None:
    media, script = narrate.find_media(folder), narrate.find_script(folder)
    own = script_scenes(folder, "")
    topic = ASK_TOPIC
    if own:
        topic = FOUND_SCRIPT.format(name=script.name, first=own[0], last=own[-1])
    # Words that were here before Claude wrote anything need no second look.
    write_note(folder, f"{TRUSTED if own else ''} {'' if media else NO_PICTURES}")
    names = ", ".join(f.name for f in media)
    print(
        QUESTIONS.format(
            topic=topic,
            media=f"I found {names}."
            if names
            else "For your own, copy them into this folder before you answer.",
            command=COMMAND,
        )
    )


def story(folder: Path, said: str) -> None:
    media, note = narrate.find_media(folder), read_choices(folder)
    asked = re.search(r"\bown\b|\bboth\b|photos and clips", said)
    if asked and not media and not re.search(DRAWN, said):
        strange = [f.name for f in folder.iterdir() if f.suffix.lower() in UNUSABLE]
        other = f" (I cannot use {', '.join(strange)})" if strange else ""
        print(NEED_PICTURES.format(folder=folder, other=other))
        return
    kept = " ".join(word for word in (TRUSTED, NO_PICTURES) if word in note)
    choices = settle(said, kept, media)
    write_note(folder, choices)
    own = script_scenes(folder, choices)
    if re.search(r"\bscript\b", choices) and not own:
        print(SAVE.format(script=folder / "script.txt"))
        return
    count = scene_count(folder, choices)
    shown = spread_pictures(folder, count, media, pictures_of(choices, media))
    target = folder / "story.json"
    if own and len(shown) == count:
        scenes: list[Json] = [{"say": say} for say in own]
        target.write_text(json.dumps({"title": "", "scenes": scenes}), encoding="utf-8")
        print(GO.format(command=COMMAND))
        return
    plan = [
        f'Scene {n + 1} shows the file "{name}" of the user: leave out place and things.'
        for n, name in shown.items()
    ]
    words = "\n".join(f"  Scene {n}: {say}" for n, say in enumerate(own, start=1))
    print(
        STORY.format(
            what="drawings" if own else "story",
            target=target,
            count=count,
            format=FORMAT.format(
                say="" if own else ' "say": "What the voice says in this scene.",'
            ),
            places=PLACES,
            plan="\n".join(plan),
            rules=OWN_WORDS.format(scenes=words) if own else f"{NEW_WORDS}\n{TRUTH}",
            command=COMMAND,
        )
    )


def take_script(folder: Path, words: list[str]) -> str:
    """The choices. A script that Claude put into the command is saved unchanged."""
    texts = [word for word in words if len(word.split()) > 4]
    choices = " ".join(w for w in words if w not in texts).lower().replace(",", " ")
    script = max(texts, key=len, default="")
    if len(script.split()) >= MIN_SCRIPT and len(narrate.split_sentences(script)) > 1:
        target = folder / "script.txt"
        if target.is_file() and target.read_text(encoding="utf-8") != script:
            target.replace(folder / "script-before.old")  # Never lose the user's text.
        target.write_text(script, encoding="utf-8")
        return "script " + re.sub(r"\btopic\b", "", choices)
    return choices


def check(folder: Path, choices: str) -> None:
    title, _, scenes = load_story(folder, choices)
    if TRUSTED in choices and script_scenes(folder, choices):
        print(GO.format(command=COMMAND))
        return
    words = [str(scene["say"]) for scene in scenes]
    lines = "\n".join(f"{n}. {say}" for n, say in enumerate(words, start=1))
    print(
        APPROVE.format(
            title=title or "Your video",
            count=len(words),
            seconds=round(sum(len(say.split()) for say in words) / 2.5),
            lines=lines,
            command=COMMAND,
            target=folder / "story.json",
        )
    )


class Studio:
    """Lets a hidden browser draw the cartoon scenes and play the music."""

    def __init__(self, job: Mapping[str, object], folder: Path) -> None:
        self.job, self.folder = job, folder
        self.music: bytes = b""
        self.problem = ""
        self.finished = 0
        self.changed = threading.Condition()
        self.writers: dict[str, subprocess.Popen[bytes]] = {}

    def clip(self, number: str | int) -> Path:
        return self.folder / f"scene-{number}.mp4"

    def add_frames(self, number: str, frames: bytes) -> None:
        if number not in self.writers:
            command = [narrate.FFMPEG, "-y", "-loglevel", "error", "-f", "image2pipe"]
            command += ["-c:v", "mjpeg", "-framerate", str(narrate.FPS), "-i", "-"]
            command += ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "14"]
            command += ["-pix_fmt", "yuv420p", str(self.clip(number))]
            self.writers[number] = subprocess.Popen(command, stdin=subprocess.PIPE)
        pipe = self.writers[number].stdin
        assert pipe is not None
        pipe.write(frames)

    def handle(self, path: str, body: bytes) -> None:
        action, _, value = path.strip("/").partition("/")
        if action == "frames":
            self.add_frames(value, body)
        elif action == "end":
            self.writers[value].communicate()
            print(f"Drawing: scene {int(value) + 1} is ready", flush=True)
        elif action == "music":
            self.music = body
        else:
            with self.changed:
                if action == "problem":
                    self.problem = body.decode(errors="replace")
                self.finished += 1
                self.changed.notify_all()

    def run(self) -> None:
        studio = self
        page = STAGE.read_bytes() + DRIVER.encode()
        job = json.dumps(self.job).encode()

        class Handler(http.server.BaseHTTPRequestHandler):
            @override
            def log_message(self, format: str, *args: object) -> None:
                pass

            def reply(self, body: bytes, kind: str) -> None:
                self.send_response(200)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self) -> None:
                if self.path == "/job":
                    self.reply(job, "application/json")
                else:
                    self.reply(page, "text/html; charset=utf-8")

            def do_POST(self) -> None:
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                try:
                    studio.handle(self.path, body)
                except (OSError, KeyError) as error:
                    studio.handle("/problem", str(error).encode())
                self.reply(b"", "text/plain")

        browser = save.find_browser()
        if browser is None:
            sys.exit("FAILED: install Google Chrome or Microsoft Edge first.")
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        address = f"http://127.0.0.1:{server.server_port}/"
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
            windows = [
                subprocess.Popen(
                    [
                        browser,
                        "--headless=new",
                        "--no-first-run",
                        f"--user-data-dir={Path(profile) / str(n)}",
                        f"{address}?n={n}",
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                for n in range(WORKERS)
            ]
            try:
                with self.changed:
                    while not self.problem and self.finished < WORKERS:
                        self.changed.wait(1)
                        if all(window.poll() is not None for window in windows):
                            break
            finally:
                for window in windows:
                    window.terminate()
                    window.wait()
                server.shutdown()
        if self.problem or self.finished < WORKERS:
            sys.exit(f"FAILED: the drawing stopped. {self.problem}")


def silent_reading(words: list[str]) -> tuple[np.ndarray, list[float]]:
    """No voice: give viewers time to read each scene."""
    starts: list[float] = []
    moment = 0.4
    for say in words:
        starts.append(moment)
        moment += max(2.5, len(say.split()) * 0.38) + narrate.PAUSE
    return np.zeros(int((moment + 0.8) * narrate.RATE), np.float32), starts


def make(folder: Path, choices: str) -> None:
    title, mood, scenes = load_story(folder, choices)
    shape, voice = shape_of(choices), voice_of(choices)
    size = narrate.SHAPES[shape]
    mood = next((name for name in MOODS if name in choices), mood)
    if re.search(r"\b(?:no|without) music|music (?:no|off)\b", choices):
        mood = ""
    # The voice comes first: it decides how long every scene is.
    firsts: list[int] = []
    sentences: list[str] = []
    for scene in scenes:
        firsts.append(len(sentences))
        sentences += narrate.split_sentences(str(scene["say"]))
    if voice is None:
        sound, starts = silent_reading(sentences)
    else:
        narrate.download_voice()
        sound, starts = narrate.speak(sentences, voice)
    seconds = len(sound) / narrate.RATE
    moments = [0.0, *(starts[n] - narrate.PAUSE / 2 for n in firsts[1:]), seconds]
    for number, scene in enumerate(scenes):
        length = moments[number + 1] - moments[number]
        scene["seconds"] = length
        scene["frames"] = round((length + narrate.FADE + 0.2) * narrate.FPS)
        if "picture" in scene:
            scene.pop("things", None)
    job = {
        "title": title,
        "music": mood,
        "scenes": scenes,
        "seconds": seconds,
        "rate": narrate.RATE,
        "fps": narrate.FPS,
        "view": VIEWS[shape],
        "width": size[0],
        "height": size[1],
        "workers": WORKERS,
    }
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work:
        studio = Studio(job, Path(work))
        studio.run()
        if studio.music:
            music = np.frombuffer(studio.music, np.float32)[: len(sound)]
            loud = 0.55 if voice is None else 0.16
            level = loud / max(0.01, float(np.abs(music).max()))
            sound = sound + np.pad(music, (0, len(sound) - len(music))) * level
        track = Path(work) / "sound.wav"
        with wave.open(str(track), "wb") as file:
            file.setnchannels(1)
            file.setsampwidth(2)
            file.setframerate(narrate.RATE)
            file.writeframes((np.clip(sound, -1, 1) * 32767).astype("<i2").tobytes())
        every = [
            narrate.Shot(
                folder / str(scene["picture"])
                if "picture" in scene
                else studio.clip(n),
                moments[n],
                moments[n + 1],
            )
            for n, scene in enumerate(scenes)
        ]
        # A picture that stays for two scenes is one long shot.
        shots = every[:1]
        for shot in every[1:]:
            if shot.path == shots[-1].path:
                shots[-1].end = shot.end
            else:
                shots.append(shot)
        name = re.sub(r"[^\w]+", "-", title.lower()).strip("-")[:40] or "video"
        target = folder / f"animated-{name}-{shape}.mp4"
        captions = narrate.make_captions(sentences, starts, seconds)
        narrate.render(shots, captions, size, seconds, track, target, CAPTIONS[shape])
    print(
        f"DONE: {target} ({seconds:.0f} seconds, {target.stat().st_size / 1e6:.1f} MB)"
    )
    files = dict.fromkeys(str(s["picture"]) for s in scenes if "picture" in s)
    drawn = sum("picture" not in scene for scene in scenes)
    print(
        f"Pictures: {drawn} drawn scenes; from the user: {', '.join(files) or 'none'}"
    )
    print(AGAIN.format(command=COMMAND))


def main() -> None:
    narrate.COMMAND = COMMAND
    step, *words = sys.argv[1:] or ["make"]
    folder = narrate.find_folder(step)
    if step == "start":
        start(folder)
        return
    if step == "story":
        story(folder, take_script(folder, words))
        return
    choices = read_choices(folder)
    try:
        if step == "check":
            check(folder, choices)
        elif step == "make":
            said = " ".join(words).lower().replace(",", " ")
            media = narrate.find_media(folder)
            if not media and re.search(r"\bown\b|\bboth\b", said):
                print(NEED_PICTURES.format(folder=folder, other=""))
                return
            choices = settle(said, choices, media)
            write_note(folder, choices)
            make(folder, choices)
        else:
            sys.exit("STOP. Use: start, story, check or make.")
    except StoryError as error:
        print(
            f"NEXT STEP: {error}\nCorrect only that in "
            f'"{folder / "story.json"}", then run: {COMMAND} check'
        )


if __name__ == "__main__":
    narrate.use_native_python()
    main()
