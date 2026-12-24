---
name: narrated-video
description: Make a narrated video from the user's own finished script and the photos or video clips in the current folder, with a spoken voice, captions and quiet music. Started by the user with /narrated-video.
disable-model-invocation: true
---

Use the Bash tool (on Windows, the PowerShell tool if there is no Bash tool) to run this command now, without cd:

uv run "${CLAUDE_SKILL_DIR}/narrate.py" start

It prints a message for the user. Send it as normal text in your reply, stop, and wait for the user's answer. Then run the command that it names. When that prints DONE, tell the user the name of the video file. If it prints STOP or FAILED, show the user the message and stop.

Rules:

- The script belongs to the user. Never write one yourself, and never change, shorten, translate or add a word.
- Never use the AskUserQuestion tool or the Skill tool here.
- Do not write your own code. narrate.py makes the voice and the video.
- Create no file except script.txt.
