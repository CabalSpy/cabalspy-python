"""0.9.0: the Sniper API, its stream and its webhooks. Offline."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import time
from typing import Any, Callable

import httpx
import pytest

import cabalspy
from cabalspy import (
    AsyncCabalSpy,
    BadRequestError,
    CabalSpy,
    CabalSpyRealtime,
    verify_webhook_signature,
)

Call = Callable[[Any], Any]


@pytest.fixture(autouse=True)
def _no_env_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CABALSPY_API_KEY", raising=False)
    monkeypatch.delenv("CABALSPY_BASE_URL", raising=False)


def _transport(seen: list[httpx.Request], *replies: httpx.Response) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if replies:
            return replies[min(len(seen), len(replies)) - 1]
        return httpx.Response(200, json={"success": True, "data": {"ok": True}})

    return httpx.MockTransport(handler)


def _sync(call: Call, *replies: httpx.Response) -> tuple[Any, list[httpx.Request]]:
    seen: list[httpx.Request] = []
    client = CabalSpy("k", http_client=httpx.Client(transport=_transport(seen, *replies)))
    return call(client), seen


def _async(call: Call, *replies: httpx.Response) -> tuple[Any, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    async def run() -> Any:
        http = httpx.AsyncClient(transport=_transport(seen, *replies))
        async with AsyncCabalSpy("k", http_client=http) as client:
            return await call(client)

    return asyncio.run(run()), seen


both = pytest.mark.parametrize("send", [_sync, _async], ids=["sync", "async"])

GET_CASES: list[tuple[Call, str, dict[str, str]]] = [
    (
        lambda c: c.snipers.leaderboard(
            blockchain="solana", period="7d", sort="roi", min_snipes=20, min_win_rate=50,
            min_pnl_usd=100, min_volume_usd=1000, max_median_hold_seconds=60,
            launchpad="pumpfun", exclude_kol=True, limit=10, cursor="c",
        ),
        "/v1/snipers/leaderboard",
        {"blockchain": "solana", "period": "7d", "sort": "roi", "min_snipes": "20",
         "min_win_rate": "50", "min_pnl_usd": "100", "min_volume_usd": "1000",
         "max_median_hold_seconds": "60", "launchpad": "pumpfun", "exclude_kol": "true",
         "limit": "10", "cursor": "c"},
    ),
    (
        lambda c: c.snipers.profile(blockchain="bnb", address="W", period="all"),
        "/v1/snipers/profile", {"blockchain": "bnb", "address": "W", "period": "all"},
    ),
    (
        lambda c: c.snipers.snipes(
            blockchain="solana", address="W", period="30d", status="sold_all", class_="block_0",
            launchpad="pumpfun", deployer="D", min_invested_usd=5, sort="pnl", include="trades",
            limit=5,
        ),
        "/v1/snipers/snipes",
        {"blockchain": "solana", "address": "W", "period": "30d", "status": "sold_all",
         "class": "block_0", "launchpad": "pumpfun", "deployer": "D", "min_invested_usd": "5",
         "sort": "pnl", "include": "trades", "limit": "5"},
    ),
    (
        lambda c: c.snipers.activity(
            blockchain="rh", address="W", mint="M", deployer="D", type="sniper_exit",
            min_value_usd=100, since="2026-12-31", until=1798700000000, confirmed_only=True,
        ),
        "/v1/snipers/activity",
        {"blockchain": "rh", "address": "W", "mint": "M", "deployer": "D", "type": "sniper_exit",
         "min_value_usd": "100", "since": "2026-12-31", "until": "1798700000000",
         "confirmed_only": "true"},
    ),
    (
        lambda c: c.snipers.calendar(blockchain="eth", address="W", from_="2026-12-29", to="2026-12-31"),
        "/v1/snipers/calendar",
        {"blockchain": "eth", "address": "W", "from": "2026-12-29", "to": "2026-12-31"},
    ),
    (
        lambda c: c.snipers.linked(blockchain="base", address="W", limit=5),
        "/v1/snipers/linked", {"blockchain": "base", "address": "W", "limit": "5"},
    ),
    (
        lambda c: c.snipers.stats(blockchain="solana", period="1d"),
        "/v1/snipers/stats", {"blockchain": "solana", "period": "1d"},
    ),
    (
        lambda c: c.tokens.snipers(
            blockchain="solana", mint="M", status="holding", class_="under_1s", sort="hold",
            confirmed_only=False, include="trades", limit=100,
        ),
        "/v1/tokens/snipers",
        {"blockchain": "solana", "mint": "M", "status": "holding", "class": "under_1s",
         "sort": "hold", "confirmed_only": "false", "include": "trades", "limit": "100"},
    ),
    (
        lambda c: c.tokens.first_buyers(
            blockchain="solana", mint="M", role="same_block_group", status="sold_partial"
        ),
        "/v1/tokens/first-buyers",
        {"blockchain": "solana", "mint": "M", "role": "same_block_group", "status": "sold_partial"},
    ),
    (
        lambda c: c.tokens.sniper_chart(blockchain="solana", mint="M", interval="1m"),
        "/v1/tokens/snipers/chart", {"blockchain": "solana", "mint": "M", "interval": "1m"},
    ),
    (
        lambda c: c.deployers.snipers(blockchain="solana", address="D", limit=5, cursor="c"),
        "/v1/deployers/snipers",
        {"blockchain": "solana", "address": "D", "limit": "5", "cursor": "c"},
    ),
]


@both
@pytest.mark.parametrize(("call", "path", "params"), GET_CASES)
def test_get_routes(send: Any, call: Call, path: str, params: dict[str, str]) -> None:
    data, seen = send(call)
    assert data == {"ok": True}
    assert (seen[0].method, seen[0].url.path) == ("GET", path)
    assert dict(seen[0].url.params) == params


WRITE_CASES: list[tuple[Call, str, str, Any]] = [
    (
        lambda c: c.tokens.snipers_batch(blockchain="solana", mints=("M1", "M2")),
        "POST", "/v1/tokens/snipers/batch", {"blockchain": "solana", "mints": ["M1", "M2"]},
    ),
    (
        lambda c: c.wallets.classify(blockchain="bnb", addresses=["W"]),
        "POST", "/v1/wallets/classify", {"blockchain": "bnb", "addresses": ["W"]},
    ),
    (
        lambda c: c.webhooks.create(
            type="sniper", url="https://x.io/h", address="W", events=["sniper_exit"], chains="solana"
        ),
        "POST", "/v1/webhooks",
        {"type": "sniper", "url": "https://x.io/h", "address": "W", "events": ["sniper_exit"],
         "chains": ["solana"]},
    ),
    (
        lambda c: c.webhooks.update("wh_1", address="W2", events=["snipe"]),
        "PATCH", "/v1/webhooks/wh_1", {"address": "W2", "events": ["snipe"]},
    ),
]


@both
@pytest.mark.parametrize(("call", "method", "path", "body"), WRITE_CASES)
def test_write_routes(send: Any, call: Call, method: str, path: str, body: Any) -> None:
    _, seen = send(call)
    assert (seen[0].method, seen[0].url.path) == (method, path)
    assert json.loads(seen[0].content) == body


BAD_CALLS: list[tuple[Call, str]] = [
    (lambda c: c.snipers.leaderboard(blockchain="elysium"), "blockchain"),
    (lambda c: c.snipers.leaderboard(blockchain="solana", period="24h"), "period"),
    (lambda c: c.snipers.leaderboard(blockchain="solana", sort="pnl"), "sort"),
    (lambda c: c.snipers.snipes(blockchain="solana", address="W", status="sold"), "status"),
    (lambda c: c.snipers.snipes(blockchain="solana", address="W", class_="block_1"), "class"),
    (lambda c: c.snipers.activity(blockchain="solana", type="exit"), "type"),
    (lambda c: c.tokens.snipers(blockchain="solana", mint="M", include="all"), "include"),
    (lambda c: c.tokens.first_buyers(blockchain="solana", mint="M", role="insider"), "role"),
    (lambda c: c.tokens.sniper_chart(blockchain="solana", mint="M", interval="2m"), "interval"),
    (lambda c: c.tokens.snipers_batch(blockchain="solana", mints=[]), "mints"),
    (lambda c: c.tokens.snipers_batch(blockchain="solana", mints=["M"] * 51), "mints"),
    (lambda c: c.wallets.classify(blockchain="solana", addresses=["W"] * 101), "addresses"),
    (lambda c: c.webhooks.create(type="kol", url="https://x.io"), "type"),
    (lambda c: c.webhooks.create(type="sniper", url="https://x.io"), "address"),
    (lambda c: c.webhooks.create(type="sniper", url="https://x.io", address="W", events=["rug"]), "events"),
    (lambda c: c.webhooks.create(type="sniper", url="https://x.io", address="W", min_tier="good"), "min_tier"),
    (lambda c: c.webhooks.create(url="https://x.io", address="W"), "address"),
    (lambda c: c.webhooks.create(url="https://x.io", events=["snipe"]), "events"),
]


@pytest.mark.parametrize(("call", "parameter"), BAD_CALLS)
def test_bad_values_never_reach_the_server(call: Call, parameter: str) -> None:
    seen: list[httpx.Request] = []
    client = CabalSpy("k", http_client=httpx.Client(transport=_transport(seen)))
    with pytest.raises(BadRequestError) as err:
        call(client)
    assert err.value.parameter == parameter
    assert seen == []


@pytest.mark.parametrize(
    ("call", "key"),
    [
        (lambda c: c.snipers.iter_leaderboard(blockchain="solana"), "leaderboard"),
        (lambda c: c.snipers.iter_snipes(blockchain="solana", address="W"), "snipes"),
        (lambda c: c.snipers.iter_activity(blockchain="solana"), "events"),
    ],
)
def test_iterators_walk_every_page(call: Call, key: str) -> None:
    def page(items: list[int], cursor: str | None) -> httpx.Response:
        return httpx.Response(200, json={
            "success": True, "data": {key: items},
            "pagination": {"has_more": cursor is not None, "next_cursor": cursor},
        })

    items, seen = _sync(lambda c: list(call(c)), page([1, 2], "c2"), page([3], None))
    assert items == [1, 2, 3]
    assert seen[1].url.params["cursor"] == "c2"


# ── stream ───────────────────────────────────────────────────────────────────


def _rt() -> tuple[CabalSpyRealtime, list[dict[str, Any]]]:
    rt = CabalSpyRealtime("wss://x", "k")
    sent: list[dict[str, Any]] = []

    async def capture(payload: dict[str, Any]) -> None:
        sent.append(payload)

    rt._send = capture  # type: ignore[method-assign]
    return rt, sent


def test_sniper_stream_options_are_sent() -> None:
    rt, sent = _rt()

    async def run() -> None:
        await rt.subscribe(stream="sniper", blockchain="solana", events=("sniper_exit",),
                           wallets=("W",), confirmed_only=True, min_value_usd=100,
                           max_entry_seconds=1, min_win_rate=60)
        await rt.subscribe(stream="sniper", mints=["M"], deployers=["D"])
        await rt.unsubscribe(stream="sniper")

    asyncio.run(run())
    assert sent[0] == {
        "op": "subscribe", "stream": "sniper", "blockchain": "solana", "events": ["sniper_exit"],
        "wallets": ["W"], "confirmed_only": True, "min_value_usd": 100, "max_entry_seconds": 1, "min_win_rate": 60,
    }
    assert sent[1] == {
        "op": "subscribe", "stream": "sniper", "blockchain": "*", "mints": ["M"], "deployers": ["D"],
    }
    assert sent[2] == {"op": "unsubscribe", "stream": "sniper", "blockchain": "*"}


@pytest.mark.parametrize(
    "bad",
    [
        {"blockchain": "elysium"},
        {"events": ["migration"]},
        {"events": "snipe"},
        {"wallets": "W"},
        {"wallets": []},
        {"mints": ["M"] * 501},
        {"min_win_rate": 101},
        {"max_entry_seconds": -1},
    ],
)
def test_bad_stream_options_are_rejected(bad: dict[str, Any]) -> None:
    rt, sent = _rt()
    with pytest.raises(BadRequestError):
        asyncio.run(rt.subscribe(stream="sniper", **bad))
    assert sent == []


def test_events_reach_their_own_handler_and_the_sniper_handler() -> None:
    rt, _ = _rt()
    got: list[str] = []
    for name in ("sniper_exit", "sniper", "deployer"):
        rt.on(name, lambda m, name=name: got.append(name))  # type: ignore[misc]
    asyncio.run(rt._dispatch({"channel": "sniper.solana", "event": "sniper_exit", "data": {}}))
    assert got == ["sniper_exit", "sniper"]


def test_sniper_webhook_signature() -> None:
    body = json.dumps({"id": "evt_1", "event": "sniper_exit", "data": {"wallet": "W"}}).encode()
    ts = str(int(time.time()))
    digest = hmac.new(b"s", ts.encode() + b"." + body, hashlib.sha256).hexdigest()
    headers = {"X-CabalSpy-Timestamp": ts, "X-CabalSpy-Signature": "sha256=" + digest}
    assert verify_webhook_signature(body, headers, "s")["event"] == "sniper_exit"


def test_every_public_name_exists() -> None:
    assert len(cabalspy.__all__) == len(set(cabalspy.__all__))
    assert [name for name in cabalspy.__all__ if not hasattr(cabalspy, name)] == []
