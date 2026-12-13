from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType

from .api import AuthError, ConnectError, SyncdoroApi
from .const import CONF_TOKEN, CONF_URL, DOMAIN

TOKEN_FIELD = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


def _clean_token(token: str) -> str:
    # The app copies the token as "Bearer syncdoro_..."; accept both forms.
    return token.strip().removeprefix("Bearer ").strip()


class SyncdoroConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def _validate(self, url: str, token: str) -> tuple[str | None, str | None]:
        """Return (error, user_id)."""
        try:
            status = await SyncdoroApi(async_get_clientsession(self.hass), url, token).status()
        except AuthError:
            return "invalid_auth", None
        except ConnectError:
            return "cannot_connect", None
        return None, status["userId"]

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input:
            url = user_input[CONF_URL].strip().rstrip("/")
            token = _clean_token(user_input[CONF_TOKEN])
            error, user_id = await self._validate(url, token)
            if error:
                errors["base"] = error
            else:
                await self.async_set_unique_id(user_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="Syncdoro", data={CONF_URL: url, CONF_TOKEN: token})
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_URL): str, vol.Required(CONF_TOKEN): TOKEN_FIELD}),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input:
            token = _clean_token(user_input[CONF_TOKEN])
            error, user_id = await self._validate(entry.data[CONF_URL], token)
            if error:
                errors["base"] = error
            else:
                await self.async_set_unique_id(user_id)
                self._abort_if_unique_id_mismatch(reason="wrong_account")
                return self.async_update_reload_and_abort(entry, data_updates={CONF_TOKEN: token})
        return self.async_show_form(
            step_id="reauth_confirm", data_schema=vol.Schema({vol.Required(CONF_TOKEN): TOKEN_FIELD}), errors=errors
        )
