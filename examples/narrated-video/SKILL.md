---
name: narrated-video
description: Make a narrated video from the user's own script and the photos or video clips in the current folder, with a spoken voice, captions and quiet music. Use it when the user asks for a narrated video, a voiceover or a slideshow with a voice.
---

Use the Bash tool (on Windows, the PowerShell tool if there is no Bash tool) to run this command, and do exactly what it prints. Stay in the user's folder: do not use cd.

uv run "${CLAUDE_SKILL_DIR}/narrate.py" start

Every command prints a NEXT STEP. Always do it, one step at a time, until a command prints DONE. Then tell the user the name of the video file. If a command prints STOP or FAILED, show the user the message and stop.

Rules:

- The script belongs to the user. Never change, shorten, translate or add a word.
- Do not write your own code and do not use other tools for the voice or the video. narrate.py does all of it.
- Create no file except script.txt.
