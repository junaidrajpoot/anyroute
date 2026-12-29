"""Only the Admin page itself may change plugins and tools."""

import pytest
from fastapi.testclient import TestClient

from anyroute.harnesses.claude_extensions import ClaudeExtensions, ExtensionError
from tests.api.support import create_test_app

HOST = "127.0.0.1:8462"
CHANGES = (
    "marketplace",
    "apps/connect",
    "tools/check",
    "tools/remove",
    "plugins/install",
    "plugins/uninstall",
)


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    seen: list[str] = []

    def record(name: str):
        def operation(self: ClaudeExtensions, *arguments: str) -> None:
            seen.append(" ".join((name, *arguments)))

        return operation

    for name in (
        "add_marketplace",
        "connect_app",
        "check_tool",
        "remove_tool",
        "change_plugin",
    ):
        monkeypatch.setattr(ClaudeExtensions, name, record(name))
    return seen


def _client() -> TestClient:
    return TestClient(
        create_test_app(), base_url=f"http://{HOST}", client=("127.0.0.1", 50000)
    )


@pytest.mark.parametrize("path", CHANGES)
@pytest.mark.parametrize(
    "origin", [None, "null", "http://localhost:3000", "https://evil.example"]
)
def test_other_websites_cannot_change_extensions(
    calls: list[str], path: str, origin: str | None
) -> None:
    headers = {"Origin": origin} if origin else {}
    response = _client().post(
        f"/admin/api/extensions/{path}", json={"id": "x"}, headers=headers
    )
    assert response.status_code == 403
    assert calls == []


@pytest.mark.parametrize("path", CHANGES)
def test_admin_page_can_change_extensions(calls: list[str], path: str) -> None:
    response = _client().post(
        f"/admin/api/extensions/{path}",
        json={"id": "x"},
        headers={"Origin": f"http://{HOST}"},
    )
    assert response.status_code == 200, response.text
    assert len(calls) == 1


def test_errors_reach_the_page_as_plain_text(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(self: ClaudeExtensions) -> None:
        raise ExtensionError("Install Git first.")

    monkeypatch.setattr(ClaudeExtensions, "overview", fail)
    response = _client().get("/admin/api/extensions")
    assert (response.status_code, response.json()) == (
        400,
        {"detail": "Install Git first."},
    )


def test_page_and_its_files_are_served() -> None:
    client = _client()
    page = client.get("/admin/extensions")
    assert page.status_code == 200
    for name in ("extensions.js", "extensions.css"):
        start = page.text.index("/admin/assets/")
        version = page.text[start:].split("/")[3]
        assert client.get(f"/admin/assets/{version}/{name}").status_code == 200
