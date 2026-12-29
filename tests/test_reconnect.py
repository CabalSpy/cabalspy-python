"""The realtime client must survive a server restart. Runs against a local server."""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any, Callable

import pytest
from websockets.asyncio.server import serve

from cabalspy import CabalSpyRealtime


class Gateway:
    """A small stand-in for the stream server that records what each connection sends."""

    def __init__(self) -> None:
        self.connections: list[Any] = []
        self.received: list[list[dict[str, Any]]] = []
        self.port = 0
        self._server: Any = None

    async def _handle(self, ws: Any) -> None:
        log: list[dict[str, Any]] = []
        self.connections.append(ws)
        self.received.append(log)
        async for raw in ws:
            log.append(json.loads(raw))

    async def start(self) -> None:
        self._server = await serve(self._handle, "127.0.0.1", self.port)
        self.port = self._server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        self._server.close()
        await self._server.wait_closed()

    def ops(self, connection: int, op: str) -> list[dict[str, Any]]:
        return [m for m in self.received[connection] if m.get("op") == op]


async def until(check: Callable[[], Any], timeout: float = 5.0) -> None:
    end = time.monotonic() + timeout
    while not check():
        assert time.monotonic() < end, "timed out waiting for the expected state"
        await asyncio.sleep(0.01)


def run(scenario: Callable[[Gateway, CabalSpyRealtime], Any], **options: Any) -> None:
    async def main() -> None:
        gateway = Gateway()
        await gateway.start()
        rt = CabalSpyRealtime(
            f"ws://127.0.0.1:{gateway.port}", "k", reconnect_delay=0.05, **options
        )
        try:
            await scenario(gateway, rt)
        finally:
            await rt.close()
            await gateway.stop()

    asyncio.run(main())


@pytest.mark.parametrize("code", [1000, 1001, 1011, 1012])
def test_reconnects_and_resubscribes_after_a_server_close(code: int) -> None:
    async def scenario(gateway: Gateway, rt: CabalSpyRealtime) -> None:
        closes: list[Any] = []
        trades: list[Any] = []
        rt.on("close", closes.append)
        rt.on("position_update", trades.append)
        await rt.connect()
        await rt.subscribe(stream="tx", blockchain="solana", type="kol")
        await until(lambda: gateway.ops(0, "subscribe"))

        await gateway.connections[0].close(code)
        await until(lambda: len(gateway.connections) == 2 and gateway.ops(1, "subscribe"))

        assert gateway.ops(1, "subscribe") == gateway.ops(0, "subscribe")
        assert len(closes) == 1
        assert closes[0].rcvd.code == code
        await gateway.connections[1].send(json.dumps({"event": "position_update", "data": {}}))
        await until(lambda: trades)

    run(scenario)


def test_reconnects_after_a_full_restart_with_downtime() -> None:
    async def scenario(gateway: Gateway, rt: CabalSpyRealtime) -> None:
        errors: list[Any] = []
        rt.on("error", errors.append)
        await rt.connect()
        await rt.subscribe(stream="count", blockchain="bnb")
        await until(lambda: gateway.ops(0, "subscribe"))

        await gateway.stop()
        await until(lambda: errors, timeout=20)  # at least one attempt while the server is down
        await gateway.start()
        await until(lambda: len(gateway.connections) == 2 and gateway.ops(1, "subscribe"), 20)

    run(scenario, max_reconnect_delay=0.1)


def test_only_one_ping_task_after_reconnects() -> None:
    async def scenario(gateway: Gateway, rt: CabalSpyRealtime) -> None:
        await rt.connect()
        pingers = [rt._pinger]
        for n in range(3):
            await gateway.connections[n].close(1012)
            await until(lambda: rt._pinger not in (None, *pingers))
            pingers.append(rt._pinger)
        await asyncio.sleep(0.05)
        assert [p.done() for p in pingers if p] == [True, True, True, False]
        before = len(gateway.ops(3, "ping"))
        await asyncio.sleep(1.0)
        # One task at 0.2 s sends about 5 pings, four tasks would send about 20.
        assert 1 <= len(gateway.ops(3, "ping")) - before <= 6

    run(scenario, ping_interval=0.2)


def test_channel_subscriptions_survive_a_reconnect() -> None:
    async def scenario(gateway: Gateway, rt: CabalSpyRealtime) -> None:
        await rt.connect()
        await rt.subscribe_channel("tx.solana.kol.*")
        await rt.subscribe_channel("count.bnb.*")
        await rt.unsubscribe_channel("count.bnb.*")
        await until(lambda: gateway.ops(0, "unsubscribe"))
        await gateway.connections[0].close(1001)
        await until(lambda: len(gateway.connections) == 2 and gateway.ops(1, "subscribe"))
        await asyncio.sleep(0.05)
        assert gateway.ops(1, "subscribe") == [{"op": "subscribe", "channel": "tx.solana.kol.*"}]

    run(scenario)


def test_unsubscribe_forgets_the_matching_channel() -> None:
    async def scenario(gateway: Gateway, rt: CabalSpyRealtime) -> None:
        for channel in ("tx.solana.kol.*", "tx.solana.kol.MINT", "count.solana", "bundle.solana.M"):
            await rt.subscribe_channel(channel)
        await rt.unsubscribe(stream="tx", blockchain="solana", type="kol", token="*")
        await rt.unsubscribe(stream="count", blockchain="solana")
        await rt.unsubscribe(stream="bundle", token="M")
        assert rt._channels == ["tx.solana.kol.MINT"]

    run(scenario)


def test_no_reconnect_when_disabled_or_closed_by_the_user() -> None:
    async def disabled(gateway: Gateway, rt: CabalSpyRealtime) -> None:
        closes: list[Any] = []
        rt.on("close", closes.append)
        await rt.connect()
        await gateway.connections[0].close(1000)
        await until(lambda: closes)
        await asyncio.sleep(0.5)
        assert len(gateway.connections) == 1

    async def closed(gateway: Gateway, rt: CabalSpyRealtime) -> None:
        await rt.connect()
        await rt.close()
        await asyncio.sleep(0.5)
        assert len(gateway.connections) == 1

    run(disabled, reconnect=False)
    run(closed)
