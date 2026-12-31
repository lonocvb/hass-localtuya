"""Tests for scene switch select entity category migration.

The helper module has no Home Assistant dependencies, so it is loaded
directly from its file path. All device ids below are fake.
"""

import importlib.util
import pathlib

_MODULE_PATH = (
    pathlib.Path(__file__).parent.parent
    / "custom_components"
    / "localtuya"
    / "core"
    / "entity_category.py"
)
_spec = importlib.util.spec_from_file_location("entity_category", _MODULE_PATH)
entity_category = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(entity_category)

is_scene_switch_select = entity_category.is_scene_switch_select
migrate_scene_switch_categories = entity_category.migrate_scene_switch_categories

CLICK_OPTIONS = {
    "single_click": "Single click",
    "double_click": "Double click",
    "long_press": "Long Press",
}


def _devices():
    return {
        "fake-device-1": {
            "friendly_name": "Living room switch",
            "entities": [
                {
                    "platform": "select",
                    "id": "1",
                    "friendly_name": "Switch 1",
                    "entity_category": "config",
                    "select_options": dict(CLICK_OPTIONS),
                },
                {
                    "platform": "select",
                    "id": "2",
                    "friendly_name": "Switch 2",
                    "entity_category": "config",
                    "select_options": dict(CLICK_OPTIONS),
                },
                {
                    "platform": "select",
                    "id": "9",
                    "friendly_name": "Display mode",
                    "entity_category": "config",
                    "select_options": {"brightness": "Brightness"},
                },
                {
                    "platform": "sensor",
                    "id": "10",
                    "friendly_name": "Battery",
                    "entity_category": "diagnostic",
                },
            ],
        },
        "fake-device-2": {
            "friendly_name": "Fan",
            "entities": [
                {
                    "platform": "select",
                    "id": "2",
                    "friendly_name": "Mode",
                    "entity_category": "config",
                    "select_options": {"normal": "Normal", "sleep": "Sleep"},
                },
            ],
        },
    }


def test_is_scene_switch_select():
    assert is_scene_switch_select(
        {"platform": "select", "select_options": CLICK_OPTIONS}
    )
    assert is_scene_switch_select(
        {"platform": "select", "select_options": ["single_click"]}
    )
    assert is_scene_switch_select(
        {"platform": "select", "select_options": "single_click,double_click"}
    )
    assert not is_scene_switch_select(
        {"platform": "select", "select_options": {"normal": "Normal"}}
    )
    assert not is_scene_switch_select(
        {"platform": "sensor", "select_options": CLICK_OPTIONS}
    )
    assert not is_scene_switch_select({"platform": "select"})
    assert not is_scene_switch_select("not-a-dict")


def test_migrate_only_scene_switch_selects():
    devices = _devices()
    migrated, changed = migrate_scene_switch_categories(devices)

    assert changed == [("fake-device-1", "1"), ("fake-device-1", "2")]
    entities = migrated["fake-device-1"]["entities"]
    assert entities[0]["entity_category"] == "None"
    assert entities[1]["entity_category"] == "None"
    # Display mode stays config, battery stays diagnostic, fan untouched.
    assert entities[2]["entity_category"] == "config"
    assert entities[3]["entity_category"] == "diagnostic"
    assert (
        migrated["fake-device-2"]["entities"][0]["entity_category"] == "config"
    )
    # Input is not modified.
    assert devices["fake-device-1"]["entities"][0]["entity_category"] == "config"


def test_migrate_is_idempotent():
    migrated, _ = migrate_scene_switch_categories(_devices())
    again, changed = migrate_scene_switch_categories(migrated)
    assert changed == []
    assert again == migrated


def test_migrate_handles_missing_or_malformed_data():
    assert migrate_scene_switch_categories({}) == ({}, [])
    assert migrate_scene_switch_categories(None) == ({}, [])
    devices = {"fake": {"entities": [None, {"platform": "select"}]}, "bad": None}
    migrated, changed = migrate_scene_switch_categories(devices)
    assert changed == []
    assert migrated == devices
