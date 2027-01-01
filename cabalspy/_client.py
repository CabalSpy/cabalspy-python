"""HTTP clients for the CabalSpy API, synchronous and asynchronous.

The resource classes are shared between both clients. Their methods simply return
whatever the underlying requester returns: a dict on the sync client, an awaitable
on the async one. That keeps the endpoint surface defined exactly once.
"""

from __future__ import annotations

import os
import random
import time
from typing import Any, AsyncIterator, Iterator, Literal, Mapping, Sequence
from urllib.parse import quote

import httpx

from ._constants import (
    ALMOST_BONDED_CHAINS,
    ALMOST_BONDED_SORTS,
    BATCH_MAX_ADDRESSES,
    BATCH_MAX_MINTS,
    BEST_TOKENS_SORTS,
    BEST_TOKENS_TIERS,
    CALL_CHAINS,
    CALL_STATS_PERIODS,
    CALL_TIERS,
    CHAINS,
    CLASSIFY_MAX_ADDRESSES,
    DEPLOYER_ACTIVITY_TYPES,
    DEPLOYER_CHAINS,
    DEPLOYER_FEED_EVENTS,
    DEPLOYER_MIN_TIERS,
    DEPLOYER_PERIODS,
    DEPLOYER_SORTS,
    DEPLOYER_STATS_PERIODS,
    DEPLOYER_TIERS,
    DEPLOYER_TOKEN_STATUSES,
    FIRST_BUYER_ROLES,
    MOVE_CATEGORIES,
    SNIPERS_BATCH_MAX_MINTS,
    SNIPER_ACTIVITY_TYPES,
    SNIPER_CHAINS,
    SNIPER_CHART_INTERVALS,
    SNIPER_CLASSES,
    SNIPER_EVENTS,
    SNIPER_PERIODS,
    SNIPER_SORTS,
    SNIPER_STATUSES,
    SNIPES_SORTS,
    TOKEN_SNIPERS_SORTS,
    WALLET_TYPES_BY_CHAIN,
    WEBHOOK_EVENTS,
    WEBHOOK_MAX_DEPLOYERS,
    WEBHOOK_STATUSES,
    WEBHOOK_TYPES,
    AlmostBondedChain,
    AlmostBondedSort,
    AnalyticsMode,
    BestTokensSort,
    BestTokensTier,
    CallChain,
    CallStatsPeriod,
    CallTier,
    Chain,
    DeployerActivityType,
    DeployerChain,
    DeployerFeedEvent,
    DeployerMinTier,
    DeployerPeriod,
    DeployerSort,
    DeployerStatsPeriod,
    DeployerTier,
    DeployerTokenStatus,
    FirstBuyerRole,
    Period,
    SignalMode,
    SniperActivityType,
    SniperChain,
    SniperChartInterval,
    SniperClass,
    SniperEvent,
    SniperPeriod,
    SniperSort,
    SniperStatus,
    SnipesSort,
    TokenSnipersSort,
    WalletType,
    WebhookEvent,
    WebhookStatus,
    WebhookType,
    wallet_type_is_valid,
)
from ._errors import (
    APIConnectionError,
    BadRequestError,
    CabalSpyError,
    InvalidResponseError,
    RateLimit,
    RateLimitError,
    error_from_status,
    is_retryable,
)

__all__ = ["CabalSpy", "AsyncCabalSpy", "Envelope", "DEMO_API_KEY"]

DEFAULT_BASE_URL = "https://api.cabalspy.xyz/v1"
DEFAULT_WS_URL = "wss://stream.cabalspy.xyz"
SDK_VERSION = "0.10.0"

#: Public demo key. 20 requests per IP per UTC day, data 15 minutes delayed and
#: at most 5 rows per list. Use :meth:`CabalSpy.demo` rather than passing it by hand.
DEMO_API_KEY = "demo"


class Envelope:
    """A full API response: data plus pagination, meta and rate limit headers.

    ``demo`` holds the top-level ``demo`` object the server adds to every response
    made with the demo key (notice, remaining_today, upgrade), and is None otherwise.
    ``credits_charged`` is what the request cost, from the X-Credits-Charged header.
    """

    __slots__ = ("data", "pagination", "meta", "rate_limit", "status", "demo", "credits_charged")

    def __init__(
        self,
        data: Any,
        pagination: dict[str, Any] | None,
        meta: dict[str, Any],
        rate_limit: RateLimit,
        status: int,
        demo: dict[str, Any] | None = None,
        credits_charged: int | None = None,
    ) -> None:
        self.data = data
        self.pagination = pagination
        self.meta = meta
        self.rate_limit = rate_limit
        self.status = status
        self.demo = demo
        self.credits_charged = credits_charged

    def __repr__(self) -> str:
        keys = list(self.data)[:5] if isinstance(self.data, dict) else type(self.data).__name__
        return f"Envelope(status={self.status}, data_keys={keys})"


def _clean_params(params: Mapping[str, Any] | None) -> dict[str, Any]:
    """Drops None and empty values so they never reach the query string."""
    if not params:
        return {}
    out: dict[str, Any] = {}
    for key, value in params.items():
        if value is None or value == "":
            continue
        out[key] = "true" if value is True else "false" if value is False else value
    return out


def _int_header(headers: Mapping[str, str], name: str) -> int | None:
    raw = headers.get(name)
    if raw is None:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def _backoff(attempt: int, last: BaseException | None) -> float:
    """Server Retry-After wins over our own exponential backoff."""
    if isinstance(last, RateLimitError) and last.retry_after is not None:
        return min(last.retry_after, 60.0)
    return min(0.5 * (2 ** (attempt - 1)), 8.0) + random.random() * 0.25


def _validate_chain_type(chain: str, wallet_type: str | None) -> None:
    """Rejects impossible chain and wallet type combinations before the request."""
    if chain not in CHAINS:
        raise BadRequestError(
            f"Unknown blockchain {chain!r}",
            code="invalid_parameter",
            parameter="blockchain",
            allowed=list(CHAINS),
        )
    if wallet_type is not None and not wallet_type_is_valid(chain, wallet_type):
        allowed = list(WALLET_TYPES_BY_CHAIN[chain])  # type: ignore[index]
        raise BadRequestError(
            f"{chain} supports only: {', '.join(allowed)}",
            code="invalid_parameter",
            parameter="type",
            allowed=allowed,
        )


def _validate_deployer_chain(chain: str) -> None:
    """Deployer tracking covers solana, bnb, base, eth and rh."""
    if chain not in DEPLOYER_CHAINS:
        raise BadRequestError(
            f"Deployer data is not available for blockchain {chain!r}",
            code="invalid_parameter",
            parameter="blockchain",
            allowed=list(DEPLOYER_CHAINS),
        )


def _validate_sniper_chain(chain: str) -> None:
    """Sniper tracking covers solana, bnb, base, eth and rh."""
    if chain not in SNIPER_CHAINS:
        raise BadRequestError(
            f"Sniper data is not available for blockchain {chain!r}",
            code="invalid_parameter",
            parameter="blockchain",
            allowed=list(SNIPER_CHAINS),
        )


def _address_list(value: Sequence[str], most: int, parameter: str) -> list[str]:
    """The addresses of a POST body: 1 to ``most``."""
    items = [value] if isinstance(value, str) else list(value)
    if not items:
        raise BadRequestError(
            f"{parameter} must not be empty", code="missing_parameter", parameter=parameter
        )
    if len(items) > most:
        raise BadRequestError(
            f"At most {most} {parameter} per request, received {len(items)}",
            code="invalid_parameter",
            parameter=parameter,
        )
    return items


def _one_of(value: str | None, allowed: Sequence[str], parameter: str) -> None:
    """Rejects an unknown enum value before the request, so a typo costs no credits."""
    if value is not None and value not in allowed:
        raise BadRequestError(
            f"Unknown {parameter} {value!r}",
            code="invalid_parameter",
            parameter=parameter,
            allowed=list(allowed),
        )


def _move_query(category: str | Sequence[str], wallet_type: str | None = None) -> dict[str, Any]:
    _one_of(wallet_type, ("kol", "smart"), "type")
    joined = _csv(category)
    if not joined:
        raise BadRequestError(
            "category must not be empty",
            code="missing_parameter",
            parameter="category",
            allowed=list(MOVE_CATEGORIES),
        )
    for name in joined.split(","):
        _one_of(name.strip(), MOVE_CATEGORIES, "category")
    return {"category": joined}


def _csv(value: Any) -> str | None:
    """A list as a comma separated string. Strings and single values pass through."""
    if value is None or value == "":
        return None
    if isinstance(value, (str, int, float)):
        return str(value)
    return ",".join(str(v).strip() for v in value) or None


# ═══════════════════════════════════════════════════════════════════════════
#  RESOURCES  (shared between the sync and async clients)
# ═══════════════════════════════════════════════════════════════════════════


class _Recorder:
    """Stands in for a client and returns the request a method would send."""

    def _get(self, path: str, params: Mapping[str, Any] | None = None) -> Any:
        return path, params


class _Resource:
    def __init__(self, client: "_BaseClient") -> None:
        self._c = client

    def _iterate(self, method: str, key: str | None, max_pages: int, filters: dict[str, Any]) -> Any:
        """Walks every page of a list method. Its own checks run before the first request."""
        path, params = getattr(type(self)(_Recorder()), method)(**filters)  # type: ignore[arg-type]
        return self._c._items(path, params, key, max_pages)


class SystemResource(_Resource):
    def health(self) -> Any:
        """GET /v1/health — Redis, MySQL and websocket status per chain and type.

        Answers without the success/data envelope, so it is fetched unwrapped.
        """
        return self._c._get_plain("/health")

    def meta(self) -> Any:
        """GET /v1/meta — available chains, types, periods, limits, wallet counts."""
        return self._c._get_plain("/meta")


class WalletsResource(_Resource):
    def list(
        self,
        *,
        blockchain: Chain,
        type: WalletType,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> Any:
        """GET /v1/wallets — every tracked wallet for one chain and wallet type.

        Omitting ``limit`` returns every wallet.
        """
        _validate_chain_type(blockchain, type)
        return self._c._get(
            "/wallets", {"blockchain": blockchain, "type": type, "limit": limit, "cursor": cursor}
        )

    def history(
        self,
        *,
        blockchain: Chain,
        address: str,
        limit: int | None = None,
        cursor: str | None = None,
        type: WalletType | None = None,
    ) -> Any:
        """GET /v1/wallets/history — trade history. Server default 500, max 1000.

        ``type`` is optional: the server finds the wallet type from the address.
        """
        _validate_chain_type(blockchain, type)
        return self._c._get(
            "/wallets/history",
            {"blockchain": blockchain, "address": address, "type": type, "limit": limit,
             "cursor": cursor},
        )

    def movements(
        self,
        *,
        blockchain: Chain,
        address: str,
        category: str | Sequence[str],
        limit: int | None = None,
        cursor: str | None = None,
    ) -> Any:
        """GET /v1/wallets/history with ``category``: what one wallet did besides trading.

        Swaps, transfers, liquidity and other moves instead of trades, newest first, for
        kol and smart wallets. ``category`` is one of swap, transfer, liquidity, other, or
        a list of them. Maximum ``limit`` 200; page with ``cursor``.
        """
        _validate_chain_type(blockchain, None)
        return self._c._get(
            "/wallets/history",
            {"blockchain": blockchain, "address": address, **_move_query(category),
             "limit": limit, "cursor": cursor},
        )

    def iter_movements(self, *, max_pages: int = 100, **filters: Any) -> Any:
        """Every move over all pages. Same arguments as :meth:`movements`."""
        return self._iterate("movements", "movements", max_pages, filters)

    def lookup(self, address: str) -> Any:
        """GET /v1/wallets/lookup — searches an address across all chains and types.

        Takes no blockchain argument by design. Note that for EVM chains the same
        address can exist on several of them; the endpoint returns the first match
        in the server's registry order, which may not be the chain you meant.
        """
        return self._c._get("/wallets/lookup", {"address": address})

    def leaderboard(
        self,
        *,
        blockchain: Chain,
        type: WalletType = "kol",
        period: Period = "1d",
        limit: int | None = None,
        cursor: str | None = None,
    ) -> Any:
        """GET /v1/wallets/leaderboard — ranking for the given period."""
        _validate_chain_type(blockchain, type)
        return self._c._get(
            "/wallets/leaderboard",
            {
                "blockchain": blockchain,
                "type": type,
                "period": period,
                "limit": limit,
                "cursor": cursor,
            },
        )

    def tracker(self, *, blockchain: Chain, address: str, period: Period = "1d") -> Any:
        """GET /v1/wallets/tracker — period stats and open positions for a wallet."""
        _validate_chain_type(blockchain, None)
        return self._c._get(
            "/wallets/tracker",
            {"blockchain": blockchain, "address": address, "period": period},
        )

    def holdings(self, *, blockchain: Chain, address: str) -> Any:
        """GET /v1/wallets/holdings — current onchain holdings, period independent."""
        _validate_chain_type(blockchain, None)
        return self._c._get("/wallets/holdings", {"blockchain": blockchain, "address": address})

    def pnl_calendar(self, *, blockchain: Chain, address: str) -> Any:
        """GET /v1/wallet/pnl_calendar — daily PNL calendar.

        This endpoint only exists under /wallet/, singular.
        """
        _validate_chain_type(blockchain, None)
        return self._c._get("/wallet/pnl_calendar", {"blockchain": blockchain, "address": address})

    def connections(self, *, blockchain: Chain, address: str, limit: int | None = None) -> Any:
        """GET /v1/wallets/connections — wallets whose traded tokens overlap, 30d."""
        _validate_chain_type(blockchain, None)
        return self._c._get(
            "/wallets/connections",
            {"blockchain": blockchain, "address": address, "limit": limit},
        )

    def batch(
        self,
        *,
        blockchain: Chain,
        addresses: Sequence[str],
        type: WalletType = "kol",
        fields: Sequence[str] | None = None,
        period: Period = "7d",
    ) -> Any:
        """POST /v1/wallets/batch — up to 100 addresses in one request."""
        _validate_chain_type(blockchain, type)
        if not addresses:
            raise BadRequestError(
                "addresses must not be empty", code="missing_parameter", parameter="addresses"
            )
        if len(addresses) > BATCH_MAX_ADDRESSES:
            raise BadRequestError(
                f"At most {BATCH_MAX_ADDRESSES} addresses per request, received {len(addresses)}",
                code="invalid_parameter",
                parameter="addresses",
            )
        body: dict[str, Any] = {
            "blockchain": blockchain,
            "type": type,
            "addresses": list(addresses),
            "period": period,
        }
        if fields is not None:
            body["fields"] = list(fields)
        return self._c._post("/wallets/batch", body)

    def classify(self, *, blockchain: SniperChain, addresses: Sequence[str]) -> Any:
        """POST /v1/wallets/classify — is each wallet a sniper, KOL, smart money or deployer?

        1 to 100 addresses. Chains: solana, bnb, base, eth, rh. ``observed`` is False for
        wallets never seen as a sniper on that chain.
        """
        _validate_sniper_chain(blockchain)
        wallets = _address_list(addresses, CLASSIFY_MAX_ADDRESSES, "addresses")
        return self._c._post("/wallets/classify", {"blockchain": blockchain, "addresses": wallets})


class TokensResource(_Resource):
    def transactions(
        self,
        *,
        blockchain: Chain,
        mint: str,
        type: WalletType | None = None,
        limit: int | None = None,
        cursor: str | None = None,
        since: str | int | None = None,
    ) -> Any:
        """GET /v1/tokens/transactions — trades by tracked wallets in this token, newest first.

        Pass ``since`` (Unix seconds, milliseconds or ISO 8601; usually the
        ``created_at`` of the newest trade you already have) to poll for new trades
        only. A poll that finds nothing new costs 0 credits. The bound is inclusive,
        so deduplicate by ``tx_signature``. For pages, pass ``cursor`` from
        ``pagination.next_cursor`` (``get_raw`` / ``pages`` return the envelope).
        """
        _validate_chain_type(blockchain, type)
        return self._c._get(
            "/tokens/transactions",
            {"blockchain": blockchain, "mint": mint, "type": type, "limit": limit,
             "cursor": cursor, "since": since},
        )

    def iter_transactions(self, *, max_pages: int = 100, **filters: Any) -> Any:
        """Every trade over all pages. Same arguments as :meth:`transactions`."""
        return self._iterate("transactions", "transactions", max_pages, filters)

    def movements(
        self,
        *,
        blockchain: Chain,
        mint: str,
        type: WalletType | None = None,
        category: str | Sequence[str],
        limit: int | None = None,
        cursor: str | None = None,
    ) -> Any:
        """GET /v1/tokens/transactions with ``category``: moves of one token.

        Swaps, transfers, liquidity and other moves instead of trades, newest first, for
        kol and smart wallets. ``category`` is one of swap, transfer, liquidity, other, or
        a list of them. Maximum ``limit`` 200; page with ``cursor``.
        """
        _validate_chain_type(blockchain, type)
        return self._c._get(
            "/tokens/transactions",
            {"blockchain": blockchain, "mint": mint, "type": type, **_move_query(category, type),
             "limit": limit, "cursor": cursor},
        )

    def iter_movements(self, *, max_pages: int = 100, **filters: Any) -> Any:
        """Every move over all pages. Same arguments as :meth:`movements`."""
        return self._iterate("movements", "movements", max_pages, filters)

    def stats(self, *, blockchain: Chain, mint: str, type: WalletType | None = None) -> Any:
        """GET /v1/tokens/stats — aggregated token statistics.

        Omitting ``type`` merges every wallet type of that chain. Market cap and
        price are filled on every chain; ``market_cap_source`` says whether the
        value is live or taken from the last tracked trade. Unrealized PnL and
        remaining value per trader are filled on solana only.
        """
        _validate_chain_type(blockchain, type)
        return self._c._get(
            "/tokens/stats", {"blockchain": blockchain, "mint": mint, "type": type}
        )

    def holders(
        self,
        *,
        blockchain: Chain,
        mint: str,
        type: WalletType | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> Any:
        """GET /v1/tokens/holders — tracked holders, sorted by balance.

        For pages, pass ``cursor`` from ``pagination.next_cursor`` with the same limit.
        """
        _validate_chain_type(blockchain, type)
        return self._c._get(
            "/tokens/holders",
            {"blockchain": blockchain, "mint": mint, "type": type, "limit": limit,
             "cursor": cursor},
        )

    def batch(
        self,
        *,
        blockchain: Chain,
        type: WalletType,
        mints: Sequence[str],
        fields: Sequence[str] | None = None,
    ) -> Any:
        """POST /v1/tokens/batch — up to 100 mints in one request."""
        _validate_chain_type(blockchain, type)
        if not mints:
            raise BadRequestError(
                "mints must not be empty", code="missing_parameter", parameter="mints"
            )
        if len(mints) > BATCH_MAX_MINTS:
            raise BadRequestError(
                f"At most {BATCH_MAX_MINTS} mints per request, received {len(mints)}",
                code="invalid_parameter",
                parameter="mints",
            )
        body: dict[str, Any] = {"blockchain": blockchain, "type": type, "mints": list(mints)}
        if fields is not None:
            body["fields"] = list(fields)
        return self._c._post("/tokens/batch", body)

    def deployer(self, *, blockchain: DeployerChain, mint: str) -> Any:
        """GET /v1/tokens/deployer — who created this token.

        Returns the token, the deployer card (tier, bond rate, launch counts), the
        dev's own position in the token, tracked KOL and Smart Money buys and the
        deployer's other recent tokens. Chains: solana, bnb, base, eth, rh.
        """
        _validate_deployer_chain(blockchain)
        return self._c._get("/tokens/deployer", {"blockchain": blockchain, "mint": mint})

    def almost_bonded(
        self,
        *,
        blockchain: AlmostBondedChain,
        min_progress: float | None = None,
        max_progress: float | None = None,
        min_tier: DeployerMinTier | None = None,
        sort: AlmostBondedSort | None = None,
        include_stalled: bool | None = None,
        min_velocity: float | None = None,
        max_age_minutes: float | None = None,
        launchpad: str | Sequence[str] | None = None,
        limit: int | None = None,
    ) -> Any:
        """GET /v1/tokens/almost-bonded — tokens close to completing their curve.

        ``min_progress`` 60 to 99 percent (server default 80). ``sort``: progress
        (default), velocity (fastest first), eta (soonest first) or newest.
        ``include_stalled=False`` leaves out curves that have not moved for 5 minutes.
        ``min_velocity`` is in percentage points per minute. ``launchpad`` is one name
        or several, for example ``["pumpfun", "meteora-dbc"]``. ``limit`` 1 to 100,
        server default 25. Chains: solana, bnb, rh.
        """
        if blockchain not in ALMOST_BONDED_CHAINS:
            raise BadRequestError(
                f"Almost bonded tokens are not available for blockchain {blockchain!r}",
                code="invalid_parameter",
                parameter="blockchain",
                allowed=list(ALMOST_BONDED_CHAINS),
            )
        _one_of(min_tier, DEPLOYER_MIN_TIERS, "min_tier")
        _one_of(sort, ALMOST_BONDED_SORTS, "sort")
        return self._c._get(
            "/tokens/almost-bonded",
            {
                "blockchain": blockchain,
                "min_progress": min_progress,
                "max_progress": max_progress,
                "min_tier": min_tier,
                "sort": sort,
                "include_stalled": include_stalled,
                "min_velocity": min_velocity,
                "max_age_minutes": max_age_minutes,
                "launchpad": _csv(launchpad),
                "limit": limit,
            },
        )

    def snipers(
        self,
        *,
        blockchain: SniperChain,
        mint: str,
        status: SniperStatus | None = None,
        class_: SniperClass | None = None,
        sort: TokenSnipersSort | None = None,
        confirmed_only: bool | None = None,
        include: Literal["trades"] | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> Any:
        """GET /v1/tokens/snipers — the snipers of one token, and all of them summed up.

        ``status``: holding, bought_more, sold_partial, sold_all or unknown. ``class_``
        (sent as ``class``): block_0, under_1s or under_3s. ``sort``: rank (default, the
        order of the first buys), pnl, roi or hold. ``include="trades"`` adds every
        trade. ``limit`` 1 to 100, server default 50. Chains: solana, bnb, base, eth, rh.
        """
        _validate_sniper_chain(blockchain)
        _one_of(status, SNIPER_STATUSES, "status")
        _one_of(class_, SNIPER_CLASSES, "class")
        _one_of(sort, TOKEN_SNIPERS_SORTS, "sort")
        _one_of(include, ("trades",), "include")
        return self._c._get(
            "/tokens/snipers",
            {
                "blockchain": blockchain,
                "mint": mint,
                "status": status,
                "class": class_,
                "sort": sort,
                "confirmed_only": confirmed_only,
                "include": include,
                "limit": limit,
                "cursor": cursor,
            },
        )

    def first_buyers(
        self,
        *,
        blockchain: SniperChain,
        mint: str,
        role: FirstBuyerRole | None = None,
        status: SniperStatus | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> Any:
        """GET /v1/tokens/first-buyers — the first 100 buyers of a token.

        ``role``: deployer, sniper, same_block_group or early_buyer. ``limit`` 1 to 100,
        server default 100. Chains: solana, bnb, base, eth, rh.
        """
        _validate_sniper_chain(blockchain)
        _one_of(role, FIRST_BUYER_ROLES, "role")
        _one_of(status, SNIPER_STATUSES, "status")
        return self._c._get(
            "/tokens/first-buyers",
            {"blockchain": blockchain, "mint": mint, "role": role, "status": status,
             "limit": limit, "cursor": cursor},
        )

    def sniper_chart(
        self, *, blockchain: SniperChain, mint: str, interval: SniperChartInterval | None = None
    ) -> Any:
        """GET /v1/tokens/snipers/chart — supply held and volume traded by the snipers over time.

        ``interval``: 1s, 5s, 15s (default), 30s, 1m, 5m, 15m, 1h, 4h or 1d. At most 1000
        points, the newest ones.
        """
        _validate_sniper_chain(blockchain)
        _one_of(interval, SNIPER_CHART_INTERVALS, "interval")
        return self._c._get(
            "/tokens/snipers/chart",
            {"blockchain": blockchain, "mint": mint, "interval": interval},
        )

    def snipers_batch(self, *, blockchain: SniperChain, mints: Sequence[str]) -> Any:
        """POST /v1/tokens/snipers/batch — the sniper summary of up to 50 tokens.

        ``found`` is False for tokens that were not tracked since their launch.
        """
        _validate_sniper_chain(blockchain)
        tokens = _address_list(mints, SNIPERS_BATCH_MAX_MINTS, "mints")
        return self._c._post("/tokens/snipers/batch", {"blockchain": blockchain, "mints": tokens})


class TransactionsResource(_Resource):
    def latest(
        self,
        *,
        blockchain: Chain,
        type: WalletType,
        limit: int | None = None,
        mint: str | None = None,
    ) -> Any:
        """GET /v1/transactions/latest — most recent trades by tracked wallets."""
        _validate_chain_type(blockchain, type)
        return self._c._get(
            "/transactions/latest",
            {"blockchain": blockchain, "type": type, "limit": limit, "mint": mint},
        )

    def timerange(
        self,
        *,
        blockchain: Chain,
        type: WalletType,
        seconds: int | None = None,
        minutes: int | None = None,
        limit: int | None = None,
        mint: str | None = None,
    ) -> Any:
        """GET /v1/transactions/timerange — trades in the last N, capped at 60 minutes."""
        _validate_chain_type(blockchain, type)
        return self._c._get(
            "/transactions/timerange",
            {
                "blockchain": blockchain,
                "type": type,
                "seconds": seconds,
                "minutes": minutes,
                "limit": limit,
                "mint": mint,
            },
        )

    def movements(
        self,
        *,
        blockchain: Chain,
        type: WalletType,
        mint: str | None = None,
        seconds: int | None = None,
        minutes: int | None = None,
        category: str | Sequence[str],
        limit: int | None = None,
        cursor: str | None = None,
    ) -> Any:
        """GET /v1/transactions/latest, or /timerange with ``seconds`` or ``minutes``, with ``category``.

        Swaps, transfers, liquidity and other moves instead of trades, newest first, for
        kol and smart wallets. ``category`` is one of swap, transfer, liquidity, other, or
        a list of them. Maximum ``limit`` 200; page with ``cursor``.
        """
        _validate_chain_type(blockchain, type)
        query = {"blockchain": blockchain, "type": type, **_move_query(category, type),
                 "mint": mint, "limit": limit, "cursor": cursor}
        if seconds or minutes:
            return self._c._get(
                "/transactions/timerange", {**query, "seconds": seconds, "minutes": minutes}
            )
        return self._c._get("/transactions/latest", query)

    def iter_movements(self, *, max_pages: int = 100, **filters: Any) -> Any:
        """Every move over all pages. Same arguments as :meth:`movements`."""
        return self._iterate("movements", "movements", max_pages, filters)

    def count(
        self,
        *,
        blockchain: Chain,
        type: WalletType,
        seconds: int | None = None,
        minutes: int | None = None,
        hours: int | None = None,
        mint: str | None = None,
    ) -> Any:
        """GET /v1/transactions/count — trade count and unique wallets, up to 24h."""
        _validate_chain_type(blockchain, type)
        return self._c._get(
            "/transactions/count",
            {
                "blockchain": blockchain,
                "type": type,
                "seconds": seconds,
                "minutes": minutes,
                "hours": hours,
                "mint": mint,
            },
        )

    def volume(
        self,
        *,
        blockchain: Chain,
        type: WalletType,
        seconds: int | None = None,
        minutes: int | None = None,
        hours: int | None = None,
        mint: str | None = None,
    ) -> Any:
        """GET /v1/transactions/volume — volume in native currency and USD, up to 24h."""
        _validate_chain_type(blockchain, type)
        return self._c._get(
            "/transactions/volume",
            {
                "blockchain": blockchain,
                "type": type,
                "seconds": seconds,
                "minutes": minutes,
                "hours": hours,
                "mint": mint,
            },
        )


class SignalsResource(_Resource):
    def list(
        self,
        *,
        blockchain: Chain,
        type: WalletType,
        mode: SignalMode,
        limit: int | None = None,
        min_wallets: int | None = None,
        min_value: float | None = None,
        hours: float | None = None,
        kol: str | int | Sequence[int] | None = None,
        smart: str | int | Sequence[int] | None = None,
        kol_min_buy: float | None = None,
        kol_max_buy: float | None = None,
        kol_exit: str | int | Sequence[int] | None = None,
        smart_min_buy: float | None = None,
        smart_max_buy: float | None = None,
        smart_exit: str | int | Sequence[int] | None = None,
        include_wallets: str | Sequence[str] | None = None,
        exclude_wallets: str | Sequence[str] | None = None,
        min_win_rate: float | None = None,
        min_token_age: float | None = None,
        max_token_age: float | None = None,
        **gated: Any,
    ) -> Any:
        """GET /v1/signals — live clusters, entries and exits.

        ``min_wallets`` (server default 3) and ``hours`` (default 1) shape a cluster.

        Setting any of the filters below switches the server into gated mode, which
        applies an AND gate across wallet types:

        ``kol`` and ``smart`` are the wallet counts at which a signal fires, up to 3
        values, for example ``3`` or ``[2, 3, 5]``. ``*_min_buy`` and ``*_max_buy``
        limit how much a wallet bought in the native currency. ``*_exit`` flags an
        exit when so many wallets or fewer still hold, up to 2 values.
        ``include_wallets`` and ``exclude_wallets`` take addresses as a list.
        ``min_win_rate`` is in percent, ``min_token_age`` and ``max_token_age`` in hours.
        """
        _validate_chain_type(blockchain, type)
        params: dict[str, Any] = {
            "blockchain": blockchain,
            "type": type,
            "mode": mode,
            "limit": limit,
            "min_wallets": min_wallets,
            "min_value": min_value,
            "hours": hours,
            "kol": _csv(kol),
            "smart": _csv(smart),
            "kol_min_buy": kol_min_buy,
            "kol_max_buy": kol_max_buy,
            "kol_exit": _csv(kol_exit),
            "smart_min_buy": smart_min_buy,
            "smart_max_buy": smart_max_buy,
            "smart_exit": _csv(smart_exit),
            "include_wallets": _csv(include_wallets),
            "exclude_wallets": _csv(exclude_wallets),
            "min_win_rate": min_win_rate,
            "min_token_age": min_token_age,
            "max_token_age": max_token_age,
        }
        params.update(gated)
        return self._c._get("/signals", params)

    def history(
        self,
        *,
        blockchain: Chain,
        type: WalletType,
        days: int | str | None = None,
        limit: int | None = None,
        mode: SignalMode | None = None,
        min_wallets: int | None = None,
        kol: str | int | Sequence[int] | None = None,
        smart: str | int | Sequence[int] | None = None,
        kol_min_buy: float | None = None,
        kol_max_buy: float | None = None,
        kol_exit: str | int | Sequence[int] | None = None,
        smart_min_buy: float | None = None,
        smart_max_buy: float | None = None,
        smart_exit: str | int | Sequence[int] | None = None,
        include_wallets: str | Sequence[str] | None = None,
        exclude_wallets: str | Sequence[str] | None = None,
        min_win_rate: float | None = None,
        min_token_age: float | None = None,
        max_token_age: float | None = None,
        **gated: Any,
    ) -> Any:
        """GET /v1/signals/history — backtest over 7, 30 or 90 days, or "all".

        ``min_wallets`` (server default 3) is the size of a cluster. The gated filters
        are the same as in :meth:`list`.
        """
        _validate_chain_type(blockchain, type)
        params: dict[str, Any] = {
            "blockchain": blockchain,
            "type": type,
            "days": days,
            "limit": limit,
            "mode": mode,
            "min_wallets": min_wallets,
            "kol": _csv(kol),
            "smart": _csv(smart),
            "kol_min_buy": kol_min_buy,
            "kol_max_buy": kol_max_buy,
            "kol_exit": _csv(kol_exit),
            "smart_min_buy": smart_min_buy,
            "smart_max_buy": smart_max_buy,
            "smart_exit": _csv(smart_exit),
            "include_wallets": _csv(include_wallets),
            "exclude_wallets": _csv(exclude_wallets),
            "min_win_rate": min_win_rate,
            "min_token_age": min_token_age,
            "max_token_age": max_token_age,
        }
        params.update(gated)
        return self._c._get("/signals/history", params)


class AnalyticsResource(_Resource):
    def get(
        self,
        *,
        blockchain: Chain,
        type: WalletType,
        mode: AnalyticsMode,
        period: Period = "7d",
        limit: int | None = None,
    ) -> Any:
        """GET /v1/analytics — volume_trend, most_traded, win_rate or top_performers."""
        _validate_chain_type(blockchain, type)
        return self._c._get(
            "/analytics",
            {
                "blockchain": blockchain,
                "type": type,
                "mode": mode,
                "period": period,
                "limit": limit,
            },
        )


class BundleResource(_Resource):
    def get(self, *, mint: str, blockchain: str = "solana") -> Any:
        """GET /v1/bundle — snapshot of the bundle stream. Solana only."""
        if blockchain != "solana":
            raise BadRequestError(
                "The bundle endpoint is available for solana only",
                code="invalid_parameter",
                parameter="blockchain",
                allowed=["solana"],
            )
        return self._c._get("/bundle", {"blockchain": "solana", "mint": mint})


def _choices(value: str | Sequence[str] | None, allowed: Sequence[str], parameter: str) -> str | None:
    """One value, a comma separated string or a list, each from allowed. Joined for the query."""
    if value is None:
        return None
    items = value.split(",") if isinstance(value, str) else list(value)
    items = [v.strip() for v in items if v and v.strip()]
    for v in items:
        if v not in allowed:
            raise BadRequestError(
                f"Unknown {parameter} {v!r}",
                code="invalid_parameter",
                parameter=parameter,
                allowed=list(allowed),
            )
    return ",".join(items) or None


class CallsResource(_Resource):
    """The curated CabalSpy calls, the same ones posted in Discord.

    For calls as they happen, subscribe to ``stream="call"`` on the realtime client.
    To walk every page use ``client.pages("/calls", {...})``.
    """

    def list(
        self,
        *,
        blockchain: CallChain | Sequence[CallChain] | None = None,
        tier: CallTier | Sequence[CallTier] | None = None,
        since: str | int | None = None,
        until: str | int | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> Any:
        """GET /v1/calls — newest first, each with its 24 h performance.

        ``performance.status`` is "pending" for about two days, until the call has
        been measured. After that it also has the price 30 seconds, 1 minute, 5
        minutes and 1 hour after the call (``multiple_30s`` and so on). since and
        until take ISO 8601 or Unix seconds/milliseconds.
        """
        return self._c._get(
            "/calls",
            {
                "blockchain": _choices(blockchain, CALL_CHAINS, "blockchain"),
                "tier": _choices(tier, CALL_TIERS, "tier"),
                "since": since,
                "until": until,
                "limit": limit,
                "cursor": cursor,
            },
        )

    def iter_calls(self, *, max_pages: int = 100, **filters: Any) -> Any:
        """Every call over all pages. Same arguments as :meth:`list`."""
        return self._iterate("list", None, max_pages, filters)

    def stats(
        self,
        *,
        period: CallStatsPeriod = "7d",
        blockchain: CallChain | Sequence[CallChain] | None = None,
        tier: CallTier | Sequence[CallTier] | None = None,
    ) -> Any:
        """GET /v1/calls/stats — hit rates (2x, 5x, 10x within 24 h) per chain and tier."""
        if period not in CALL_STATS_PERIODS:
            raise BadRequestError(
                f"Unknown period {period!r}",
                code="invalid_parameter",
                parameter="period",
                allowed=list(CALL_STATS_PERIODS),
            )
        return self._c._get(
            "/calls/stats",
            {
                "period": period,
                "blockchain": _choices(blockchain, CALL_CHAINS, "blockchain"),
                "tier": _choices(tier, CALL_TIERS, "tier"),
            },
        )


class DeployersResource(_Resource):
    """Token deployers (the wallets that create tokens): tier, bond rate, launches, rugs.

    Chains: solana, bnb, base, eth, rh. The tiers from bond history exist on solana,
    bnb and rh; on base and eth a deployer is "unrated" or "rugger". To start from a token instead of a wallet,
    use ``client.tokens.deployer(blockchain=..., mint=...)``. For launches,
    migrations and dev trades as they happen, subscribe to ``stream="deployer"`` on
    the realtime client or use ``client.webhooks``. ``iter_tokens``,
    ``iter_activity``, ``iter_leaderboard`` and ``iter_feed`` walk every page.

    Timestamps on these routes are ISO 8601 UTC; :func:`parse_api_date` reads them.
    """

    def profile(self, *, blockchain: DeployerChain, address: str) -> Any:
        """GET /v1/deployers/profile — everything about a deployer in one call.

        ``quality`` (tier, confidence, reasons), ``launch_stats``, ``bonding_stats``
        (with the rug numbers), ``streaks``, ``after_bond_stats``, ``performance``,
        ``trading_stats``, ``creator_fees``, ``fee_sharing_stats``, ``funding`` and
        ``tracked_wallets``. Deployers the server has not seen before are loaded on
        the first request, so that call can take a second longer. ``pending`` names
        the parts that were still loading: ask again after a few seconds.
        """
        _validate_deployer_chain(blockchain)
        return self._c._get("/deployers/profile", {"blockchain": blockchain, "address": address})

    def tokens(
        self,
        *,
        blockchain: DeployerChain,
        address: str,
        status: DeployerTokenStatus | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> Any:
        """GET /v1/deployers/tokens — every token a deployer created, newest first.

        ``status``: all (default), migrated, bonding, unconfirmed, unknown (the curve
        cannot be checked on chain), no_curve (starts directly in a DEX pool) or
        no_launchpad.
        ``limit`` 1 to 100, server default 20. For pages, pass ``cursor`` from
        ``pagination.next_cursor`` (``get_raw`` / ``pages`` return the envelope).
        """
        _validate_deployer_chain(blockchain)
        _one_of(status, DEPLOYER_TOKEN_STATUSES, "status")
        return self._c._get(
            "/deployers/tokens",
            {"blockchain": blockchain, "address": address, "status": status,
             "limit": limit, "cursor": cursor},
        )

    def iter_tokens(self, *, max_pages: int = 100, **filters: Any) -> Any:
        """Every token over all pages. Same arguments as :meth:`tokens`."""
        return self._iterate("tokens", "tokens", max_pages, filters)

    def activity(
        self,
        *,
        blockchain: DeployerChain,
        address: str,
        types: DeployerActivityType | Sequence[DeployerActivityType] | None = None,
        mint: str | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> Any:
        """GET /v1/deployers/activity — a deployer's timeline, newest first.

        ``types`` is one event type, a list or a comma separated string of launch,
        migration, dev_buy, dev_sell, dev_transfer_in, dev_transfer_out and
        fee_claim; omit it for all. ``mint`` limits events to one token and reads
        the dev's trades in it in full. ``limit`` 1 to 200, server default 50.
        """
        _validate_deployer_chain(blockchain)
        return self._c._get(
            "/deployers/activity",
            {
                "blockchain": blockchain,
                "address": address,
                "types": _choices(types, DEPLOYER_ACTIVITY_TYPES, "types"),
                "mint": mint,
                "limit": limit,
                "cursor": cursor,
            },
        )

    def iter_activity(self, *, max_pages: int = 100, **filters: Any) -> Any:
        """Every event over all pages. Same arguments as :meth:`activity`."""
        return self._iterate("activity", "events", max_pages, filters)

    def history(
        self,
        *,
        blockchain: DeployerChain,
        address: str,
        days: int | None = None,
        date: str | None = None,
    ) -> Any:
        """GET /v1/deployers/history — how a deployer's rating developed.

        One entry per day in ``history`` plus ``tier_changes``. ``days`` 1 to 365,
        server default 30. With ``date`` ("2026-12-01") the answer has only ``record``,
        the numbers as of the end of that day in UTC, with the reasons for the tier.
        """
        _validate_deployer_chain(blockchain)
        return self._c._get(
            "/deployers/history",
            {"blockchain": blockchain, "address": address, "days": days, "date": date},
        )

    def linked(
        self, *, blockchain: DeployerChain, address: str, limit: int | None = None
    ) -> Any:
        """GET /v1/deployers/linked — other deployers connected by funding.

        ``relation`` is same_funding_source, funded_this_deployer or
        funded_by_this_deployer; ``group`` sums up all linked wallets. Shared funding
        is a strong hint, not proof that one person runs both wallets. ``limit`` 1 to
        50, server default 25.
        """
        _validate_deployer_chain(blockchain)
        return self._c._get(
            "/deployers/linked", {"blockchain": blockchain, "address": address, "limit": limit}
        )

    def best_tokens(
        self,
        *,
        blockchain: DeployerChain,
        period: DeployerPeriod | None = None,
        tier: BestTokensTier | Sequence[BestTokensTier] | None = None,
        sort: BestTokensSort | None = None,
        include_rugged: bool | None = None,
        limit: int | None = None,
    ) -> Any:
        """GET /v1/deployers/best-tokens — the best bonded tokens of rated deployers.

        ``period``: bonded within 7d (default), 30d, 90d or all. ``tier``: one or more
        of elite, good, moderate and rising, or all; server default elite and good.
        ``sort``: ath (default), multiple (all-time high against the start market cap)
        or after_bond (peak against the market cap at the bond). Tokens that rugged are
        left out unless ``include_rugged=True``. ``limit`` 1 to 100, server default 20.
        """
        _validate_deployer_chain(blockchain)
        _one_of(period, DEPLOYER_PERIODS, "period")
        _one_of(sort, BEST_TOKENS_SORTS, "sort")
        return self._c._get(
            "/deployers/best-tokens",
            {
                "blockchain": blockchain,
                "period": period,
                "tier": _choices(tier, BEST_TOKENS_TIERS, "tier"),
                "sort": sort,
                "include_rugged": include_rugged,
                "limit": limit,
            },
        )

    def stats(
        self, *, blockchain: DeployerChain, period: DeployerStatsPeriod | None = None
    ) -> Any:
        """GET /v1/deployers/stats — launch statistics of a whole chain.

        Launches, bond rate, rug rate, what happens after the bond, deployers per tier
        and a comparison of launchpads. ``period``: tokens launched within 24h, 7d
        (default), 30d or all.
        """
        _validate_deployer_chain(blockchain)
        _one_of(period, DEPLOYER_STATS_PERIODS, "period")
        return self._c._get("/deployers/stats", {"blockchain": blockchain, "period": period})

    def leaderboard(
        self,
        *,
        blockchain: DeployerChain,
        sort: DeployerSort | None = None,
        period: DeployerPeriod | None = None,
        tier: DeployerTier | Sequence[DeployerTier] | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> Any:
        """GET /v1/deployers/leaderboard — the best deployers on a chain.

        ``sort``: tier (default; tier, then migrations), migrated, bond_rate or
        recent. ``period``: 7d, 30d (default), 90d or all; only deployers who
        launched in the period are ranked. ``tier`` filters to one or more tiers.
        ``limit`` 1 to 100, server default 50. Refreshed about every 10 minutes. A
        ``cursor`` is valid for 30 minutes and pages through the first 1000 deployers.
        """
        _validate_deployer_chain(blockchain)
        _one_of(sort, DEPLOYER_SORTS, "sort")
        _one_of(period, DEPLOYER_PERIODS, "period")
        return self._c._get(
            "/deployers/leaderboard",
            {
                "blockchain": blockchain,
                "sort": sort,
                "period": period,
                "tier": _choices(tier, DEPLOYER_TIERS, "tier"),
                "limit": limit,
                "cursor": cursor,
            },
        )

    def iter_leaderboard(self, *, max_pages: int = 100, **filters: Any) -> Any:
        """Every ranked deployer over all pages. Same arguments as :meth:`leaderboard`."""
        return self._iterate("leaderboard", "leaderboard", max_pages, filters)

    def feed(
        self,
        *,
        blockchain: DeployerChain,
        event: DeployerFeedEvent | None = None,
        min_tier: DeployerMinTier | None = None,
        include_instant: bool | None = None,
        limit: int | None = None,
        cursor: str | None = None,
        launchpad: str | None = None,
        min_kols: int | None = None,
        min_ath_usd: float | None = None,
        from_: str | None = None,
        to: str | None = None,
    ) -> Any:
        """GET /v1/deployers/feed — recent launches and migrations on a chain.

        ``event``: all (default), launch or migration. ``min_tier`` keeps deployers
        at that tier or better (elite, good, moderate, rising, cold, new; all for
        everyone). ``launchpad`` keeps one launchpad, for example "pumpfun";
        ``min_kols`` tokens that so many tracked KOL wallets bought; ``min_ath_usd``
        tokens whose highest market cap reached that value. ``from_`` and ``to`` take a
        date ("2026-12-20") or a time ("2026-12-20T10:00:00Z") in UTC; ``from_`` is sent
        as ``from``, which is a reserved word in Python. ``include_instant`` is kept for
        compatibility: every proven bond is listed. ``limit`` 1 to 100, server default
        20. With rare filters a page can be empty while more pages follow, so go on
        with the cursor or use :meth:`iter_feed`.
        """
        _validate_deployer_chain(blockchain)
        _one_of(event, DEPLOYER_FEED_EVENTS, "event")
        _one_of(min_tier, DEPLOYER_MIN_TIERS, "min_tier")
        return self._c._get(
            "/deployers/feed",
            {
                "blockchain": blockchain,
                "event": event,
                "min_tier": min_tier,
                "launchpad": launchpad,
                "min_kols": min_kols,
                "min_ath_usd": min_ath_usd,
                "from": from_,
                "to": to,
                "include_instant": include_instant,
                "limit": limit,
                "cursor": cursor,
            },
        )

    def iter_feed(self, *, max_pages: int = 100, **filters: Any) -> Any:
        """Every event over all pages. Same arguments as :meth:`feed`."""
        return self._iterate("feed", "events", max_pages, filters)

    def snipers(
        self,
        *,
        blockchain: SniperChain,
        address: str,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> Any:
        """GET /v1/deployers/snipers — wallets that snipe this dev again and again.

        ``address`` is the deployer wallet. ``limit`` 1 to 100, server default 50.
        """
        _validate_sniper_chain(blockchain)
        return self._c._get(
            "/deployers/snipers",
            {"blockchain": blockchain, "address": address, "limit": limit, "cursor": cursor},
        )


class SnipersResource(_Resource):
    """Snipers: wallets whose first buy of a token lands within 3 seconds of its first
    trade (eth: in the launch block) for at least $1. Every later trade of the wallet in
    that token is tracked too.

    Chains: solana, bnb, base, eth, rh. Tracking started on 2026-12-29, so longer
    periods only hold data since then (``coverage.tracking_since``). PnL is proceeds
    minus invested of the tracked trades; None means not known. ``confirmed_sniper``:
    at least 10 snipes at 10 different devs within 30 days.

    Per token: ``client.tokens.snipers``, ``first_buyers``, ``sniper_chart`` and
    ``snipers_batch``. Per dev: ``client.deployers.snipers``. Any wallet:
    ``client.wallets.classify``. For events as they happen, subscribe to
    ``stream="sniper"`` on the realtime client or use ``client.webhooks``.
    ``iter_leaderboard``, ``iter_snipes`` and ``iter_activity`` walk every page.
    """

    def leaderboard(
        self,
        *,
        blockchain: SniperChain,
        period: SniperPeriod | None = None,
        sort: SniperSort | None = None,
        min_snipes: int | None = None,
        min_win_rate: float | None = None,
        min_pnl_usd: float | None = None,
        min_volume_usd: float | None = None,
        max_median_hold_seconds: float | None = None,
        launchpad: str | None = None,
        exclude_kol: bool | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> Any:
        """GET /v1/snipers/leaderboard — the best snipers of a chain.

        ``period``: 1d, 7d, 30d (default) or all. ``sort``: realized_pnl (default),
        net_pnl, roi, win_rate, snipes or volume. ``exclude_kol=True`` leaves out tracked
        KOL wallets. ``limit`` 1 to 100, server default 50. Recalculated every few
        minutes, see ``generated_at``.
        """
        _validate_sniper_chain(blockchain)
        _one_of(period, SNIPER_PERIODS, "period")
        _one_of(sort, SNIPER_SORTS, "sort")
        return self._c._get(
            "/snipers/leaderboard",
            {
                "blockchain": blockchain,
                "period": period,
                "sort": sort,
                "min_snipes": min_snipes,
                "min_win_rate": min_win_rate,
                "min_pnl_usd": min_pnl_usd,
                "min_volume_usd": min_volume_usd,
                "max_median_hold_seconds": max_median_hold_seconds,
                "launchpad": launchpad,
                "exclude_kol": exclude_kol,
                "limit": limit,
                "cursor": cursor,
            },
        )

    def iter_leaderboard(self, *, max_pages: int = 100, **filters: Any) -> Any:
        """Every ranked sniper over all pages. Same arguments as :meth:`leaderboard`."""
        return self._iterate("leaderboard", "leaderboard", max_pages, filters)

    def profile(
        self, *, blockchain: SniperChain, address: str, period: SniperPeriod | None = None
    ) -> Any:
        """GET /v1/snipers/profile — speed, holding time, size, results and origin of a sniper.

        ``period``: 1d, 7d, 30d (default) or all. A wallet that was never seen as a
        sniper on the chain raises ``NotFoundError`` (``sniper_not_found``).
        """
        _validate_sniper_chain(blockchain)
        _one_of(period, SNIPER_PERIODS, "period")
        return self._c._get(
            "/snipers/profile", {"blockchain": blockchain, "address": address, "period": period}
        )

    def snipes(
        self,
        *,
        blockchain: SniperChain,
        address: str,
        period: SniperPeriod | None = None,
        status: SniperStatus | None = None,
        class_: SniperClass | None = None,
        launchpad: str | None = None,
        deployer: str | None = None,
        min_invested_usd: float | None = None,
        sort: SnipesSort | None = None,
        include: Literal["trades"] | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> Any:
        """GET /v1/snipers/snipes — every token the wallet sniped, with entry, totals,
        holding and PnL.

        ``period`` default all. ``status``: holding, bought_more, sold_partial, sold_all
        or unknown. ``class_``: block_0, under_1s or under_3s; it is sent as ``class``,
        which is a reserved word in Python. ``deployer`` keeps the tokens of one dev.
        ``sort``: time (default, newest first), pnl, roi or hold. ``include="trades"``
        adds every trade. ``limit`` 1 to 100, server default 50.
        """
        _validate_sniper_chain(blockchain)
        _one_of(period, SNIPER_PERIODS, "period")
        _one_of(status, SNIPER_STATUSES, "status")
        _one_of(class_, SNIPER_CLASSES, "class")
        _one_of(sort, SNIPES_SORTS, "sort")
        _one_of(include, ("trades",), "include")
        return self._c._get(
            "/snipers/snipes",
            {
                "blockchain": blockchain,
                "address": address,
                "period": period,
                "status": status,
                "class": class_,
                "launchpad": launchpad,
                "deployer": deployer,
                "min_invested_usd": min_invested_usd,
                "sort": sort,
                "include": include,
                "limit": limit,
                "cursor": cursor,
            },
        )

    def iter_snipes(self, *, max_pages: int = 100, **filters: Any) -> Any:
        """Every snipe over all pages. Same arguments as :meth:`snipes`."""
        return self._iterate("snipes", "snipes", max_pages, filters)

    def activity(
        self,
        *,
        blockchain: SniperChain,
        address: str | None = None,
        mint: str | None = None,
        deployer: str | None = None,
        type: SniperActivityType | None = None,
        min_value_usd: float | None = None,
        since: str | int | None = None,
        until: str | int | None = None,
        confirmed_only: bool | None = None,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> Any:
        """GET /v1/snipers/activity — buys and sells of snipers, newest first.

        All snipers of the chain, or one wallet (``address``), one token (``mint``) or
        the tokens of one dev (``deployer``). ``type``: buy, sell, snipe, sniper_buy,
        sniper_sell or sniper_exit. ``since`` and ``until`` take an ISO 8601 date or time
        (UTC) or Unix milliseconds. ``limit`` 1 to 100, server default 50.
        """
        _validate_sniper_chain(blockchain)
        _one_of(type, SNIPER_ACTIVITY_TYPES, "type")
        return self._c._get(
            "/snipers/activity",
            {
                "blockchain": blockchain,
                "address": address,
                "mint": mint,
                "deployer": deployer,
                "type": type,
                "min_value_usd": min_value_usd,
                "since": since,
                "until": until,
                "confirmed_only": confirmed_only,
                "limit": limit,
                "cursor": cursor,
            },
        )

    def iter_activity(self, *, max_pages: int = 100, **filters: Any) -> Any:
        """Every event over all pages. Same arguments as :meth:`activity`."""
        return self._iterate("activity", "events", max_pages, filters)

    def calendar(
        self,
        *,
        blockchain: SniperChain,
        address: str,
        from_: str | None = None,
        to: str | None = None,
    ) -> Any:
        """GET /v1/snipers/calendar — results of one wallet day by day (UTC).

        ``from_`` and ``to`` are days like "2026-12-29"; default the last 30 days.
        ``from_`` is sent as ``from``, which is a reserved word in Python.
        """
        _validate_sniper_chain(blockchain)
        return self._c._get(
            "/snipers/calendar",
            {"blockchain": blockchain, "address": address, "from": from_, "to": to},
        )

    def linked(
        self,
        *,
        blockchain: SniperChain,
        address: str,
        limit: int | None = None,
        cursor: str | None = None,
    ) -> Any:
        """GET /v1/snipers/linked — snipers that probably belong together.

        ``link_reasons``: same_private_funder or buys_together. A strong hint, not proof
        of the same person. ``limit`` 1 to 100, server default 50.
        """
        _validate_sniper_chain(blockchain)
        return self._c._get(
            "/snipers/linked",
            {"blockchain": blockchain, "address": address, "limit": limit, "cursor": cursor},
        )

    def stats(self, *, blockchain: SniperChain, period: SniperPeriod | None = None) -> Any:
        """GET /v1/snipers/stats — how many launches of a chain get sniped, and how the
        snipers do. ``period``: 1d (default), 7d, 30d or all.
        """
        _validate_sniper_chain(blockchain)
        _one_of(period, SNIPER_PERIODS, "period")
        return self._c._get("/snipers/stats", {"blockchain": blockchain, "period": period})


class WebhooksResource(_Resource):
    """Webhooks: a signed HTTPS call. Type deployer (default) for launches, migrations,
    almost bonded tokens and rugs, type sniper for the trades of one sniper wallet.

    Managing webhooks is free, each delivered event costs 1 credit. An account can have
    10 webhooks. The public demo and pay per call cannot use them. Check incoming calls
    with :func:`~cabalspy.verify_webhook_signature`.
    """

    @staticmethod
    def _path(id: str, action: str = "") -> str:
        if not id:
            raise BadRequestError("id must not be empty", code="missing_parameter", parameter="id")
        return f"/webhooks/{quote(id, safe='')}{action}"

    @staticmethod
    def _body(fields: Mapping[str, Any], kind: str | None = None) -> dict[str, Any]:
        """The JSON body: checked, with lists as lists and without None.

        ``kind`` is only known on create. An update may carry the events of either type.
        """
        body = {key: value for key, value in fields.items() if value is not None}
        foreign = {"sniper": ("min_tier", "deployers"), "deployer": ("address",)}.get(kind or "", ())
        for name in foreign:
            if name in body:
                raise BadRequestError(
                    f"{name} is not used by {kind} webhooks", code="invalid_parameter", parameter=name
                )
        events: tuple[str, ...] = (
            SNIPER_EVENTS if kind == "sniper"
            else WEBHOOK_EVENTS if kind == "deployer"
            else (*WEBHOOK_EVENTS, *SNIPER_EVENTS)
        )
        for name, allowed in (("events", events), ("chains", DEPLOYER_CHAINS)):
            if name in body:
                joined = _choices(body[name], ("all", *allowed), name)
                if joined is None:
                    raise BadRequestError(
                        f"{name} must not be empty", code="invalid_parameter", parameter=name,
                        allowed=["all", *allowed],
                    )
                body[name] = joined.split(",")
        _one_of(body.get("min_tier"), DEPLOYER_MIN_TIERS, "min_tier")
        _one_of(body.get("status"), WEBHOOK_STATUSES, "status")
        if "deployers" in body:
            wallets = body["deployers"]
            wallets = [wallets] if isinstance(wallets, str) else list(wallets)
            if len(wallets) > WEBHOOK_MAX_DEPLOYERS:
                raise BadRequestError(
                    f"At most {WEBHOOK_MAX_DEPLOYERS} deployers per webhook, received {len(wallets)}",
                    code="invalid_parameter",
                    parameter="deployers",
                )
            body["deployers"] = wallets
        return body

    def create(
        self,
        *,
        url: str,
        type: WebhookType | None = None,
        address: str | None = None,
        events: (
            WebhookEvent | SniperEvent | Literal["all"]
            | Sequence[WebhookEvent] | Sequence[SniperEvent] | None
        ) = None,
        chains: DeployerChain | Literal["all"] | Sequence[DeployerChain] | None = None,
        min_tier: DeployerMinTier | None = None,
        deployers: Sequence[str] | None = None,
        label: str | None = None,
    ) -> Any:
        """POST /v1/webhooks — create a webhook.

        The answer has the ``id`` and the signing ``secret``. The secret is shown only
        here, so store it. ``url`` must use https and a public domain. ``events``:
        launch, migration (server default), almost_bonded, rug, or "all". ``chains``:
        solana (server default), bnb, base, eth, rh, or "all". ``deployers`` limits it
        to up to 500 wallets.

        ``type="sniper"`` follows exactly one sniper wallet, given as ``address``. Its
        ``events``: snipe, sniper_buy, sniper_sell, sniper_exit (server default all four).
        ``chains`` default to solana for a Solana address and to bnb, base, eth and rh for
        a 0x address. ``min_tier`` and ``deployers`` are not used. The type cannot be
        changed later. For many wallets use the sniper stream.

        Not retried after a network or server error, because that could create a second
        webhook. Check :meth:`list` before you try again.
        """
        if not url:
            raise BadRequestError("url must not be empty", code="missing_parameter", parameter="url")
        _one_of(type, WEBHOOK_TYPES, "type")
        if type == "sniper" and not address:
            raise BadRequestError(
                "address must not be empty", code="missing_parameter", parameter="address"
            )
        return self._c._write("POST", "/webhooks", self._body({
            "type": type, "url": url, "address": address, "events": events, "chains": chains,
            "min_tier": min_tier, "deployers": deployers, "label": label,
        }, type or "deployer"))

    def list(self) -> Any:
        """GET /v1/webhooks — your webhooks with status and counters, without secrets."""
        return self._c._get("/webhooks")

    def get(self, id: str) -> Any:
        """GET /v1/webhooks/{id} — one webhook with its last 50 deliveries."""
        return self._c._get(self._path(id))

    def update(
        self,
        id: str,
        *,
        url: str | None = None,
        address: str | None = None,
        events: (
            WebhookEvent | SniperEvent | Literal["all"]
            | Sequence[WebhookEvent] | Sequence[SniperEvent] | None
        ) = None,
        chains: DeployerChain | Literal["all"] | Sequence[DeployerChain] | None = None,
        min_tier: DeployerMinTier | None = None,
        deployers: Sequence[str] | None = None,
        label: str | None = None,
        status: WebhookStatus | None = None,
    ) -> Any:
        """PATCH /v1/webhooks/{id} — change a webhook. Only what you pass changes.

        ``status="paused"`` stops it, ``status="active"`` starts it again, also after it
        was switched off because of failed deliveries. ``deployers=[]`` removes the
        wallet filter. ``address`` lets a sniper webhook follow another wallet.
        """
        body = self._body({
            "url": url, "address": address, "events": events, "chains": chains, "min_tier": min_tier,
            "deployers": deployers, "label": label, "status": status,
        })
        if not body:
            raise BadRequestError("Nothing to change", code="missing_parameter")
        return self._c._write("PATCH", self._path(id), body)

    def delete(self, id: str) -> Any:
        """DELETE /v1/webhooks/{id} — delete a webhook."""
        return self._c._write("DELETE", self._path(id))

    def test(self, id: str) -> Any:
        """POST /v1/webhooks/{id}/test — send a recent real event, marked ``test: true``.

        Free of charge. ``delivered`` says whether your address answered with 2xx.
        """
        return self._c._write("POST", self._path(id, "/test"))

    def rotate_secret(self, id: str) -> Any:
        """POST /v1/webhooks/{id}/rotate-secret — create a new signing secret.

        The answer has the new ``secret``. The old one stops working at once.
        """
        return self._c._write("POST", self._path(id, "/rotate-secret"))


# ═══════════════════════════════════════════════════════════════════════════
#  CLIENTS
# ═══════════════════════════════════════════════════════════════════════════


class _BaseClient:
    def __init__(
        self,
        api_key: str | None = None,
        *,
        base_url: str | None = None,
        ws_url: str | None = None,
        timeout: float = 30.0,
        max_retries: int = 2,
        headers: Mapping[str, str] | None = None,
        pays_per_call: bool = False,
    ) -> None:
        key = api_key or os.environ.get("CABALSPY_API_KEY")
        if not key and not pays_per_call:
            raise CabalSpyError(
                "Missing credentials. Pass api_key=, set CABALSPY_API_KEY, or hand in an "
                "http_client that pays per call with x402. To try the API without signing "
                "up use CabalSpy.demo(); a free test key is at https://apidashboard.cabalspy.xyz/",
                code="missing_api_key",
            )
        self._api_key = key or ""

        #: True when requests are paid per call rather than authenticated by key.
        self.pays_per_call = bool(pays_per_call and not key)
        self.base_url = (base_url or os.environ.get("CABALSPY_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        self.ws_url = (ws_url or os.environ.get("CABALSPY_WS_URL") or DEFAULT_WS_URL).rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
        self._extra_headers = dict(headers or {})
        #: Rate limit state from the most recent request.
        self.last_rate_limit = RateLimit()
        #: The ``demo`` object from the most recent response, None unless using the demo key.
        self.last_demo: dict[str, Any] | None = None
        #: Credits the most recent request cost, None when the server did not say.
        self.last_credits_charged: int | None = None

        self.system = SystemResource(self)
        self.wallets = WalletsResource(self)
        self.tokens = TokensResource(self)
        self.transactions = TransactionsResource(self)
        self.signals = SignalsResource(self)
        self.analytics = AnalyticsResource(self)
        self.bundle = BundleResource(self)
        self.calls = CallsResource(self)
        self.deployers = DeployersResource(self)
        self.snipers = SnipersResource(self)
        self.webhooks = WebhooksResource(self)

    @property
    def is_demo(self) -> bool:
        """True when this client authenticates with the public demo key."""
        return self._api_key == DEMO_API_KEY

    # ── plumbing shared by both clients ──────────────────────────────────

    def _request_headers(self, json_body: bool) -> dict[str, str]:
        headers = {
            "Accept": "application/json",
            "User-Agent": f"cabalspy-python/{SDK_VERSION}",
        }
        # Omitted when paying per call: an empty bearer token is rejected before
        # the server ever offers a price, so the payment flow never starts.
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        if json_body:
            headers["Content-Type"] = "application/json"
        headers.update(self._extra_headers)
        return headers

    def _interpret(self, response: httpx.Response, method: str, path: str) -> Envelope:
        """Turns an HTTP response into an Envelope, or raises the right error."""
        rate_limit = RateLimit(
            _int_header(response.headers, "X-RateLimit-Limit"),
            _int_header(response.headers, "X-RateLimit-Remaining"),
            _int_header(response.headers, "X-RateLimit-Reset"),
        )
        self.last_rate_limit = rate_limit
        self.last_credits_charged = _int_header(response.headers, "X-Credits-Charged")

        try:
            parsed: Any = response.json() if response.content else None
        except ValueError:
            parsed = None

        if response.status_code >= 400:
            body = parsed.get("error") if isinstance(parsed, dict) else None
            # demo_limit_reached carries its upgrade links next to error, not inside it.
            upgrade = parsed.get("upgrade") if isinstance(parsed, dict) else None
            raise error_from_status(
                response.status_code,
                body if isinstance(body, dict) else None,
                rate_limit,
                _int_header(response.headers, "Retry-After"),
                f"HTTP {response.status_code} on {method} {path}",
                upgrade=upgrade if isinstance(upgrade, dict) else None,
            )

        if not isinstance(parsed, dict) or "data" not in parsed:
            raise InvalidResponseError(
                f"Unexpected response shape on {method} {path}: no data field",
                status=response.status_code,
                code="invalid_response",
                rate_limit=rate_limit,
            )

        demo = parsed.get("demo")
        self.last_demo = demo if isinstance(demo, dict) else None
        return Envelope(
            parsed["data"],
            parsed.get("pagination"),
            parsed.get("meta") or {},
            rate_limit,
            response.status_code,
            self.last_demo,
            self.last_credits_charged,
        )

    def _connection_error(self, exc: Exception, method: str, path: str) -> APIConnectionError:
        if isinstance(exc, httpx.TimeoutException):
            return APIConnectionError(
                f"Request timed out after {self.timeout}s: {method} {path}", code="timeout"
            )
        return APIConnectionError(f"Network error: {exc}", code="connection_error")

    # Overridden by the concrete clients.
    def _get(self, path: str, params: Mapping[str, Any] | None = None) -> Any:  # pragma: no cover
        raise NotImplementedError

    def _post(self, path: str, body: Any) -> Any:  # pragma: no cover
        raise NotImplementedError

    def _write(self, method: str, path: str, body: Any = None) -> Any:  # pragma: no cover
        raise NotImplementedError

    def _items(  # pragma: no cover
        self, path: str, params: Mapping[str, Any], key: str | None, max_pages: int
    ) -> Any:
        raise NotImplementedError

    def _get_plain(self, path: str) -> Any:  # pragma: no cover
        raise NotImplementedError

    def websocket_url(self) -> str:
        """The gateway URL including the auth query parameter."""
        return f"{self.ws_url}/?apiKey={quote(self._api_key, safe='')}"


class CabalSpy(_BaseClient):
    """Synchronous client.

        from cabalspy import CabalSpy

        client = CabalSpy()                      # reads CABALSPY_API_KEY
        wallet = client.wallets.lookup("As7H...")
    """

    def __init__(self, api_key: str | None = None, **kwargs: Any) -> None:
        http_client = kwargs.pop("http_client", None)
        # A caller-supplied client may be one that pays for 402 responses, which
        # is what makes an API key optional.
        kwargs.setdefault("pays_per_call", http_client is not None)
        super().__init__(api_key, **kwargs)
        self._http = http_client or httpx.Client(timeout=self.timeout)
        self._owns_http = http_client is None

    @classmethod
    def demo(cls, **options: Any) -> "CabalSpy":
        """A client on the public demo key, no sign up needed.

        20 requests per IP per UTC day shared with the websocket, data 15 minutes
        delayed, at most 5 rows per list. Takes the same options as the constructor.
        A spent budget raises :class:`DemoLimitError`.
        """
        options.pop("api_key", None)
        return cls(DEMO_API_KEY, **options)

    def __enter__(self) -> "CabalSpy":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    def close(self) -> None:
        if self._owns_http:
            self._http.close()

    def _send(
        self, method: str, path: str, params: Any = None, body: Any = None, *, repeatable: bool = True
    ) -> Envelope:
        url = f"{self.base_url}{path if path.startswith('/') else '/' + path}"
        last: BaseException | None = None
        for attempt in range(self.max_retries + 1):
            if attempt:
                time.sleep(_backoff(attempt, last))
            try:
                response = self._http.request(
                    method,
                    url,
                    params=_clean_params(params),
                    json=body,
                    headers=self._request_headers(body is not None),
                )
            except httpx.HTTPError as exc:
                last = self._connection_error(exc, method, path)
                if not repeatable:
                    raise last from exc
                continue
            try:
                return self._interpret(response, method, path)
            except CabalSpyError as exc:
                # A 429 was refused before anything happened, so it is always safe to repeat.
                again = is_retryable(exc) and (repeatable or isinstance(exc, RateLimitError))
                if again and attempt < self.max_retries:
                    last = exc
                    continue
                raise
        raise last or APIConnectionError(f"Request failed: {method} {path}")

    def _get(self, path: str, params: Mapping[str, Any] | None = None) -> Any:
        return self._send("GET", path, params=params).data

    def _post(self, path: str, body: Any) -> Any:
        return self._send("POST", path, body=body).data

    def _write(self, method: str, path: str, body: Any = None) -> Any:
        return self._send(method, path, body=body, repeatable=method != "POST").data

    def _items(
        self, path: str, params: Mapping[str, Any], key: str | None, max_pages: int
    ) -> Iterator[Any]:
        for page in self.pages(path, params, max_pages=max_pages):
            yield from (page.data if key is None else page.data.get(key)) or ()

    def _get_plain(self, path: str) -> Any:
        """For /health and /meta, which answer without the success/data envelope."""
        response = self._http.get(
            f"{self.base_url}{path}", headers=self._request_headers(False)
        )
        if response.status_code >= 400:
            raise error_from_status(
                response.status_code, None, RateLimit(), None,
                f"HTTP {response.status_code} on GET {path}",
            )
        parsed = response.json()
        return parsed.get("data", parsed) if isinstance(parsed, dict) else parsed

    def get_raw(self, path: str, params: Mapping[str, Any] | None = None) -> Envelope:
        """Escape hatch: any GET, returning the full envelope."""
        return self._send("GET", path, params=params)

    def post_raw(self, path: str, body: Any) -> Envelope:
        """Escape hatch: any POST, returning the full envelope."""
        return self._send("POST", path, body=body)

    def pages(
        self, path: str, params: Mapping[str, Any] | None = None, *, max_pages: int = 100
    ) -> Iterator[Envelope]:
        """Walks a cursor paginated route and yields whole pages.

        Pages are yielded rather than individual items because the key holding the
        array differs from endpoint to endpoint. /wallets/history nests its
        pagination inside ``data`` instead of on the envelope; both are handled.
        """
        query = dict(params or {})
        cursor = query.pop("cursor", None)
        for _ in range(max_pages):
            page = self._send("GET", path, params={**query, "cursor": cursor})
            inner = page.data.get("pagination") if isinstance(page.data, dict) else None
            pagination = page.pagination or inner
            page.pagination = pagination
            yield page
            if not pagination or not pagination.get("has_more"):
                return
            cursor = pagination.get("next_cursor")
            if not cursor:
                return

    def realtime(self, **kwargs: Any) -> Any:
        """Opens an async realtime client. The gateway is async only."""
        from ._realtime import CabalSpyRealtime

        return CabalSpyRealtime(self.ws_url, self._api_key, **kwargs)


class AsyncCabalSpy(_BaseClient):
    """Asynchronous client.

        from cabalspy import AsyncCabalSpy

        async with AsyncCabalSpy() as client:
            wallet = await client.wallets.lookup("As7H...")
    """

    def __init__(self, api_key: str | None = None, **kwargs: Any) -> None:
        http_client = kwargs.pop("http_client", None)
        # A caller-supplied client may be one that pays for 402 responses, which
        # is what makes an API key optional.
        kwargs.setdefault("pays_per_call", http_client is not None)
        super().__init__(api_key, **kwargs)
        self._http = http_client or httpx.AsyncClient(timeout=self.timeout)
        self._owns_http = http_client is None

    @classmethod
    def demo(cls, **options: Any) -> "AsyncCabalSpy":
        """Async version of :meth:`CabalSpy.demo`."""
        options.pop("api_key", None)
        return cls(DEMO_API_KEY, **options)

    async def __aenter__(self) -> "AsyncCabalSpy":
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._owns_http:
            await self._http.aclose()

    async def _send(
        self, method: str, path: str, params: Any = None, body: Any = None, *, repeatable: bool = True
    ) -> Envelope:
        import asyncio

        url = f"{self.base_url}{path if path.startswith('/') else '/' + path}"
        last: BaseException | None = None
        for attempt in range(self.max_retries + 1):
            if attempt:
                await asyncio.sleep(_backoff(attempt, last))
            try:
                response = await self._http.request(
                    method,
                    url,
                    params=_clean_params(params),
                    json=body,
                    headers=self._request_headers(body is not None),
                )
            except httpx.HTTPError as exc:
                last = self._connection_error(exc, method, path)
                if not repeatable:
                    raise last from exc
                continue
            try:
                return self._interpret(response, method, path)
            except CabalSpyError as exc:
                # A 429 was refused before anything happened, so it is always safe to repeat.
                again = is_retryable(exc) and (repeatable or isinstance(exc, RateLimitError))
                if again and attempt < self.max_retries:
                    last = exc
                    continue
                raise
        raise last or APIConnectionError(f"Request failed: {method} {path}")

    async def _get(self, path: str, params: Mapping[str, Any] | None = None) -> Any:
        return (await self._send("GET", path, params=params)).data

    async def _post(self, path: str, body: Any) -> Any:
        return (await self._send("POST", path, body=body)).data

    async def _write(self, method: str, path: str, body: Any = None) -> Any:
        return (await self._send(method, path, body=body, repeatable=method != "POST")).data

    async def _items(
        self, path: str, params: Mapping[str, Any], key: str | None, max_pages: int
    ) -> AsyncIterator[Any]:
        async for page in self.pages(path, params, max_pages=max_pages):
            for item in (page.data if key is None else page.data.get(key)) or ():
                yield item

    async def _get_plain(self, path: str) -> Any:
        response = await self._http.get(
            f"{self.base_url}{path}", headers=self._request_headers(False)
        )
        if response.status_code >= 400:
            raise error_from_status(
                response.status_code, None, RateLimit(), None,
                f"HTTP {response.status_code} on GET {path}",
            )
        parsed = response.json()
        return parsed.get("data", parsed) if isinstance(parsed, dict) else parsed

    async def get_raw(self, path: str, params: Mapping[str, Any] | None = None) -> Envelope:
        return await self._send("GET", path, params=params)

    async def post_raw(self, path: str, body: Any) -> Envelope:
        return await self._send("POST", path, body=body)

    async def pages(
        self, path: str, params: Mapping[str, Any] | None = None, *, max_pages: int = 100
    ) -> AsyncIterator[Envelope]:
        """Async version of :meth:`CabalSpy.pages`."""
        query = dict(params or {})
        cursor = query.pop("cursor", None)
        for _ in range(max_pages):
            page = await self._send("GET", path, params={**query, "cursor": cursor})
            inner = page.data.get("pagination") if isinstance(page.data, dict) else None
            pagination = page.pagination or inner
            page.pagination = pagination
            yield page
            if not pagination or not pagination.get("has_more"):
                return
            cursor = pagination.get("next_cursor")
            if not cursor:
                return

    def realtime(self, **kwargs: Any) -> Any:
        from ._realtime import CabalSpyRealtime

        return CabalSpyRealtime(self.ws_url, self._api_key, **kwargs)
