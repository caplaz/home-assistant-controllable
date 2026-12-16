"""Test the Controllable config flow."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.controllable.const import DOMAIN

from .test_switch import AUTO_UPDATE, LIGHT, make_strip


async def test_multi_entity_device_asks_for_entity(hass: HomeAssistant):
    """A device with several candidates gets an entity step, preset to the light."""
    device_id = make_strip(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Strip Control", "target_device": device_id}
    )
    assert result["type"] == "form"
    assert result["step_id"] == "entity"
    schema_default = next(iter(result["data_schema"].schema)).default()
    assert schema_default == LIGHT

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"target_entity": AUTO_UPDATE}
    )
    assert result["type"] == "create_entry"
    assert result["data"] == {
        "name": "Strip Control",
        "target_device": device_id,
        "target_entity": AUTO_UPDATE,
    }


async def test_single_entity_device_skips_entity_step(hass: HomeAssistant):
    """A device with one candidate is created directly with that target."""
    source = MockConfigEntry(domain="demo")
    source.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=source.entry_id, identifiers={("demo", "plug")}
    )
    er.async_get(hass).async_get_or_create(
        "switch",
        "demo",
        "plug",
        suggested_object_id="plug",
        device_id=device.id,
        config_entry=source,
    )

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Plug Control", "target_device": device.id}
    )
    assert result["type"] == "create_entry"
    assert result["data"]["target_entity"] == "switch.plug"


async def test_device_without_candidates_is_rejected(hass: HomeAssistant):
    """A device with no switch/light/fan entity shows invalid_device."""
    source = MockConfigEntry(domain="demo")
    source.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=source.entry_id, identifiers={("demo", "sensor")}
    )

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Nope", "target_device": device.id}
    )
    assert result["type"] == "form"
    assert result["errors"] == {"target_device": "invalid_device"}
