# /// script
# requires-python = ">=3.12"
# ///
"""Save the video in this folder as an MP4: uv run save.py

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


def main() -> None:
    folder = Path.cwd() if Path("index.html").is_file() else Path(__file__).parent
    page = folder / "index.html"
    if not page.is_file():
        sys.exit("FAILED: there is no index.html in this folder.")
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
