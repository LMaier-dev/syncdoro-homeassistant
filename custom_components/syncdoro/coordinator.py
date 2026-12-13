from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import AuthError, ConnectError, SyncdoroApi
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

type SyncdoroConfigEntry = ConfigEntry[SyncdoroCoordinator]


class SyncdoroCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    config_entry: SyncdoroConfigEntry

    def __init__(self, hass: HomeAssistant, entry: SyncdoroConfigEntry, api: SyncdoroApi) -> None:
        # Polling is the safety net and keeps the running timers (elapsed/credit) fresh;
        # the WebSocket makes mode/task changes show up instantly.
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=timedelta(seconds=30))
        self.api = api

    def start_push(self) -> None:
        self.config_entry.async_create_background_task(self.hass, self._listen(), f"{DOMAIN}_push")

    async def _listen(self) -> None:
        delay = 5
        while True:
            try:
                async for msg in self.api.events():
                    delay = 5
                    if msg.get("type") in ("state", "todoUpsert"):
                        await self.async_request_refresh()
            except AuthError:
                self.config_entry.async_start_reauth(self.hass)
                return
            except ConnectError as err:
                _LOGGER.debug("push connection lost: %s", err)
            await asyncio.sleep(delay)
            delay = min(delay * 2, 300)

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self.api.status()
        except AuthError as err:
            raise ConfigEntryAuthFailed from err
        except ConnectError as err:
            raise UpdateFailed(str(err)) from err

    async def async_action(self, name: str) -> None:
        try:
            self.async_set_updated_data(await self.api.action(name))
        except AuthError as err:
            raise ConfigEntryAuthFailed from err
        except ConnectError as err:
            raise UpdateFailed(str(err)) from err
