"""Options flow for Controllable integration."""

import logging
from typing import Any

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.helpers import selector
import voluptuous as vol

from .const import CONF_TARGET_DEVICE, CONF_TARGET_ENTITY
from .target import candidate_entities, resolve_target

_LOGGER = logging.getLogger(__name__)


def target_entity_selector(entity_ids: list[str]) -> selector.EntitySelector:
    """Return an entity selector limited to the given entities."""
    return selector.EntitySelector(
        selector.EntitySelectorConfig(include_entities=entity_ids)
    )


class ControllableOptionsFlow(config_entries.OptionsFlow):
    """Let the user choose which entity on the device is controlled."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize options flow."""
        self._entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        errors: dict[str, str] = {}
        device_id = self._entry.data.get(CONF_TARGET_DEVICE, "")
        candidates = [
            entry.entity_id for entry in candidate_entities(self.hass, device_id)
        ]

        if user_input is not None:
            if user_input[CONF_TARGET_ENTITY] not in candidates:
                errors[CONF_TARGET_ENTITY] = "invalid_target"
            else:
                return self.async_create_entry(title="", data=user_input)

        current = resolve_target(self.hass, self._entry)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_TARGET_ENTITY,
                        default=current if current in candidates else vol.UNDEFINED,
                    ): target_entity_selector(candidates),
                }
            ),
            errors=errors,
        )
