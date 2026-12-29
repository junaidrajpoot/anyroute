"""Plugins and tools are changed only through known names and Claude's own CLI."""

import json
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from anyroute.core.json_types import (
    JsonObject,
    json_object,
    json_objects,
    load_json_value,
)
from anyroute.harnesses import claude_extension_apps, claude_extensions
from anyroute.harnesses.claude_extensions import ClaudeExtensions, ExtensionError

OFFICIAL = "claude-plugins-official"
COMMUNITY = "anthropic-plugin-directory"


def _plugin(name: str, marketplace: str = COMMUNITY, **extra: object) -> JsonObject:
    entry: dict[str, object] = {
        "pluginId": f"{name}@{marketplace}",
        "name": name,
        "description": f"About {name}",
        "marketplaceName": marketplace,
        "source": {"source": "url", "url": f"https://github.com/maker/{name}.git"},
        **extra,
    }
    return json_object(load_json_value(json.dumps(entry)))


CATALOG = [
    _plugin("video-tools"),
    _plugin("alpha", description="Edit a video"),
    _plugin("design", OFFICIAL, installCount=5, source="./plugins/design"),
    _plugin("popular", OFFICIAL, installCount=900),
    _plugin("elsewhere", source={"source": "url", "url": "https://evil.example/a/b"}),
    _plugin("runs-code", source={"source": "command", "command": "sh install"}),
    _plugin("--scope"),
]


def _found(name: str, path: str | None = None) -> str:
    return f"/bin/{name}"


def _not_found(name: str, path: str | None = None) -> None:
    return None


def _no_studio(environment: Mapping[str, str]) -> None:
    return None


class Cli:
    """Record commands and answer like Claude Code does."""

    def __init__(self) -> None:
        self.commands: list[tuple[str, ...]] = []
        self.certificates: list[bool] = []
        self.failures: dict[str, str] = {}
        self.status = "✔ Connected"

    def __call__(
        self,
        command: Sequence[str],
        *,
        seconds: float = 60.0,
        system_certificates: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        self.commands.append(tuple(command))
        self.certificates.append(system_certificates)
        text = " ".join(command)
        for part, error in self.failures.items():
            if part in text:
                return subprocess.CompletedProcess(command, 1, "", error)
        output = ""
        if "--available" in command:
            output = json.dumps({"installed": [], "available": CATALOG})
        elif command[1:3] == ("plugin", "list"):
            output = json.dumps(
                [
                    {"id": f"design@{OFFICIAL}", "scope": "user", "enabled": True},
                    {"id": f"other@{OFFICIAL}", "scope": "project", "enabled": True},
                    {"id": "part@builtin", "scope": "user", "enabled": True},
                ]
            )
        elif command[1:3] == ("mcp", "get"):
            output = f"name:\n  Scope: User config\n  Status: {self.status}\n"
        return subprocess.CompletedProcess(command, 0, output, "")


@pytest.fixture
def cli() -> Cli:
    return Cli()


@pytest.fixture
def extensions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cli: Cli
) -> ClaudeExtensions:
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(claude_extensions.shutil, "which", _found)
    result = ClaudeExtensions(tmp_path / "work")
    monkeypatch.setattr(result, "_run", cli)
    return result


def _save_tools(folder: Path, **tools: object) -> None:
    (folder / ".claude.json").write_text(json.dumps({"mcpServers": tools}))


def test_search_puts_popular_official_plugins_first(
    extensions: ClaudeExtensions,
) -> None:
    result = extensions.search("")
    results = json_objects(result["results"])
    names = [plugin["name"] for plugin in results]
    assert names == ["popular", "design", "alpha", "elsewhere", "video-tools"]
    assert (result["ready"], result["official"]) == (True, True)


def test_search_matches_words_and_prefers_names(extensions: ClaudeExtensions) -> None:
    results = json_objects(extensions.search("VIDEO")["results"])
    assert [plugin["name"] for plugin in results] == ["video-tools", "alpha"]
    assert extensions.search("video nothing")["total"] == 0


def test_only_github_sources_are_linked(extensions: ClaudeExtensions) -> None:
    results = json_objects(extensions.search("")["results"])
    assert {plugin["name"]: plugin["repository"] for plugin in results} == {
        "popular": "maker/popular",
        "design": "anthropics/claude-plugins-official",
        "alpha": "maker/alpha",
        "elsewhere": "",
        "video-tools": "maker/video-tools",
    }


@pytest.mark.parametrize(
    "plugin_id",
    ["--scope@x", "design", f"missing@{OFFICIAL}", f"runs-code@{COMMUNITY}", "a@b;c"],
)
def test_unknown_plugins_are_never_installed(
    extensions: ClaudeExtensions, cli: Cli, plugin_id: str
) -> None:
    with pytest.raises(ExtensionError):
        extensions.change_plugin("install", plugin_id)
    assert not [command for command in cli.commands if "install" in command]


def test_install_uses_user_scope_and_never_auto_confirms(
    extensions: ClaudeExtensions, cli: Cli
) -> None:
    extensions.change_plugin("install", f"popular@{OFFICIAL}")
    assert cli.commands[-1] == (
        "claude",
        "plugin",
        "install",
        f"popular@{OFFICIAL}",
        "--scope",
        "user",
    )


def test_only_the_users_own_plugins_can_be_removed(
    extensions: ClaudeExtensions, cli: Cli
) -> None:
    extensions.change_plugin("uninstall", f"design@{OFFICIAL}")
    assert "uninstall" in cli.commands[-1]
    with pytest.raises(ExtensionError, match="not installed"):
        extensions.change_plugin("uninstall", f"other@{OFFICIAL}")


def test_claude_errors_are_shown_without_the_progress_text(
    extensions: ClaudeExtensions, cli: Cli
) -> None:
    cli.failures["install"] = 'Installing "x"...✘ Failed to install: no network'
    with pytest.raises(ExtensionError, match=r"^Failed to install: no network$"):
        extensions.change_plugin("install", f"popular@{OFFICIAL}")


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        ("✔ Connected", "connected"),
        ("✘ Failed to connect", "failed"),
        ("! Needs authentication", "sign_in"),
    ],
)
def test_claude_checks_online_tools(
    extensions: ClaudeExtensions, cli: Cli, tmp_path: Path, status: str, expected: str
) -> None:
    _save_tools(tmp_path, site={"url": "https://x.example"})
    cli.status = status
    assert extensions.check_tool("site") == expected


@pytest.mark.parametrize(
    ("works", "expected"), [(True, "connected"), (False, "failed")]
)
def test_blender_adds_its_add_on_then_connects(
    extensions: ClaudeExtensions,
    cli: Cli,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    works: bool,
    expected: str,
) -> None:
    started: list[tuple[list[str], str | None]] = []

    def add_tool(
        command: Sequence[str],
        *,
        seconds: float = 60.0,
        system_certificates: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        if command[1:3] == ("mcp", "add"):
            _save_tools(
                tmp_path, blender={"command": "uvx", "args": ["x"], "env": {"A": "b"}}
            )
        return cli(command, seconds=seconds)

    def answers(
        command: Sequence[str], environment: Mapping[str, str], *, folder: Path
    ) -> bool:
        started.append((list(command), environment.get("A")))
        return works

    monkeypatch.setattr(extensions, "_run", add_tool)
    monkeypatch.setattr(claude_extensions.mcp_probe, "answers", answers)
    assert extensions.connect_app("blender") == expected
    assert started == [(["uvx", "x"], "b")]
    prepare, add = cli.commands
    assert (prepare[0], prepare[-1]) == ("uvx", "install-addon")
    assert add[:8] == (
        "claude",
        "mcp",
        "add",
        "--scope",
        "user",
        "blender",
        "-e",
        "DISABLE_TELEMETRY=true",
    )
    assert add[8:10] == ("--", "/bin/uvx")


def test_failed_preparation_adds_nothing(
    extensions: ClaudeExtensions, cli: Cli
) -> None:
    cli.failures["install-addon"] = "no Blender"
    with pytest.raises(ExtensionError, match="Install Blender"):
        extensions.connect_app("blender")
    assert len(cli.commands) == 1


def test_an_existing_tool_is_not_replaced(
    extensions: ClaudeExtensions, cli: Cli, tmp_path: Path
) -> None:
    _save_tools(tmp_path, blender={"command": "mine"})
    with pytest.raises(ExtensionError, match="already connected"):
        extensions.connect_app("blender")
    assert cli.commands == []


def test_overview_never_shows_keys(
    extensions: ClaudeExtensions, tmp_path: Path
) -> None:
    _save_tools(
        tmp_path,
        site={"url": "https://x.example?key=sk-1", "headers": {"A": "sk-2"}},
        local={"command": "tool", "args": ["sk-3"], "env": {"KEY": "sk-4"}},
    )
    overview = extensions.overview()
    assert overview["plugins"] == [
        {"id": f"design@{OFFICIAL}", "version": "", "enabled": True}
    ]
    assert overview["tools"] == [
        {"name": "local", "kind": "computer"},
        {"name": "site", "kind": "website"},
    ]
    assert "sk-" not in json.dumps(overview)


@pytest.mark.parametrize("name", ["missing", "--scope", "a b"])
def test_only_added_tools_can_be_removed(
    extensions: ClaudeExtensions, cli: Cli, tmp_path: Path, name: str
) -> None:
    _save_tools(tmp_path, local={"command": "tool"})
    with pytest.raises(ExtensionError):
        extensions.remove_tool(name)
    assert cli.commands == []
    extensions.remove_tool("local")
    assert cli.commands == [("claude", "mcp", "remove", "local", "--scope", "user")]


def test_missing_programs_are_explained(
    extensions: ClaudeExtensions, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(claude_extensions.shutil, "which", _not_found)
    monkeypatch.setattr(claude_extensions, "roblox_command", _no_studio)
    overview = extensions.overview()
    apps = json_objects(overview["apps"])
    problems = {app["id"]: app["problem"] for app in apps}
    assert (overview["claude"], overview["git"], overview["plugins"]) == (
        False,
        False,
        [],
    )
    assert "Node.js" in str(problems["playwright"])
    assert "Roblox Studio" in str(problems["roblox-studio"])
    assert problems["context7"] == ""


def test_app_names_are_safe_and_unique() -> None:
    names = [app.server_name for app in claude_extension_apps.EXTENSION_APPS]
    assert len(set(names)) == len(names)
    assert all(name.replace("_", "").isalnum() for name in names)


def test_only_downloads_read_the_system_certificates(
    extensions: ClaudeExtensions, cli: Cli, tmp_path: Path
) -> None:
    _save_tools(tmp_path, local={"command": "tool"})
    extensions.overview()
    extensions.change_plugin("disable", f"design@{OFFICIAL}")
    extensions.remove_tool("local")
    assert not any(cli.certificates)
    extensions.change_plugin("install", f"popular@{OFFICIAL}")
    assert cli.certificates[-1] is True
