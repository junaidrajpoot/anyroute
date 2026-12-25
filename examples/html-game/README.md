# Turn an idea into a playable game

Tell Claude your idea in one sentence. You get a real 2D or 3D game with characters,
levels, points, sound and a restart button, in **one HTML file** that opens with a double-click
on a computer and also works on a phone.

![2D games made with this skill](preview.png)

![3D games made with this skill](preview3d.jpg)

**Why these games work:** the AI model does not write the game code. It only describes
your game: the hero, the enemies, the items and the rules. A finished engine runs it.
Then a robot plays your game several times. If nobody can win it, the skill makes it
easier before you get it.

## 1. Install it once

macOS (Terminal):

```bash
mkdir -p ~/.claude/skills/html-game && cd ~/.claude/skills/html-game && B="https://raw.githubusercontent.com/junaidrajpoot/anyroute/main/examples" && curl -fsSLO "$B/html-game/SKILL.md" -O "$B/html-game/game.py" -O "$B/html-game/engine.html" -O "$B/html-game/engine3d.html" -O "$B/video-maker/save.py"
```

Windows: open **PowerShell** (not CMD) and paste this:

```powershell
$B="https://raw.githubusercontent.com/junaidrajpoot/anyroute/main/examples"; mkdir "$HOME\.claude\skills\html-game" -Force; cd "$HOME\.claude\skills\html-game"; foreach ($f in "html-game/SKILL.md","html-game/game.py","html-game/engine.html","html-game/engine3d.html","video-maker/save.py") { irm "$B/$f" -OutFile (Split-Path $f -Leaf) }
```

You need Google Chrome or Microsoft Edge, and `uv`, which comes with AnyRoute CC. If you
installed the skill before it could make 3D games, run the command again.

## 2. Make a game

1. Make a new folder and open it in Claude Code. In the Claude Desktop app, press
   **Cmd+Shift+M** (Windows: **Ctrl+Shift+M**) and choose **Manual**.
2. Type `/html-game` and answer the questions: 2D or 3D, your idea, the characters, how
   difficult, phone or computer, and the style: cartoon or neon.
3. Click **Allow** when Claude asks.
4. Open the HTML file and play. Then ask for changes: "make the shark faster", "give me 5
   lives", "add a boss".

## Which games can it make?

### 2D

| Kind | Example idea |
|---|---|
| Run, jump and slide | a dinosaur runs in the desert and jumps over rocks |
| Platforms | a ninja jumps from roof to roof |
| Fly through gaps | a bird flies between spikes |
| Shoot | an astronaut shoots aliens, with a boss at the end |
| Collect and escape | a cat steals fish from a shark |
| Maze | a mouse looks for cheese while a cat is chasing it |
| Catch | a panda catches fruit, but no bombs |
| Drive | a taxi collects coins in the city |
| Tower defence | knights protect a castle from zombies |
| Slingshot | a chick knocks down towers |
| Three in a row | swap candies |
| Ball and paddle, snake, memory cards, quiz, tap quickly | your own theme |

### 3D

| Kind | What you do | Example idea |
|---|---|---|
| Tiny planet | run all the way around a small globe, bring parcels to the houses | a fox delivers parcels and runs away from slimes |
| Runner | three lanes: jump, slide, change lanes | a ninja runs through a neon city |
| Traffic | overtake on a busy road, passing closely gives extra points | a taxi collects coins |
| Drift | two laps against a ghost car, a long drift gives a turbo | a panda races in the desert |
| Space shooter | fly, shoot, big boss at the end | an astronaut shoots aliens |
| Marble maze | turn the whole level until the marble is in the ring | roll a marble home, collect candies |
| Crane | stack loads while the wind blows | build a tower in the city |
| Island | place tiles, good neighbours give points | a rabbit lives on a little island |
| Shadow puzzle | turn an odd object until its shadow is the right picture | a cat, a rocket and a key |

**Race a friend's ghost:** after a drift game, click **Copy my ghost for a friend** and send
the code together with the HTML file. Your friend clicks **Race a friend's ghost** and
pastes it. Both need the same file, because the tracks belong to it.

**Not supported:** online multiplayer, very big worlds and realistic graphics. If you ask
for one, Claude offers the closest game.

## Two styles

- **Cartoon:** bright and friendly.
- **Neon:** glowing characters, a dark city or mountains, and reflections on the road.
  In 3D: a dark world with glowing edges and a big sun.

Every kind of game works in both styles and plays the same. To change it later, say "make
it neon" or "make it cartoon" in the same chat.

## Characters

The skill draws 74 characters and things, such as cat, fox, dragon, ninja, knight,
astronaut, robot, zombie, slime, shark, car, rocket, coin and gem, in 2D and in 3D. For
everything else it uses an emoji. In 3D, emoji and your own pictures stand in the world
like cardboard figures.

**Your own pictures:** copy them into the folder before you answer the questions, with
these names. PNG, JPG and WEBP work.

| Name | Used for |
|---|---|
| `hero.png` | the player |
| `enemy1.png`, `enemy2.png` | the enemies |
| `item1.png`, `item2.png` | what you collect |
| `card1.png`, `card2.png`, ... | memory cards and three in a row |

A plain background, such as white, becomes transparent. A photo gets a round shape. Your
pictures become part of the HTML file, so you can share the game as one file. Use only
pictures that you are allowed to use.

## Controls

| | Computer | Phone |
|---|---|---|
| Move | arrow keys, WASD or the mouse | drag, swipe or the buttons on the screen |
| Jump or fly | Space or arrow up | tap |
| Running games: slide under signs | arrow down | hold the left side (jump: tap the right side) |
| Drift | arrow down or Space | hold both sides |
| Pause, sound | P, M | the buttons at the top |

## If something goes wrong

- **You want to change the game?** Say it in the same chat. You don't have to start again.
- **It is too difficult or too easy?** Say "make it easier" or "make it harder".
- **It became the wrong kind of game?** Say, for example, "make it a maze game instead" or
  "make it 3D".
- **A 3D game is slow on an old phone?** It lowers its picture quality by itself after a few
  seconds. If it is still slow, ask for the 2D version.
- **Claude starts writing game code?** Press Stop, open a new chat and type `/html-game`
  again.
- **A quiz?** Check the answers before you share it. Free models get facts wrong.

The robot checks that a game starts, reacts, can be won and lost, and starts again. It
cannot tell whether a game is fun. That is your part.
