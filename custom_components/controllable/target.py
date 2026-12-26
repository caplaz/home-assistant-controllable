"""Target entity resolution for the Controllable integration.

A controllable entry always records the device it belongs to and may record
an explicit target entity (set during setup or later in the options). When
no explicit target is stored, a sensible default is picked from the device.
"""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import CONF_TARGET_DEVICE, CONF_TARGET_ENTITY, CONTROLLABLE_DOMAINS, DOMAIN


def candidate_entities(hass: HomeAssistant, device_id: str) -> list[er.RegistryEntry]:
    """Return the enabled entities on a device that a controllable can drive.

    Entities created by this integration are excluded, so a controllable never
    picks itself (or another controllable on the same device) as its target.
    """
    entity_reg = er.async_get(hass)
    return [
        entry
        for entry in entity_reg.entities.get_entries_for_device_id(device_id)
        if entry.domain in CONTROLLABLE_DOMAINS and entry.platform != DOMAIN
    ]


def default_target(hass: HomeAssistant, device_id: str) -> str | None:
    """Pick the most likely main entity on a device.

    Entities without an entity category (the device's primary controls) win
    over config/diagnostic ones such as firmware auto-update or LED switches.
    """
    candidates = candidate_entities(hass, device_id)
    if not candidates:
        return None
    primary = [entry for entry in candidates if entry.entity_category is None]
    return (primary or candidates)[0].entity_id


def resolve_target(hass: HomeAssistant, entry: ConfigEntry) -> str | None:
    """Return the entity a config entry controls.

    Order: the target chosen in the options, then the one chosen at setup,
    then a default picked from the device.
    """
    explicit = entry.options.get(CONF_TARGET_ENTITY) or entry.data.get(
        CONF_TARGET_ENTITY
    )
    if explicit:
        return str(explicit)
    device_id = entry.data.get(CONF_TARGET_DEVICE)
    if not device_id:
        return None
    return default_target(hass, device_id)
