from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import SyncdoroConfigEntry
from .entity import SyncdoroEntity

BUTTONS = ("toggle", "reset")


async def async_setup_entry(hass: HomeAssistant, entry: SyncdoroConfigEntry, add: AddConfigEntryEntitiesCallback) -> None:
    add(ActionButton(entry.runtime_data, k) for k in BUTTONS)


class ActionButton(SyncdoroEntity, ButtonEntity):
    def __init__(self, coordinator, action: str) -> None:
        super().__init__(coordinator, action)
        self._action = action

    async def async_press(self) -> None:
        await self.coordinator.async_action(self._action)
