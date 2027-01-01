"""Setup screens, the switch and the switching, in a real Home Assistant."""

from datetime import datetime, timedelta

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)

# Imported first, so the test Home Assistant finds this custom_components folder, not its own.
from custom_components.away_mode.const import DOMAIN
from custom_components.away_mode.detect import detect
from custom_components.away_mode.settings import NUMBERS, PAIRS, TIMES


async def _setup(hass: HomeAssistant, freezer):
    await hass.config.async_set_time_zone("Europe/Lisbon")
    hass.config.latitude, hass.config.longitude = 41.5, -8.4
    freezer.move_to(datetime(2027, 1, 4, 12, 0, tzinfo=dt_util.get_default_time_zone()))
    hass.states.async_set("switch.lamp", "off", {"friendly_name": "Lamp"})
    hass.states.async_set("cover.blind", "closed", {"supported_features": 15})
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"lights": ["switch.lamp"], "blinds": ["cover.blind"]},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    return result["result"]


async def test_setup_makes_a_subentry_for_each_device(hass, freezer):
    entry = await _setup(hass, freezer)
    subs = {s.unique_id: s for s in entry.subentries.values()}
    assert set(subs) == {"switch.lamp", "cover.blind"}
    assert subs["switch.lamp"].title == "Lamp"
    assert subs["cover.blind"].data["max_position"] == 100
    assert hass.states.get("switch.away_mode").state == "off"
    events = hass.states.get("sensor.away_mode_next_planned_switching").attributes["events"]
    assert {e["entity_id"] for e in events} == {"switch.lamp", "cover.blind"}


async def test_device_settings_can_be_changed(hass, freezer):
    entry = await _setup(hass, freezer)
    blind = next(s for s in entry.subentries.values() if s.subentry_type == "blind")
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "blind"),
        context={"source": "reconfigure", "subentry_id": blind.subentry_id},
    )
    await hass.config_entries.subentries.async_configure(result["flow_id"], {"max_position": 40})
    await hass.async_block_till_done()
    events = hass.states.get("sensor.away_mode_next_planned_switching").attributes["events"]
    assert {e["position"] for e in events if e["action"] == "open"} == {40}


async def test_household_times_can_be_changed(hass, freezer):
    entry = await _setup(hass, freezer)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "household"}
    )
    changed = {k: entry.options[k] for k in (*TIMES, *PAIRS, *NUMBERS, "holidays")}
    changed |= {"bed_week_from": "21:00:00", "bed_week_to": "21:00:00"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], changed)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    events = hass.states.get("sensor.away_mode_next_planned_switching").attributes["events"]
    off = next(e for e in events if e["reason"] == "bedtime")
    assert off["at"].startswith("2027-01-04T21:0")


async def test_switches_only_while_on(hass, freezer):
    await _setup(hass, freezer)
    on = async_mock_service(hass, "homeassistant", "turn_on")
    off = async_mock_service(hass, "homeassistant", "turn_off")
    close = async_mock_service(hass, "cover", "close_cover")

    async def run_for(hours):
        for _ in range(hours * 60):
            freezer.tick(timedelta(minutes=1))
            async_fire_time_changed(hass)
            await hass.async_block_till_done()

    await run_for(7)  # to 19:00, Away off
    assert not on and not off and not close

    freezer.move_to(datetime(2027, 1, 5, 12, 0, tzinfo=dt_util.get_default_time_zone()))
    await hass.services.async_call("switch", "turn_on", {"entity_id": "switch.away_mode"}, blocking=True)
    await run_for(13)  # to 01:00: sunset, bedtime
    assert [c.data["entity_id"] for c in close] == ["cover.blind"]
    assert "switch.lamp" in [c.data["entity_id"] for c in on]
    assert "switch.lamp" in [c.data["entity_id"] for c in off]


# Frozen before the fixtures run, or the login token is made at another date and refused.
async def test_switching_on_sets_the_blinds_where_the_plan_has_them(hass, freezer):
    await _setup(hass, freezer)  # noon: the blinds opened after sunrise
    moved = async_mock_service(hass, "cover", "set_cover_position")
    async_mock_service(hass, "homeassistant", "turn_on")
    async_mock_service(hass, "homeassistant", "turn_off")
    await hass.services.async_call("switch", "turn_on", {"entity_id": "switch.away_mode"}, blocking=True)
    assert [(c.data["entity_id"], c.data["position"]) for c in moved] == [("cover.blind", 100)]


@pytest.mark.freeze_time("2027-01-04 12:00:00+00:00")
async def test_switch_lists_what_it_controls_and_stays_on_through_a_change(hass, freezer, hass_ws_client):
    entry = await _setup(hass, freezer)
    async_mock_service(hass, "homeassistant", "turn_on")
    async_mock_service(hass, "homeassistant", "turn_off")
    await hass.services.async_call("switch", "turn_on", {"entity_id": "switch.away_mode"}, blocking=True)
    before = hass.states.get("switch.away_mode").attributes
    assert before["entities"] == ["cover.blind", "switch.lamp"]

    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "away_mode/get"})
    got = (await client.receive_json())["result"]
    assert got["household"]["bed_week_from"] == "22:30:00"
    blind = next(d for d in got["devices"] if d["kind"] == "blind")

    await client.send_json_auto_id(
        {"type": "away_mode/update", "device": blind["id"], "values": {"max_position": 5}}
    )
    assert not (await client.receive_json())["success"]
    await client.send_json_auto_id(
        {"type": "away_mode/update", "values": {"bed_week_from": "21:00"}}
    )
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()
    assert entry.options["bed_week_from"] == "21:00"
    after = hass.states.get("switch.away_mode")
    assert after.state == "on"
    assert after.attributes["since"] == before["since"]


async def _configure(hass, entry, step, values):
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": step})
    result = await hass.config_entries.options.async_configure(result["flow_id"], values)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()


async def test_house_goes_quiet_alerts_and_comes_back(hass, freezer):
    entry = await _setup(hass, freezer)
    on = async_mock_service(hass, "homeassistant", "turn_on")
    off = async_mock_service(hass, "homeassistant", "turn_off")
    told = async_mock_service(hass, "notify", "phone")
    hass.states.async_set("switch.privacy", "on")
    hass.states.async_set("switch.boiler", "off")
    hass.states.async_set("binary_sensor.hall", "off", {"friendly_name": "Hall person"})
    await _configure(hass, entry, "house", {
        "privacy_switches": ["switch.privacy"], "off_while_away": ["switch.boiler"],
        "person_sensors": ["binary_sensor.hall"], "notify": "notify.phone",
    })
    assert "switch.privacy" in hass.states.get("switch.away_mode").attributes["entities"]

    await hass.services.async_call("switch", "turn_on", {"entity_id": "switch.away_mode"}, blocking=True)
    assert {c.data["entity_id"] for c in off} >= {"switch.privacy", "switch.boiler"}
    hass.states.async_set("binary_sensor.hall", "on", {"friendly_name": "Hall person"})
    await hass.async_block_till_done()
    assert told[-1].data["message"] == "Hall person"

    on.clear()
    await hass.services.async_call("switch", "turn_off", {"entity_id": "switch.away_mode"}, blocking=True)
    # Only what was on before leaving.
    assert [c.data["entity_id"] for c in on] == ["switch.privacy"]
    assert told[-1].data["title"] == "Away mode off"


async def test_lights_on_while_the_sky_is_dark(hass, freezer):
    entry = await _setup(hass, freezer)
    on = async_mock_service(hass, "homeassistant", "turn_on")
    async_mock_service(hass, "homeassistant", "turn_off")
    hass.states.async_set("sensor.solar", "20")
    lamp = next(s for s in entry.subentries.values() if s.subentry_type == "light")
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "light"), context={"source": "reconfigure", "subentry_id": lamp.subentry_id}
    )
    await hass.config_entries.subentries.async_configure(
        result["flow_id"], {k: v for k, v in lamp.data.items() if k != "entity_id"} | {"dark_days": True}
    )
    await hass.async_block_till_done()
    await _configure(hass, entry, "dark", {
        "dark_sensor": "sensor.solar", "dark_start": "09:00:00", "dark_end": "17:00:00", "dark_level": 100,
        "dark_minutes": 10, "dark_shortest": 30, "dark_longest": 30, "dark_gap": 45,
    })
    await hass.services.async_call("switch", "turn_on", {"entity_id": "switch.away_mode"}, blocking=True)
    on.clear()
    for _ in range(12):
        freezer.tick(timedelta(minutes=1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    assert "switch.lamp" in [c.data["entity_id"] for c in on]
    assert len(hass.states.get("switch.away_mode").attributes["dark"]) == 1


async def test_setup_finds_a_strange_house_and_leaves_gates_alone(hass):
    registry = er.async_get(hass)
    other = MockConfigEntry(domain="other")
    other.add_to_hass(hass)
    camera = dr.async_get(hass).async_get_or_create(config_entry_id=other.entry_id, identifiers={("other", "cam")})
    for domain, name in (("camera", "hall"), ("switch", "hall_privacy"), ("binary_sensor", "hall_person"), ("light", "hall_led")):
        registry.async_get_or_create(domain, "other", name, device_id=camera.id, suggested_object_id=name)
    for entity_id, attributes in (
        ("camera.hall", {}), ("switch.hall_privacy", {}), ("binary_sensor.hall_person", {}), ("light.hall_led", {}),
        ("light.sofa", {}), ("light.all", {"entity_id": ["light.sofa"]}), ("switch.porch_lamp", {}), ("switch.pond_pump", {}),
        ("cover.bedroom", {"device_class": "shutter"}), ("cover.kitchen_estore", {}),
        ("cover.drive", {"device_class": "gate"}), ("cover.garage_door", {}), ("climate.house", {}),
        ("water_heater.tank", {}), ("fan.loft", {}),
        ("switch.boiler", {}), ("automation.boiler_frost_alert", {}),
        ("binary_sensor.hall_person_recent", {"device_class": "occupancy"}),
        ("sensor.pv_power", {"device_class": "power"}), ("sensor.fridge_power", {"device_class": "power"}),
    ):
        hass.states.async_set(entity_id, "0", attributes)
    async_mock_service(hass, "notify", "mobile_app_phone")

    found = detect(hass)
    assert found["lights"] == ["light.sofa", "switch.porch_lamp"]
    assert found["blinds"] == ["cover.bedroom", "cover.kitchen_estore"]
    assert found["privacy_switches"] == ["switch.hall_privacy"]
    assert found["off_while_away"] == ["climate.house", "water_heater.tank", "fan.loft", "switch.boiler"]
    assert found["person_sensors"] == ["binary_sensor.hall_person"]
    assert found["notify"] == "notify.mobile_app_phone"
    assert found["dark_sensor"] == "sensor.pv_power"

    # Accepting the screen as filled in is enough.
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {k: v for k, v in found.items() if k != "dark_forecast"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert hass.states.get("switch.away_mode").state == "off"


async def test_setup_on_an_empty_home(hass):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert hass.states.get("switch.away_mode").state == "off"


async def test_thermostat_and_water_heater_return_to_their_mode(hass, freezer):
    entry = await _setup(hass, freezer)
    async_mock_service(hass, "homeassistant", "turn_on")
    off = async_mock_service(hass, "homeassistant", "turn_off")
    mode = async_mock_service(hass, "climate", "set_hvac_mode")
    water = async_mock_service(hass, "water_heater", "set_operation_mode")
    hass.states.async_set("climate.house", "cool")
    hass.states.async_set("water_heater.tank", "eco", {"operation_list": ["off", "eco"]})
    await _configure(hass, entry, "house", {"off_while_away": ["climate.house", "water_heater.tank"]})

    await hass.services.async_call("switch", "turn_on", {"entity_id": "switch.away_mode"}, blocking=True)
    assert "climate.house" in [c.data["entity_id"] for c in off]
    assert [c.data["operation_mode"] for c in water] == ["off"]
    await hass.services.async_call("switch", "turn_off", {"entity_id": "switch.away_mode"}, blocking=True)
    assert [c.data["hvac_mode"] for c in mode] == ["cool"]
    assert [c.data["operation_mode"] for c in water] == ["off", "eco"]
