"""Config flow for Controllable integration.

Handles the setup flow for creating controllable switches that control
entities on selected devices.
"""

import logging
from typing import Any

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntry, ConfigFlowResult
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, selector
import voluptuous as vol

from .const import CONF_NAME, CONF_TARGET_DEVICE, CONF_TARGET_ENTITY, DOMAIN
from .options_flow import ControllableOptionsFlow, target_entity_selector
from .target import candidate_entities, default_target

_LOGGER = logging.getLogger(__name__)


class ControllableConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Controllable.

    This flow allows users to select a device and create a controllable
    switch that controls the main controllable entity on that device.
    """

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the flow."""
        self._user_input: dict[str, Any] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> ControllableOptionsFlow:
        """Return the options flow, used to change the target entity."""
        return ControllableOptionsFlow(config_entry)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step.

        Prompts the user to enter a name and select a target device.

        Args:
            user_input: The user input from the form.

        Returns:
            The next flow step result.
        """
        errors: dict[str, str] = {}

        if user_input is not None:
            # Validate target device
            target_device = user_input[CONF_TARGET_DEVICE]
            if not self._is_valid_device(self.hass, target_device):
                errors[CONF_TARGET_DEVICE] = "invalid_device"
            else:
                self._user_input = dict(user_input)
                candidates = candidate_entities(self.hass, target_device)
                if len(candidates) > 1:
                    return await self.async_step_entity()
                return self._create_entry(candidates[0].entity_id)

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_NAME): str,
                    vol.Required(CONF_TARGET_DEVICE): selector.DeviceSelector(),
                }
            ),
            errors=errors,
        )

    async def async_step_entity(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose which entity on the device to control.

        Only shown when the device has more than one controllable entity.
        """
        errors: dict[str, str] = {}
        device_id = self._user_input[CONF_TARGET_DEVICE]
        candidates = [
            entry.entity_id for entry in candidate_entities(self.hass, device_id)
        ]

        if user_input is not None:
            if user_input[CONF_TARGET_ENTITY] in candidates:
                return self._create_entry(user_input[CONF_TARGET_ENTITY])
            errors[CONF_TARGET_ENTITY] = "invalid_target"

        default = default_target(self.hass, device_id)
        return self.async_show_form(
            step_id="entity",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_TARGET_ENTITY,
                        default=default if default else vol.UNDEFINED,
                    ): target_entity_selector(candidates),
                }
            ),
            errors=errors,
        )

    def _create_entry(self, target_entity: str) -> ConfigFlowResult:
        """Create the entry with the chosen target entity."""
        return self.async_create_entry(
            title=self._user_input[CONF_NAME],
            data={**self._user_input, CONF_TARGET_ENTITY: target_entity},
        )

    def _is_valid_device(self, hass: HomeAssistant, device_id: str) -> bool:
        """Check if the device exists and has controllable entities.

        A device is valid if it exists and has at least one entity
        in the switch, light, or fan domains.

        Args:
            hass: The Home Assistant instance.
            device_id: The device ID to validate.

        Returns:
            True if the device is valid.
        """
        device_reg = dr.async_get(hass)
        device = device_reg.async_get(device_id)
        if not device:
            return False

        return bool(candidate_entities(hass, device_id))
