"""Test the Controllable switch against real registries and config entries."""

from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import InvalidData
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)

from custom_components.controllable.const import DOMAIN

LIGHT = "light.strip"
AUTO_UPDATE = "switch.strip_auto_update"


def make_strip(hass: HomeAssistant) -> str:
    """Create a TP-Link-like light strip device and return its device id.

    The config-category auto-update switch is registered before the light,
    which is the registry order that made the old pick land on it (#2).
    """
    source = MockConfigEntry(domain="tplink")
    source.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=source.entry_id, identifiers={("tplink", "strip")}
    )
    entity_reg = er.async_get(hass)
    entity_reg.async_get_or_create(
        "switch",
        "tplink",
        "strip_auto_update",
        suggested_object_id="strip_auto_update",
        device_id=device.id,
        config_entry=source,
        entity_category=EntityCategory.CONFIG,
    )
    entity_reg.async_get_or_create(
        "light",
        "tplink",
        "strip_light",
        suggested_object_id="strip",
        device_id=device.id,
        config_entry=source,
    )
    return device.id


async def setup_controllable(
    hass: HomeAssistant, device_id: str, **extra_data
) -> tuple[MockConfigEntry, str]:
    """Set up a controllable entry and return it with its entity id."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Strip Control",
        data={"name": "Strip Control", "target_device": device_id, **extra_data},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    entity_id = er.async_get(hass).async_get_entity_id(
        "switch", DOMAIN, f"{entry.entry_id}_Strip Control"
    )
    assert entity_id
    return entry, entity_id


async def test_default_target_skips_config_entities(hass: HomeAssistant):
    """Without an explicit target, the device's primary entity is controlled."""
    device_id = make_strip(hass)
    hass.states.async_set(LIGHT, "on")
    hass.states.async_set(AUTO_UPDATE, "on")

    _, entity_id = await setup_controllable(hass, device_id)

    state = hass.states.get(entity_id)
    assert state.attributes["target_entity"] == LIGHT
    assert state.state == "on"
    assert state.attributes["is_synced"] is True


async def test_switch_is_grouped_with_target_device(hass: HomeAssistant):
    """The virtual switch lives on the target device."""
    device_id = make_strip(hass)
    _, entity_id = await setup_controllable(hass, device_id)
    assert er.async_get(hass).async_get(entity_id).device_id == device_id


async def test_explicit_target_in_data_is_used(hass: HomeAssistant):
    """A target chosen at setup wins over the default."""
    device_id = make_strip(hass)
    hass.states.async_set(AUTO_UPDATE, "off")

    _, entity_id = await setup_controllable(hass, device_id, target_entity=AUTO_UPDATE)

    assert hass.states.get(entity_id).attributes["target_entity"] == AUTO_UPDATE


async def test_options_change_retargets_and_reloads(hass: HomeAssistant):
    """Choosing a target in the options takes effect without a restart."""
    device_id = make_strip(hass)
    hass.states.async_set(LIGHT, "on")
    hass.states.async_set(AUTO_UPDATE, "off")
    entry, entity_id = await setup_controllable(hass, device_id)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] == "form"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"target_entity": AUTO_UPDATE}
    )
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()

    state = hass.states.get(entity_id)
    assert state.attributes["target_entity"] == AUTO_UPDATE
    assert state.state == "off"


async def test_options_reject_entity_from_another_device(hass: HomeAssistant):
    """The options flow only accepts entities on the target device."""
    device_id = make_strip(hass)
    hass.states.async_set("light.elsewhere", "on")
    entry, _ = await setup_controllable(hass, device_id)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"target_entity": LIGHT}
    )
    assert result["type"] == "create_entry"

    result = await hass.config_entries.options.async_init(entry.entry_id)
    # The selector rejects entities outside its include_entities list
    with pytest.raises(InvalidData):
        await hass.config_entries.options.async_configure(
            result["flow_id"], {"target_entity": "light.elsewhere"}
        )


async def test_external_change_updates_is_synced(hass: HomeAssistant):
    """is_synced follows changes made to the target outside the switch."""
    device_id = make_strip(hass)
    hass.states.async_set(LIGHT, "on")
    _, entity_id = await setup_controllable(hass, device_id)
    assert hass.states.get(entity_id).attributes["is_synced"] is True

    hass.states.async_set(LIGHT, "off")
    await hass.async_block_till_done()
    state = hass.states.get(entity_id)
    assert state.state == "on"  # the virtual switch keeps its own state
    assert state.attributes["is_synced"] is False

    hass.states.async_set(LIGHT, "on")
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).attributes["is_synced"] is True


async def test_unavailable_target_is_not_synced(hass: HomeAssistant):
    """An unavailable target never counts as in sync."""
    device_id = make_strip(hass)
    hass.states.async_set(LIGHT, "on")
    _, entity_id = await setup_controllable(hass, device_id)

    hass.states.async_set(LIGHT, "unavailable")
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).attributes["is_synced"] is False


async def test_target_loaded_after_switch(hass: HomeAssistant):
    """A target that reports late becomes the switch's starting state."""
    device_id = make_strip(hass)
    _, entity_id = await setup_controllable(hass, device_id)

    state = hass.states.get(entity_id)
    assert state.state == "unknown"
    assert state.attributes["is_synced"] is False

    hass.states.async_set(LIGHT, "off")
    await hass.async_block_till_done()
    state = hass.states.get(entity_id)
    assert state.state == "off"
    assert state.attributes["is_synced"] is True


async def test_turn_on_and_off_drive_target(hass: HomeAssistant):
    """Toggling the switch calls the target, and sync follows the result."""
    assert await async_setup_component(hass, "homeassistant", {})
    turn_on = async_mock_service(hass, "light", "turn_on")
    turn_off = async_mock_service(hass, "light", "turn_off")
    device_id = make_strip(hass)
    hass.states.async_set(LIGHT, "off")
    _, entity_id = await setup_controllable(hass, device_id)

    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": entity_id}, blocking=True
    )
    assert [c.data["entity_id"] for c in turn_on] == [[LIGHT]]
    # The mocked light did not actually turn on, so the switch is not in sync
    assert hass.states.get(entity_id).attributes["is_synced"] is False
    hass.states.async_set(LIGHT, "on")
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).attributes["is_synced"] is True

    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": entity_id}, blocking=True
    )
    assert [c.data["entity_id"] for c in turn_off] == [[LIGHT]]
    assert hass.states.get(entity_id).state == "off"


async def test_unload_stops_tracking(hass: HomeAssistant):
    """After unload, target changes no longer reach the removed entity."""
    device_id = make_strip(hass)
    hass.states.async_set(LIGHT, "on")
    entry, entity_id = await setup_controllable(hass, device_id)

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    hass.states.async_set(LIGHT, "off")
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == "unavailable"
