"""The Plugins & Tools page connects apps and installs plugins after a clear yes."""

import pytest
from playwright.sync_api import Page, Route, expect

from anyroute.core.json_types import JsonObject

PLUGIN: JsonObject = {
    "id": "design@claude-plugins-official",
    "name": "design",
    "description": "<b>Better</b> pages",
    "installs": 1200,
    "official": True,
    "repository": "maker/design",
}


class FakeClaude:
    def __init__(self) -> None:
        self.plugins: list[JsonObject] = []
        self.tools: list[JsonObject] = []
        self.changes: list[str] = []
        self.official = True
        self.claude = True
        self.error = ""

    def overview(self) -> JsonObject:
        added = [tool["name"] for tool in self.tools]
        return {
            "claude": self.claude,
            "git": True,
            "plugins": list(self.plugins),
            "tools": list(self.tools),
            "apps": [
                {
                    "id": "blender",
                    "title": "Blender",
                    "description": "Build 3D scenes.",
                    "publisher": "Maker",
                    "homepage": "https://github.com/maker/blender",
                    "steps": ["Open Blender."],
                    "tool": "blender",
                    "installed": "blender" in added,
                    "problem": "",
                },
                {
                    "id": "browser",
                    "title": "Browser",
                    "description": "Open pages.",
                    "publisher": "Maker",
                    "homepage": "https://github.com/maker/browser",
                    "steps": [],
                    "tool": "browser",
                    "installed": False,
                    "problem": "Install Node.js first.",
                },
            ],
        }

    def handle(self, route: Route) -> None:
        path = route.request.url.split("/admin/api/extensions")[1]
        if route.request.method == "GET":
            if path.startswith("/search"):
                results = [PLUGIN] if "zzz" not in path else []
                payload: JsonObject = {
                    "ready": True,
                    "official": self.official,
                    "total": len(results),
                    "results": results,
                }
                route.fulfill(json=payload)
            else:
                route.fulfill(json=self.overview())
            return
        self.changes.append(path)
        if self.error:
            route.fulfill(status=400, json={"detail": self.error})
            return
        if path == "/apps/connect":
            self.tools = [{"name": "blender", "kind": "computer"}]
        elif path == "/tools/remove":
            self.tools = []
        elif path == "/marketplace":
            self.official = True
        elif path == "/plugins/uninstall":
            self.plugins = []
        else:
            enabled = path != "/plugins/disable"
            self.plugins = [{"id": PLUGIN["id"], "version": "1", "enabled": enabled}]
        status = "connected" if path == "/apps/connect" else "done"
        route.fulfill(json={"status": status})


@pytest.fixture
def fake(page: Page) -> FakeClaude:
    claude = FakeClaude()
    page.route("**/admin/api/extensions**", claude.handle)
    page.route("**/admin/api/extensions/**", claude.handle)
    return claude


def test_connect_an_app_then_remove_it(
    page: Page, admin_base_url: str, fake: FakeClaude
) -> None:
    page.goto(f"{admin_base_url}/admin")
    page.get_by_role("button", name="Plugins & Tools").click()
    expect(page.locator(".action-bar")).to_be_hidden()
    expect(page.get_by_role("button", name="Connect Browser")).to_be_disabled()
    expect(page.get_by_text("Install Node.js first.")).to_be_visible()
    page.get_by_role("button", name="Connect Blender").click()
    dialog = page.locator("#extensionDialog")
    expect(dialog).to_contain_text("only if you trust who made it")
    dialog.get_by_role("button", name="Cancel").click()
    assert fake.changes == []
    page.get_by_role("button", name="Connect Blender").click()
    dialog.get_by_role("button", name="Connect", exact=True).click()
    expect(dialog).to_contain_text("Connected.")
    dialog.locator("#cancelExtensionDialog").click()
    row = page.locator('[data-installed="blender"]')
    expect(row).to_contain_text("Connected")
    row.get_by_role("button", name="Remove blender").click()
    dialog.get_by_role("button", name="Remove", exact=True).click()
    expect(page.get_by_text("Nothing installed yet.")).to_be_visible()
    assert fake.changes == ["/apps/connect", "/tools/remove"]


def test_find_install_and_turn_off_a_plugin(
    page: Page, admin_base_url: str, fake: FakeClaude
) -> None:
    page.goto(f"{admin_base_url}/admin/extensions")
    row = page.locator('[data-plugin="design@claude-plugins-official"]')
    # Descriptions come from other people and must stay plain text.
    expect(row).to_contain_text("<b>Better</b> pages")
    page.get_by_label("Search plugins").fill("zzz")
    expect(page.locator("#extensionSearchCount")).to_have_text("0 plugins")
    page.get_by_label("Search plugins").fill("design")
    page.get_by_role("button", name="Install design").click()
    dialog = page.locator("#extensionDialog")
    expect(dialog.get_by_role("link")).to_have_attribute(
        "href", "https://github.com/maker/design"
    )
    dialog.get_by_role("button", name="Install", exact=True).click()
    expect(dialog).to_contain_text("Installed.")
    dialog.locator("#cancelExtensionDialog").click()
    expect(row).to_contain_text("Installed")
    page.get_by_role("button", name="Turn off design").click()
    expect(page.get_by_role("button", name="Turn on design")).to_be_visible()
    assert fake.changes == ["/plugins/install", "/plugins/disable"]


def test_failed_install_explains_and_can_be_retried(
    page: Page, admin_base_url: str, fake: FakeClaude
) -> None:
    fake.error = "Plugins need Git."
    page.goto(f"{admin_base_url}/admin/extensions")
    page.get_by_role("button", name="Install design").click()
    dialog = page.locator("#extensionDialog")
    install = dialog.get_by_role("button", name="Install", exact=True)
    install.click()
    expect(dialog).to_contain_text("Plugins need Git.")
    expect(install).to_be_enabled()


def test_offers_the_official_list_and_reports_missing_claude(
    page: Page, admin_base_url: str, fake: FakeClaude
) -> None:
    fake.official = False
    page.goto(f"{admin_base_url}/admin/extensions")
    page.get_by_role("button", name="Get Anthropic's list").click()
    expect(page.locator("#extensionSetup")).to_be_hidden()
    expect(page.locator("#extensionResults li")).to_have_count(1)
    fake.claude = False
    page.reload()
    expect(page.locator("#extensionNotice")).to_contain_text(
        "Claude Code was not found"
    )
    expect(page.get_by_role("button", name="Connect Blender")).to_be_disabled()


def test_page_fits_a_phone(page: Page, admin_base_url: str, fake: FakeClaude) -> None:
    page.set_viewport_size({"width": 360, "height": 740})
    page.goto(f"{admin_base_url}/admin/extensions")
    expect(page.get_by_role("button", name="Install design")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth") is True
