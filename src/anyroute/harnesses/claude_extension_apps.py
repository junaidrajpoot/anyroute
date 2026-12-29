"""Ready-made app connections offered in the Admin UI."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal


@dataclass(frozen=True, slots=True)
class ExtensionApp:
    """One MCP server that Claude Code can start or reach for an app."""

    app_id: str
    title: str
    description: str
    publisher: str
    homepage: str
    # The name Claude Code stores; guides and prompts refer to it.
    server_name: str
    steps: tuple[str, ...]
    # "npm" arguments are the package and the script inside it to run with Node.
    runner: Literal["uvx", "npm", "app", "url"]
    arguments: tuple[str, ...] = ()
    environment: tuple[tuple[str, str], ...] = ()
    # An extra command run with uvx before connecting.
    prepare: tuple[str, ...] = ()
    prepare_hint: str = ""


# Another Python on the computer, such as Conda, can lack ready-made packages for
# this one; without them the tool would have to be compiled and usually fails.
_UVX = ("--managed-python", "--python", "3.12", "--no-build")

EXTENSION_APPS: tuple[ExtensionApp, ...] = (
    ExtensionApp(
        app_id="blender",
        title="Blender",
        description="Build and change 3D scenes in Blender by describing them.",
        publisher="ahujasid (community tool)",
        homepage="https://github.com/ahujasid/mcp-for-blender",
        server_name="blender",
        steps=(
            "Before you click Connect: install Blender, open it once, then close it.",
            "After connecting, open Blender and turn on Edit > Preferences > Add-ons > MCP for Blender.",
            "Keep Blender open, and save your project before you start.",
        ),
        runner="uvx",
        arguments=(*_UVX, "mcp-for-blender"),
        environment=(("DISABLE_TELEMETRY", "true"),),
        prepare=(*_UVX, "mcp-for-blender", "install-addon"),
        prepare_hint=(
            "Could not add the Blender add-on. Install Blender, open it once, "
            "close it, then try again."
        ),
    ),
    ExtensionApp(
        app_id="roblox-studio",
        title="Roblox Studio",
        description="Add parts and scripts to your open Roblox Studio place.",
        publisher="Roblox",
        homepage="https://github.com/junaidrajpoot/anyroute/blob/main/docs/roblox-studio.md",
        server_name="Roblox_Studio",
        steps=(
            "In Studio, click MCP off at the bottom right and turn it on.",
            "Open an empty place first, and keep Studio open.",
            "In Model Config, click Auto-set for Roblox to pick suitable models.",
        ),
        runner="app",
    ),
    ExtensionApp(
        app_id="playwright",
        title="Browser (Playwright)",
        description="Open websites, click and fill in pages, and test your own site.",
        publisher="Microsoft",
        homepage="https://github.com/microsoft/playwright-mcp",
        server_name="playwright",
        steps=(
            "Needs Node.js, and Google Chrome.",
            "The model controls that browser, so do not sign in to private accounts.",
        ),
        runner="npm",
        arguments=("@playwright/mcp@latest", "node_modules/@playwright/mcp/cli.js"),
    ),
    ExtensionApp(
        app_id="context7",
        title="Context7 docs",
        description="Look up current documentation for programming libraries.",
        publisher="Upstash",
        homepage="https://github.com/upstash/context7",
        server_name="context7",
        steps=(
            "Nothing to install. Your documentation questions go to Context7's website.",
        ),
        runner="url",
        arguments=("https://mcp.context7.com/mcp",),
    ),
)
APPS_BY_ID = {app.app_id: app for app in EXTENSION_APPS}


def roblox_command(environment: Mapping[str, str]) -> tuple[str, ...] | None:
    """Studio ships its own MCP program; find it where Studio is installed."""
    if os.name == "nt":
        local = environment.get("LOCALAPPDATA")
        script = Path(local) / "Roblox" / "mcp.bat" if local else None
        if script is None or not script.is_file():
            return None
        return ("cmd.exe", "/c", str(script))
    for root in (Path("/Applications"), Path.home() / "Applications"):
        program = root / "RobloxStudio.app/Contents/MacOS/StudioMCP"
        if program.is_file():
            return (str(program),)
    return None
