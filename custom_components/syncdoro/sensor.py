from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import SyncdoroConfigEntry
from .entity import SyncdoroEntity

# key -> (status field, state class); durations are reported in seconds.
DURATIONS = {
    "phase_elapsed": ("phaseElapsedSeconds", SensorStateClass.MEASUREMENT),
    "break_credit": ("breakCreditSeconds", SensorStateClass.MEASUREMENT),
    "total_work": ("totalWorkSeconds", SensorStateClass.TOTAL),
}


async def async_setup_entry(hass: HomeAssistant, entry: SyncdoroConfigEntry, add: AddConfigEntryEntitiesCallback) -> None:
    c = entry.runtime_data
    add([StatusSensor(c), TaskSensor(c), *(DurationSensor(c, k, *v) for k, v in DURATIONS.items())])


class StatusSensor(SyncdoroEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["work", "break", "paused", "idle"]

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "status")

    @property
    def native_value(self) -> str:
        return self.coordinator.data["status"]


class TaskSensor(SyncdoroEntity, SensorEntity):
    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "active_task")

    @property
    def native_value(self) -> str | None:
        return self.coordinator.data.get("activeTask")


class DurationSensor(SyncdoroEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _attr_suggested_unit_of_measurement = UnitOfTime.MINUTES

    def __init__(self, coordinator, key: str, field: str, state_class: SensorStateClass) -> None:
        super().__init__(coordinator, key)
        self._field = field
        self._attr_state_class = state_class

    @property
    def native_value(self) -> int:
        return self.coordinator.data[self._field]
