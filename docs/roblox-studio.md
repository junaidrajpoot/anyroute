# Use Claude Code inside Roblox Studio

Claude Code can add parts and scripts straight into your open Roblox Studio place.
AnyRoute lets free models do the work. This guide covers the setup, a first prompt,
and 8 prompts that build a small game.

Tested in December 2026 on a Mac, in the Terminal and in the Claude desktop app.
The Windows steps are not tested yet.

- [Before you start](#before-you-start)
- [Step 1: Turn on the connection in Studio](#step-1-turn-on-the-connection-in-studio)
- [Step 2: Connect Claude Code](#step-2-connect-claude-code)
- [Step 3: Choose the models](#step-3-choose-the-models)
- [Step 4: Open Claude Code](#step-4-open-claude-code)
- [Step 5: Send a first prompt](#step-5-send-a-first-prompt)
- [Build a small game: Lava Coin Run](#build-a-small-game-lava-coin-run)
- [If something does not work](#if-something-does-not-work)
- [What was tested](#what-was-tested)

## Before you start

1. Install [Roblox Studio](https://create.roblox.com) and sign in.
2. [Install AnyRoute](../README.md#1-install) and add a free
   [NVIDIA key](../README.md#3-configure-nvidia-nim). A second free provider, such as
   OpenRouter, gives you a backup.
3. Open a **new Baseplate** in Studio.

> [!WARNING]
> A connected AI tool can change **any place you can open in Studio**, not only the
> open one. Start with an empty place. Save a copy before you use it on a real game.

## Step 1: Turn on the connection in Studio

1. Click **MCP off** at the bottom right of Studio.
   You can also open Assistant > **...** > **Manage MCP Servers**.
2. Turn on **Enable Studio as MCP server**. The label changes to **MCP Ready**.

This also turns on **Data access**, which shares prompt information with Roblox. Turn
it off if you do not want that.

**Leave the Claude Desktop switch off.** You will see it under **Quick connect**. It
connects the normal Claude app. AnyRoute uses its own separate Claude profile, so the
switch does not help here. Use the command in step 2.

## Step 2: Connect Claude Code

Run this **once**. It works for both the Terminal and the Claude desktop app.

**Mac**, in Terminal:

```bash
claude mcp add --transport stdio --scope user Roblox_Studio -- /Applications/RobloxStudio.app/Contents/MacOS/StudioMCP
```

**Windows** (not tested), in Command Prompt:

```bat
claude mcp add --transport stdio --scope user Roblox_Studio -- cmd.exe /c %LOCALAPPDATA%\Roblox\mcp.bat
```

Keep the name `Roblox_Studio`, because the prompts below use it. `--scope user` makes
it work in every folder. If it says the server **already exists**, you are already
connected.

To remove the connection later: `claude mcp remove Roblox_Studio -s user`

## Step 3: Choose the models

1. Open AnyRoute's Admin page and go to **Model Config**.
2. Click **Auto-set for Roblox**. It takes one to three minutes.
3. Check the list and click **Apply these settings**.

AnyRoute gives each model a small practice job with tools and keeps only the models
that finish it. The others in the list become backups. **Undo auto-set** puts your
earlier models back. If you do not see the button, update AnyRoute.

Each click uses some of your free requests, so do not run it too often.

## Step 4: Open Claude Code

**Terminal**

1. Run `ar-claude`.
2. Type `/model` and choose **Opus**. AnyRoute sends it to the free model you applied.

**Claude desktop app**

1. Quit Claude fully.
2. In AnyRoute's Admin page, open **Integrations** and click **Connect** on the Claude
   Desktop card. Then open Claude again.
3. Open the **Code** tab, start a **new session** and choose a folder. An empty folder
   is fine.
4. Choose **Opus** in the model menu.

## Step 5: Send a first prompt

Copy this prompt. Later, change only the last line.

```text
Work directly in my open Roblox Studio place. Use only these two tools, with these exact names:
1. mcp__Roblox_Studio__list_roblox_studios - call it first to get the studio_id. If the list is empty, call it again.
2. mcp__Roblox_Studio__execute_luau - it needs 3 arguments: "studio_id", "datamodel_type" (always "Edit") and "code" (the Luau code).
Make every change by running Luau with tool 2. To add a script: Instance.new("Script"), then set Name, Source and Parent. To change a script: find it by name in the game, set its Source to the full new code, and return its Source. End the code with a return line that shows what is now in Studio. Do not write code in the chat.
Task: Add an anchored Bright red Part named Lava to Workspace, size 10, 1, 10, position 20, 0.5, 0. Inside it add a Script named KillScript that sets Humanoid.Health to 0 when a player touches the part.
```

If Claude asks to use a Roblox Studio tool, read the request and allow it.

Then look in Studio's **Explorer**. Do not trust only the chat: weak models sometimes
say "done" when nothing changed.

**Tips:** ask for one small job at a time. Give the name, the place, the size and the
position.

## Build a small game: Lava Coin Run

Jump over the lava, collect at least 5 coins and reach the green finish.

Open a **new Baseplate** and start **one new session**. Send the prompts one at a
time in that same session.

### 1. Rules and lava

```text
Work directly in my open Roblox Studio place. Use only these two tools, with these exact names:
1. mcp__Roblox_Studio__list_roblox_studios - call it first to get the studio_id. If the list is empty, call it again.
2. mcp__Roblox_Studio__execute_luau - it needs 3 arguments: "studio_id", "datamodel_type" (always "Edit") and "code" (the Luau code).
Make every change by running Luau with tool 2. To add a script: Instance.new("Script"), then set Name, Source and Parent. End the code with a return line that shows what is now in Studio. Do not write code in the chat. Follow these rules for every task in this session.
Task: Create a Folder named Game in Workspace. Inside it add an anchored Bright red Neon Part named Lava, size 40, 1, 120, position 0, 0.5, -75. Inside Lava add a Script named KillScript that sets Humanoid.Health to 0 when a player touches it.
```

### 2. Platforms

```text
Same rules. Task: In Workspace.Game add 8 anchored Medium stone grey Parts named Platform1 to Platform8, each size 10, 1, 10. All have Y = 4. Their Z positions are -20, -35, -50, -65, -80, -95, -110, -125. Their X positions are 0, 4, 0, -4, 0, 4, 0, -4.
```

### 3. Score

```text
Same rules. Task: In ServerScriptService add a Script named ScoreScript. When a player joins, it creates a Folder named leaderstats inside the player, with two IntValues named Coins and Wins, both 0. It must also do this for players who are already in the game.
```

### 4. Coins

```text
Same rules. Task: In Workspace.Game add 8 Parts named Coin1 to Coin8. Each is a Ball, size 2, 2, 2, Bright yellow, Neon, anchored, CanCollide false. Put each coin 3 studs above the center of the platform with the same number. Inside each coin add a Script named CoinScript: when a player touches the coin, add 1 to that player's leaderstats.Coins, hide the coin and turn off CanTouch for 10 seconds, then show it again. One touch must give only 1 coin.
```

### 5. Finish

```text
Same rules. Task: In Workspace.Game add an anchored Lime green Part named Finish, size 20, 1, 16, position 0, 4, -142. Inside it add a Script named FinishScript. When a player with 5 or more Coins touches it, add 1 to leaderstats.Wins, set Coins to 0, and move the player's character to 0, 5, 0. Give each player a 3 second cooldown so one finish counts once.
```

### 6. Disappearing platforms

```text
Same rules. Task: Inside Platform4 and Platform7 add a Script named FadeScript. One second after a player touches the platform, set Transparency to 1 and CanCollide to false. After 3 more seconds, set Transparency to 0 and CanCollide to true. Ignore new touches while this is running.
```

### 7. Text on the screen

```text
Same rules. Task: In StarterGui add a ScreenGui named GameGui with a TextLabel named Info at the top center of the screen, size 420 by 50 pixels, white text on a dark background. The text is: Collect 5 coins and reach the green finish!
```

### 8. Final check

```text
Same rules. Task: Do not change anything. List every object inside Workspace.Game with its class and position, and every script in the game with its full Source. Tell me if a part or script from the earlier tasks is missing or has a mistake.
```

Press **Play** in Studio to try the game.

## If something does not work

| Problem | What to do |
|---|---|
| Claude only writes code in the chat | Send the first prompt's rules again. Check that Studio shows **MCP Ready**. |
| Claude has no Roblox Studio tools | Run the command in step 2, then start a **new** session. |
| Claude finds no open Studio | Open a place in Studio first, then ask again. |
| Claude says "done" but nothing changed | Run **Auto-set for Roblox** again and use the model it picks. |
| The game shows a red error | Open Studio's **Output** window, copy the error and send the prompt below. |

```text
Same rules. Task: Fix this problem. What I expected: [write it]. What happened: [write it]. Error from Output: [paste it]. Change only the script that causes the problem.
```

This fix prompt was not needed in the tests, so it is not tested.

## What was tested

- **Nemotron 3.5 Super VL** (free, NVIDIA) built the whole game. All 8 prompts worked
  the first time, in about 2 minutes. A test character finished the course 3 times.
- The same free model on **OpenRouter** took over when the NVIDIA key was broken on
  purpose.
- **Nemotron 3 Nano Omni** and **Nemotron 3.5 Lightning** were not reliable with tools.
- Not tested: Windows, and the full game with the backup models.

Free models change often, so your results can be different.

AnyRoute is not affiliated with Roblox.
