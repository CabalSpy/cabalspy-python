"""Realtime client for the CabalSpy gateway.

One socket carries every stream. Subscriptions are remembered and re-sent after a
reconnect, so a dropped connection does not silently stop the data flow.

    from cabalspy import AsyncCabalSpy

    async with AsyncCabalSpy() as client:
        rt = client.realtime()

        @rt.on("position_update")
        def _(msg):
            print(msg["data"])

        await rt.connect()
        await rt.subscribe(stream="tx", blockchain="solana", type="kol")
        await rt.run_forever()

Note that ``position_update`` arrives on two different channels with two entirely
different payloads: ``tx.<chain>.<type>`` sends one wallet and one trade, while
``holder.<chain>`` sends every holder of a token. Branch on ``msg["channel"]``, or
use :func:`is_tx_position_update`.

The deployer stream sends ``launch`` and ``migration``, and ``dev_buy`` and
``dev_sell`` when you ask for them. Every message of that stream is also emitted as
``deployer``, so one handler can take them all.

The sniper stream sends ``snipe``, ``sniper_buy``, ``sniper_sell`` and ``sniper_exit``.
Every message of that stream is also emitted as ``sniper``.
"""

from __future__ import annotations

import asyncio
import json
import random
from typing import Any, Awaitable, Callable, Mapping, Sequence
from urllib.parse import quote

# Optional: the REST client must import without it. Only connect() needs it.
try:
    import websockets
except ImportError:  # pip install "cabalspy[realtime]"
    websockets = None  # type: ignore[assignment]

from ._constants import (
    CALL_CHAINS,
    CALL_TIERS,
    CHAINS,
    DEPLOYER_CHAINS,
    DEPLOYER_MIN_TIERS,
    DEPLOYER_STREAM_EVENTS,
    DEPLOYER_STREAM_MAX_MINTS,
    DEPLOYER_STREAM_MAX_WALLETS,
    MOVE_CATEGORIES,
    SNIPER_CHAINS,
    SNIPER_EVENTS,
    SNIPER_STREAM_MAX_LIST,
    STREAM_MODES,
    WALLET_TYPES_BY_CHAIN,
    wallet_type_is_valid,
)
from ._errors import APIConnectionError, BadRequestError, CabalSpyError

Handler = Callable[[dict[str, Any]], Any]

GATEWAY_EVENTS = (
    "position_update",
    "wallet_count",
    "signal",
    "kol_bundle",
    "holder_update",
    "balance_update",
    "init",
    "call",
    "launch",
    "migration",
    "dev_buy",
    "dev_sell",
    "snipe",
    "sniper_buy",
    "sniper_sell",
    "sniper_exit",
)


def is_tx_position_update(message: dict[str, Any]) -> bool:
    """True for the per-trade variant that arrives on the tx channel."""
    data = message.get("data") or {}
    return "wallet" in data and "transaction" in data


def is_holder_position_update(message: dict[str, Any]) -> bool:
    """True for the token-wide variant that arrives on the holder channel."""
    return "holders" in (message.get("data") or {})


def is_deployer_event(message: dict[str, Any]) -> bool:
    """True for any event of the deployer stream: launch, migration, dev_buy, dev_sell."""
    channel = message.get("channel")
    return isinstance(channel, str) and channel.startswith("deployer.")


def is_sniper_event(message: dict[str, Any]) -> bool:
    """True for any event of the sniper stream: snipe, sniper_buy, sniper_sell, sniper_exit."""
    channel = message.get("channel")
    return isinstance(channel, str) and channel.startswith("sniper.")


def _validate_mode(sub: dict[str, Any]) -> None:
    """mode and mc_interval of the holder and bundle streams."""
    mode = sub.get("mode")
    if mode is not None and mode not in STREAM_MODES:
        raise BadRequestError(
            f"Unknown mode {mode!r}",
            code="invalid_parameter",
            parameter="mode",
            allowed=list(STREAM_MODES),
        )
    interval = sub.get("mc_interval")
    if interval is not None and not 1 <= interval <= 30:
        raise BadRequestError(
            "mc_interval must be between 1 and 30",
            code="invalid_parameter",
            parameter="mc_interval",
        )


def _validate_addresses(sub: dict[str, Any], name: str, what: str, most: int) -> None:
    value = sub.get(name)
    if isinstance(value, str):
        raise BadRequestError(
            f"{name} must be a list of {what}", code="invalid_parameter", parameter=name
        )
    if value is not None and len(value) > most:
        raise BadRequestError(
            f"At most {most} {name} per subscription, received {len(value)}",
            code="invalid_parameter",
            parameter=name,
        )


def _validate_sniper(sub: dict[str, Any]) -> None:
    """Chain and filters of the sniper stream."""
    chain = sub.get("blockchain", "*")
    if chain != "*" and chain not in SNIPER_CHAINS:
        raise BadRequestError(
            f"Unknown blockchain {chain!r}",
            code="invalid_parameter",
            parameter="blockchain",
            allowed=[*SNIPER_CHAINS, "*"],
        )
    events = sub.get("events")
    bad = [events] if isinstance(events, str) else [e for e in events or [] if e not in SNIPER_EVENTS]
    if bad:
        raise BadRequestError(
            f"Unknown event {bad[0]!r}. events must be a list, for example ['sniper_exit']",
            code="invalid_parameter",
            parameter="events",
            allowed=list(SNIPER_EVENTS),
        )
    for name, what in (
        ("wallets", "wallet addresses"), ("mints", "token addresses"), ("deployers", "wallet addresses"),
    ):
        _validate_addresses(sub, name, what, SNIPER_STREAM_MAX_LIST)
        # The gateway reads an empty list as "no filter", which would send (and charge) every event.
        if sub.get(name) is not None and len(sub[name]) == 0:
            raise BadRequestError(
                f"{name} must not be empty. Leave it out for all {name}",
                code="invalid_parameter",
                parameter=name,
            )
    for name, most in (
        ("min_value_usd", float("inf")), ("max_entry_seconds", float("inf")), ("min_win_rate", 100),
    ):
        value = sub.get(name)
        if value is not None and not 0 <= value <= most:
            raise BadRequestError(
                f"{name} must be {'between 0 and 100' if most == 100 else '0 or higher'}",
                code="invalid_parameter",
                parameter=name,
            )


def _validate_activity(sub: dict[str, Any]) -> None:
    for name, allowed in (("blockchain", CHAINS), ("type", ("kol", "smart")),
                          ("category", (*MOVE_CATEGORIES, "*"))):
        value = sub.get(name)
        if value is None and name == "category":
            continue
        if value not in allowed:
            raise BadRequestError(
                f"Stream 'activity' needs {name}, one of: {', '.join(allowed)}",
                code="missing_parameter" if value is None else "invalid_parameter",
                parameter=name,
                allowed=list(allowed),
            )


def _validate_subscription(sub: dict[str, Any]) -> None:
    stream = sub.get("stream")

    if stream == "activity":
        _validate_activity(sub)
        return

    if stream == "bundle":
        chain = sub.get("blockchain", "solana")
        if chain != "solana":
            raise BadRequestError(
                "The bundle stream is currently available for solana only",
                code="invalid_parameter",
                parameter="blockchain",
                allowed=["solana"],
            )
        _validate_mode(sub)
        return

    if stream == "call":
        chain = sub.get("blockchain", "*")
        if chain != "*" and chain not in CALL_CHAINS:
            raise BadRequestError(
                f"Unknown blockchain {chain!r}",
                code="invalid_parameter",
                parameter="blockchain",
                allowed=[*CALL_CHAINS, "*"],
            )
        bad = [t for t in sub.get("tiers") or [] if t not in CALL_TIERS]
        if bad:
            raise BadRequestError(
                f"Unknown tier {bad[0]!r}",
                code="invalid_parameter",
                parameter="tiers",
                allowed=list(CALL_TIERS),
            )
        return

    if stream == "sniper":
        _validate_sniper(sub)
        return

    if stream == "deployer":
        chain = sub.get("blockchain", "*")
        if chain != "*" and chain not in DEPLOYER_CHAINS:
            raise BadRequestError(
                f"Unknown blockchain {chain!r}",
                code="invalid_parameter",
                parameter="blockchain",
                allowed=[*DEPLOYER_CHAINS, "*"],
            )
        events = sub.get("events")
        if isinstance(events, str):
            raise BadRequestError(
                "events must be a list, for example ['migration']",
                code="invalid_parameter",
                parameter="events",
                allowed=list(DEPLOYER_STREAM_EVENTS),
            )
        bad = [e for e in events or [] if e not in DEPLOYER_STREAM_EVENTS]
        if bad:
            raise BadRequestError(
                f"Unknown event {bad[0]!r}",
                code="invalid_parameter",
                parameter="events",
                allowed=list(DEPLOYER_STREAM_EVENTS),
            )
        min_tier = sub.get("min_tier")
        if min_tier is not None and min_tier not in DEPLOYER_MIN_TIERS:
            raise BadRequestError(
                f"Unknown min_tier {min_tier!r}",
                code="invalid_parameter",
                parameter="min_tier",
                allowed=list(DEPLOYER_MIN_TIERS),
            )
        _validate_addresses(sub, "deployers", "wallet addresses", DEPLOYER_STREAM_MAX_WALLETS)
        _validate_addresses(sub, "mints", "token addresses", DEPLOYER_STREAM_MAX_MINTS)
        return

    chain = sub.get("blockchain")
    if not chain:
        raise BadRequestError(
            f"Stream {stream!r} requires blockchain",
            code="missing_parameter",
            parameter="blockchain",
            allowed=list(CHAINS),
        )
    if chain not in CHAINS:
        raise BadRequestError(
            f"Unknown blockchain {chain!r}",
            code="invalid_parameter",
            parameter="blockchain",
            allowed=list(CHAINS),
        )

    if stream == "tx":
        wtype = sub.get("type")
        if not wallet_type_is_valid(chain, str(wtype)):
            allowed = list(WALLET_TYPES_BY_CHAIN[chain])
            raise BadRequestError(
                f"{chain} supports only: {', '.join(allowed)}",
                code="invalid_parameter",
                parameter="type",
                allowed=allowed,
            )

    if stream == "holder":
        _validate_mode(sub)

    if stream == "balance" and not sub.get("wallet"):
        raise BadRequestError(
            "Stream 'balance' requires wallet", code="missing_parameter", parameter="wallet"
        )


def _wire(op: str, sub: dict[str, Any]) -> dict[str, Any]:
    """The message sent for a subscription.

    The deployer stream is addressed by channel, ``deployer.<chain>`` or
    ``deployer.*``, which is the form the gateway documents for every chain at once.
    """
    if sub.get("stream") == "deployer":
        rest = {k: v for k, v in sub.items() if k not in ("stream", "blockchain")}
        if op != "subscribe":
            rest = {}
        return {"op": op, "channel": f"deployer.{sub.get('blockchain', '*')}", **rest}
    return {"op": op, **sub}


class CabalSpyRealtime:
    """Async websocket client. Obtain one via ``client.realtime()``."""

    def __init__(
        self,
        ws_url: str,
        api_key: str,
        *,
        reconnect: bool = True,
        reconnect_delay: float = 1.0,
        max_reconnect_delay: float = 30.0,
        ping_interval: float = 25.0,
    ) -> None:
        self._url = f"{ws_url.rstrip('/')}/?apiKey={quote(api_key, safe='')}"
        self._safe_url = f"{ws_url.rstrip('/')}/?apiKey=***"
        self.reconnect = reconnect
        self.reconnect_delay = reconnect_delay
        self.max_reconnect_delay = max_reconnect_delay
        self.ping_interval = ping_interval

        self._ws: Any = None
        self._subs: dict[str, dict[str, Any]] = {}
        self._channels: list[str] = []
        self._handlers: dict[str, list[Handler]] = {}
        self._attempt = 0
        self._closed = False
        self._reader: asyncio.Task[None] | None = None
        self._pinger: asyncio.Task[None] | None = None

    # ── handlers ─────────────────────────────────────────────────────────

    def on(self, event: str, handler: Handler | None = None) -> Any:
        """Registers a handler. Usable directly or as a decorator.

        Gateway events: position_update, wallet_count, signal, kol_bundle,
        holder_update, balance_update, init, call, launch, migration, dev_buy, dev_sell.
        SDK events: open, close, error, ack, message, and deployer (every event of the
        deployer stream).
        """
        def register(fn: Handler) -> Handler:
            self._handlers.setdefault(event, []).append(fn)
            return fn

        return register if handler is None else register(handler)

    def off(self, event: str, handler: Handler) -> None:
        if handler in self._handlers.get(event, []):
            self._handlers[event].remove(handler)

    async def _emit(self, event: str, payload: Any) -> None:
        for handler in list(self._handlers.get(event, [])):
            try:
                result = handler(payload)
                if isinstance(result, Awaitable):
                    await result
            except Exception as exc:  # a throwing handler must not kill the socket
                if event != "error":
                    await self._emit("error", exc)

    # ── connection ───────────────────────────────────────────────────────

    async def connect(self) -> None:
        """Connects and returns once the gateway has accepted the socket."""
        if websockets is None:
            raise CabalSpyError(
                'The realtime client needs the websockets package: pip install "cabalspy[realtime]"',
                code="missing_dependency",
            )
        self._closed = False
        try:
            self._ws = await websockets.connect(self._url, open_timeout=20)
        except Exception as exc:
            raise APIConnectionError(
                f"Could not connect to {self._safe_url}: {exc}", code="ws_error"
            ) from exc

        self._reader = asyncio.create_task(self._read_loop())
        self._stop_pinging()
        if self.ping_interval:
            self._pinger = asyncio.create_task(self._ping_loop())
        await self._emit("open", None)
        for sub in list(self._subs.values()):
            await self._send(_wire("subscribe", sub))
        for channel in list(self._channels):
            await self._send({"op": "subscribe", "channel": channel})

    def _stop_pinging(self) -> None:
        if self._pinger is not None and not self._pinger.done():
            self._pinger.cancel()
        self._pinger = None

    async def _read_loop(self) -> None:
        try:
            # recv() raises on every close. "async for" ends without an exception when
            # the server closes with 1000 or 1001, which is what a restart looks like.
            while True:
                raw = await self._ws.recv()
                self._attempt = 0
                try:
                    message = json.loads(raw)
                except (ValueError, TypeError):
                    continue
                await self._dispatch(message)
        except websockets.ConnectionClosed as exc:
            self._stop_pinging()
            await self._emit("close", exc)
            if not self._closed and self.reconnect:
                await self._schedule_reconnect()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            await self._emit("error", exc)

    async def _dispatch(self, message: dict[str, Any]) -> None:
        await self._emit("message", message)
        event = message.get("event")
        if isinstance(event, str):
            await self._emit(event, message)
            if is_deployer_event(message):
                await self._emit("deployer", message)
            if is_sniper_event(message):
                await self._emit("sniper", message)
            return
        kind = message.get("type")
        if kind in ("subscribed", "unsubscribed", "connected") or (
            isinstance(kind, str) and (kind == "subscriptions" or kind.endswith("_subscriptions"))
        ):
            await self._emit("ack", message)
            return
        if kind == "error" or message.get("success") is False:
            await self._emit(
                "error",
                CabalSpyError(str(message.get("message") or "Gateway error"), code="gateway_error"),
            )

    async def _schedule_reconnect(self) -> None:
        while not self._closed and self.reconnect:
            # The exponent is capped so a long outage cannot overflow the float.
            delay = min(self.reconnect_delay * 2 ** min(self._attempt, 30), self.max_reconnect_delay)
            self._attempt += 1
            await asyncio.sleep(delay + random.random() * 0.25)
            if self._closed:
                return
            try:
                await self.connect()
                return
            except Exception as exc:
                await self._emit("error", exc)

    async def _ping_loop(self) -> None:
        try:
            while not self._closed:
                await asyncio.sleep(self.ping_interval)
                await self._send({"op": "ping"})
        except asyncio.CancelledError:
            raise
        except Exception:
            pass

    async def _send(self, payload: dict[str, Any]) -> None:
        if self._ws is None:
            return
        try:
            await self._ws.send(json.dumps(payload))
        except Exception:
            pass

    # ── subscriptions ────────────────────────────────────────────────────

    @staticmethod
    def _key(sub: dict[str, Any]) -> str:
        target = sub.get("token") or sub.get("wallet") or "*"
        wtype = sub.get("type") or "+".join(sub.get("wallet_types") or [])
        if sub.get("stream") == "activity":
            wtype = f"{wtype}:{sub.get('category', '*')}"
        return f"{sub.get('stream')}:{sub.get('blockchain', 'solana')}:{wtype}:{target}"

    async def subscribe(
        self,
        *,
        stream: str | None = None,
        blockchain: str | None = None,
        type: str | None = None,
        token: str | None = None,
        wallet: str | None = None,
        wallet_types: Sequence[str] | None = None,
        mode: str | None = None,
        mc_interval: int | None = None,
        kol: Mapping[str, Any] | None = None,
        smart: Mapping[str, Any] | None = None,
        include_wallets: Sequence[str] | None = None,
        exclude_wallets: Sequence[str] | None = None,
        min_win_rate: float | None = None,
        min_token_age: float | None = None,
        max_token_age: float | None = None,
        tiers: Sequence[str] | None = None,
        events: Sequence[str] | None = None,
        min_tier: str | None = None,
        deployers: Sequence[str] | None = None,
        mints: Sequence[str] | None = None,
        min_value_usd: float | None = None,
        include_instant: bool | None = None,
        wallets: Sequence[str] | None = None,
        confirmed_only: bool | None = None,
        max_entry_seconds: float | None = None,
        category: str | None = None,
        **extra: Any,
    ) -> None:
        """Subscribes to a stream. Re-sent automatically after a reconnect.

        Streams and their fields:
          tx       blockchain, type, token
          activity blockchain, type (kol or smart), category (swap, transfer, liquidity,
                   other or "*", default "*"), token. Event: wallet_activity
          count    blockchain, token
          signal   blockchain, token, kol={...}, smart={...}, include_wallets,
                   exclude_wallets, min_win_rate, min_token_age, max_token_age (hours)
          bundle   token, mode="full"|"events", mc_interval=1..30   (solana only)
          holder   blockchain, token, wallet_types=[...], mode="full"|"events",
                   mc_interval=1..30
          balance  blockchain, wallet, wallet_types=[...]
          call     blockchain (solana, bnb, eth, rh or "*", default "*"),
                   tiers=["gamble", "moderate", "good", "big", "whale"]
          deployer blockchain (solana, bnb, base, eth, rh or "*", default "*"),
                   events=["launch", "migration", "dev_buy", "dev_sell"],
                   min_tier="good", deployers=[...] and mints=[...] (up to 500 each),
                   min_value_usd (dev trades only), include_instant
          sniper   blockchain (solana, bnb, base, eth, rh or "*", default "*"),
                   events=["snipe", "sniper_buy", "sniper_sell", "sniper_exit"]
                   (default all four), wallets=[...], mints=[...] and deployers=[...]
                   (up to 500 each), confirmed_only, min_value_usd, max_entry_seconds,
                   min_win_rate (0 to 100)

        ``mode`` decides how much the holder and bundle streams send, and so how many
        credits they use: "full" (server default) also sends an update when the market
        cap moves, at most one every ``mc_interval`` seconds; "events" sends real trades
        only.

        The deployer stream sends dev_buy and dev_sell only when you list them in
        ``events``. ``include_instant=False`` leaves out tokens that bonded within 60
        seconds of launch. It keeps one subscription per chain: subscribing again to the
        same chain replaces its filters.

        The sniper stream does the same. Without filters it sends every event of every
        sniper, on solana about 6 to 10 per second at 1 credit each, so set a filter.
        """
        given = {
            "stream": stream, "blockchain": blockchain, "type": type, "token": token,
            "wallet": wallet, "wallet_types": wallet_types, "mode": mode,
            "mc_interval": mc_interval, "kol": kol, "smart": smart,
            "include_wallets": include_wallets, "exclude_wallets": exclude_wallets,
            "min_win_rate": min_win_rate, "min_token_age": min_token_age,
            "max_token_age": max_token_age, "tiers": tiers, "events": events,
            "min_tier": min_tier, "deployers": deployers, "mints": mints,
            "min_value_usd": min_value_usd, "include_instant": include_instant,
            "wallets": wallets, "confirmed_only": confirmed_only,
            "max_entry_seconds": max_entry_seconds, "category": category,
        }
        sub = {**{k: v for k, v in given.items() if v is not None}, **extra}
        _validate_subscription(sub)
        if sub.get("stream") == "bundle":
            sub = {**sub, "blockchain": "solana"}
        elif sub.get("stream") in ("call", "deployer", "sniper"):
            sub = {**sub, "blockchain": sub.get("blockchain", "*")}
        if sub.get("stream") in ("deployer", "sniper"):
            for field in ("events", "wallets", "deployers", "mints"):
                if sub.get(field) is not None:
                    sub[field] = list(sub[field])
        self._subs[self._key(sub)] = sub
        await self._send(_wire("subscribe", sub))

    async def subscribe_channel(self, channel: str) -> None:
        """Channel shorthand, for example "tx.solana.kol.*" or "bundle.solana.<MINT>".

        Re-sent automatically after a reconnect. End it with :meth:`unsubscribe_channel`.
        """
        if channel not in self._channels:
            self._channels.append(channel)
        await self._send({"op": "subscribe", "channel": channel})

    async def unsubscribe_channel(self, channel: str) -> None:
        """Ends a subscription made with :meth:`subscribe_channel`."""
        if channel in self._channels:
            self._channels.remove(channel)
        await self._send({"op": "unsubscribe", "channel": channel})

    async def unsubscribe(self, **sub: Any) -> None:
        if sub.get("stream") in ("call", "deployer", "sniper"):
            sub = {**sub, "blockchain": sub.get("blockchain", "*")}
        self._subs.pop(self._key(sub), None)
        # The same subscription may have been made with subscribe_channel().
        head = ".".join(
            str(part)
            for part in (sub.get("stream"), sub.get("blockchain", "solana"), sub.get("type"),
                         sub.get("category") if sub.get("stream") == "activity" else None)
            if part and part != "*"
        )
        target = sub.get("token") or sub.get("wallet")
        same = (f"{head}.{target}",) if target and target != "*" else (head, f"{head}.*")
        self._channels = [c for c in self._channels if c not in same]
        await self._send(_wire("unsubscribe", sub))

    async def list_subscriptions(self, stream: str | None = None) -> None:
        """Asks the server for its subscription list. The reply arrives as "ack".

        Without a stream the server lists the tx, count and balance channels.
        Pass a stream ("deployer", "sniper", "signal", "bundle", "holder", "call",
        "marketcap") to list that stream's subscriptions with their filters;
        the reply type is then e.g. "deployer_subscriptions".
        """
        await self._send({"op": "subscriptions", "stream": stream} if stream else {"op": "subscriptions"})

    # ── lifecycle ────────────────────────────────────────────────────────

    async def run_forever(self) -> None:
        """Blocks until the connection is closed with :meth:`close`."""
        while not self._closed:
            await asyncio.sleep(0.25)

    async def close(self) -> None:
        """Closes the socket and disables reconnecting."""
        self._closed = True
        for task in (self._pinger, self._reader):
            if task and not task.done():
                task.cancel()
        if self._ws is not None:
            try:
                await self._ws.close()
            except Exception:
                pass
            self._ws = None

    async def __aenter__(self) -> "CabalSpyRealtime":
        await self.connect()
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.close()
