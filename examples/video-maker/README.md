# Make a cartoon video from one idea

Type an idea, and Claude Code writes the story. The page in this folder draws it
and saves a 30-second vertical MP4. You need AnyRoute CC, Claude Code and nothing
else: no FFmpeg and no editing app.

![Two videos written by free models](preview.png)

## 1. Get the starter page

macOS (Terminal):

```bash
mkdir -p ~/Downloads/my-video && curl -fsSL "https://raw.githubusercontent.com/junaidrajpoot/anyroute/main/examples/video-maker/index.html" -o ~/Downloads/my-video/index.html
```

Windows (PowerShell):

```powershell
mkdir "$HOME\Downloads\my-video" -Force; irm "https://raw.githubusercontent.com/junaidrajpoot/anyroute/main/examples/video-maker/index.html" -OutFile "$HOME\Downloads\my-video\index.html"
```

## 2. Open the folder in Claude Code

Open the **my-video** folder and start a new chat. In the Claude Desktop app,
press **Cmd+Shift+M** (Windows: **Ctrl+Shift+M**) and choose **Manual**, then
click **Allow** when Claude asks.

## 3. Make the video

Change `[YOUR IDEA]` in the first line, then paste this:

```text
Make a 30-second animated video about: [YOUR IDEA]

1. Read index.html in this folder. The comment at the top explains everything you can use.
2. Think of a clear little story with 5 scenes of 6 seconds: a beginning, a problem or a journey, and a happy ending.
3. In index.html, use the Edit tool to replace this one line with your video, in exactly the same format as the example in the comment:
let video = null; // YOUR VIDEO GOES HERE

Rules:
- Use a different place in at least 3 of the scenes, and keep the same main character (same colour) in the whole story.
- Every scene needs a title, a place, a caption and 3 to 5 things. At least one thing moves.
- Choose emoji that really show the story.
- Use only words from the lists in the comment. Change nothing else in index.html.
- Finish by checking the commas and brackets.
```

## 4. Save the MP4

```text
Open index.html from this folder in your built-in browser. If you see a red message under the video, fix that mistake first.
Click "Save video" and wait 40 seconds without touching the page.
Then move the new .mp4 file from my Downloads folder into this folder and tell me its name.
```

You can also open `index.html` in Chrome or Edge yourself and click **Save
video**. The file goes to your Downloads folder. Keep the page open and visible
while it records.

## Tips

- In our tests, NVIDIA's Nemotron 3 Nano Omni with **Effort** set to **Off** was
  the fastest and most reliable free model for this.
- Something looks wrong? Tell Claude in plain words: "In scene 2, use a bus
  instead of a car."
- For a new video, download the starter page again into a new folder.
- The style is simple cartoons with emoji. It suits short stories and explainers,
  not realistic video.
