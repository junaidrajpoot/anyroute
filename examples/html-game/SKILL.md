---
name: html-game
description: Make a playable 2D or 3D game in one HTML file from an idea, with drawn characters or the user's own pictures, tested by a robot player. Started by the user with /html-game.
disable-model-invocation: true
---

Use the Bash tool (on Windows, the PowerShell tool if there is no Bash tool) to run this command now, without cd:

uv run "${CLAUDE_SKILL_DIR}/game.py" start

It prints a message for the user. Send it as normal text in your reply, stop, and wait for the user's answer. After that, every command prints what to do next. Do exactly that, one step at a time, until a command prints DONE. Then tell the user the name of the game file. If a command prints STOP or FAILED, show the user the message and stop.

Rules:

- Never use the AskUserQuestion tool or the Skill tool here.
- Never write HTML, JavaScript or other code. The engines for 2D and 3D are finished; you only write game.json.
- Create no files except game.json. Never change the finished HTML file.
- Never search the folder and never open the pictures. The program finds them by itself.
- If the user wants neon, cartoon, easier or harder, run `uv run "${CLAUDE_SKILL_DIR}/game.py" build neon` (or cartoon, easy, medium, hard).
- If the user wants another change, edit game.json and run `uv run "${CLAUDE_SKILL_DIR}/game.py" build` again.
