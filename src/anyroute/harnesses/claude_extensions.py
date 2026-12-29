"""List, install and remove Claude Code plugins and tools through its own CLI."""

import json
import os
import re
import shutil
import subprocess
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from anyroute.core.json_types import JsonObject, JsonValue
from anyroute.harnesses import mcp_probe
from anyroute.harnesses.claude_extension_apps import (
    APPS_BY_ID,
    EXTENSION_APPS,
    ExtensionApp,
    roblox_command,
)
from anyroute.harnesses.config_file import decode_json

MARKETPLACE = "claude-plugins-official"
MARKETPLACE_SOURCE = "anthropics/claude-plugins-official"
SEARCH_LIMIT = 30
CATALOG_SECONDS = 600.0
# Names reach a command line, so an option such as "--scope" must never match.
_PLUGIN_ID = re.compile(r"[A-Za-z0-9][\w.-]*@[A-Za-z0-9][\w.-]*", re.ASCII)
_TOOL_NAME = re.compile(r"\w[\w-]*", re.ASCII)
_GITHUB_REPO = re.compile(r"[A-Za-z0-9][\w.-]*/[\w.-]+", re.ASCII)

type PluginAction = Literal["install", "enable", "disable", "uninstall"]


class ExtensionError(Exception):
    """A failure whose message tells the user what to do."""


def _tool_environment() -> dict[str, str]:
    """The desktop app starts with a short PATH, so add the usual install folders."""
    environment = dict(os.environ)
    home = Path.home()
    folders = [home / ".local/bin", home / ".claude/local", home / ".cargo/bin"]
    if os.name == "nt":
        if roaming := environment.get("APPDATA"):
            folders.append(Path(roaming) / "npm")
        if programs := environment.get("PROGRAMFILES"):
            folders += [Path(programs) / "nodejs", Path(programs) / "Git/cmd"]
    else:
        folders += [Path("/opt/homebrew/bin"), Path("/usr/local/bin")]
        folders += sorted(home.glob(".nvm/versions/node/*/bin"), reverse=True)[:1]
    current = environment.get("PATH", "")
    known = current.split(os.pathsep)
    extra = [
        str(folder)
        for folder in folders
        if str(folder) not in known and folder.is_dir()
    ]
    environment["PATH"] = os.pathsep.join([*known, *extra] if current else extra)
    return environment


class ClaudeExtensions:
    """Run Claude Code's plugin and MCP commands for the current user."""

    def __init__(self, work_dir: Path) -> None:
        # A folder without project settings, so only the user's own tools count.
        self._work_dir = work_dir
        self._catalog: list[JsonObject] = []
        self._catalog_read_at: float | None = None

    def _run(
        self,
        command: Sequence[str],
        *,
        seconds: float = 60.0,
        system_certificates: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        environment = _tool_environment()
        if not system_certificates:
            # Reading a large macOS keychain can add 20 seconds or more to a start.
            environment.setdefault("CLAUDE_CODE_CERT_STORE", "bundled")
        program = shutil.which(command[0], path=environment["PATH"])
        if program is None:
            raise ExtensionError(
                "Claude Code was not found. Run the AnyRoute install command again "
                "and let it install Claude Code."
                if command[0] == "claude"
                else f"{command[0]} was not found on this computer."
            )
        self._work_dir.mkdir(parents=True, exist_ok=True)
        try:
            return subprocess.run(
                [program, *command[1:]],
                cwd=self._work_dir,
                env=environment,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=seconds,
                check=False,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
        except subprocess.TimeoutExpired:
            raise ExtensionError(
                "This took too long and was stopped. Check your internet connection "
                "and try again."
            ) from None

    def _claude(
        self, *arguments: str, seconds: float = 60.0, online: bool = False
    ) -> str:
        result = self._run(
            ("claude", *arguments), seconds=seconds, system_certificates=online
        )
        if result.returncode != 0:
            raise ExtensionError(_failure_text(result))
        return result.stdout

    def overview(self) -> JsonObject:
        """What is installed, and what this computer still needs."""
        path = _tool_environment()["PATH"]
        has_claude = shutil.which("claude", path=path) is not None
        tools = self._tools()
        return {
            "claude": has_claude,
            "git": shutil.which("git", path=path) is not None,
            "plugins": list(self._installed_plugins()) if has_claude else [],
            "tools": [
                {"name": name, "kind": _tool_kind(entry)}
                for name, entry in sorted(tools.items())
            ],
            "apps": [
                {
                    "id": app.app_id,
                    "title": app.title,
                    "description": app.description,
                    "publisher": app.publisher,
                    "homepage": app.homepage,
                    "steps": list(app.steps),
                    "tool": app.server_name,
                    "installed": app.server_name in tools,
                    "problem": _missing(app, path),
                }
                for app in EXTENSION_APPS
            ],
        }

    def search(self, query: str) -> JsonObject:
        """Match every typed word against the plugins Claude Code can install."""
        catalog = self._available()
        terms = query.lower().split()
        matches = [
            plugin
            for plugin in catalog
            if all(
                term in f"{plugin['name']} {plugin['description']}".lower()
                for term in terms
            )
        ]
        if terms:
            joined = "-".join(terms)
            matches.sort(
                key=lambda plugin: (
                    (name := str(plugin["name"]).lower()) != joined,
                    not plugin["official"],
                    not all(term in name for term in terms),
                )
            )
        return {
            "ready": bool(catalog),
            # Claude Code may know only the community list until this one is added.
            "official": any(plugin["official"] for plugin in catalog),
            "total": len(matches),
            "results": list(matches[:SEARCH_LIMIT]),
        }

    def add_marketplace(self) -> None:
        """Let Claude Code download Anthropic's plugin list."""
        self._require_git()
        self._claude(
            "plugin",
            "marketplace",
            "add",
            MARKETPLACE_SOURCE,
            seconds=180.0,
            online=True,
        )
        self._catalog_read_at = None

    def change_plugin(self, action: PluginAction, plugin_id: str) -> None:
        if not _PLUGIN_ID.fullmatch(plugin_id):
            raise ExtensionError("That is not a valid plugin name.")
        if action == "install":
            if plugin_id not in {plugin["id"] for plugin in self._available()}:
                raise ExtensionError("That plugin is not in the plugin list.")
            self._require_git()
        elif plugin_id not in {plugin["id"] for plugin in self._installed_plugins()}:
            raise ExtensionError("That plugin is not installed for your user.")
        # No --yes: a plugin that wants to run a command to install is refused.
        self._claude(
            "plugin",
            action,
            plugin_id,
            "--scope",
            "user",
            seconds=180.0,
            online=action == "install",
        )

    def connect_app(self, app_id: str) -> str:
        """Add one app's tool and report whether Claude Code can reach it."""
        app = APPS_BY_ID.get(app_id)
        if app is None:
            raise ExtensionError("That app is not in the list.")
        environment = _tool_environment()
        if problem := _missing(app, environment["PATH"]):
            raise ExtensionError(problem)
        if app.server_name in self._tools():
            raise ExtensionError(f"{app.title} is already connected.")
        if app.runner == "npm":
            self._install_npm(app)
        if app.prepare:
            prepared = self._run((app.runner, *app.prepare), seconds=180.0)
            if prepared.returncode != 0:
                raise ExtensionError(app.prepare_hint)
        folder = self._npm_folder(app)
        self._claude(*_add_arguments(app, environment, folder))
        return self.check_tool(app.server_name)

    def _npm_folder(self, app: ExtensionApp) -> Path:
        return self._work_dir / "tools" / app.app_id

    def _install_npm(self, app: ExtensionApp) -> None:
        """Install once: npx asks the registry on every start, which can take longer
        than the 30 seconds Claude Code gives a tool."""
        folder = self._npm_folder(app)
        folder.mkdir(parents=True, exist_ok=True)
        package, script = app.arguments
        command = ("npm", "install", "--no-fund", "--no-audit", "--prefix")
        result = self._run((*command, str(folder), package), seconds=300.0)
        if result.returncode != 0 or not (folder / script).is_file():
            raise ExtensionError(
                f"Could not download {app.title}. Check your internet connection "
                "and try again."
            )

    def check_tool(self, name: str) -> str:
        """Reach one tool now; the first start may download it."""
        self._require_tool(name)
        entry = self._tools()[name]
        if not entry.get("url"):
            return "connected" if self._local_tool_answers(entry) else "failed"
        output = self._claude("mcp", "get", name, seconds=120.0, online=True)
        status = re.search(r"^\s*Status:\s*(.+)$", output, re.MULTILINE)
        text = status[1].lower() if status else ""
        if "auth" in text:
            return "sign_in"
        # "Failed to connect" also contains "connect".
        return "connected" if "connected" in text else "failed"

    def _local_tool_answers(self, entry: JsonObject) -> bool:
        # Claude Code itself starts no local tools in a folder nobody has trusted.
        environment = _tool_environment()
        arguments = entry.get("args")
        variables = entry.get("env")
        command = [
            str(entry.get("command") or ""),
            *(map(str, arguments) if isinstance(arguments, list) else ()),
        ]
        added = {
            name: mcp_probe.expand(str(value), environment)
            for name, value in (
                variables.items() if isinstance(variables, dict) else ()
            )
        }
        self._work_dir.mkdir(parents=True, exist_ok=True)
        return mcp_probe.answers(
            [mcp_probe.expand(part, environment) for part in command],
            {**environment, **added},
            folder=self._work_dir,
        )

    def remove_tool(self, name: str) -> None:
        self._require_tool(name)
        self._claude("mcp", "remove", name, "--scope", "user")

    def _require_tool(self, name: str) -> None:
        if not _TOOL_NAME.fullmatch(name) or name not in self._tools():
            raise ExtensionError("That tool is not added for your user.")

    def _require_git(self) -> None:
        if shutil.which("git", path=_tool_environment()["PATH"]) is None:
            raise ExtensionError(
                "Plugins need Git. Install it from https://git-scm.com, "
                "restart AnyRoute, then try again."
            )

    def _tools(self) -> dict[str, JsonObject]:
        folder = os.environ.get("CLAUDE_CONFIG_DIR")
        path = (Path(folder) if folder else Path.home()) / ".claude.json"
        try:
            document = decode_json(path.read_text(encoding="utf-8-sig"))
        except FileNotFoundError:
            return {}
        except OSError, ValueError:
            raise ExtensionError(
                f"Could not read Claude Code's settings in {path}."
            ) from None
        servers = document.get("mcpServers") if isinstance(document, dict) else None
        if not isinstance(servers, dict):
            return {}
        return {
            name: entry for name, entry in servers.items() if isinstance(entry, dict)
        }

    def _installed_plugins(self) -> list[JsonObject]:
        listed = _json(self._claude("plugin", "list", "--json"))
        plugins = listed if isinstance(listed, list) else []
        return [
            {
                "id": str(plugin["id"]),
                "version": str(plugin.get("version") or ""),
                "enabled": plugin.get("enabled") is True,
            }
            for plugin in plugins
            if isinstance(plugin, dict)
            and "id" in plugin
            and plugin.get("scope") == "user"
            # Claude Code's own parts; it lists them next to real plugins.
            and not str(plugin["id"]).endswith("@builtin")
        ]

    def _list_available(self, *, online: bool) -> list[JsonValue]:
        output = self._claude("plugin", "list", "--available", "--json", online=online)
        listed = _json(output)
        available = listed.get("available") if isinstance(listed, dict) else None
        return available if isinstance(available, list) else []

    def _available(self) -> list[JsonObject]:
        now = time.monotonic()
        if (
            self._catalog
            and self._catalog_read_at is not None
            and now - self._catalog_read_at < CATALOG_SECONDS
        ):
            return self._catalog
        available = self._list_available(online=False)
        # Behind a company certificate the quick way finds no list to download.
        available = available or self._list_available(online=True)
        plugins = [
            plugin
            for entry in available
            if isinstance(entry, dict) and (plugin := _catalog_entry(entry)) is not None
        ]
        plugins.sort(
            key=lambda plugin: (
                not plugin["official"],
                -_count(plugin["installs"]),
                str(plugin["name"]).lower(),
            )
        )
        self._catalog = plugins
        self._catalog_read_at = now
        return plugins


def _json(output: str) -> JsonValue:
    try:
        value: JsonValue = json.loads(output)
    except ValueError:
        raise ExtensionError(
            "Claude Code gave an answer AnyRoute does not understand. "
            "Update Claude Code with: claude update"
        ) from None
    return value


def _count(value: JsonValue) -> int:
    return value if isinstance(value, int) else 0


def _catalog_entry(entry: JsonObject) -> JsonObject | None:
    plugin_id = str(entry.get("pluginId") or "")
    source = entry.get("source")
    if not _PLUGIN_ID.fullmatch(plugin_id):
        return None
    # A "command" source runs a program just to install; leave those to the CLI.
    if isinstance(source, dict) and source.get("source") == "command":
        return None
    official = entry.get("marketplaceName") == MARKETPLACE
    return {
        "id": plugin_id,
        "name": str(entry.get("name") or plugin_id),
        "description": str(entry.get("description") or ""),
        "installs": _count(entry.get("installCount")),
        "official": official,
        "repository": _repository(source, official=official),
    }


def _repository(source: JsonValue, *, official: bool) -> str:
    """The owner/name on GitHub that the plugin's code comes from, if known."""
    if isinstance(source, str):
        return MARKETPLACE_SOURCE if official else ""
    if not isinstance(source, dict):
        return ""
    text = str(source.get("url") or source.get("repo") or "")
    if text.startswith("https://"):
        parts = urlsplit(text)
        if parts.hostname != "github.com":
            return ""
        text = parts.path.strip("/")
    text = text.removesuffix(".git")
    return text if _GITHUB_REPO.fullmatch(text) else ""


def _tool_kind(entry: JsonObject) -> str:
    # Commands, addresses and headers can hold keys, so only the kind is shown.
    return "website" if entry.get("url") else "computer"


def _missing(app: ExtensionApp, path: str) -> str:
    if app.runner == "app" and roblox_command(os.environ) is None:
        return "Install Roblox Studio and open it once, then reload this page."
    if app.runner == "uvx" and shutil.which("uvx", path=path) is None:
        return "Run the AnyRoute install command again: the uv program is missing."
    if app.runner == "npm" and None in (
        shutil.which("node", path=path),
        shutil.which("npm", path=path),
    ):
        return "Install Node.js from https://nodejs.org, then restart AnyRoute."
    return ""


def _add_arguments(
    app: ExtensionApp, environment: Mapping[str, str], npm_folder: Path
) -> tuple[str, ...]:
    base = ("mcp", "add", "--scope", "user")
    if app.runner == "url":
        return (*base, "--transport", "http", app.server_name, *app.arguments)
    if app.runner == "app":
        command = roblox_command(environment) or ()
    else:
        # Claude Desktop may not see the terminal's PATH, so store the full path.
        name = "node" if app.runner == "npm" else app.runner
        program = shutil.which(name, path=environment["PATH"]) or name
        arguments = app.arguments
        if app.runner == "npm":
            arguments = (str(npm_folder / app.arguments[1]),)
        command = (program, *arguments)
    # The name goes first because -e accepts several values.
    variables = [
        part for key, value in app.environment for part in ("-e", f"{key}={value}")
    ]
    return (*base, app.server_name, *variables, "--", *command)


def _failure_text(result: subprocess.CompletedProcess[str]) -> str:
    lines = [
        line.strip()
        for line in f"{result.stdout}\n{result.stderr}".splitlines()
        if line.strip()
    ]
    if not lines:
        return "Claude Code could not finish this."
    text = next((line for line in lines if "✘" in line), lines[-1])
    return text.rpartition("✘")[2].strip()[:400]
