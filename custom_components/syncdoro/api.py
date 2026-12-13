"""Thin client for the Syncdoro server's status/action API."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from aiohttp import ClientError, ClientResponseError, ClientSession, WSMsgType


class AuthError(Exception):
    pass


class ConnectError(Exception):
    pass


class SyncdoroApi:
    def __init__(self, session: ClientSession, url: str, token: str) -> None:
        self._session = session
        self._base = url.rstrip("/")
        self._headers = {"Authorization": f"Bearer {token}"}

    async def _call(self, method: str, path: str) -> dict[str, Any]:
        try:
            async with self._session.request(
                method, f"{self._base}{path}", headers=self._headers, timeout=10
            ) as resp:
                if resp.status in (401, 403):
                    raise AuthError
                resp.raise_for_status()
                return await resp.json()
        except ClientResponseError as err:
            raise ConnectError(str(err)) from err
        except (ClientError, TimeoutError) as err:
            raise ConnectError(str(err)) from err

    async def status(self) -> dict[str, Any]:
        return await self._call("GET", "/api/status")

    async def action(self, name: str) -> dict[str, Any]:
        return await self._call("POST", f"/api/action/{name}")

    async def events(self) -> AsyncIterator[dict[str, Any]]:
        """Yield server push messages until the socket closes.

        `observer=1` keeps this socket out of the server's `onlineClients`, so
        `clientOnline` still means "a real device is connected".
        """
        url = self._base.replace("http", "ws", 1) + "/sync?observer=1"
        token = self._headers["Authorization"].removeprefix("Bearer ")
        try:
            async with self._session.ws_connect(
                url, protocols=(f"bearer.{token}", "syncdoro.v1"), heartbeat=30
            ) as ws:
                async for msg in ws:
                    if msg.type is WSMsgType.TEXT:
                        yield msg.json()
        except ClientResponseError as err:
            if err.status in (401, 403):
                raise AuthError from err
            raise ConnectError(str(err)) from err
        except (ClientError, TimeoutError) as err:
            raise ConnectError(str(err)) from err
