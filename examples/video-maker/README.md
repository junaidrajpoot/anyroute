# Make a cartoon video from one idea

Type an idea, and Claude Code writes the story. The page in this folder draws it
and saves a vertical MP4 with music, 30 seconds to 3 minutes long. You need
AnyRoute CC, Claude Code and nothing else: no FFmpeg and no editing app.

![Two videos written by free models](preview.png)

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

Change `[YOUR IDEA]` in the first line, then paste this:

```text
Make an animated video about: [YOUR IDEA]

1. Read only the first 69 lines of index.html in this folder (Read tool, limit 69). They explain everything you can use. The rest is the drawing engine: do not read it.
2. Think of a clear little story with 5 scenes of 6 seconds: a beginning, a problem or a journey, and a happy ending.
3. In index.html, use the Edit tool to replace this one line with your video, in exactly the same format as the example in the comment:
let video = null; // YOUR VIDEO GOES HERE

Rules:
- Do everything now, without stopping. Never ask me a question: you choose the music, titles, places, colours and emoji yourself.
- Write all 5 scenes. Choose the music that fits the story.
- Use a different place in at least 3 of the scenes, and keep the same main character (same colour) in the whole story.
- Every scene needs a title, a place, a caption and 3 to 5 things. At least one thing moves.
- Choose emoji that really show the story.
- Use only words from the lists in the comment. Change nothing else in index.html.
- Never use the Write tool on index.html and never rewrite the whole file. If an edit fails, read those lines again and retry the same small edit.
- Finish by checking the commas and brackets.
```

### Ideas to try

Copy one in place of `[YOUR IDEA]`, or change it to fit you:

| Type | Idea |
|---|---|
| Story | a shy dragon who learns to make friends |
| Story | a cat who flies to the moon to find cheese |
| Story | a small fish who crosses the ocean to find its family |
| Everyday life | a man who misses the bus but still gets to work on time |
| Everyday life | a girl who dreams of opening her own bakery |
| Learning | how a coffee bean travels from a farm to your morning cup |
| Learning | how a message travels around the world to a friend |
| Learning | why the moon seems to change its shape |
| Advice | why you should start saving a little money every month |
| Advice | five small habits that help you sleep better |
| Business | how a small pizza shop became the busiest in town |
| Celebration | a birthday surprise for my best friend Sara |

The best ideas say **who** it is about and **what happens**. "A man who misses the
bus but still gets to work on time" works better than "a video about work".

## 4. Make it 2 to 3 minutes long (optional)

![A long story in 12 different places, written by a free model](long-preview.png)

Every part adds 30 seconds. When the first video is ready, paste this in the same
folder:

```text
Make the video in index.html 2 minutes long. Write part 2, part 3 and part 4, then stop.

1. Read only the first 260 lines of index.html (Read tool, limit 260), up to the line that says STOP READING HERE: the comment, and the scenes that are already there.
2. Continue the same story with 5 new scenes of 6 seconds in each part:
   - Part 2: the main character meets someone new and starts a bigger adventure.
   - Part 3: something goes wrong, and it looks impossible.
   - Part 4: a clever idea solves it, and the story ends happily.
3. Write one part at a time. For part 2, use the Edit tool to replace this one line with the finished list of 5 scenes:
let part2 = []; // PART 2 GOES HERE
Then do the same for part 3, and then for part 4.

Rules:
- Do everything now, without stopping. Never ask me a question: you make all the choices yourself.
- Use exactly the same format, main character and colours as the scenes that are already there.
- Never use the same place twice in a row. Use at least 4 different places in each part, from the list of places in the comment.
- Every scene has a new title, a new caption, and 3 to 5 things that were not all in the scene before. At least one thing moves.
- Never use the Write tool on index.html and never rewrite the whole file. Make one small edit for each part.
- Do not change the scenes that are already there. Leave the lines for part 5 and part 6 as they are.
- Check the commas and brackets after each part.
```

Some free models carry on and fill all six parts, which makes 3 minutes. For
exactly 1 minute, ask for part 2 only. Stories that visit many places look best
when they are long.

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
keep the page visible. The MP4 goes to your Downloads folder.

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
- The style is simple cartoons with emoji. It suits short stories and explainers,
  not realistic video.
