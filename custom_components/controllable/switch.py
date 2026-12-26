"""Switch platform for Controllable integration.

Provides the ControllableSwitch entity that creates virtual switches
associated with devices, controlling their main controllable entities.
"""

import logging
from typing import Any

from homeassistant.components.switch import SwitchDeviceClass, SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event

from .const import ATTR_IS_SYNCED, ATTR_TARGET_ENTITY, CONF_NAME, CONF_TARGET_DEVICE
from .target import resolve_target

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Controllable switch.

    Creates a ControllableSwitch entity for the config entry.

    Args:
        hass: The Home Assistant instance.
        config_entry: The config entry for this controllable.
        async_add_entities: Callback to add entities.
    """
    data = config_entry.data
    entity = ControllableSwitch(
        hass,
        config_entry.entry_id,
        data[CONF_NAME],
        data[CONF_TARGET_DEVICE],
        resolve_target(hass, config_entry),
    )
    async_add_entities([entity])


class ControllableSwitch(SwitchEntity):
    """Representation of a Controllable switch.

    A virtual switch that controls a target entity on a device,
    with sync status tracking.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        name: str,
        target_device: str,
        target_entity: str | None,
    ) -> None:
        """Initialize the switch.

        Args:
            hass: The Home Assistant instance.
            entry_id: The config entry ID.
            name: The name of the controllable switch.
            target_device: The device ID the switch is grouped with.
            target_entity: The entity ID to control.
        """
        self.hass = hass
        self._entry_id = entry_id
        self._name = name
        self._target_device = target_device
        self._target_entity = target_entity
        self._is_synced = False
        self._is_on: bool | None = None  # Internal state, separate from target
        self._attr_unique_id = f"{entry_id}_{name}"
        self._attr_name = name
        self._attr_device_class = SwitchDeviceClass.SWITCH

        if target_entity:
            _LOGGER.info("Controllable %s will control %s", name, target_entity)
        else:
            _LOGGER.error("No controllable entity found on device %s", target_device)

        # Get device info to properly associate with existing device
        device_reg = dr.async_get(hass)
        device = device_reg.async_get(target_device)
        if device:
            # Use the device's identifiers to link this entity to the same device
            self._attr_device_info = {
                "identifiers": device.identifiers,
                "connections": device.connections,
            }
        else:
            _LOGGER.error("Device %s not found", target_device)

        # Initialize internal state to match target, if it already reports one
        self._adopt_target_state()
        self._compute_sync()

    async def async_added_to_hass(self) -> None:
        """Track the target entity so sync status follows external changes."""
        if not self._target_entity:
            return

        @callback
        def _target_changed(event: Event[EventStateChangedData]) -> None:
            self._adopt_target_state()
            self.async_update_sync_status()

        self.async_on_remove(
            async_track_state_change_event(
                self.hass, [self._target_entity], _target_changed
            )
        )
        # The target may have changed between construction and being added
        self._adopt_target_state()
        self._compute_sync()

    def _target_on(self) -> bool | None:
        """Return the target's on/off state, or None if it is not on or off."""
        if not self._target_entity:
            return None
        state = self.hass.states.get(self._target_entity)
        if state is None or state.state not in (STATE_ON, STATE_OFF):
            return None
        return state.state == STATE_ON

    def _adopt_target_state(self) -> None:
        """Take the target's state while this switch has none of its own yet.

        At startup the target may not be loaded yet; the first on/off it
        reports becomes the switch's starting state.
        """
        if self._is_on is None:
            self._is_on = self._target_on()

    def _compute_sync(self) -> None:
        """Set is_synced: true only when the target reports the switch's state."""
        target_on = self._target_on()
        self._is_synced = target_on is not None and self._is_on == target_on

    @property
    def is_on(self) -> bool | None:
        """Return true if the switch is on."""
        return self._is_on

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the switch on.

        Turns on the target entity and updates sync status.

        Args:
            **kwargs: Additional arguments (unused).
        """
        self._is_on = True
        await self.hass.services.async_call(
            "homeassistant",
            "turn_on",
            {"entity_id": self._target_entity},
            blocking=True,
        )
        self.async_update_sync_status()
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the switch off.

        Turns off the target entity and updates sync status.

        Args:
            **kwargs: Additional arguments (unused).
        """
        self._is_on = False
        await self.hass.services.async_call(
            "homeassistant",
            "turn_off",
            {"entity_id": self._target_entity},
            blocking=True,
        )
        self.async_update_sync_status()
        self.async_write_ha_state()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the state attributes.

        Returns:
            Dictionary with sync status and target entity.
        """
        return {
            ATTR_IS_SYNCED: self._is_synced,
            ATTR_TARGET_ENTITY: self._target_entity,
        }

    @callback
    def async_update_sync_status(self) -> None:
        """Recompute the sync status and write the state."""
        self._compute_sync()
        self.async_write_ha_state()
