# Your first custom skill: an animated birthday card

Type `/birthday-card` and a name. Claude writes a short message and saves an animated
card with a cake and falling confetti as **one HTML file** that opens with a double-click.

It is a small example on purpose: one text file, no scripts and nothing else to install.
Use it to learn how to add your own skills to Claude Code.

![A birthday card made with this skill](preview.png)

## 1. Install it once

### The way shown in the video

1. Download **[Birthday-Card-SKILL.md.zip](https://github.com/junaidrajpoot/anyroute/raw/main/examples/birthday-card/Birthday-Card-SKILL.md.zip)**.
2. Copy the path of the zip file. On a Mac, right-click the file, hold **Option** and
   choose **Copy as Pathname**. On Windows, right-click it and choose **Copy as path**.
3. Start a new session in Claude Code, paste the path, and paste this prompt under it:

```text
Install the custom Claude Code skill using the above file zip file path. First look inside without running anything, and tell me what it does and which commands or scripts it has. Wait for my OK. Then copy the whole skill folder to ~/.claude/skills/my-skill, so that SKILL.md is directly inside it. If that folder already exists, ask me before you replace anything. At the end, show me the files in the folder.
```

### Or with one command

macOS (Terminal):

```bash
mkdir -p ~/.claude/skills/birthday-card && cd ~/.claude/skills/birthday-card && curl -fsSLO "https://raw.githubusercontent.com/junaidrajpoot/anyroute/main/examples/birthday-card/SKILL.md"
```

Windows (PowerShell):

```powershell
mkdir "$HOME\.claude\skills\birthday-card" -Force; cd "$HOME\.claude\skills\birthday-card"; irm "https://raw.githubusercontent.com/junaidrajpoot/anyroute/main/examples/birthday-card/SKILL.md" -OutFile SKILL.md
```

Use one of the two ways, not both.

## 2. Make a card

1. **Start a new session.** Claude Code only finds a new skill in a new session.
2. Type `/birthday-card` and a name, for example `/birthday-card Alex`. You can add what
   the person likes: `/birthday-card Alex, loves football`.
3. Click **Allow** when Claude asks to save the file.
4. Double-click `birthday-card.html` to open the card.

## Make it your own

Open `SKILL.md` in a text editor. The top part has the name and says when to use the
skill. The steps below it tell Claude what to do. Change the colors, the emojis or the
steps, save the file and start a new session.

## If `/birthday-card` is not in the list

- Start a new session.
- Check that `SKILL.md` is directly inside its folder in `~/.claude/skills/`, not one
  folder deeper.

Only install skills from people you trust, and look inside before you use them.
