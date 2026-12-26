"""The one-click Auto-set explains what to do when no provider is set up."""

from playwright.sync_api import Page, Route, expect

from anyroute.core.json_types import json_object, json_objects, load_json_value


def test_auto_set_without_providers_asks_for_a_key(page: Page, admin_base_url: str):
    page.goto(f"{admin_base_url}/admin/model_config")
    page.get_by_role("button", name="Auto-set best models").click()
    dialog = page.get_by_role("dialog", name="Auto-set best models")
    expect(dialog).to_be_visible()
    expect(dialog.locator("#autoSetStatus")).to_contain_text("Add a provider key")
    expect(dialog.get_by_role("button", name="Apply these settings")).to_be_disabled()
    dialog.get_by_role("button", name="Cancel").click()
    expect(dialog).to_be_hidden()


SUPER_VL = "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b"
SUPER_VL_FREE = "open_router/nvidia/nemotron-3.5-super-vl:free"
NANO = "nvidia_nim/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning"


def _tool_plan(route: Route) -> None:
    assert route.request.post_data_json == {"probe": True, "purpose": "tools"}
    backup = [{"model": SUPER_VL_FREE, "reasoning": "inherit", "api_key_number": 1}]
    route.fulfill(
        json={
            "providers": ["nvidia_nim", "open_router"],
            "tested": True,
            "slots": [
                {
                    "label": "Default",
                    "model": SUPER_VL,
                    "effort": None,
                    "fallbacks": [SUPER_VL_FREE],
                }
            ],
            "values": {
                "MODEL": SUPER_VL,
                "MODEL_FALLBACKS": backup,
                "MODEL_OPUS": SUPER_VL,
                "REASONING_OPUS": "low",
                "MODEL_FALLBACKS_OPUS": backup,
                "MODEL_FALLBACK_RETRY_ROUNDS": 3,
            },
            "results": {
                SUPER_VL: {
                    "status": "ok",
                    "reason": "passed the tool test, answered in 10.1s",
                },
                NANO: {
                    "status": "broken",
                    "reason": "tool test: stopped before the work was done",
                },
            },
        }
    )


def test_auto_set_for_roblox_can_be_applied_and_undone(page: Page, admin_base_url: str):
    page.route("**/admin/api/models/recommend", _tool_plan)
    page.goto(f"{admin_base_url}/admin/model_config")
    keys = (
        "MODEL",
        "MODEL_FALLBACKS",
        "MODEL_OPUS",
        "REASONING_OPUS",
        "MODEL_FALLBACKS_OPUS",
        "MODEL_FALLBACK_RETRY_ROUNDS",
    )

    def saved() -> dict[str, object]:
        response = page.request.get(f"{admin_base_url}/admin/api/config")
        config = json_object(load_json_value(response.text()))
        fields = {field["key"]: field for field in json_objects(config["fields"])}
        return {key: fields[key]["value"] for key in keys}

    before = saved()
    expect(page.get_by_role("button", name="Undo auto-set")).to_have_count(0)
    page.get_by_role("button", name="Auto-set for Roblox").click()
    dialog = page.get_by_role("dialog", name="Auto-set for Roblox")
    expect(dialog.locator("#autoSetPlan")).to_contain_text(SUPER_VL)
    expect(dialog.locator("#autoSetSkipped summary")).to_contain_text("1 model skipped")
    expect(dialog.locator("#autoSetPlan")).not_to_contain_text(NANO)
    dialog.get_by_role("button", name="Apply these settings").click()
    expect(page.locator("#messageArea")).to_contain_text("Auto-set for Roblox applied")
    # MODEL itself is locked by the environment these tests run in.
    after = saved()
    assert after["MODEL_OPUS"] == SUPER_VL
    assert after["REASONING_OPUS"] == "low"
    assert SUPER_VL_FREE in str(after["MODEL_FALLBACKS_OPUS"])
    assert SUPER_VL_FREE in str(after["MODEL_FALLBACKS"])

    page.reload()
    page.get_by_role("button", name="Undo auto-set").click()
    expect(page.locator("#messageArea")).to_contain_text("Undone")
    expect(page.get_by_role("button", name="Undo auto-set")).to_have_count(0)
    assert saved() == before


def test_auto_set_buttons_fit_a_phone(page: Page, admin_base_url: str):
    page.set_viewport_size({"width": 375, "height": 800})
    page.goto(f"{admin_base_url}/admin/model_config")
    expect(page.get_by_role("button", name="Auto-set for Roblox")).to_be_visible()
    assert page.evaluate(
        "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    )
