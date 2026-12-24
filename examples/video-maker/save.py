# /// script
# requires-python = ">=3.12"
# ///
"""Make and save the video in this folder.

uv run save.py              saves the video as an MP4
uv run save.py start        tells Claude which questions to ask you
uv run save.py 60 mix       tells Claude the next step of a 60-second video, and
                            saves it once every scene is written
uv run save.py 30 mix nophotos      the same, without the photos and clips that
                            are in this folder

Opens index.html in a hidden Chrome or Edge window, records it, and writes the
MP4 next to it. Nothing is uploaded; the page is only served on this computer.
"""

import http.server
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from typing import override
from urllib.parse import unquote

CLIPS = (".mp4", ".webm", ".mov", ".m4v")
MEDIA = (*CLIPS, ".jpg", ".jpeg", ".png", ".webp")

PAGE_SCRIPT = b"""<script>
HTMLAnchorElement.prototype.click = async function () {
  await fetch('/save/' + encodeURIComponent(this.download), { method: 'POST', body: await (await fetch(this.href)).blob() });
};
setTimeout(async () => {
  await mediaReady;
  let text = document.getElementById('problem').textContent;
  await fetch(scenes.length ? '/start/' + Math.ceil(total) : '/problem', { method: 'POST', body: text });
  if (scenes.length) saveButton.click();
}, 1000);
</script>"""


def find_browser() -> str | None:
    paths = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        str(
            Path.home() / "Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
        ),
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    ]
    for folder in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        if base := os.environ.get(folder):
            paths.append(str(Path(base, "Google/Chrome/Application/chrome.exe")))
            paths.append(str(Path(base, "Microsoft/Edge/Application/msedge.exe")))
    names = ("google-chrome", "chromium", "chromium-browser", "microsoft-edge")
    paths += [found for name in names if (found := shutil.which(name))]
    return next((path for path in paths if Path(path).is_file()), None)


def with_broken_line(problem: str, page: Path) -> str:
    """Add the text of the line the browser complained about."""
    found = re.search(r"\(line (\d+)\)", problem)
    lines = page.read_text(encoding="utf-8").splitlines()
    if found is None or not 0 < int(found[1]) <= len(lines):
        return problem
    return f"{problem}\nThe mistake is in or just before this line:\n{lines[int(found[1]) - 1].strip()}"


QUESTIONS = """NEXT STEP: ask the user these 5 questions, as plain text, then stop and wait.

1. What is the video about?
2. Which text, facts or numbers must be in it? (or "no")
3. Your own photos and video clips: copy them into this folder now if you want them in
   the video. Found so far: {media}. Use them, yes or no?
4. Which style: mix, no animation, or cartoon?
5. How long: 30 seconds, 1 minute, 2 minutes or 3 minutes?

The next message of the user is the answer, even if it is short. Choose whatever is
missing yourself and never ask again. Then CALL THE BASH TOOL with this command. Do
not write the command as text: really run it, with a timeout of 600000.
  uv run save.py SECONDS STYLE
SECONDS is 30, 60, 120 or 180. STYLE is mix, text or cartoon (no animation = text).
The photos and clips in the folder are used by themselves. Only if the user does not
want them, add the word nophotos.
Example: uv run save.py 30 mix
After that, always do the NEXT STEP that the command prints, until it prints DONE."""
PLANS = {
    "mix": ("text", "cartoon", "list", "cartoon", "text"),
    "text": ("text", "list", "text", "list", "text"),
    "cartoon": ("cartoon",) * 5,
}
ROLES = (
    "Start with a scene that makes people curious, then the most important points.",
    "Go deeper: something new and surprising.",
    "Show a problem, a common mistake or a comparison.",
    "Show how to solve it, with practical details.",
    "Give a real-life example.",
    "Sum up the most important points and finish with a clear ending.",
)
SLOTS = (
    "let video = null; // YOUR VIDEO GOES HERE",
    *tuple(f"let part{n} = []; // PART {n} GOES HERE" for n in range(2, 7)),
)


def find_media(page: Path) -> list[str]:
    """The user's photos and clips, without the video that this page saved."""
    text = page.read_text(encoding="utf-8")
    stems = {
        str(found[1]).replace(" ", "-")
        for found in re.finditer(r"""name: *["']([^"']+)["']""", text)
    }
    return sorted(
        f.name
        for f in page.parent.iterdir()
        if f.suffix.lower() in MEDIA and f.stem not in stems
    )


def next_step(page: Path, words: list[str]) -> str | None:
    """What Claude has to do next, or None when every part is written."""
    seconds = next((int(word) for word in words if word.isdigit()), 30)
    count = min(6, max(1, round(seconds / 30)))
    said = " ".join(words).lower().replace("-", " ")
    style = next((name for name in PLANS if name in said.split()), "mix")
    if "no animation" in said:
        style = "text"
    files = [word for word in words if Path(word).suffix]
    if not files and "nophotos" not in words:
        files = find_media(page)
    here = {f.name for f in page.parent.iterdir()}
    if missing := [name for name in files if name not in here]:
        media = [n for n in sorted(here) if Path(n).suffix.lower() in MEDIA]
        return (
            f"STOP. These files are not in the folder: {', '.join(missing)}. Photos and "
            f"clips that are here: {', '.join(media) or 'none'}. Tell the user."
        )
    text = page.read_text(encoding="utf-8")
    part = next((n for n in range(count) if text.count(SLOTS[n])), None)
    if part is None:
        return None
    scenes = [
        f'  Scene {n}: kind "{kind}"' for n, kind in enumerate(PLANS[style], start=1)
    ]
    # Up to three files per part, in the middle scenes.
    for place, name in enumerate(files[part * 3 : part * 3 + 3], start=1):
        kind = "clip" if Path(name).suffix.lower() in CLIPS else "photo"
        scenes[place] = f'  Scene {place + 1}: kind "{kind}", file "{name}", a caption'
    plan = "\n".join(scenes)
    if part == 0:
        read = f'1. Read this file with the Read tool and limit 81: "{page}"\n'
        shape = "the video, in the same format as the example in the file"
    else:
        read = "1. Think of 5 new scenes that continue the video. Repeat nothing.\n"
        shape = f"let part{part + 1} = [ ...5 scenes in the same format... ];"
    command = " ".join(["uv run save.py", *words])
    return f"""NEXT STEP: write part {part + 1} of {count}.
{read}2. Use the Edit tool on "{page}".
   old_string is exactly this line:
{SLOTS[part]}
   new_string is {shape}
3. Write exactly these 5 scenes, 6 seconds each:
{plan}
   {ROLES[part] if part + 1 < count or count == 1 else ROLES[5]}
   If the user gave numbers to compare, make one scene a "chart" with those numbers.
   Use the user's facts exactly. Invent no facts, numbers, quotes or experts.
4. Then run this command again: {command}"""


def main() -> None:
    folder = Path.cwd() if Path("index.html").is_file() else Path(__file__).parent
    page = folder / "index.html"
    if not page.is_file():
        sys.exit("FAILED: there is no index.html in this folder.")
    if sys.argv[1:] == ["start"]:
        found = ", ".join(find_media(page.resolve())) or "none"
        print(QUESTIONS.format(media=found))
        return
    if (words := sys.argv[1:]) and (step := next_step(page.resolve(), words)):
        print(step)
        return
    browser = find_browser()
    if browser is None:
        sys.exit("FAILED: install Google Chrome or Microsoft Edge first.")
    outcome: dict[str, str] = {}
    done = threading.Event()

    class Handler(http.server.BaseHTTPRequestHandler):
        @override
        def log_message(self, format: str, *args: object) -> None:
            pass

        def reply(
            self,
            body: bytes = b"",
            kind: str = "text/html; charset=utf-8",
            status: int = 200,
        ) -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            if self.path == "/":
                self.reply(page.read_bytes() + PAGE_SCRIPT)
                return
            # Only photos and clips lying directly in this folder.
            name = unquote(self.path.removeprefix("/"))
            media = next((f for f in folder.iterdir() if f.name == name), None)
            kind = mimetypes.guess_type(name)[0] or ""
            if media and media.is_file() and kind.startswith(("image/", "video/")):
                self.reply(media.read_bytes(), kind)
            else:
                self.reply(status=404)

        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            self.reply()
            action, _, value = self.path.strip("/").partition("/")
            if action == "start":
                if body:
                    print("Note:", body.decode(errors="replace"), flush=True)
                print(f"Recording {value} seconds, please wait...", flush=True)
            elif action == "save":
                kind = ".webm" if value.endswith(".webm") else ".mp4"
                name = Path(unquote(value)).stem.replace(" ", "-")
                stem = "".join(c for c in name if c.isalnum() or c in "-_")
                target = folder / f"{stem or 'video'}{kind}"
                target.write_bytes(body)
                outcome["saved"] = f"{target} ({len(body) / 1e6:.1f} MB)"
                done.set()
            else:
                outcome["problem"] = body.decode(errors="replace")
                done.set()

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        window = subprocess.Popen(
            [
                browser,
                "--headless=new",
                "--no-first-run",
                "--autoplay-policy=no-user-gesture-required",
                f"--user-data-dir={profile}",
                f"http://127.0.0.1:{server.server_port}/",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            done.wait(900)
        finally:
            window.terminate()
            window.wait()
    if "saved" in outcome:
        print("DONE:", outcome["saved"])
    else:
        problem = outcome.get("problem", "the recording did not finish.")
        sys.exit("FAILED: " + with_broken_line(problem, page))


if __name__ == "__main__":
    main()
