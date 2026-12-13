# Syncdoro for Home Assistant

Custom integration: reads and controls your Syncdoro timer. Needs a Syncdoro server and a Personal API Token.

## Install

Copy `custom_components/syncdoro` into your HA config dir's `custom_components/`, restart, then
Settings > Devices & services > Add integration > Syncdoro.

- **Server URL**: e.g. `https://syncdoro.lmaier.net`
- **API token**: Syncdoro app > Options > "Generate Home Assistant token" (pasted as `Bearer syncdoro_...` or bare). Re-generating it replaces only the Home Assistant token (web and extension tokens are unaffected); HA then asks you to re-authenticate.

## Entities

| Entity | Source |
|---|---|
| `sensor` Status (work/break/paused/idle), Active task | `status`, `activeTask` |
| `sensor` Phase elapsed, Break credit, Total work (durations) | `*Seconds` |
| `binary_sensor` Session active, Break overdraft, Device online | `sessionActive`, `overdraft`, `clientOnline` |
| `select` Timer (work/break/idle) | `POST /api/action/{work,break,stop}` |
| `button` Toggle work/break, Reset day | `POST /api/action/{toggle,reset}` |

Polls `/api/status` every 30 s and listens on the `/sync?observer=1` WebSocket for instant updates (the socket does not count as a device). Actions update state immediately.

## Test

```bash
uv venv --python 3.14 .venv && . .venv/bin/activate
uv pip install pytest-homeassistant-custom-component
python -m pytest
```
