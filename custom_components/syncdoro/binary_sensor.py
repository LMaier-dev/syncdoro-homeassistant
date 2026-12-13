from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import SyncdoroConfigEntry
from .entity import SyncdoroEntity

# key -> (status field, device class)
FLAGS = {
    "session_active": ("sessionActive", None),
    "overdraft": ("overdraft", BinarySensorDeviceClass.PROBLEM),
    "client_online": ("clientOnline", BinarySensorDeviceClass.CONNECTIVITY),
}


async def async_setup_entry(hass: HomeAssistant, entry: SyncdoroConfigEntry, add: AddConfigEntryEntitiesCallback) -> None:
    add(Flag(entry.runtime_data, k, *v) for k, v in FLAGS.items())


class Flag(SyncdoroEntity, BinarySensorEntity):
    def __init__(self, coordinator, key: str, field: str, device_class) -> None:
        super().__init__(coordinator, key)
        self._field = field
        self._attr_device_class = device_class

    @property
    def is_on(self) -> bool:
        return self.coordinator.data[self._field]
