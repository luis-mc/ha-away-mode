"""Setup screens, the switch and the switching, in a real Home Assistant."""

from datetime import datetime, timedelta

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    async_fire_time_changed,
    async_mock_service,
)

# Imported first, so the test Home Assistant finds this custom_components folder, not its own.
from custom_components.away_mode.const import DOMAIN


async def _setup(hass: HomeAssistant, freezer):
    await hass.config.async_set_time_zone("Europe/Lisbon")
    hass.config.latitude, hass.config.longitude = 41.5, -8.4
    freezer.move_to(datetime(2027, 1, 4, 12, 0, tzinfo=dt_util.get_default_time_zone()))
    hass.states.async_set("switch.lamp", "off", {"friendly_name": "Lamp"})
    hass.states.async_set("cover.blind", "closed", {"supported_features": 15})
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"lights": [], "switch_lights": ["switch.lamp"], "blinds": ["cover.blind"]},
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
    assert hass.states.get("switch.away_mode_away").state == "off"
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
    changed = dict(entry.options) | {"bed_week_from": "21:00:00", "bed_week_to": "21:00:00"}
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
    await hass.services.async_call("switch", "turn_on", {"entity_id": "switch.away_mode_away"}, blocking=True)
    await run_for(13)  # to 01:00: sunset, bedtime
    assert [c.data["entity_id"] for c in close] == ["cover.blind"]
    assert "switch.lamp" in [c.data["entity_id"] for c in on]
    assert "switch.lamp" in [c.data["entity_id"] for c in off]
