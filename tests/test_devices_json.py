"""Tests for the TinyTuya devices.json import parser.

The parser module has no Home Assistant dependencies, so it is loaded
directly from its file path to keep these tests runnable without a full
Home Assistant test environment. All keys below are fake.
"""

import importlib.util
import json
import pathlib

import pytest

_MODULE_PATH = (
    pathlib.Path(__file__).parent.parent
    / "custom_components"
    / "localtuya"
    / "core"
    / "devices_json.py"
)
_spec = importlib.util.spec_from_file_location("devices_json", _MODULE_PATH)
devices_json = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(devices_json)

DevicesJsonError = devices_json.DevicesJsonError
parse_devices_json = devices_json.parse_devices_json
infer_gateways = devices_json.infer_gateways
build_import_payload = devices_json.build_import_payload
merge_cloud_data = devices_json.merge_cloud_data
serialize_library = devices_json.serialize_library
deserialize_library = devices_json.deserialize_library
available_devices = devices_json.available_devices
device_option_label = devices_json.device_option_label
gateway_candidates = devices_json.gateway_candidates
resolve_host_ip = devices_json.resolve_host_ip
remember_host_ip = devices_json.remember_host_ip
parse_snapshot_json = devices_json.parse_snapshot_json
serialize_snapshot = devices_json.serialize_snapshot
deserialize_snapshot = devices_json.deserialize_snapshot
snapshot_by_id = devices_json.snapshot_by_id
gateway_option_label = devices_json.gateway_option_label
resolve_device_host = devices_json.resolve_device_host
apply_library_update = devices_json.apply_library_update
devices_library_to_json_text = devices_json.devices_library_to_json_text
snapshot_to_json_text = devices_json.snapshot_to_json_text

GATEWAY = {
    "name": "1F Gateway",
    "id": "bfgateway00000000001",
    "key": "gatewaykey000001",
    "category": "wg2",
    "product_name": "Multi-mode Gateway",
    "product_id": "prod-gateway",
    "sub": False,
}
SUB_SWITCH = {
    "name": "Living room scene switch",
    "id": "bfsubswitch000000001",
    "key": "gatewaykey000001",
    "category": "wxkg",
    "product_name": "Zigbee scene switch",
    "product_id": "prod-switch",
    "sub": True,
    "node_id": "a4c1380000000001",
}
ORPHAN_SUB = {
    "name": "Bedroom scene switch",
    "id": "bfsubswitch000000002",
    "key": "othergatewaykey1",
    "category": "wxkg",
    "sub": True,
    "node_id": "a4c1380000000002",
}
WIFI_PLUG = {
    "name": "WiFi plug",
    "id": "bfwifiplug0000000001",
    "key": "plugkey000000001",
    "category": "cz",
    "sub": False,
}


def _dump(entries):
    return json.dumps(entries)


def test_parse_tinytuya_format():
    devices, skipped = parse_devices_json(_dump([GATEWAY, SUB_SWITCH, WIFI_PLUG]))

    assert skipped == 0
    assert [device["id"] for device in devices] == [
        GATEWAY["id"],
        SUB_SWITCH["id"],
        WIFI_PLUG["id"],
    ]
    sub = devices[1]
    assert sub["name"] == "Living room scene switch"
    assert sub["local_key"] == "gatewaykey000001"
    assert sub["node_id"] == "a4c1380000000001"
    assert sub["sub"] is True
    assert sub["category"] == "wxkg"
    assert devices[0]["sub"] is False
    assert devices[0]["node_id"] is None


def test_parse_tolerates_wrappers_and_extra_fields():
    entry = dict(WIFI_PLUG, mac="aa:bb:cc:dd:ee:ff", icon="http://example.invalid")
    devices, skipped = parse_devices_json(_dump({"devices": [entry]}))

    assert skipped == 0
    assert devices[0]["id"] == WIFI_PLUG["id"]


def test_parse_skips_unusable_and_duplicate_entries():
    devices, skipped = parse_devices_json(
        _dump(
            [
                WIFI_PLUG,
                dict(WIFI_PLUG),  # duplicate id
                {"name": "missing key", "id": "bfnokey0000000000001"},
                {"name": "missing id", "key": "somekey000000001"},
                "not a dict",
            ]
        )
    )

    assert [device["id"] for device in devices] == [WIFI_PLUG["id"]]
    assert skipped == 4


def test_parse_rejects_invalid_json_without_leaking_keys():
    with pytest.raises(DevicesJsonError) as err:
        parse_devices_json('[{"id": "x", "key": "supersecretkey01",}]')

    assert "not valid JSON" in str(err.value)
    assert "supersecretkey01" not in str(err.value)


def test_parse_rejects_empty_and_deviceless_content():
    with pytest.raises(DevicesJsonError):
        parse_devices_json("   ")
    with pytest.raises(DevicesJsonError):
        parse_devices_json("[]")
    with pytest.raises(DevicesJsonError):
        parse_devices_json('[{"name": "no id or key"}]')


def test_infer_gateways_by_shared_local_key():
    devices, _ = parse_devices_json(_dump([GATEWAY, SUB_SWITCH, ORPHAN_SUB]))
    inferred = infer_gateways(devices)

    assert inferred[SUB_SWITCH["id"]] == GATEWAY["id"]
    # Gateway not present in the file: cannot infer.
    assert inferred[ORPHAN_SUB["id"]] is None
    # Non-sub devices are not in the mapping.
    assert GATEWAY["id"] not in inferred


def test_infer_gateways_ambiguous_key_is_unknown():
    other_gateway = dict(GATEWAY, id="bfgateway00000000002", name="Other gateway")
    devices, _ = parse_devices_json(_dump([GATEWAY, other_gateway, SUB_SWITCH]))

    assert infer_gateways(devices)[SUB_SWITCH["id"]] is None


def test_build_import_payload():
    devices, _ = parse_devices_json(_dump([GATEWAY, SUB_SWITCH, WIFI_PLUG]))
    discovered, cloud_data = build_import_payload(
        devices,
        selected_ids=[SUB_SWITCH["id"], WIFI_PLUG["id"]],
        host_ips={SUB_SWITCH["id"]: "192.0.2.10", WIFI_PLUG["id"]: "192.0.2.20"},
        gateway_assignments={SUB_SWITCH["id"]: GATEWAY["id"]},
        protocol_version="3.4",
    )

    assert discovered[SUB_SWITCH["id"]] == {
        "ip": "192.0.2.10",
        "gwId": SUB_SWITCH["id"],
        "version": "3.4",
        "productKey": "prod-switch",
        "node_id": "a4c1380000000001",
        "gateway_id": GATEWAY["id"],
    }
    assert "gateway_id" not in discovered[WIFI_PLUG["id"]]
    assert cloud_data[SUB_SWITCH["id"]]["local_key"] == "gatewaykey000001"
    assert cloud_data[SUB_SWITCH["id"]]["node_id"] == "a4c1380000000001"
    assert cloud_data[SUB_SWITCH["id"]]["category"] == "wxkg"


def test_merge_cloud_data_prefers_existing_cloud():
    imported = {
        "dev1": {"name": "Imported name", "local_key": "importedkey00001",
                 "category": "wxkg", "node_id": "node1"},
        "dev2": {"name": "Only imported", "local_key": "importedkey00002",
                 "category": "cz", "node_id": None},
    }
    existing = {
        "dev1": {"name": "Cloud name", "category": "wxkg",
                 "dps_data": {"1": {"code": "switch_1"}}, "local_key": ""},
    }

    merged = merge_cloud_data(imported, existing)

    assert merged["dev1"]["name"] == "Cloud name"
    assert merged["dev1"]["dps_data"] == {"1": {"code": "switch_1"}}
    # Empty cloud values do not overwrite imported ones.
    assert merged["dev1"]["local_key"] == "importedkey00001"
    assert merged["dev1"]["node_id"] == "node1"
    assert merged["dev2"] == imported["dev2"]


def _library():
    devices, _ = parse_devices_json(
        _dump([GATEWAY, SUB_SWITCH, ORPHAN_SUB, WIFI_PLUG])
    )
    return devices


def test_library_serialize_deserialize_roundtrip():
    devices = _library()
    stored = serialize_library(devices)
    # Stored form must survive a JSON round trip (config entry options).
    restored = deserialize_library(json.loads(json.dumps(stored)))

    assert restored == devices


def test_deserialize_library_tolerates_garbage():
    assert deserialize_library(None) == []
    assert deserialize_library("not a list") == []
    assert deserialize_library([{"id": "x"}, "junk", None]) == []
    # Duplicates collapse to the first entry.
    entry = serialize_library(_library())[0]
    assert deserialize_library([entry, dict(entry)]) == deserialize_library(
        [entry]
    )


def test_available_devices_hides_configured():
    devices = _library()
    available = available_devices(devices, {GATEWAY["id"], SUB_SWITCH["id"]})

    assert [device["id"] for device in available] == [
        ORPHAN_SUB["id"],
        WIFI_PLUG["id"],
    ]


def test_device_option_labels():
    devices = _library()
    by_id = {device["id"]: device for device in devices}
    snapshot = snapshot_by_id(_snapshot())

    # Device found by the LAN scan shows its IP.
    assert device_option_label(by_id[WIFI_PLUG["id"]], snapshot[WIFI_PLUG["id"]]) == (
        "WiFi plug (192.0.2.20)"
    )
    # Sub-device only in devices.json is marked as needing a gateway.
    assert device_option_label(by_id[SUB_SWITCH["id"]], None) == (
        "Living room scene switch (no IP — select gateway)"
    )
    assert gateway_option_label(snapshot[GATEWAY["id"]]) == (
        "1F Gateway (192.0.2.10)"
    )


def test_gateway_candidates_are_non_sub_devices():
    candidates = gateway_candidates(_library())

    assert [device["id"] for device in candidates] == [
        GATEWAY["id"],
        WIFI_PLUG["id"],
    ]


def test_resolve_host_ip_prefers_remembered_then_configured():
    remembered = {GATEWAY["id"]: "192.0.2.10"}
    configured = {
        GATEWAY["id"]: {"host": "192.0.2.11", "gateway_id": None},
        SUB_SWITCH["id"]: {"host": "192.0.2.12", "gateway_id": "bfothergw"},
        ORPHAN_SUB["id"]: {"host": "192.0.2.13", "gateway_id": "bfothergw"},
    }

    # Remembered IP wins over the configured gateway's host.
    assert resolve_host_ip(GATEWAY["id"], remembered, configured) == "192.0.2.10"
    # Falls back to the configured gateway itself.
    assert resolve_host_ip(GATEWAY["id"], {}, configured) == "192.0.2.11"
    # Falls back to a configured sub-device pointing at that gateway.
    assert resolve_host_ip("bfothergw", {}, configured) == "192.0.2.12"
    # Unknown host device: no suggestion.
    assert resolve_host_ip("bfunknown", remembered, configured) == ""
    assert resolve_host_ip(None, remembered, configured) == ""


def test_remember_host_ip_updates_copy():
    original = {GATEWAY["id"]: "192.0.2.10"}
    updated = remember_host_ip(original, GATEWAY["id"], " 192.0.2.99 ")

    assert updated == {GATEWAY["id"]: "192.0.2.99"}
    assert original == {GATEWAY["id"]: "192.0.2.10"}
    # Empty values never overwrite a remembered IP.
    assert remember_host_ip(original, GATEWAY["id"], "  ") == original
    assert remember_host_ip(original, None, "192.0.2.1") == original
    assert remember_host_ip(None, WIFI_PLUG["id"], "192.0.2.20") == {
        WIFI_PLUG["id"]: "192.0.2.20"
    }


# Anonymized TinyTuya snapshot.json scan sample (all values fake).
SNAPSHOT_SAMPLE = {
    "timestamp": 1798677633.65,
    "devices": [
        {
            "id": GATEWAY["id"],
            "ip": "192.0.2.10",
            "active": 2,
            "encrypt": True,
            "productKey": "prod-gateway",
            "name": "1F Gateway",
            "key": "gatewaykey000001",
            "mac": "00:11:22:33:44:01",
            "dev_type": "default",
            "err": "",
            "type": "default",
            "dps": {"dps": {"4": False, "32": "normal"}},
            "origin": "broadcast",
            "ver": "3.4",
        },
        {
            "id": WIFI_PLUG["id"],
            "ip": "192.0.2.20",
            "productKey": "prod-plug",
            "name": "WiFi plug",
            "key": "plugkey000000001",
            "mac": "00:11:22:33:44:02",
            "ver": "3.3",
            "dps": {"devId": WIFI_PLUG["id"], "dps": {"1": False}},
        },
        {
            "id": "bfswitch000000000001",
            "ip": "192.0.2.30",
            "uuid": "uuid0000001122334406",
            "productKey": "prod-switch-panel",
            "name": "2F switch panel",
            "key": "panelkey00000001",
            "err": "Unable to poll",
            "ver": "3.5",
        },
    ],
}


def _snapshot():
    entries, _ = parse_snapshot_json(json.dumps(SNAPSHOT_SAMPLE))
    return entries


def test_parse_snapshot_json_strips_secrets():
    entries, skipped = parse_snapshot_json(json.dumps(SNAPSHOT_SAMPLE))

    assert skipped == 0
    assert [entry["id"] for entry in entries] == [
        GATEWAY["id"],
        WIFI_PLUG["id"],
        "bfswitch000000000001",
    ]
    gateway = entries[0]
    assert gateway == {
        "id": GATEWAY["id"],
        "ip": "192.0.2.10",
        "name": "1F Gateway",
        "version": "3.4",
        "product_key": "prod-gateway",
    }
    # Local key / DPS / MAC never survive parsing or storage.
    stored = json.dumps(serialize_snapshot(entries))
    assert "gatewaykey000001" not in stored
    assert "00:11:22:33:44:01" not in stored
    assert "dps" not in stored


def test_parse_snapshot_json_skips_and_rejects():
    entries, skipped = parse_snapshot_json(
        json.dumps(
            {
                "devices": [
                    {"id": "a", "ip": "192.0.2.1"},
                    {"id": "a", "ip": "192.0.2.2"},  # duplicate
                    {"id": "b"},  # no ip
                    {"ip": "192.0.2.3"},  # no id
                    "junk",
                ]
            }
        )
    )
    assert [entry["id"] for entry in entries] == ["a"]
    assert skipped == 4

    with pytest.raises(DevicesJsonError) as err:
        parse_snapshot_json('{"devices": [{"id": "x", "key": "supersecret01",}]}')
    assert "supersecret01" not in str(err.value)
    with pytest.raises(DevicesJsonError):
        parse_snapshot_json('{"devices": []}')
    with pytest.raises(DevicesJsonError):
        parse_snapshot_json("   ")


def test_snapshot_serialize_deserialize_roundtrip_and_garbage():
    entries = _snapshot()
    restored = deserialize_snapshot(
        json.loads(json.dumps(serialize_snapshot(entries)))
    )
    assert restored == entries
    assert deserialize_snapshot(None) == []
    assert deserialize_snapshot("junk") == []
    assert deserialize_snapshot([{"id": "x"}, None, "junk"]) == []


def test_resolve_device_host_own_ip_ignores_gateway():
    devices = {device["id"]: device for device in _library()}
    target = resolve_device_host(
        devices[WIFI_PLUG["id"]],
        _snapshot(),
        gateway_id=GATEWAY["id"],
        manual_ip="192.0.2.99",
        protocol_choice="3.4",
    )
    assert target == {
        "host_ip": "192.0.2.20",
        "gateway_id": None,
        # Left at default 3.4: snapshot version 3.3 wins.
        "protocol_version": "3.3",
        "product_key": "prod-plug",
    }
    # Explicit non-default choice wins over the snapshot version.
    target = resolve_device_host(
        devices[WIFI_PLUG["id"]], _snapshot(), None, None, "3.5"
    )
    assert target["protocol_version"] == "3.5"


def test_resolve_device_host_sub_device_needs_gateway():
    devices = {device["id"]: device for device in _library()}
    sub = devices[SUB_SWITCH["id"]]

    # No gateway and no manual IP: cannot resolve.
    assert resolve_device_host(sub, _snapshot(), None, None) is None
    assert resolve_device_host(sub, _snapshot(), None, "  ") is None
    assert resolve_device_host(sub, [], GATEWAY["id"], None) is None

    target = resolve_device_host(sub, _snapshot(), GATEWAY["id"], None)
    assert target["host_ip"] == "192.0.2.10"
    assert target["gateway_id"] == GATEWAY["id"]
    assert target["protocol_version"] == "3.4"

    # Manual IP works without a gateway selection.
    target = resolve_device_host(sub, _snapshot(), None, " 192.0.2.77 ")
    assert target["host_ip"] == "192.0.2.77"
    assert target["gateway_id"] is None

    # A selected gateway is never overridden by a manual IP.
    target = resolve_device_host(
        sub, _snapshot(), GATEWAY["id"], "192.0.2.78", "3.5"
    )
    assert target["host_ip"] == "192.0.2.10"
    assert target["gateway_id"] == GATEWAY["id"]
    assert target["protocol_version"] == "3.5"


def test_apply_library_update_only_filled_boxes():
    devices = _library()
    snapshot = _snapshot()

    # Only snapshot filled: devices kept as-is.
    new_devices, new_snapshot = apply_library_update(
        devices,
        snapshot,
        devices_text="",
        snapshot_text=json.dumps(
            {"devices": [{"id": "newgw", "ip": "192.0.2.50", "ver": "3.5"}]}
        ),
    )
    assert new_devices == devices
    assert [entry["id"] for entry in new_snapshot] == ["newgw"]

    # Only devices filled: snapshot kept as-is.
    new_devices, new_snapshot = apply_library_update(
        devices, snapshot, devices_text=_dump([WIFI_PLUG]), snapshot_text=None
    )
    assert [device["id"] for device in new_devices] == [WIFI_PLUG["id"]]
    assert new_snapshot == snapshot

    with pytest.raises(DevicesJsonError):
        apply_library_update(devices, snapshot, "", "  ")
    with pytest.raises(DevicesJsonError):
        apply_library_update(devices, snapshot, "not json", None)


def test_translation_key_parity():
    translations = (
        pathlib.Path(__file__).parent.parent
        / "custom_components"
        / "localtuya"
        / "translations"
    )

    def key_paths(data, prefix=""):
        paths = set()
        if isinstance(data, dict):
            for key, value in data.items():
                paths.add(prefix + key)
                paths |= key_paths(value, prefix + key + ".")
        return paths

    en_keys = key_paths(
        json.loads((translations / "en.json").read_text(encoding="utf-8"))
    )
    files = sorted(translations.glob("*.json"))
    assert (translations / "zh-Hant.json") in files
    for path in files:
        keys = key_paths(json.loads(path.read_text(encoding="utf-8")))
        assert keys == en_keys, f"{path.name} key set differs from en.json"


def test_prefill_text_roundtrip_is_lossless():
    devices = _library()
    snapshot = _snapshot()

    devices_text = devices_library_to_json_text(devices)
    snapshot_text = snapshot_to_json_text(snapshot, timestamp=1234567890.0)

    # Re-parsing the prefilled text (what happens when the user edits
    # only one box and submits both) yields identical lists.
    reparsed_devices, skipped = parse_devices_json(devices_text)
    assert skipped == 0
    assert reparsed_devices == devices
    reparsed_snapshot, skipped = parse_snapshot_json(snapshot_text)
    assert skipped == 0
    assert reparsed_snapshot == snapshot

    # apply_library_update with both prefilled boxes is a no-op.
    new_devices, new_snapshot = apply_library_update(
        devices, snapshot, devices_text, snapshot_text
    )
    assert new_devices == devices
    assert new_snapshot == snapshot


def test_prefill_text_content_and_empty():
    assert devices_library_to_json_text([]) == ""
    assert snapshot_to_json_text([]) == ""

    devices_text = devices_library_to_json_text(_library())
    entries = json.loads(devices_text)
    sub = next(e for e in entries if e["id"] == SUB_SWITCH["id"])
    assert sub["key"] == SUB_SWITCH["key"]
    assert sub["node_id"] == SUB_SWITCH["node_id"]
    assert sub["category"] == "wxkg"
    assert sub["sub"] is True

    snapshot_text = snapshot_to_json_text(_snapshot(), timestamp=1.0)
    payload = json.loads(snapshot_text)
    assert payload["timestamp"] == 1.0
    gateway = payload["devices"][0]
    assert gateway == {
        "id": GATEWAY["id"],
        "ip": "192.0.2.10",
        "name": "1F Gateway",
        "productKey": "prod-gateway",
        "ver": "3.4",
    }
    # Dropped-at-parse fields cannot come back in the prefill.
    assert "gatewaykey000001" not in snapshot_text
    assert "dps" not in snapshot_text
    assert "mac" not in snapshot_text


def test_import_flow_field_labels_translated():
    """Schema field keys must have labels in en, zh-Hant and strings.json.

    Regression: the import pages showed raw field keys
    (import_device / snapshot_json / ...) instead of labels.
    """
    component = (
        pathlib.Path(__file__).parent.parent
        / "custom_components"
        / "localtuya"
    )
    expected_data = {
        "import_devices_json": {
            "device",
            "gateway",
            "protocol_version",
        },
        "import_gateway_ip": {
            "gateway_ip",
        },
        "import_devices_update": {
            "snapshot_json",
            "devices_json",
            "clear_devices_json_library",
        },
    }
    expected_labels = {
        "en": {
            "device": "Device",
            "gateway": "Gateway (optional — only if device has no IP)",
            "protocol_version": "Protocol version",
            "gateway_ip": "Gateway IP",
        },
        "zh-Hant": {
            "device": "裝置",
            "gateway": "Gateway（選填，裝置沒有 IP 時才選）",
            "protocol_version": "Protocol 版本",
            "gateway_ip": "Gateway IP 位址",
        },
        "strings": {
            "device": "Device",
            "gateway": "Gateway (optional — only if device has no IP)",
            "protocol_version": "Protocol version",
            "gateway_ip": "Gateway IP",
        },
    }
    sources = {
        "en": component / "translations" / "en.json",
        "zh-Hant": component / "translations" / "zh-Hant.json",
        "strings": component / "strings.json",
    }
    for name, path in sources.items():
        data = json.loads(path.read_text(encoding="utf-8"))
        steps = data["options"]["step"]
        menu = steps["init"]["menu_options"]
        assert menu["import_devices_json"], name
        assert menu["import_devices_update"], name
        for step_id, fields in expected_data.items():
            labels = steps[step_id]["data"]
            assert set(labels) == fields, (name, step_id, set(labels))
            assert all(labels[field] for field in fields), (name, step_id)
            # Labels must be human text, not the raw field key.
            assert all(
                labels[field] != field.replace("_", " ")
                for field in fields
            ), (name, step_id)
        for field, label in expected_labels[name].items():
            step_id = (
                "import_gateway_ip"
                if field == "gateway_ip"
                else "import_devices_json"
            )
            assert steps[step_id]["data"][field] == label, (name, field)
