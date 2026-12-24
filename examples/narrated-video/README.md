# Your script and your images, with a voice

You bring the words and the pictures. This skill adds a natural voice, moving
images, captions and quiet music, and gives you a finished MP4. The words stay
exactly as you wrote them.

The voice is [Kokoro](https://github.com/hexgrad/kokoro). It is free, also for
commercial videos (Apache 2.0), and it runs on your own computer: no API key, and
your script and images are not uploaded to make the video. Your script does go to
the model you use in Claude Code when you paste it in the chat.

## 1. Install it once

macOS (Terminal):

```bash
mkdir -p ~/.claude/skills/narrated-video && cd ~/.claude/skills/narrated-video && curl -fsSLO "https://raw.githubusercontent.com/junaidrajpoot/anyroute/main/examples/narrated-video/SKILL.md" -O "https://raw.githubusercontent.com/junaidrajpoot/anyroute/main/examples/narrated-video/narrate.py"
```

Windows (PowerShell):

```powershell
mkdir "$HOME\.claude\skills\narrated-video" -Force; cd "$HOME\.claude\skills\narrated-video"; irm "https://raw.githubusercontent.com/junaidrajpoot/anyroute/main/examples/narrated-video/SKILL.md" -OutFile SKILL.md; irm "https://raw.githubusercontent.com/junaidrajpoot/anyroute/main/examples/narrated-video/narrate.py" -OutFile narrate.py
```

It then works in every folder. The first video downloads the voice, about 142 MB,
one time only. You need `uv`, which comes with AnyRoute CC. A Mac needs an Apple
chip and macOS 14 or later.

## 2. Make a video

1. Make a new folder and put your photos (JPG, PNG, WEBP) and clips (MP4) in it.
   Name them in order: `1-shop.jpg`, `2-bread.jpg`, `3-oven.mp4`.
2. Open the folder in Claude Code. In the Claude Desktop app, press
   **Cmd+Shift+M** (Windows: **Ctrl+Shift+M**) and choose **Manual**.
3. Type `/narrated-video` and answer the four questions: your script, your images,
   the voice, and the shape.
4. Click **Allow** when Claude asks.

**For a long script,** save it as `script.txt` next to your images and answer
"file". Then no model touches your words.

## Without Claude

The same script works by itself. In a folder with your images and `script.txt`:

```bash
uv run ~/.claude/skills/narrated-video/narrate.py make voice=bm_george shape=wide
```

To choose when each image appears, first run the command with `plan` instead of
`make`. It numbers your sentences. Then add, for example, `1=1-shop.jpg 4=3-oven.mp4`.

| Setting | Choices |
|---|---|
| `voice` | `af_heart` (American woman), `am_michael` (American man), `bf_emma` (British woman), `bm_george` (British man) |
| `shape` | `tall` for Shorts, `wide` for YouTube, `square` |
| `music` | `yes` or `no` |

## Tips

- Write the way you speak, in short sentences. Write out unusual names and
  abbreviations the way they sound.
- Plan one image for about every 5 to 8 seconds of speech.
- The sound of your clips is not used.
- iPhone photos are often HEIC files. Export them as JPG first.
- Use only photos, clips and words that you are allowed to use.
- Claude stopped halfway? Save your text as `script.txt` and use the command above.
- The voice is best in English.
