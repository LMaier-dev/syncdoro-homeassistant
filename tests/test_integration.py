import asyncio
from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.syncdoro.api import AuthError, ConnectError
from custom_components.syncdoro.const import CONF_TOKEN, CONF_URL, DOMAIN

STATUS = {
    "mode": "work", "status": "work", "sessionActive": True, "clientOnline": True, "onlineClients": 1,
    "phaseElapsedSeconds": 90, "totalWorkSeconds": 600, "breakCreditSeconds": -30, "overdraft": True,
    "activeTask": "Write tests", "updatedAt": 1.0, "userId": "u1",
}
API = "custom_components.syncdoro.api.SyncdoroApi"


async def _no_events(self):
    """Idle push stream: yields nothing, ends immediately."""
    return
    yield


async def test_flow_strips_bearer_prefix(hass):
    with patch(f"{API}.status", AsyncMock(return_value=STATUS)), patch(
        "custom_components.syncdoro.async_setup_entry", return_value=True
    ):
        r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
        r = await hass.config_entries.flow.async_configure(
            r["flow_id"], {CONF_URL: "https://s.example/", CONF_TOKEN: "Bearer syncdoro_abc"}
        )
    assert r["type"] is FlowResultType.CREATE_ENTRY
    assert r["data"] == {CONF_URL: "https://s.example", CONF_TOKEN: "syncdoro_abc"}


async def test_flow_invalid_auth(hass):
    with patch(f"{API}.status", AsyncMock(side_effect=AuthError)):
        r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
        r = await hass.config_entries.flow.async_configure(r["flow_id"], {CONF_URL: "https://s.example", CONF_TOKEN: "x"})
    assert r["errors"] == {"base": "invalid_auth"}


async def test_flow_unique_id_is_user_id(hass):
    MockConfigEntry(domain=DOMAIN, unique_id="u1", data={CONF_URL: "https://old", CONF_TOKEN: "t"}).add_to_hass(hass)
    with patch(f"{API}.status", AsyncMock(return_value=STATUS)):
        r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
        r = await hass.config_entries.flow.async_configure(r["flow_id"], {CONF_URL: "https://new", CONF_TOKEN: "t"})
    assert r["type"] is FlowResultType.ABORT and r["reason"] == "already_configured"


async def test_entities_and_actions(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_URL: "https://s.example", CONF_TOKEN: "t"})
    entry.add_to_hass(hass)
    action = AsyncMock(return_value={**STATUS, "mode": "break", "status": "break"})
    with patch(f"{API}.status", AsyncMock(return_value=STATUS)), patch(f"{API}.action", action), patch(
        f"{API}.events", _no_events
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.LOADED
        assert hass.states.get("sensor.syncdoro_status").state == "work"
        assert hass.states.get("sensor.syncdoro_active_task").state == "Write tests"
        assert float(hass.states.get("sensor.syncdoro_break_credit").state) == -0.5  # minutes
        assert hass.states.get("binary_sensor.syncdoro_break_overdraft").state == "on"
        assert hass.states.get("select.syncdoro_timer").state == "work"

        await hass.services.async_call(
            "select", "select_option", {"entity_id": "select.syncdoro_timer", "option": "break"}, blocking=True
        )
        action.assert_awaited_with("break")
        assert hass.states.get("select.syncdoro_timer").state == "break"

        await hass.services.async_call("button", "press", {"entity_id": "button.syncdoro_reset_day"}, blocking=True)
        action.assert_awaited_with("reset")


async def test_auth_failure_starts_reauth(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_URL: "https://s.example", CONF_TOKEN: "t"})
    entry.add_to_hass(hass)
    with patch(f"{API}.status", AsyncMock(side_effect=AuthError)), patch(f"{API}.events", _no_events):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert any(f["context"]["source"] == "reauth" for f in hass.config_entries.flow.async_progress())


async def test_push_message_triggers_refresh(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_URL: "https://s.example", CONF_TOKEN: "t"})
    entry.add_to_hass(hass)
    gate = asyncio.Event()

    async def events(self):
        await gate.wait()
        yield {"type": "state"}
        await asyncio.sleep(3600)

    status = AsyncMock(return_value=STATUS)
    with patch(f"{API}.status", status), patch(f"{API}.events", events):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert hass.states.get("sensor.syncdoro_status").state == "work"
        status.return_value = {**STATUS, "mode": "idle", "status": "paused"}
        gate.set()
        for _ in range(20):
            await asyncio.sleep(0)
            await hass.async_block_till_done(wait_background_tasks=False)
            if hass.states.get("sensor.syncdoro_status").state == "paused":
                break
        assert hass.states.get("sensor.syncdoro_status").state == "paused"
        await hass.config_entries.async_unload(entry.entry_id)


async def test_push_auth_error_starts_reauth(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_URL: "https://s.example", CONF_TOKEN: "t"})
    entry.add_to_hass(hass)

    async def events(self):
        raise AuthError
        yield

    with patch(f"{API}.status", AsyncMock(return_value=STATUS)), patch(f"{API}.events", events):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    assert any(f["context"]["source"] == "reauth" for f in hass.config_entries.flow.async_progress())


async def test_push_reconnects_after_drop(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_URL: "https://s.example", CONF_TOKEN: "t"})
    entry.add_to_hass(hass)
    calls = 0

    async def events(self):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise ConnectError("down")
        await asyncio.Event().wait()  # not sleep(): that is patched below, and asyncio.sleep is global
        yield

    with patch(f"{API}.status", AsyncMock(return_value=STATUS)), patch(f"{API}.events", events), patch(
        "custom_components.syncdoro.coordinator.asyncio.sleep", AsyncMock(return_value=None)
    ):
        await hass.config_entries.async_setup(entry.entry_id)
        for _ in range(20):
            await asyncio.sleep(0)
            if calls >= 2:
                break
        assert calls >= 2
        await hass.config_entries.async_unload(entry.entry_id)
