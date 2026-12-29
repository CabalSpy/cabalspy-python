"""0.8.0: the newer deployer routes, almost bonded tokens, webhooks, filters. Offline."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import time
from typing import Any, Callable

import httpx
import pytest

from cabalspy import (
    CHAINS,
    MARKETCAP_CHAINS_REST,
    AsyncCabalSpy,
    BadRequestError,
    CabalSpy,
    CabalSpyRealtime,
    ConflictError,
    ServerError,
    WebhookVerificationError,
    verify_webhook_signature,
)

Call = Callable[[Any], Any]


@pytest.fixture(autouse=True)
def _no_env_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CABALSPY_API_KEY", raising=False)
    monkeypatch.delenv("CABALSPY_BASE_URL", raising=False)
    monkeypatch.setattr("cabalspy._client._backoff", lambda *_: 0.0)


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
        lambda c: c.deployers.history(blockchain="solana", address="W", days=90),
        "/v1/deployers/history", {"blockchain": "solana", "address": "W", "days": "90"},
    ),
    (
        lambda c: c.deployers.history(blockchain="rh", address="W", date="2026-12-01"),
        "/v1/deployers/history", {"blockchain": "rh", "address": "W", "date": "2026-12-01"},
    ),
    (
        lambda c: c.deployers.linked(blockchain="bnb", address="W", limit=50),
        "/v1/deployers/linked", {"blockchain": "bnb", "address": "W", "limit": "50"},
    ),
    (
        lambda c: c.deployers.best_tokens(
            blockchain="solana", period="30d", tier=["elite", "rising"], sort="after_bond",
            include_rugged=True, limit=10,
        ),
        "/v1/deployers/best-tokens",
        {"blockchain": "solana", "period": "30d", "tier": "elite,rising", "sort": "after_bond",
         "include_rugged": "true", "limit": "10"},
    ),
    (
        lambda c: c.deployers.stats(blockchain="base", period="24h"),
        "/v1/deployers/stats", {"blockchain": "base", "period": "24h"},
    ),
    (
        lambda c: c.tokens.almost_bonded(
            blockchain="solana", min_progress=70, max_progress=95, min_tier="good", sort="eta",
            include_stalled=False, min_velocity=0.5, max_age_minutes=60,
            launchpad=["pumpfun", "meteora-dbc"], limit=5,
        ),
        "/v1/tokens/almost-bonded",
        {"blockchain": "solana", "min_progress": "70", "max_progress": "95", "min_tier": "good",
         "sort": "eta", "include_stalled": "false", "min_velocity": "0.5",
         "max_age_minutes": "60", "launchpad": "pumpfun,meteora-dbc", "limit": "5"},
    ),
    (
        lambda c: c.deployers.leaderboard(blockchain="solana", tier="rugger", cursor="c2"),
        "/v1/deployers/leaderboard", {"blockchain": "solana", "tier": "rugger", "cursor": "c2"},
    ),
    (
        lambda c: c.deployers.feed(
            blockchain="solana", launchpad="pumpfun", min_kols=3, min_ath_usd=100000,
            from_="2026-12-20", to="2026-12-21",
        ),
        "/v1/deployers/feed",
        {"blockchain": "solana", "launchpad": "pumpfun", "min_kols": "3",
         "min_ath_usd": "100000", "from": "2026-12-20", "to": "2026-12-21"},
    ),
    (
        lambda c: c.deployers.tokens(blockchain="base", address="W", status="no_curve"),
        "/v1/deployers/tokens", {"blockchain": "base", "address": "W", "status": "no_curve"},
    ),
    (
        lambda c: c.deployers.tokens(blockchain="base", address="W", status="unknown"),
        "/v1/deployers/tokens", {"blockchain": "base", "address": "W", "status": "unknown"},
    ),
    (
        lambda c: c.wallets.history(blockchain="elysium", address="W", type="kol"),
        "/v1/wallets/history", {"blockchain": "elysium", "address": "W", "type": "kol"},
    ),
    (
        lambda c: c.signals.history(blockchain="bnb", type="kol", days=7, min_wallets=5),
        "/v1/signals/history", {"blockchain": "bnb", "type": "kol", "days": "7", "min_wallets": "5"},
    ),
    (
        lambda c: c.signals.list(
            blockchain="solana", type="kol", mode="cluster", hours=0.5, kol=[2, 3, 5], smart=2,
            kol_exit="1", include_wallets=["A", "B"], min_token_age=1, max_token_age=24,
            kol_min_buy=2, something_new="x",
        ),
        "/v1/signals",
        {"blockchain": "solana", "type": "kol", "mode": "cluster", "hours": "0.5", "kol": "2,3,5",
         "smart": "2", "kol_exit": "1", "include_wallets": "A,B", "min_token_age": "1",
         "max_token_age": "24", "kol_min_buy": "2", "something_new": "x"},
    ),
    (lambda c: c.webhooks.list(), "/v1/webhooks", {}),
    (lambda c: c.webhooks.get("wh_1"), "/v1/webhooks/wh_1", {}),
]


@both
@pytest.mark.parametrize(("call", "path", "params"), GET_CASES)
def test_get_routes(send: Any, call: Call, path: str, params: dict[str, str]) -> None:
    data, seen = send(call)
    assert data == {"ok": True}
    assert (seen[0].method, seen[0].url.path) == ("GET", path)
    assert dict(seen[0].url.params) == params


BAD_CALLS: list[tuple[Call, str]] = [
    (lambda c: c.deployers.history(blockchain="elysium", address="W"), "blockchain"),
    (lambda c: c.deployers.linked(blockchain="elysium", address="W"), "blockchain"),
    (lambda c: c.deployers.best_tokens(blockchain="elysium"), "blockchain"),
    (lambda c: c.deployers.best_tokens(blockchain="solana", tier="cold"), "tier"),
    (lambda c: c.deployers.best_tokens(blockchain="solana", sort="tier"), "sort"),
    (lambda c: c.deployers.stats(blockchain="solana", period="90d"), "period"),
    (lambda c: c.deployers.feed(blockchain="solana", min_tier="rugger"), "min_tier"),
    (lambda c: c.tokens.almost_bonded(blockchain="base"), "blockchain"),
    (lambda c: c.tokens.almost_bonded(blockchain="solana", sort="speed"), "sort"),
    (lambda c: c.webhooks.create(url=""), "url"),
    (lambda c: c.webhooks.create(url="https://x.io", events=["dev_buy"]), "events"),
    (lambda c: c.webhooks.create(url="https://x.io", events=[]), "events"),
    (lambda c: c.webhooks.create(url="https://x.io", chains="elysium"), "chains"),
    (lambda c: c.webhooks.create(url="https://x.io", min_tier="rugger"), "min_tier"),
    (lambda c: c.webhooks.create(url="https://x.io", deployers=["W"] * 501), "deployers"),
    (lambda c: c.webhooks.update("wh_1", status="off"), "status"),
    (lambda c: c.webhooks.update("wh_1"), None),  # type: ignore[list-item]
    (lambda c: c.webhooks.delete(""), "id"),
]


@pytest.mark.parametrize(("call", "parameter"), BAD_CALLS)
def test_bad_values_never_reach_the_server(call: Call, parameter: str) -> None:
    seen: list[httpx.Request] = []
    client = CabalSpy("k", http_client=httpx.Client(transport=_transport(seen)))
    with pytest.raises(BadRequestError) as err:
        call(client)
    assert err.value.parameter == parameter
    assert seen == []


# ── webhooks ─────────────────────────────────────────────────────────────────

WRITE_CASES: list[tuple[Call, str, str, Any]] = [
    (
        lambda c: c.webhooks.create(
            url="https://x.io/h", events=("migration", "rug"), chains="solana", min_tier="good",
            deployers=["W1"], label="mine",
        ),
        "POST", "/v1/webhooks",
        {"url": "https://x.io/h", "events": ["migration", "rug"], "chains": ["solana"],
         "min_tier": "good", "deployers": ["W1"], "label": "mine"},
    ),
    (
        lambda c: c.webhooks.create(url="https://x.io/h", events="all", chains="all"),
        "POST", "/v1/webhooks", {"url": "https://x.io/h", "events": ["all"], "chains": ["all"]},
    ),
    (
        lambda c: c.webhooks.update("wh_1", status="paused", deployers=[], label=""),
        "PATCH", "/v1/webhooks/wh_1", {"status": "paused", "deployers": [], "label": ""},
    ),
    (lambda c: c.webhooks.delete("wh_1"), "DELETE", "/v1/webhooks/wh_1", None),
    (lambda c: c.webhooks.test("wh_1"), "POST", "/v1/webhooks/wh_1/test", None),
    (lambda c: c.webhooks.rotate_secret("wh_1"), "POST", "/v1/webhooks/wh_1/rotate-secret", None),
]


@both
@pytest.mark.parametrize(("call", "method", "path", "body"), WRITE_CASES)
def test_webhook_writes(send: Any, call: Call, method: str, path: str, body: Any) -> None:
    data, seen = send(call)
    assert data == {"ok": True}
    assert (seen[0].method, seen[0].url.path) == (method, path)
    assert (json.loads(seen[0].content) if seen[0].content else None) == body
    assert seen[0].headers["Authorization"] == "Bearer k"


def test_webhook_id_cannot_leave_its_path() -> None:
    _, seen = _sync(lambda c: c.webhooks.get("../wallets?x=1"))
    assert seen[0].url.raw_path == b"/v1/webhooks/..%2Fwallets%3Fx%3D1"


@both
def test_webhook_create_is_not_repeated_after_a_server_error(send: Any) -> None:
    calls: list[int] = []

    def create(client: Any) -> Any:
        calls.append(1)
        return client.webhooks.create(url="https://x.io/h")

    seen: list[httpx.Request] = []
    replies = (httpx.Response(503, json={"error": {"code": "service_unavailable"}}),)
    transport = _transport(seen, *replies)
    with pytest.raises(ServerError):
        if send is _sync:
            create(CabalSpy("k", http_client=httpx.Client(transport=transport)))
        else:
            async def run() -> None:
                await create(AsyncCabalSpy("k", http_client=httpx.AsyncClient(transport=transport)))

            asyncio.run(run())
    assert len(seen) == 1


@both
def test_webhook_create_is_repeated_after_a_rate_limit_and_delete_after_an_error(send: Any) -> None:
    ok = httpx.Response(200, json={"success": True, "data": {"id": "wh_1"}})
    limited = httpx.Response(429, json={"error": {"code": "rate_limit_exceeded"}})
    broken = httpx.Response(500, json={"error": {"code": "internal_error"}})
    data, seen = send(lambda c: c.webhooks.create(url="https://x.io/h"), limited, ok)
    assert data == {"id": "wh_1"} and len(seen) == 2
    data, seen = send(lambda c: c.webhooks.delete("wh_1"), broken, ok)
    assert data == {"id": "wh_1"} and len(seen) == 2


def test_webhook_limit_is_a_conflict() -> None:
    reply = httpx.Response(409, json={"error": {"code": "webhook_limit_reached", "message": "full"}})
    with pytest.raises(ConflictError) as err:
        _sync(lambda c: c.webhooks.create(url="https://x.io/h"), reply)
    assert err.value.code == "webhook_limit_reached"


# ── webhook signature ────────────────────────────────────────────────────────

SECRET = "test-secret"
BODY = json.dumps({"id": "evt_1", "event": "rug", "test": False, "data": {"name": "é"}},
                  ensure_ascii=False).encode()


def _signed(body: bytes = BODY, secret: str = SECRET, age: int = 0) -> dict[str, str]:
    # Built by hand the way the docs describe it, not with the SDK's own code.
    ts = str(int(time.time()) - age)
    digest = hmac.new(secret.encode(), ts.encode() + b"." + body, hashlib.sha256).hexdigest()
    return {"X-CabalSpy-Timestamp": ts, "X-CabalSpy-Signature": "sha256=" + digest}


def test_signature_accepts_bytes_text_and_any_header_case() -> None:
    for headers in (_signed(), {k.lower(): v for k, v in _signed().items()}, httpx.Headers(_signed())):
        assert verify_webhook_signature(BODY, headers, SECRET)["event"] == "rug"
    assert verify_webhook_signature(BODY.decode(), _signed(), SECRET)["id"] == "evt_1"
    assert verify_webhook_signature(BODY, _signed(age=500), SECRET, tolerance=600)


@pytest.mark.parametrize(
    ("body", "headers", "secret", "code"),
    [
        (BODY + b" ", _signed(), SECRET, "invalid_signature"),
        (BODY, _signed(secret="other"), SECRET, "invalid_signature"),
        (BODY, {**_signed(), "X-CabalSpy-Signature": "sha256=é"}, SECRET, "invalid_signature"),
        (BODY, _signed(age=301), SECRET, "invalid_timestamp"),
        (BODY, _signed(age=-400), SECRET, "invalid_timestamp"),
        (BODY, {**_signed(), "X-CabalSpy-Timestamp": "soon"}, SECRET, "invalid_timestamp"),
        (BODY, {}, SECRET, "missing_headers"),
        (BODY, _signed(), "", "invalid_secret"),
        (b"nope", _signed(b"nope"), SECRET, "invalid_payload"),
        (b"[]", _signed(b"[]"), SECRET, "invalid_payload"),
    ],
)
def test_signature_rejects(body: bytes, headers: dict[str, str], secret: str, code: str) -> None:
    with pytest.raises(WebhookVerificationError) as err:
        verify_webhook_signature(body, headers, secret)
    assert err.value.code == code


# ── iterators and credits ────────────────────────────────────────────────────


def _pages(key: str | None) -> tuple[httpx.Response, ...]:
    def page(items: list[int], cursor: str | None) -> httpx.Response:
        return httpx.Response(200, headers={"X-Credits-Charged": "10"}, json={
            "success": True,
            "data": items if key is None else {key: items},
            "pagination": {"has_more": cursor is not None, "next_cursor": cursor},
        })

    # An empty page in the middle: the feed does that with rare filters.
    return page([1, 2], "c2"), page([], "c3"), page([3], None)


ITER_CASES: list[tuple[Call, str, str | None]] = [
    (lambda c: c.tokens.iter_transactions(blockchain="solana", mint="M"), "/v1/tokens/transactions", "transactions"),
    (lambda c: c.calls.iter_calls(tier="good"), "/v1/calls", None),
    (lambda c: c.deployers.iter_tokens(blockchain="solana", address="W"), "/v1/deployers/tokens", "tokens"),
    (lambda c: c.deployers.iter_activity(blockchain="solana", address="W"), "/v1/deployers/activity", "events"),
    (lambda c: c.deployers.iter_leaderboard(blockchain="solana"), "/v1/deployers/leaderboard", "leaderboard"),
    (lambda c: c.deployers.iter_feed(blockchain="solana", from_="2026-12-20"), "/v1/deployers/feed", "events"),
]


@pytest.mark.parametrize(("call", "path", "key"), ITER_CASES)
def test_iterators_walk_every_page(call: Call, path: str, key: str | None) -> None:
    items, seen = _sync(lambda c: list(call(c)), *_pages(key))
    assert items == [1, 2, 3]
    assert [r.url.path for r in seen] == [path] * 3
    assert seen[2].url.params["cursor"] == "c3"

    async def collect(client: Any) -> list[int]:
        return [item async for item in call(client)]

    items, seen = _async(collect, *_pages(key))
    assert items == [1, 2, 3] and len(seen) == 3


def test_iterators_stop_at_max_pages_and_check_first() -> None:
    items, seen = _sync(
        lambda c: list(c.deployers.iter_feed(blockchain="solana", max_pages=1)), *_pages("events")
    )
    assert items == [1, 2] and len(seen) == 1
    with pytest.raises(BadRequestError):
        _sync(lambda c: c.deployers.iter_feed(blockchain="elysium"))
    with pytest.raises(TypeError):
        _sync(lambda c: c.deployers.iter_feed(blockchain="solana", min_kol=3))


def test_credits_charged() -> None:
    client = CabalSpy("k", http_client=httpx.Client(transport=_transport([], *_pages("tokens"))))
    assert client.last_credits_charged is None
    assert client.get_raw("/deployers/tokens").credits_charged == 10
    assert client.last_credits_charged == 10


def test_market_cap_is_on_every_chain() -> None:
    assert MARKETCAP_CHAINS_REST == CHAINS and "elysium" in CHAINS


# ── streams ──────────────────────────────────────────────────────────────────


def _rt() -> tuple[CabalSpyRealtime, list[dict[str, Any]]]:
    rt = CabalSpyRealtime("wss://x", "k")
    sent: list[dict[str, Any]] = []

    async def capture(payload: dict[str, Any]) -> None:
        sent.append(payload)

    rt._send = capture  # type: ignore[method-assign]
    return rt, sent


def test_stream_options_are_sent() -> None:
    rt, sent = _rt()

    async def run() -> None:
        await rt.subscribe(stream="deployer", blockchain="solana", events=["dev_buy", "dev_sell"],
                           mints=("M",), min_value_usd=100)
        await rt.subscribe(stream="holder", blockchain="elysium", token="M", mode="full", mc_interval=5)
        await rt.subscribe(stream="signal", blockchain="solana", kol={"entry_at": [3]},
                           min_token_age=1, max_token_age=24, something_new=1)

    asyncio.run(run())
    assert sent == [
        {"op": "subscribe", "channel": "deployer.solana", "events": ["dev_buy", "dev_sell"],
         "mints": ["M"], "min_value_usd": 100},
        {"op": "subscribe", "stream": "holder", "blockchain": "elysium", "token": "M",
         "mode": "full", "mc_interval": 5},
        {"op": "subscribe", "stream": "signal", "blockchain": "solana", "kol": {"entry_at": [3]},
         "min_token_age": 1, "max_token_age": 24, "something_new": 1},
    ]


@pytest.mark.parametrize(
    "bad",
    [
        {"stream": "deployer", "mints": "M"},
        {"stream": "deployer", "mints": ["M"] * 501},
        {"stream": "deployer", "min_tier": "rugger"},
        {"stream": "holder", "blockchain": "solana", "mode": "all"},
        {"stream": "holder", "blockchain": "solana", "mc_interval": 31},
        {"stream": "bundle", "token": "M", "mc_interval": 0},
    ],
)
def test_bad_stream_options_are_rejected(bad: dict[str, Any]) -> None:
    rt, sent = _rt()
    with pytest.raises(BadRequestError):
        asyncio.run(rt.subscribe(**bad))
    assert sent == []


def test_dev_trades_reach_their_own_handler_and_the_deployer_handler() -> None:
    rt, _ = _rt()
    got: list[str] = []
    rt.on("dev_sell", lambda m: got.append("dev_sell"))
    rt.on("deployer", lambda m: got.append("deployer"))
    asyncio.run(rt._dispatch({"channel": "deployer.solana", "event": "dev_sell", "data": {}}))
    assert got == ["dev_sell", "deployer"]
