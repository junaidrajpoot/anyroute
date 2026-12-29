"""The installers close a running AnyRoute themselves instead of refusing."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def _functions_only(name: str, first_statement: str) -> str:
    text = (SCRIPTS / name).read_text(encoding="utf-8")
    return text[: text.index(first_statement)]


@pytest.mark.skipif(sys.platform == "win32", reason="install.sh is for macOS and Linux")
@pytest.mark.parametrize(
    ("command", "reopens"), [("ar-server", False), ("ar-desktop", True)]
)
@pytest.mark.parametrize("ignores_term", [False, True])
def test_shell_installer_closes_a_running_app(
    tmp_path: Path, command: str, reopens: bool, ignores_term: bool
) -> None:
    trap = "trap '' TERM; " if ignores_term else ""
    process = subprocess.Popen(
        ["sh", "-c", f"{trap}echo ready; while :; do sleep 0.1; done"],
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert process.stdout is not None
        assert process.stdout.readline() == "ready\n"
        # Report only the stand-in, so a real AnyRoute here is never touched.
        script = _functions_only("install.sh", '\nparse_args "$@"') + (
            f'\nar_process_ids() {{ [ "$1" != {command} ] || '
            f"ps -o pid=,stat= -p {process.pid} | awk '$2 !~ /^Z/ {{print $1}}'; }}\n"
            "sleep() { command sleep 0.05; }\n"
            "reopen_desktop_app() { echo REOPENED; }\n"
            "stop_ar_servers\nassert_no_ar_processes_running\necho CONTINUED\n"
        )
        result = subprocess.run(
            ["sh", "-c", script],
            env={"HOME": str(tmp_path), "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"},
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert result.returncode == 0, result.stderr
        assert "CONTINUED" in result.stdout
        assert ("REOPENED" in result.stdout) is reopens
        process.wait(timeout=5)
    finally:
        process.kill()
        process.wait()
        if process.stdout is not None:
            process.stdout.close()


@pytest.mark.parametrize("shell", ["powershell", "pwsh"])
def test_windows_installer_closes_a_running_app(tmp_path: Path, shell: str) -> None:
    executable = shutil.which(shell)
    if executable is None:
        pytest.skip(f"{shell} is not installed")
    # Stand-in processes, so a real AnyRoute here is never touched.
    script = _functions_only("install.ps1", "\nInitialize-InstallLog\n")
    start = script.index("$script:RestartArDesktop = $false")
    end = script.index("function Restart-ArDesktop")
    check = script.index("function Assert-NoArProcessesRunning")
    check_end = script.index("\n}\n", check) + 3
    body = (
        "$ErrorActionPreference = 'Stop'\n$DryRun = $false\n"
        "$ArCommands = @('ar-desktop', 'ar-server', 'ar-claude')\n"
        "function Write-Step { param($Message) Write-Host $Message }\n"
        "$script:child = Start-Process -PassThru -FilePath "
        f"'{executable}' -ArgumentList '-NoProfile', '-Command', 'Start-Sleep 60'\n"
        "function Get-Process { param($Name, $ErrorAction)\n"
        "  if ($Name -eq 'ar-desktop' -and -not $script:child.HasExited) "
        "{ $script:child } }\n"
        + script[start:end]
        + script[check:check_end]
        + "try { Stop-ArServers; Assert-NoArProcessesRunning\n"
        'Write-Host "CONTINUED reopen=$($script:RestartArDesktop)" }\n'
        "finally { if (-not $script:child.HasExited) { $script:child.Kill() } }\n"
    )
    path = tmp_path / "check.ps1"
    path.write_text(body, encoding="utf-8")
    result = subprocess.run(
        [executable, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(path)],
        capture_output=True,
        text=True,
        timeout=90,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "CONTINUED reopen=True" in result.stdout
