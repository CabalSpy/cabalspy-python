"""Swaps, transfers and the activity stream. Offline, httpx is mocked."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx
import pytest

from cabalspy import AsyncCabalSpy, BadRequestError, CabalSpy
from cabalspy._realtime import CabalSpyRealtime

MOVE = {"tx_signature": "s", "category": "swap", "subcategory": "token_token", "mint": "a", "from_mint": "b"}


def _handler(seen: list[httpx.Request]) -> Any:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        last = "cursor" in request.url.params
        body = {"success": True, "data": {"movements": [MOVE]}, "meta": {},
                "pagination": {"limit": 1, "total": None, "has_more": not last, "next_cursor": None if last else "c"}}
        return httpx.Response(200, content=json.dumps(body).encode())

    return handler


def test_movements_paths_and_category() -> None:
    seen: list[httpx.Request] = []
    c = CabalSpy("k", http_client=httpx.Client(transport=httpx.MockTransport(_handler(seen))))
    assert c.wallets.movements(blockchain="solana", address="w", category=["swap", "transfer"])["movements"] == [MOVE]
    c.tokens.movements(blockchain="bnb", mint="m", category="transfer", type="smart")
    c.transactions.movements(blockchain="base", type="kol", category="liquidity")
    c.transactions.movements(blockchain="base", type="kol", category="other", minutes=5)
    assert [r.url.path for r in seen] == [
        "/v1/wallets/history", "/v1/tokens/transactions", "/v1/transactions/latest", "/v1/transactions/timerange"]
    assert [r.url.params["category"] for r in seen] == ["swap,transfer", "transfer", "liquidity", "other"]
    assert seen[3].url.params["minutes"] == "5"


def test_iter_movements_follows_the_cursor() -> None:
    seen: list[httpx.Request] = []
    c = CabalSpy("k", http_client=httpx.Client(transport=httpx.MockTransport(_handler(seen))))
    assert len(list(c.wallets.iter_movements(blockchain="solana", address="w", category="swap"))) == 2
    assert seen[1].url.params["cursor"] == "c" and seen[1].url.params["category"] == "swap"


def test_async_movements() -> None:
    seen: list[httpx.Request] = []

    async def run() -> Any:
        c = AsyncCabalSpy("k", http_client=httpx.AsyncClient(transport=httpx.MockTransport(_handler(seen))))
        return await c.transactions.movements(blockchain="eth", type="smart", category="swap")

    assert asyncio.run(run())["movements"] == [MOVE]


@pytest.mark.parametrize("bad", [{"category": "trade"}, {"category": []}, {"category": "swap", "type": "whale"}])
def test_impossible_movements_never_leave(bad: dict[str, Any]) -> None:
    seen: list[httpx.Request] = []
    c = CabalSpy("k", http_client=httpx.Client(transport=httpx.MockTransport(_handler(seen))))
    with pytest.raises(BadRequestError):
        c.transactions.movements(**{"blockchain": "solana", "type": "kol", **bad})
    assert not seen


def test_activity_subscriptions_are_kept_apart() -> None:
    async def run() -> None:
        rt = CabalSpyRealtime("wss://x", "k")
        sent: list[dict[str, Any]] = []

        async def send(payload: dict[str, Any]) -> None:
            sent.append(payload)

        rt._send = send  # type: ignore[method-assign]
        base = {"stream": "activity", "blockchain": "solana", "type": "kol"}
        await rt.subscribe(**base, category="swap")
        await rt.subscribe(**base, category="transfer")
        assert len(rt._subs) == 2
        assert sent[0] == {"op": "subscribe", **base, "category": "swap"}
        await rt.unsubscribe(**base, category="swap")
        assert [s["category"] for s in rt._subs.values()] == ["transfer"]
        for bad in ({"type": "whale"}, {"category": "trade"}, {"blockchain": None}):
            with pytest.raises(BadRequestError):
                await rt.subscribe(**{**base, **bad})

    asyncio.run(run())
