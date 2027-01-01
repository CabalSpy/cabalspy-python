"""Chains, wallet types, currencies and the API's timestamp quirk."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

Chain = Literal["solana", "bnb", "base", "eth", "rh", "elysium"]
WalletType = Literal["kol", "smart", "whale"]
Period = Literal["6h", "1d", "7d", "30d"]
Currency = Literal["SOL", "BNB", "ETH", "HYPE"]
SignalMode = Literal["cluster", "entry", "exit"]
AnalyticsMode = Literal["volume_trend", "most_traded", "win_rate", "top_performers"]

CHAINS: tuple[Chain, ...] = ("solana", "bnb", "base", "eth", "rh", "elysium")

#: Wallet moves that are not trades.
MoveCategory = Literal["swap", "transfer", "liquidity", "other"]
MOVE_CATEGORIES: tuple[MoveCategory, ...] = ("swap", "transfer", "liquidity", "other")

#: Which wallet types each chain actually has. Mirrors CHAIN_REGISTRY on the server.
WALLET_TYPES_BY_CHAIN: dict[Chain, tuple[WalletType, ...]] = {
    "solana": ("kol", "smart", "whale"),
    "bnb": ("kol", "smart"),
    "base": ("kol", "smart"),
    "eth": ("kol", "smart"),
    "rh": ("kol", "smart"),
    "elysium": ("kol", "smart"),
}

CURRENCY_BY_CHAIN: dict[Chain, Currency] = {
    "solana": "SOL",
    "bnb": "BNB",
    "base": "ETH",
    "eth": "ETH",
    "rh": "ETH",
    "elysium": "HYPE",
}

#: Chains for which the REST token endpoints return market cap and price: all of them.
#: ``token.market_cap_source`` says whether the value is live or comes from the last
#: tracked trade.
MARKETCAP_CHAINS_REST: tuple[Chain, ...] = CHAINS

#: Chains for which the REST API returns the live position fields: unrealized PnL,
#: remaining value and entry market cap. They are None on every other chain. The
#: holder stream carries them on every chain.
UNREALIZED_PNL_CHAINS_REST: tuple[Chain, ...] = ("solana",)

PERIODS: tuple[Period, ...] = ("6h", "1d", "7d", "30d")
SIGNAL_MODES: tuple[SignalMode, ...] = ("cluster", "entry", "exit")
ANALYTICS_MODES: tuple[AnalyticsMode, ...] = (
    "volume_trend",
    "most_traded",
    "win_rate",
    "top_performers",
)

CallChain = Literal["solana", "bnb", "eth", "rh"]
CallTier = Literal["gamble", "moderate", "good", "big", "whale"]
CallStatsPeriod = Literal["1d", "7d", "30d", "90d"]

#: Chains with curated calls. Base has none.
CALL_CHAINS: tuple[CallChain, ...] = ("solana", "bnb", "eth", "rh")
#: big and whale exist on solana only.
CALL_TIERS: tuple[CallTier, ...] = ("gamble", "moderate", "good", "big", "whale")
CALL_STATS_PERIODS: tuple[CallStatsPeriod, ...] = ("1d", "7d", "30d", "90d")

DeployerChain = Literal["solana", "bnb", "base", "eth", "rh"]
DeployerTier = Literal["elite", "good", "moderate", "rising", "cold", "new", "unrated", "rugger"]
DeployerMinTier = Literal["all", "elite", "good", "moderate", "rising", "cold", "new"]
DeployerTokenStatus = Literal[
    "all", "migrated", "bonding", "unconfirmed", "unknown", "no_curve", "no_launchpad"
]
DeployerActivityType = Literal[
    "launch",
    "migration",
    "dev_buy",
    "dev_sell",
    "dev_transfer_in",
    "dev_transfer_out",
    "fee_claim",
]
DeployerSort = Literal["tier", "migrated", "bond_rate", "recent"]
DeployerPeriod = Literal["7d", "30d", "90d", "all"]
DeployerFeedEvent = Literal["all", "launch", "migration"]
DeployerStreamEvent = Literal["launch", "migration", "dev_buy", "dev_sell"]
DeployerStatsPeriod = Literal["24h", "7d", "30d", "all"]
BestTokensTier = Literal["all", "elite", "good", "moderate", "rising"]
BestTokensSort = Literal["ath", "multiple", "after_bond"]
AlmostBondedChain = Literal["solana", "bnb", "rh"]
AlmostBondedSort = Literal["progress", "velocity", "eta", "newest"]
WebhookEvent = Literal["launch", "migration", "almost_bonded", "rug"]
WebhookStatus = Literal["active", "paused"]
StreamMode = Literal["full", "events"]

SniperChain = Literal["solana", "bnb", "base", "eth", "rh"]
SniperPeriod = Literal["1d", "7d", "30d", "all"]
SniperClass = Literal["block_0", "under_1s", "under_3s"]
SniperStatus = Literal["holding", "bought_more", "sold_partial", "sold_all", "unknown"]
SniperEvent = Literal["snipe", "sniper_buy", "sniper_sell", "sniper_exit"]
SniperActivityType = Literal[
    "buy", "sell", "snipe", "sniper_buy", "sniper_sell", "sniper_exit"
]
SniperSort = Literal["realized_pnl", "net_pnl", "roi", "win_rate", "snipes", "volume"]
SnipesSort = Literal["time", "pnl", "roi", "hold"]
TokenSnipersSort = Literal["rank", "pnl", "roi", "hold"]
FirstBuyerRole = Literal["deployer", "sniper", "same_block_group", "early_buyer"]
SniperChartInterval = Literal["1s", "5s", "15s", "30s", "1m", "5m", "15m", "1h", "4h", "1d"]
WebhookType = Literal["deployer", "sniper"]

#: Chains with token deployer tracking. Elysium has none.
DEPLOYER_CHAINS: tuple[DeployerChain, ...] = ("solana", "bnb", "base", "eth", "rh")
#: Best first, then two tiers outside the ranking: "unrated" has no launches on a
#: launchpad whose curve can be checked, "rugger" rugged more than 75% of all launches.
#: The tiers from bond history (elite to new) exist on solana, bnb and rh; on base and
#: eth a deployer is "unrated" or "rugger".
DEPLOYER_TIERS: tuple[DeployerTier, ...] = (
    "elite", "good", "moderate", "rising", "cold", "new", "unrated", "rugger",
)
#: Accepted by min_tier on deployers.feed, tokens.almost_bonded, webhooks and the
#: deployer stream.
DEPLOYER_MIN_TIERS: tuple[DeployerMinTier, ...] = (
    "all", "elite", "good", "moderate", "rising", "cold", "new",
)
DEPLOYER_TOKEN_STATUSES: tuple[DeployerTokenStatus, ...] = (
    "all", "migrated", "bonding", "unconfirmed", "unknown", "no_curve", "no_launchpad",
)
DEPLOYER_ACTIVITY_TYPES: tuple[DeployerActivityType, ...] = (
    "launch",
    "migration",
    "dev_buy",
    "dev_sell",
    "dev_transfer_in",
    "dev_transfer_out",
    "fee_claim",
)
DEPLOYER_SORTS: tuple[DeployerSort, ...] = ("tier", "migrated", "bond_rate", "recent")
DEPLOYER_PERIODS: tuple[DeployerPeriod, ...] = ("7d", "30d", "90d", "all")
DEPLOYER_FEED_EVENTS: tuple[DeployerFeedEvent, ...] = ("all", "launch", "migration")
#: The stream sends dev_buy and dev_sell only when you list them in events.
DEPLOYER_STREAM_EVENTS: tuple[DeployerStreamEvent, ...] = (
    "launch", "migration", "dev_buy", "dev_sell",
)
#: Most deployer wallets one deployer stream subscription can watch.
DEPLOYER_STREAM_MAX_WALLETS = 500
#: Most tokens one deployer stream subscription can watch.
DEPLOYER_STREAM_MAX_MINTS = 500
DEPLOYER_STATS_PERIODS: tuple[DeployerStatsPeriod, ...] = ("24h", "7d", "30d", "all")
BEST_TOKENS_TIERS: tuple[BestTokensTier, ...] = ("all", "elite", "good", "moderate", "rising")
BEST_TOKENS_SORTS: tuple[BestTokensSort, ...] = ("ath", "multiple", "after_bond")

#: Chains whose launchpad curves are tracked for tokens.almost_bonded.
ALMOST_BONDED_CHAINS: tuple[AlmostBondedChain, ...] = ("solana", "bnb", "rh")
ALMOST_BONDED_SORTS: tuple[AlmostBondedSort, ...] = ("progress", "velocity", "eta", "newest")

WEBHOOK_EVENTS: tuple[WebhookEvent, ...] = ("launch", "migration", "almost_bonded", "rug")
#: deployer: launches, bonds and rugs. sniper: every trade of one sniper wallet.
WEBHOOK_TYPES: tuple[WebhookType, ...] = ("deployer", "sniper")
WEBHOOK_STATUSES: tuple[WebhookStatus, ...] = ("active", "paused")
#: Most deployer wallets one webhook can watch.
WEBHOOK_MAX_DEPLOYERS = 500

#: Chains with sniper tracking. Elysium has none.
SNIPER_CHAINS: tuple[SniperChain, ...] = ("solana", "bnb", "base", "eth", "rh")
SNIPER_PERIODS: tuple[SniperPeriod, ...] = ("1d", "7d", "30d", "all")
#: block_0: in the same block as the first trade of the token.
SNIPER_CLASSES: tuple[SniperClass, ...] = ("block_0", "under_1s", "under_3s")
SNIPER_STATUSES: tuple[SniperStatus, ...] = (
    "holding", "bought_more", "sold_partial", "sold_all", "unknown",
)
#: snipe: first buy. sniper_buy: buys again. sniper_sell: sells a part. sniper_exit: sold all.
SNIPER_EVENTS: tuple[SniperEvent, ...] = ("snipe", "sniper_buy", "sniper_sell", "sniper_exit")
#: buy is snipe and sniper_buy, sell is sniper_sell and sniper_exit.
SNIPER_ACTIVITY_TYPES: tuple[SniperActivityType, ...] = ("buy", "sell", *SNIPER_EVENTS)
SNIPER_SORTS: tuple[SniperSort, ...] = (
    "realized_pnl", "net_pnl", "roi", "win_rate", "snipes", "volume",
)
SNIPES_SORTS: tuple[SnipesSort, ...] = ("time", "pnl", "roi", "hold")
TOKEN_SNIPERS_SORTS: tuple[TokenSnipersSort, ...] = ("rank", "pnl", "roi", "hold")
FIRST_BUYER_ROLES: tuple[FirstBuyerRole, ...] = (
    "deployer", "sniper", "same_block_group", "early_buyer",
)
SNIPER_CHART_INTERVALS: tuple[SniperChartInterval, ...] = (
    "1s", "5s", "15s", "30s", "1m", "5m", "15m", "1h", "4h", "1d",
)
#: Most tokens in one tokens.snipers_batch call.
SNIPERS_BATCH_MAX_MINTS = 50
#: Most wallets in one wallets.classify call.
CLASSIFY_MAX_ADDRESSES = 100
#: Most entries of wallets, mints and deployers in one sniper stream subscription.
SNIPER_STREAM_MAX_LIST = 500

#: Modes of the holder and bundle streams.
STREAM_MODES: tuple[StreamMode, ...] = ("full", "events")

BATCH_MAX_MINTS = 100
BATCH_MAX_ADDRESSES = 100
MAX_LIMIT = 200

#: Maximum time windows the feed endpoints accept before clamping.
TIMERANGE_MAX_SECONDS = 60 * 60
VOLUME_MAX_SECONDS = 24 * 60 * 60


def wallet_type_is_valid(chain: str, wallet_type: str) -> bool:
    """True when the chain actually has that wallet type.

    Takes plain str so it can be used to validate untrusted input, not just
    values a type checker has already narrowed to Chain and WalletType.
    """
    for known, types in WALLET_TYPES_BY_CHAIN.items():
        if known == chain:
            return wallet_type in types
    return False


def parse_api_date(value: str | None) -> datetime | None:
    """Parses the timestamps the API returns inside ``data``, as UTC.

    Timestamps in response bodies come back as ``"YYYY-MM-DD HH:MM:SS"`` with no
    timezone marker. Naive parsing treats them as local time, which silently
    shifts every value by the machine's UTC offset. This helper always reads them
    as UTC and also accepts the proper ISO form used by ``meta.timestamp``.

    Returns None for empty input or anything unparseable, rather than raising.
    """
    if not value:
        return None
    text = value.strip()
    try:
        if len(text) == 19 and text[10] == " ":
            return datetime.strptime(text, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        parsed = datetime.fromisoformat(text)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except (ValueError, IndexError):
        return None
