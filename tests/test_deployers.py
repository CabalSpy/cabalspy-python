"""Deployers: the six deployer routes and the deployer stream. Offline, httpx is mocked."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx
import pytest

from cabalspy import (
    AsyncCabalSpy,
    BadRequestError,
    CabalSpy,
    CabalSpyRealtime,
    DeployerProfileResponse,
    is_deployer_event,
)

PROFILE_OK = {
    "success": True,
    "data": {
        "wallet": "W1",
        "quality": {"tier": "elite", "confidence": "high", "reasons": ["16 of 35 migrated"]},
        "bonding_stats": {"launchpad_launches": 35, "migrated_count": 16, "bond_rate_pct": 45.71},
        "funding": {"from": "F1", "source_name": "Hot Wallet", "amount": 0.66, "currency": "SOL"},
    },
    "meta": {"request_id": "r1"},
}

PAGE_1 = {
    "success": True,
    "data": {"wallet": "W1", "tokens": [{"mint": "m1", "bonding": {"status": "migrated"}}]},
    "pagination": {"limit": 1, "has_more": True, "next_cursor": "c2"},
    "meta": {"request_id": "r1"},
}

PAGE_2 = {
    "success": True,
    "data": {"wallet": "W1", "tokens": [{"mint": "m2", "bonding": {"status": "bonding"}}]},
    "pagination": {"limit": 1, "has_more": False, "next_cursor": None},
    "meta": {"request_id": "r2"},
}


def _handler(seen: list[httpx.Request], *bodies: dict[str, Any]) -> Any:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        body = bodies[min(len(seen), len(bodies)) - 1]
        return httpx.Response(200, content=json.dumps(body).encode())

    return handler


def _client(seen: list[httpx.Request], *bodies: dict[str, Any]) -> CabalSpy:
    transport = httpx.MockTransport(_handler(seen, *(bodies or (PROFILE_OK,))))
    return CabalSpy("k", http_client=httpx.Client(transport=transport))


@pytest.fixture(autouse=True)
def _no_env_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CABALSPY_API_KEY", raising=False)
    monkeypatch.delenv("CABALSPY_BASE_URL", raising=False)


def test_profile() -> None:
    seen: list[httpx.Request] = []
    profile: DeployerProfileResponse = _client(seen).deployers.profile(
        blockchain="solana", address="W1"
    )
    assert profile["quality"]["tier"] == "elite"
    assert profile["funding"] is not None and profile["funding"]["from"] == "F1"
    assert seen[0].url.path == "/v1/deployers/profile"
    assert dict(seen[0].url.params) == {"blockchain": "solana", "address": "W1"}
    assert seen[0].headers["Authorization"] == "Bearer k"


def test_tokens_passes_status_limit_and_cursor() -> None:
    seen: list[httpx.Request] = []
    _client(seen, PAGE_1).deployers.tokens(
        blockchain="bnb", address="0xabc", status="migrated", limit=10, cursor="c1"
    )
    q: Any = seen[0].url.params
    assert seen[0].url.path == "/v1/deployers/tokens"
    assert (q["blockchain"], q["address"], q["status"], q["limit"], q["cursor"]) == (
        "bnb", "0xabc", "migrated", "10", "c1",
    )


def test_tokens_omits_unset_params() -> None:
    seen: list[httpx.Request] = []
    _client(seen, PAGE_1).deployers.tokens(blockchain="solana", address="W1")
    assert set(seen[0].url.params) == {"blockchain", "address"}


def test_tokens_rejects_unknown_status_before_request() -> None:
    seen: list[httpx.Request] = []
    with pytest.raises(BadRequestError) as err:
        _client(seen).deployers.tokens(
            blockchain="solana", address="W1", status="rugged"  # type: ignore[arg-type]
        )
    assert err.value.parameter == "status"
    assert seen == []


def test_activity_joins_types() -> None:
    seen: list[httpx.Request] = []
    _client(seen).deployers.activity(
        blockchain="solana", address="W1", types=["dev_sell", "dev_transfer_out"], mint="m1",
        limit=200,
    )
    q: Any = seen[0].url.params
    assert seen[0].url.path == "/v1/deployers/activity"
    assert q["types"] == "dev_sell,dev_transfer_out"
    assert q["mint"] == "m1"
    assert q["limit"] == "200"
    with pytest.raises(BadRequestError) as err:
        _client([]).deployers.activity(blockchain="solana", address="W1", types="dev_sell,rug")  # type: ignore[arg-type]
    assert err.value.parameter == "types"


def test_token_deployer() -> None:
    seen: list[httpx.Request] = []
    _client(seen).tokens.deployer(blockchain="base", mint="0xmint")
    assert seen[0].url.path == "/v1/tokens/deployer"
    assert dict(seen[0].url.params) == {"blockchain": "base", "mint": "0xmint"}


def test_leaderboard() -> None:
    seen: list[httpx.Request] = []
    _client(seen).deployers.leaderboard(
        blockchain="solana", sort="bond_rate", period="7d", tier=["elite", "good"], limit=25
    )
    q: Any = seen[0].url.params
    assert seen[0].url.path == "/v1/deployers/leaderboard"
    assert (q["sort"], q["period"], q["tier"], q["limit"]) == ("bond_rate", "7d", "elite,good", "25")
    with pytest.raises(BadRequestError):
        _client([]).deployers.leaderboard(blockchain="solana", period="1y")  # type: ignore[arg-type]
    with pytest.raises(BadRequestError):
        _client([]).deployers.leaderboard(blockchain="solana", sort="pnl")  # type: ignore[arg-type]
    with pytest.raises(BadRequestError):
        _client([]).deployers.leaderboard(blockchain="solana", tier="legend")  # type: ignore[arg-type]


def test_feed_sends_include_instant_as_bool_string() -> None:
    seen: list[httpx.Request] = []
    _client(seen).deployers.feed(
        blockchain="eth", event="migration", min_tier="good", include_instant=True, cursor="c1"
    )
    q: Any = seen[0].url.params
    assert seen[0].url.path == "/v1/deployers/feed"
    assert (q["event"], q["min_tier"], q["include_instant"], q["cursor"]) == (
        "migration", "good", "true", "c1",
    )
    with pytest.raises(BadRequestError):
        _client([]).deployers.feed(blockchain="eth", min_tier="unrated")  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "call",
    [
        lambda c: c.deployers.profile(blockchain="elysium", address="W1"),
        lambda c: c.deployers.tokens(blockchain="elysium", address="W1"),
        lambda c: c.deployers.activity(blockchain="elysium", address="W1"),
        lambda c: c.deployers.leaderboard(blockchain="elysium"),
        lambda c: c.deployers.feed(blockchain="elysium"),
        lambda c: c.tokens.deployer(blockchain="elysium", mint="m"),
    ],
)
def test_unsupported_chain_rejected_before_request(call: Any) -> None:
    seen: list[httpx.Request] = []
    with pytest.raises(BadRequestError) as err:
        call(_client(seen))
    assert err.value.parameter == "blockchain"
    assert "elysium" not in (err.value.allowed or [])
    assert seen == []


def test_pages_walks_deployer_tokens() -> None:
    seen: list[httpx.Request] = []
    client = _client(seen, PAGE_1, PAGE_2)
    pages = list(client.pages("/deployers/tokens", {"blockchain": "solana", "address": "W1", "limit": 1}))
    assert [p.data["tokens"][0]["mint"] for p in pages] == ["m1", "m2"]
    assert "cursor" not in seen[0].url.params
    assert seen[1].url.params["cursor"] == "c2"


def test_async_client_has_the_same_methods() -> None:
    seen: list[httpx.Request] = []

    async def run() -> Any:
        transport = httpx.MockTransport(_handler(seen, PROFILE_OK))
        async with AsyncCabalSpy("k", http_client=httpx.AsyncClient(transport=transport)) as client:
            profile = await client.deployers.profile(blockchain="rh", address="0xabc")
            await client.deployers.feed(blockchain="rh", event="launch")
            await client.tokens.deployer(blockchain="rh", mint="0xmint")
            return profile

    profile = asyncio.run(run())
    assert profile["quality"]["tier"] == "elite"
    assert [r.url.path for r in seen] == [
        "/v1/deployers/profile", "/v1/deployers/feed", "/v1/tokens/deployer",
    ]


# ── stream ───────────────────────────────────────────────────────────────────


def _rt() -> tuple[CabalSpyRealtime, list[dict[str, Any]]]:
    rt = CabalSpyRealtime("wss://x", "k")
    sent: list[dict[str, Any]] = []

    async def capture(payload: dict[str, Any]) -> None:
        sent.append(payload)

    rt._send = capture  # type: ignore[method-assign]
    return rt, sent


def test_deployer_stream_subscribes_by_channel() -> None:
    rt, sent = _rt()
    asyncio.run(
        rt.subscribe(
            stream="deployer", blockchain="solana", events=("migration",), min_tier="good",
            deployers=["W1"], include_instant=False,
        )
    )
    assert sent[-1] == {
        "op": "subscribe",
        "channel": "deployer.solana",
        "events": ["migration"],
        "min_tier": "good",
        "deployers": ["W1"],
        "include_instant": False,
    }
    asyncio.run(rt.subscribe(stream="deployer"))
    assert sent[-1] == {"op": "subscribe", "channel": "deployer.*"}


def test_deployer_stream_resubscribe_replaces_and_unsubscribe_forgets() -> None:
    rt, sent = _rt()
    asyncio.run(rt.subscribe(stream="deployer", blockchain="bnb", min_tier="good"))
    asyncio.run(rt.subscribe(stream="deployer", blockchain="bnb", min_tier="elite"))
    assert len(rt._subs) == 1
    assert next(iter(rt._subs.values()))["min_tier"] == "elite"
    asyncio.run(rt.unsubscribe(stream="deployer", blockchain="bnb"))
    assert sent[-1] == {"op": "unsubscribe", "channel": "deployer.bnb"}
    assert rt._subs == {}


def test_deployer_stream_validates() -> None:
    rt, sent = _rt()
    for bad in (
        {"blockchain": "elysium"},
        {"events": ["rug"]},
        {"events": "migration"},
        {"min_tier": "unrated"},
        {"deployers": "W1"},
        {"deployers": [f"W{i}" for i in range(501)]},
    ):
        with pytest.raises(BadRequestError):
            asyncio.run(rt.subscribe(stream="deployer", **bad))
    assert sent == []


def test_deployer_events_are_also_emitted_as_deployer() -> None:
    rt = CabalSpyRealtime("wss://x", "k")
    got: dict[str, list[str]] = {"migration": [], "deployer": [], "call": []}
    def collect(name: str) -> Any:
        return lambda msg: got[name].append(msg["event"])

    for name in got:
        rt.on(name, collect(name))

    migration = {
        "success": True,
        "channel": "deployer.solana",
        "event": "migration",
        "data": {"blockchain": "solana", "token": {"mint": "m"}, "deployer": {"tier": "cold"}},
    }
    call = {"success": True, "channel": "call.solana", "event": "call", "data": {}}
    asyncio.run(rt._dispatch(migration))
    asyncio.run(rt._dispatch(call))
    assert got == {"migration": ["migration"], "deployer": ["migration"], "call": ["call"]}
    assert is_deployer_event(migration) and not is_deployer_event(call)


def test_list_subscriptions_replies_arrive_as_ack() -> None:
    rt, sent = _rt()
    acks: list[dict[str, Any]] = []
    rt.on("ack", acks.append)

    async def run() -> None:
        await rt.list_subscriptions()
        await rt.list_subscriptions("deployer")
        await rt._dispatch({"success": True, "type": "subscriptions", "subscriptions": ["tx.solana.kol"], "count": 1})
        await rt._dispatch({"success": True, "type": "deployer_subscriptions",
                            "subscriptions": [{"channel": "deployer.solana", "min_tier": "good"}]})

    asyncio.run(run())
    assert sent == [{"op": "subscriptions"}, {"op": "subscriptions", "stream": "deployer"}]
    assert [a["type"] for a in acks] == ["subscriptions", "deployer_subscriptions"]
