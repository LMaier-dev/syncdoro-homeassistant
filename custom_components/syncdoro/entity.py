from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import SyncdoroCoordinator


class SyncdoroEntity(CoordinatorEntity[SyncdoroCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: SyncdoroCoordinator, key: str) -> None:
        super().__init__(coordinator)
        self._attr_translation_key = key
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.config_entry.entry_id)},
            name="Syncdoro",
            manufacturer="Syncdoro",
            entry_type=DeviceEntryType.SERVICE,
        )
