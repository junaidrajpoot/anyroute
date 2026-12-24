---
name: animated-video
description: Make an animated cartoon video with a spoken voice from a topic or the user's own script, with drawn scenes, the user's own photos and clips, or both. Started by the user with /animated-video.
disable-model-invocation: true
---

Use the Bash tool (on Windows, the PowerShell tool if there is no Bash tool) to run this command now, without cd:

uv run "${CLAUDE_SKILL_DIR}/animate.py" start

It prints a message for the user. Send it as normal text in your reply, stop, and wait for the user's answer. After that, every command prints what to do next. Do exactly that, one step at a time, until a command prints DONE. Then tell the user the name of the video file. If a command prints STOP or FAILED, show the user the message and stop.

Rules:

- Never use the AskUserQuestion tool or the Skill tool here.
- Do not write your own code. animate.py makes the pictures, the voice and the video.
- Create no files except story.json and script.txt.
- Never change a script that the user wrote.
- If the user wants the finished video with other pictures, or another voice, shape or music, run `uv run "${CLAUDE_SKILL_DIR}/animate.py" make` followed by what changes, for example `make own pictures`. The program finds the pictures by itself: never search the folder and never open the images.
