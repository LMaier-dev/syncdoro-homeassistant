from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import SyncdoroConfigEntry
from .entity import SyncdoroEntity

# select option -> server action
ACTIONS = {"work": "work", "break": "break", "idle": "stop"}


async def async_setup_entry(hass: HomeAssistant, entry: SyncdoroConfigEntry, add: AddConfigEntryEntitiesCallback) -> None:
    add([TimerSelect(entry.runtime_data)])


class TimerSelect(SyncdoroEntity, SelectEntity):
    _attr_options = list(ACTIONS)

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "timer")

    @property
    def current_option(self) -> str:
        return self.coordinator.data["mode"]

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_action(ACTIONS[option])
