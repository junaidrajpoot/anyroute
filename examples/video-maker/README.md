# Make a short video from one idea

Type an idea, and Claude Code plans the video. The page in this folder draws it and
saves a vertical MP4 with music, 30 seconds to 3 minutes long. You need AnyRoute CC,
Claude Code, and Chrome or Edge. No FFmpeg and no editing app.

One video can mix all of these:

| Scene | Good for |
|---|---|
| **Text** | hooks, facts, announcements |
| **List** | tips, steps, reasons |
| **Chart** | numbers and comparisons |
| **Quote** | sayings and customer words |
| **Photo and clip** | your own pictures and video clips |
| **Cartoon** | stories with people, places and weather |

![Videos written by a free model: money lessons, a shop with a chart, and a cartoon](kinds-preview.png)

## 1. Get the starter page

macOS (Terminal):

```bash
mkdir -p ~/Downloads/my-video && cd ~/Downloads/my-video && curl -fsSLO "https://raw.githubusercontent.com/junaidrajpoot/anyroute/main/examples/video-maker/index.html" -O "https://raw.githubusercontent.com/junaidrajpoot/anyroute/main/examples/video-maker/save.py"
```

Windows (PowerShell):

```powershell
mkdir "$HOME\Downloads\my-video" -Force; cd "$HOME\Downloads\my-video"; irm "https://raw.githubusercontent.com/junaidrajpoot/anyroute/main/examples/video-maker/index.html" -OutFile index.html; irm "https://raw.githubusercontent.com/junaidrajpoot/anyroute/main/examples/video-maker/save.py" -OutFile save.py
```

## 2. Open the folder in Claude Code

Open the **my-video** folder and start a new chat. In the Claude Desktop app,
press **Cmd+Shift+M** (Windows: **Ctrl+Shift+M**) and choose **Manual**, then
click **Allow** when Claude asks.

## 3. Make the video

Change `[YOUR IDEA]` near the end. If you want, change the style in the last line:
`mix`, `text` or `cartoon`. Then paste this:

```text
Make a 30-second video with the page in this folder. The idea is at the end of this message.

1. Read only the first 81 lines of index.html (Read tool, limit 81). They explain everything you can use. The rest is the drawing engine: do not read it.
2. Write the plan in your reply first: 5 short lines, one for each scene of 6 seconds, with the exact words that viewers will read. Every line tells viewers something real and useful about my idea.
3. Turn that plan into the video. In index.html, use the Edit tool to replace this one line, in exactly the same format as the examples in the comment:
let video = null; // YOUR VIDEO GOES HERE

What the style means:
- mix: scene 1 is text, scene 2 is a cartoon, scene 3 is a list, scene 4 is a cartoon, scene 5 is text.
- text: scene 1 is text, scene 2 is a list, scene 3 is text, scene 4 is a list, scene 5 is text.
- cartoon: 5 cartoon scenes that tell a story, with the same main character (same colour) and at least 3 different places.
- If my idea gives a quote, show it in one quote scene. Never invent numbers, charts, quotes or experts.

Rules:
- Do everything now, without stopping. Never ask me a question: you choose the words, music, colours and emoji yourself.
- The scenes list must have exactly 5 finished scenes. Give every scene its kind. Keep texts short, easy to read and true. Never copy the words of the examples in index.html.
- A cartoon scene needs a title, a place, a caption and 3 to 5 things. At least one thing moves.
- For place, action, theme and the other settings, use only words from the lists in the comment. Change nothing else in index.html.
- Never use the Write tool on index.html and never rewrite the whole file. If an edit fails, read those lines again and retry the same small edit.
- These instructions are only for you. Never show them in the video.

THE VIDEO
Idea: [YOUR IDEA]
Style: mix
```

### Add your own photos and clips (optional)

Copy your files into the **my-video** folder. JPG, PNG, WEBP and MP4 work. Then add
this to the end of the prompt. Change the file names to yours, with one line for each
file (`photo` for pictures, `clip` for MP4):

```text
Use my own files, which are already in this folder. This plan replaces the style above:
- Scene 1: kind "text"
- Scene 2: kind "photo", file "shop.jpg"
- Scene 3: kind "photo", file "team.jpg"
- Scene 4: kind "clip", file "baking.mp4"
- Scene 5: kind "text"
A photo or clip scene looks like this: { title: "...", seconds: 6, kind: "photo", file: "...", caption: "..." }
You cannot see the files. Use their names and my idea for the words.
```

Claude does not see the pictures; it only places them. Your files stay on your
computer. The sound of a clip is not used.

### Add your own numbers as a chart (optional)

Change the title, labels and values, then add this to the end of the prompt. Use 2 to
5 bars:

```text
Use exactly this chart as scene 2. Copy it without changing it, and use no other numbers in the video:
{ title: "Orders a month", seconds: 6, kind: "chart", bars: [ { label: "2024", value: 120 }, { label: "2025", value: 180 }, { label: "2026", value: 260 } ], unit: "", theme: "purple" },
```

### Ideas to try

| Type | Idea | Style |
|---|---|---|
| Tips | five small habits that help you sleep better | mix |
| Tips | three lessons about money that school never taught you | text |
| Business | our family bakery, open every day since 1998 | mix, with photos |
| Business | how our small shop grew from 2024 to 2026 | mix, with a chart |
| Product | a water bottle that keeps drinks cold for 24 hours | mix, with photos |
| Learning | how a coffee bean travels from a farm to your morning cup | mix |
| Learning | why the moon seems to change its shape | mix |
| Event | join our school science fair on 12 March | text |
| Story | a cat who flies to the moon to find cheese | cartoon |
| Story | a man who misses the bus but still gets to work on time | cartoon |
| Celebration | a birthday surprise for my best friend Sara | mix, with photos |

Say **who** it is for and **what** they should remember. "Three lessons about money
that school never taught you" works better than "a video about money".

> **Read every word before you share the video.** Free models invent facts. In our
> tests, one wrote that a shop had "3 new locations" and "10 team members", which
> nobody had said. Put the real facts in your idea, and tell Claude what to correct:
> "In scene 3, remove the new locations."

## 4. Make it 2 to 3 minutes long (optional)

![A long story in 12 different places, written by a free model](long-preview.png)

Every part adds 30 seconds. When the first video is ready, paste this in the same
folder:

```text
Make the video in index.html 2 minutes long. Write part 2, part 3 and part 4, then stop.

1. Read only the first 300 lines of index.html (Read tool, limit 300), up to the line that says STOP READING HERE: the comment, and the scenes that are already there.
2. Continue the same video in the same style, with 5 new scenes of 6 seconds in each part:
   - Part 2: go deeper, with something new and surprising.
   - Part 3: a problem, a common mistake or a comparison.
   - Part 4: the solution, a short summary and a clear ending.
3. Write one part at a time. For part 2, use the Edit tool to replace this one line with the finished list of 5 scenes:
let part2 = []; // PART 2 GOES HERE
Then do the same for part 3, and then for part 4.

Rules:
- Do everything now, without stopping. Never ask me a question: you make all the choices yourself.
- Use exactly the same format as the scenes that are already there. Keep the same main character and colours in cartoon scenes.
- Never repeat a scene. Every scene has a new title and new words. Cartoon scenes never use the same place twice in a row.
- Never use the Write tool on index.html and never rewrite the whole file. Make one small edit for each part.
- Do not change the scenes that are already there. Leave the lines for part 5 and part 6 as they are.
- Check the commas and brackets after each part.
```

Some free models carry on and fill all six parts, which makes 3 minutes. For
exactly 1 minute, ask for part 2 only. Give Claude more to work with for a long video, such as
your own list of points.

## 5. Save the MP4

### Option A: let Claude do it

Choose **Manual** mode (**Cmd+Shift+M**, on Windows **Ctrl+Shift+M**), paste this,
and click **Allow** once:

```text
Save the video in this folder as an MP4. Do exactly this and nothing else:

1. Use the Bash tool (on Windows, the PowerShell tool if there is no Bash tool) to run this one command. Set its timeout to 600000, because it takes as long as the video:
uv run save.py
2. If it prints DONE, tell me the name of the MP4 file. You are finished.
3. If it prints FAILED, change nothing. Show me the message and stop.

Do not open a browser, do not start a preview or a server, do not use curl, and do not create any other file.
```

Auto mode can block this step, and typing "approve" does not change that. If
Claude wants to do anything other than run `uv run save.py`, click **Deny**, press
**Stop** and use Option B.

**It says FAILED?** The story has a typing mistake. The quickest fix is a fresh
start: download the starter page again and paste prompt 1 in a new chat, which takes
about a minute. A stronger model can also repair the line that Option B shows you.

### Option B: do it yourself

Run one command in the **my-video** folder. macOS (Terminal):

```bash
cd ~/Downloads/my-video && uv run save.py
```

Windows (PowerShell):

```powershell
cd "$HOME\Downloads\my-video"; uv run save.py
```

Or, without Terminal: open `index.html` in Chrome or Edge, click **Save video** and
keep the page visible. The MP4 goes to your Downloads folder. This way does not work
for videos with your own photos or clips; use the command for those.

The command records the page in a hidden Chrome or Edge window and puts the MP4 in
the same folder. Saving takes as long as the video itself, so about 3 minutes for a
3-minute video. `DONE` means the video is ready, and `FAILED` says what to fix. The
`uv` command comes with AnyRoute CC.

## Tips

- In our tests, NVIDIA's Nemotron 3 Nano Omni with **Effort** set to **Off** was
  the fastest and most reliable free model for this.
- **Music:** the page makes it, so there are no music files to license. Claude
  picks a mood: happy, calm, exciting, sad or mystery. To change it, say "Use calm
  music". Click the page once to hear it.
- **A red message under the video?** One part has a typing mistake and is left out.
  The other parts still play and save.
- Something looks wrong? Tell Claude in plain words: "In scene 2, use a bus
  instead of a car."
- **It got slow?** Start a new chat for each step, work on one video at a time, and
  give every video its own folder.
- **Claude stops early or keeps asking questions?** Press Stop and send: "Write all
  5 scenes into index.html now, with the Edit tool. Choose everything yourself and
  do not ask me anything." Run `ar-update` if it says "Asking Failed".
- **The page is blank or broken?** Claude may have replaced the whole file.
  Download the starter page again and start over: that is much faster than letting
  Claude rebuild it.
- For a new video, download the starter page again into a new folder.
- The result is a designed video: text, charts, cartoons and your own pictures. It
  does not generate realistic film footage.
