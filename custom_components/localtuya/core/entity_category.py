"""Entity category helpers for scene switch (wxkg) select entities.

Scene switch buttons report ``single_click`` / ``double_click`` /
``long_press`` through select entities. Those selects are the device's
primary function, not configuration, so they must not carry the
``config`` entity category: Home Assistant's automatic area dashboard
only shows primary/control entities and would hide the whole device.

This module has no Home Assistant dependencies so the migration logic
can be unit tested on its own.
"""

from copy import deepcopy
from typing import Any

SCENE_SWITCH_CLICK_VALUES = frozenset(
    {"single_click", "double_click", "long_press"}
)

# Stored entity config values (see core/ha_entities/base.py and
# entity.py): the string "None" means primary category.
PRIMARY_CATEGORY = "None"
CONFIG_CATEGORY = "config"


def _option_values(options: Any) -> set[str]:
    """Return the raw option values from a stored select config."""
    if isinstance(options, dict):
        return {str(key) for key in options}
    if isinstance(options, (list, tuple, set)):
        return {str(value) for value in options}
    if isinstance(options, str):
        return {part.strip() for part in options.split(",") if part.strip()}
    return set()


def is_scene_switch_select(entity: dict) -> bool:
    """Return True for a scene switch button select entity config."""
    if not isinstance(entity, dict):
        return False
    if str(entity.get("platform", "")) != "select":
        return False
    values = _option_values(entity.get("select_options"))
    return bool(values & SCENE_SWITCH_CLICK_VALUES)


def migrate_scene_switch_categories(
    devices: dict,
) -> tuple[dict, list[tuple[str, Any]]]:
    """Move scene switch selects from config to primary category.

    ``devices`` is the config entry ``devices`` mapping
    (device id -> device config with an ``entities`` list). Returns a
    migrated deep copy plus the list of ``(device_id, dp_id)`` pairs
    that changed. The input is not modified; when nothing changes the
    returned mapping equals the input and the list is empty.
    """
    migrated = deepcopy(devices) if isinstance(devices, dict) else {}
    changed: list[tuple[str, Any]] = []
    for device_id, device in migrated.items():
        if not isinstance(device, dict):
            continue
        for entity in device.get("entities") or []:
            if not is_scene_switch_select(entity):
                continue
            category = entity.get("entity_category")
            if category is None or str(category) == PRIMARY_CATEGORY:
                continue
            if str(category) != CONFIG_CATEGORY:
                continue
            entity["entity_category"] = PRIMARY_CATEGORY
            changed.append((str(device_id), entity.get("id")))
    return migrated, changed
