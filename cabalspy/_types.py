"""Response shapes, derived from live responses and from the server source.

These are :class:`TypedDict` definitions, so they cost nothing at runtime and
give editors and type checkers something to work with. Responses stay plain
dicts, which means unknown fields the server adds later are never dropped.

Two conventions worth knowing:

1. Timestamps inside ``data`` are NOT ISO 8601. They come back as
   ``"YYYY-MM-DD HH:MM:SS"`` with no timezone, which naive parsing reads as local
   time. Use :func:`cabalspy.parse_api_date`. Only ``meta.timestamp`` is ISO.

2. ``realized_pnl`` is computed as ``total_sell - total_buy``. A wallet that has
   bought and not yet sold reports its whole investment as a loss and
   ``realized_pnl_percentage: -100``. Treat it as net flow and check
   ``still_holding`` before showing it to a user.
"""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from ._constants import (
    AlmostBondedChain,
    BestTokensSort,
    CallChain,
    CallTier,
    Chain,
    Currency,
    DeployerActivityType,
    DeployerChain,
    DeployerMinTier,
    DeployerPeriod,
    DeployerSort,
    DeployerStatsPeriod,
    DeployerStreamEvent,
    DeployerTier,
    FirstBuyerRole,
    SniperChain,
    SniperChartInterval,
    SniperClass,
    SniperEvent,
    SniperPeriod,
    SniperSort,
    SniperStatus,
    WalletType,
    WebhookEvent,
    WebhookType,
)

# ── envelope ─────────────────────────────────────────────────────────────────


class ResponseMeta(TypedDict):
    request_id: str
    cached: bool
    cache_age_seconds: int
    version: str
    timestamp: str


class Pagination(TypedDict):
    limit: int
    total: int
    has_more: bool
    next_cursor: str | None


class DemoUpgrade(TypedDict, total=False):
    test_key: str
    pay_per_call: str
    docs: str


class DemoInfo(TypedDict, total=False):
    """Top-level ``demo`` object on responses made with the demo key.

    Available as ``Envelope.demo`` and ``client.last_demo``.
    """

    notice: str
    remaining_today: int
    upgrade: DemoUpgrade


# ── shared ───────────────────────────────────────────────────────────────────


class WalletProfile(TypedDict, total=False):
    wallet_address: str
    name: str
    image_url: str
    twitter: str
    telegram: str
    copytrade_link: str
    type: WalletType
    blockchain: Chain
    currency: Currency
    active_hours: str


class TokenBlock(TypedDict, total=False):
    """Token block from tokens/stats, tokens/holders and tokens/transactions.

    Market cap and price are filled on every chain. ``market_cap_source`` is "live" for
    a token that is actively trading and "last_trade" when the value comes from the
    newest tracked trade. They are None when neither is available.
    """

    blockchain: Chain
    currency: Currency
    mint: str
    token_name: str
    token_supply: float
    token_decimals: int
    market_cap: float | None
    market_cap_usd: float | None
    market_cap_currency: Currency | None
    market_cap_source: Literal["live", "last_trade"] | None
    market_cap_updated_at: int | None
    price: float | None
    price_usd: float | None
    sol_price_usd: float | None
    pool: str | None
    on_curve: bool | None
    bonding_curve_progress: float | None


class HoldingsAfter(TypedDict):
    token_amount: float
    token_amount_peak: float
    supply_pct: float
    supply_pct_peak: float
    bag_pct: float
    still_holding: bool


# ── wallets/tracker ──────────────────────────────────────────────────────────


class PeriodStats(TypedDict, total=False):
    period: str
    buy_txn: int
    sell_txn: int
    total_buy: float
    total_buy_usd: float
    total_sell: float
    total_sell_usd: float
    volume: float
    volume_usd: float
    realized_pnl: float
    realized_pnl_usd: float
    realized_pnl_percentage: float
    win_count: int
    loss_count: int
    best_trade_pnl: float
    worst_trade_pnl: float
    largest_buy: float
    avg_hold_time_minutes: float


class WinRateDistribution(TypedDict, total=False):
    below_zero: int
    above_zero_to_100: int
    above_100_to_500: int
    above_500: int
    closed_count: int
    win_count: int
    win_rate_percentage: float


class ActiveTokensSummary(TypedDict, total=False):
    """A summary object, not a list, despite the plural name."""

    active_tokens_count: int
    still_holding_count: int
    avg_position_size: float


class WalletTrackerResponse(TypedDict, total=False):
    wallet: str
    profile: WalletProfile
    period_stats: PeriodStats
    period_active_tokens: ActiveTokensSummary
    period_win_rate_distribution: WinRateDistribution
    period_history_tokens: list[dict[str, Any]]
    period_realized_pnl_chart: list[dict[str, Any]]
    period_trades: list[dict[str, Any]]


# ── tokens/stats ─────────────────────────────────────────────────────────────


class TotalHolders(TypedDict, total=False):
    kol_count: int
    smart_count: int
    whale_count: int
    still_holding_count: int
    insider_count: int | None


class TotalHoldings(TypedDict, total=False):
    token_amount: float
    token_amount_peak: float
    supply_pct: float
    supply_pct_peak: float


class TokenTotalStatistics(TypedDict, total=False):
    total_buy: float
    total_buy_usd: float
    total_sell: float
    total_sell_usd: float
    total_volume: float
    total_volume_usd: float
    net_flow: float
    net_flow_usd: float
    buying_pressure: float
    avg_position_size: float
    largest_position: float
    first_entry_time: str
    first_entry_type: WalletType
    first_entry_wallet_address: str
    latest_entry_time: str
    latest_entry_type: WalletType
    latest_entry_wallet_address: str
    time_since_first_entry_hours: float


class TraderHoldings(TypedDict, total=False):
    """Entry market cap, unrealized PnL and remaining value are filled on Solana only."""

    token_amount: float
    token_amount_peak: float
    supply_pct: float
    supply_pct_peak: float
    bag_pct: float
    still_holding: bool
    entry_market_cap: float | None
    entry_market_cap_usd: float | None
    unrealized_pnl_sol: float | None
    unrealized_pnl_usd: float | None
    unrealized_pnl_pct: float | None
    remaining_sol: float | None
    remaining_usd: float | None


class TraderStats(TypedDict, total=False):
    buy: float
    buy_usd: float
    buy_count: int
    buy_tokens: float
    sell: float
    sell_usd: float
    sell_count: int
    sell_tokens: float
    volume_buy: float
    volume_buy_usd: float
    volume_sell: float
    volume_sell_usd: float
    avg_buy_price: float
    realized_pnl: float
    realized_pnl_usd: float
    realized_pnl_percentage: float
    first_trade_at: str
    last_trade_at: str


class TokenTrader(TypedDict, total=False):
    profile: WalletProfile
    trader_holdings: TraderHoldings
    trader_stats: TraderStats


class TokenStatsResponse(TypedDict, total=False):
    token: TokenBlock
    total_holders: TotalHolders
    total_holdings: TotalHoldings
    total_statistics: TokenTotalStatistics
    traders: list[TokenTrader]


# ── signals ──────────────────────────────────────────────────────────────────


class SignalTokenBlock(TypedDict, total=False):
    """Token block on the signals endpoint. Carries no market cap at all."""

    blockchain: Chain
    currency: Currency
    mint: str
    token_name: str
    token_supply: float
    token_decimals: int


class SignalWallet(TypedDict, total=False):
    profile: WalletProfile
    bought_at: str
    is_active: bool
    still_holding: bool
    buy_txn: int
    sell_txn: int
    buy_tokens: float
    sell_tokens: float
    held_tokens: float
    held_tokens_peak: float
    bag_pct: float
    supply_pct: float
    supply_pct_peak: float
    total_buy: float
    total_buy_usd: float
    total_sell: float
    total_sell_usd: float
    realized_pnl: float
    realized_pnl_usd: float
    realized_pnl_percentage: float
    window_buy_txn: int
    window_invested: float
    window_invested_usd: float
    window_tokens_bought: float


class SignalWindow(TypedDict, total=False):
    hours: float
    wallet_count: int
    first_buy_at: str
    latest_buy_at: str
    time_span_minutes: float
    total_invested: float
    total_invested_usd: float
    avg_invested: float
    avg_invested_usd: float
    total_tokens_bought: float
    supply_pct_bought: float


class ClusterSignal(TypedDict, total=False):
    signal_type: Literal["cluster", "entry", "exit"]
    signal_strength: str
    currency: Currency
    token: SignalTokenBlock
    token_stats: dict[str, Any]
    wallets: list[SignalWallet]
    window: SignalWindow


class SignalsResponse(TypedDict, total=False):
    blockchain: Chain
    type: WalletType
    currency: Currency
    mode: Literal["cluster", "entry", "exit"]
    signals: list[ClusterSignal]


# ── feed ─────────────────────────────────────────────────────────────────────


class FeedTransaction(TypedDict, total=False):
    tx_signature: str
    mint: str
    token_name: str
    token_supply: float | None
    token_decimals: int | None
    transaction_type: Literal["buy", "sell"]
    value: float
    value_usd: float | None
    currency: Currency
    token_amount: float | None
    price_per_token: float | None
    price_per_token_usd: float | None
    #: The eight fields below are None for trades recorded before they were introduced.
    category: Literal["trade"] | None
    subcategory: Literal["buy", "sell"] | None
    #: SOL, USDC, a token address, or MIXED.
    paid_with: str | None
    paid_amount: float | None
    #: Fees in native currency.
    network_fee: float | None
    tip: float | None
    platform_fee: float | None
    value_without_fees: float | None
    created_at: str
    profile: WalletProfile
    holdings_after: HoldingsAfter


class _MoveFields(TypedDict, total=False):
    category: MoveCategory
    subcategory: str | None
    side: str | None
    #: The token; for a swap the one received. None for the native coin.
    mint: str | None
    token_symbol: str | None
    token_amount: float | None
    #: Swap: the token given away.
    from_mint: str | None
    from_amount: float | None
    #: Transfer: the other address.
    counterparty: str | None
    value: float | None
    value_usd: float | None
    currency: Currency
    paid_with: str | None
    paid_amount: float | None
    network_fee: float | None
    tip: float | None
    platform_fee: float | None
    value_without_fees: float | None


class Movement(_MoveFields, total=False):
    """One swap, transfer, liquidity move or other move of a tracked wallet."""

    tx_signature: str
    created_at: str
    profile: WalletProfile


class MovementsResponse(TypedDict, total=False):
    blockchain: Chain
    category: list[MoveCategory]
    currency: Currency
    count: int
    movements: list[Movement]


class ActivityMove(_MoveFields, total=False):
    signature: str
    slot: int | None
    created_at: str | None


class WalletActivityData(TypedDict, total=False):
    wallet: str
    profile: WalletProfile
    activity: ActivityMove


class WalletActivityEvent(TypedDict, total=False):
    """Event ``wallet_activity`` of the activity stream."""

    success: bool
    channel: str
    event: Literal["wallet_activity"]
    data: WalletActivityData
    meta: dict[str, Any]


class TransactionsListResponse(TypedDict, total=False):
    blockchain: Chain
    type: WalletType
    mode: Literal["latest", "timerange"]
    currency: Currency
    count: int
    transactions: list[FeedTransaction]
    time_window_seconds: int
    warnings: list[str]


class CountResponse(TypedDict, total=False):
    blockchain: Chain
    type: WalletType
    mode: Literal["count"]
    count: int
    wallet_count: int
    time_window_seconds: int
    mint: str
    warnings: list[str]


class VolumeResponse(TypedDict, total=False):
    blockchain: Chain
    type: WalletType
    mode: Literal["volume"]
    volume: float
    volume_usd: float | None
    currency: Currency
    time_window_seconds: int
    mint: str
    warnings: list[str]


# ── bundle ───────────────────────────────────────────────────────────────────


class BundlePosition(TypedDict, total=False):
    held: float
    peak: float
    bought_tokens: float
    sold_tokens: float
    bag_pct: float | None
    supply_pct: float | None
    invested: float
    invested_usd: float | None
    max_single_buy: float
    buy_txn: int
    sell_txn: int
    sold_value: float
    sold_value_usd: float | None
    realized_pnl_sol: float
    realized_pnl_usd: float | None
    entry_market_cap: float | None
    entry_market_cap_usd: float | None
    unrealized_pnl_sol: float | None
    unrealized_pnl_usd: float | None
    unrealized_pnl_pct: float | None
    remaining_sol: float | None
    remaining_usd: float | None
    first_buy_at: str | None
    last_activity_at: str | None


class BundleWallet(TypedDict, total=False):
    address: str
    is_kol: bool
    transaction_type: Literal["buy", "sell"]
    signature: str | None
    entry_source: str | None
    position_source: Literal["live"]
    profile: WalletProfile
    position: BundlePosition
    fee_lamports: int | None
    block_index: int | None
    adjacent_to_kol: bool | None
    same_fee: bool | None
    occurrences: int | None


class BundleEntry(TypedDict, total=False):
    bundle_id: str | None
    kol_wallet: str | None
    kol_profile: WalletProfile | None
    confidence: Literal["low", "medium", "high", "verified"] | None
    jito_confirmed: bool | None
    proof_type: str | None
    slot: int | None
    wallet_count: int
    proof: Any
    verify_hint: Any
    detected_at: str | None
    bundle_wallets: list[BundleWallet]


class BundleResponse(TypedDict, total=False):
    blockchain: Literal["solana"]
    token: TokenBlock
    bundles: list[BundleEntry]


# ── deployers ────────────────────────────────────────────────────────────────
#
# Timestamps on the deployer routes are ISO 8601 UTC ("2026-12-15T12:43:42Z").

TokenBondingStatus = Literal[
    "bonding", "migrated", "unconfirmed", "unknown", "no_curve", "no_launchpad"
]
#: A launch in a streak: tokens still on their curve count as "not_migrated".
BondOutcome = Literal["migrated", "not_migrated"]
TierConfidence = Literal["high", "medium", "low"]
BondTrend = Literal["improving", "stable", "declining"]


class DeployerProfileCard(TypedDict, total=False):
    """Profile block of a deployer. ``type`` is always "deployer"."""

    name: str
    image_url: str
    twitter: str
    telegram: str
    blockchain: DeployerChain
    currency: Currency
    type: Literal["deployer"]


class DeployerQuality(TypedDict, total=False):
    tier: DeployerTier
    confidence: TierConfidence
    reasons: list[str]


class LaunchpadCount(TypedDict, total=False):
    name: str
    count: int


class DeployerLaunchStats(TypedDict, total=False):
    total_launches: int
    launches_24h: int
    launches_7d: int
    launches_30d: int
    first_launch_at: str | None
    last_launch_at: str | None
    avg_days_between_launches: float | None
    launchpads: list[LaunchpadCount]


class BondStreak(TypedDict, total=False):
    type: BondOutcome
    count: int


class DeployerBondingStats(TypedDict, total=False):
    """Every bond proven on chain counts, however fast it was. ``instant_bond_count`` are
    the tokens that bonded within 60 seconds of launch."""

    launchpad_launches: int
    migrated_count: int
    bonding_count: int
    unconfirmed_count: int
    instant_bond_count: int
    bond_rate_pct: float | None
    recent_bond_rate_pct: float | None
    recent_outcomes: list[BondOutcome]
    current_streak: BondStreak | None
    trend: BondTrend | None
    fastest_bond_minutes: float | None
    median_time_to_bond_minutes: float | None
    avg_time_to_bond_minutes: float | None
    last_bond_at: str | None
    no_curve_count: int
    rug_count: int
    rug_checked_count: int
    rug_rate_pct: float | None
    migrated_rug_count: int
    migrated_rug_rate_pct: float | None
    dump_count: int
    last_rug_at: str | None
    migrated_checked_count: int
    migrated_without_tracked_buyers: int
    migrated_without_tracked_buyers_pct: float | None
    tokens_with_tracked_buyers: int
    tracked_buyers_checked_count: int


class AfterBondStats(TypedDict, total=False):
    """What happens to bonded tokens after the bond. None while no token is old enough."""

    tokens_measured: int
    survival_rate_24h_pct: float | None
    survival_rate_7d_pct: float | None
    reached_2x_rate_24h_pct: float | None
    reached_2x_rate_7d_pct: float | None
    median_change_24h_pct: float | None
    median_peak_multiple: float | None


class DeployerFeeSharingStats(TypedDict, total=False):
    """On how many pump.fun tokens the creator fees go to somebody else."""

    tokens_checked: int
    tokens_redirected: int
    redirected_rate_pct: float | None
    top_recipients: list[dict[str, Any]]


class DeployerBestToken(TypedDict, total=False):
    mint: str
    token_symbol: str
    ath_market_cap_usd: float | None
    ath_at: str | None


class DeployerPerformance(TypedDict, total=False):
    tokens_covered: int
    reached_100k: int
    reached_1m: int
    median_ath_market_cap_usd: float | None
    avg_ath_market_cap_usd: float | None
    best_token: DeployerBestToken | None
    traded_24h_count: int
    total_volume_24h_usd: float | None


class DeployerTradingStats(TypedDict, total=False):
    """How the dev trades their own tokens."""

    tokens_traded: int
    buy_txn: int
    sell_txn: int
    total_buy: float
    total_buy_usd: float | None
    total_sell: float
    total_sell_usd: float | None
    realized_pnl: float
    realized_pnl_usd: float | None
    closed_count: int
    win_count: int
    win_rate_percentage: float | None
    fully_sold_count: int
    median_time_to_full_exit_minutes: float | None


class DeployerCreatorFees(TypedDict, total=False):
    """``complete`` is False when not all fee claims could be read. The totals leave out
    claims paid in other tokens (``claims_in_other_tokens``)."""

    claims_count: int
    total_claimed: float | None
    claims_in_other_tokens: int
    total_claimed_usd: float | None
    last_claim_at: str | None
    complete: bool


#: First funding transfer into the wallet. Functional syntax because ``from`` is a
#: reserved word; read it as ``funding["from"]``. ``source_name`` names the sender
#: when known, for example an exchange hot wallet.
DeployerFunding = TypedDict(
    "DeployerFunding",
    {
        "from": str,
        "source_name": str | None,
        "amount": float,
        "currency": Currency,
        "funded_at": str | None,
        "signature": str | None,
    },
    total=False,
)


class TrackedTopToken(TypedDict, total=False):
    mint: str
    token_symbol: str
    kol_count: int
    smart_count: int
    total_buy_usd: float | None


class DeployerTrackedWallets(TypedDict, total=False):
    """KOL and Smart Money wallets that bought any of this deployer's tokens."""

    kol_count: int
    smart_count: int
    tokens_bought: int
    tokens_bought_pct: float | None
    total_buy: float
    total_buy_usd: float | None
    top_tokens: list[TrackedTopToken]


class DeployerProfileResponse(TypedDict, total=False):
    """data of deployers.profile. ``pending`` names parts that were still loading."""

    wallet: str
    profile: DeployerProfileCard
    labels: list[str]
    trading_platform: str | None
    quality: DeployerQuality
    launch_stats: DeployerLaunchStats
    bonding_stats: DeployerBondingStats
    performance: DeployerPerformance
    trading_stats: DeployerTradingStats
    creator_fees: DeployerCreatorFees | None
    funding: DeployerFunding | None
    tracked_wallets: DeployerTrackedWallets
    streaks: dict[str, Any] | None
    after_bond_stats: AfterBondStats | None
    fee_sharing_stats: DeployerFeeSharingStats | None
    pending: list[str]


class TokenSocials(TypedDict, total=False):
    twitter: str
    telegram: str
    website: str


class TokenBonding(TypedDict, total=False):
    status: TokenBondingStatus
    progress: float | None
    bonded_at: str | None
    time_to_bond_minutes: float | None
    instant: bool
    method: Literal["launchpad_milestone", "pool_migration"] | None
    detected_live: bool
    pool: str | None
    pool_address: str | None
    verified: bool
    migration_tx: str | None


class TokenRug(TypedDict, total=False):
    """Rug check of a token. "small" never reached $5K, so it has nothing to rug."""

    status: Literal["rug", "dump", "clean", "small", "nodata"]
    at: str | None
    from_market_cap_usd: float | None
    to_market_cap_usd: float | None
    drop_pct: float | None
    run_lost_pct: float | None
    start_market_cap_usd: float | None
    ath_market_cap_usd: float | None


class FeeRecipient(TypedDict, total=False):
    address: str
    share_pct: float
    is_deployer: bool
    social: dict[str, Any] | None


class TokenFeeSharing(TypedDict, total=False):
    """Who receives the creator fees of a pump.fun token."""

    shared: bool
    redirected_pct: float
    locked: bool
    admin: str | None
    recipients: list[FeeRecipient]
    checked_at: str | None


class BalanceAtLaunch(TypedDict, total=False):
    amount: float | None
    currency: Currency


class TokenAfterBond(TypedDict, total=False):
    """What happened to one token after its bond. Values are None until the time passed."""

    market_cap_at_bond_usd: float | None
    market_cap_1h_usd: float | None
    change_1h_pct: float | None
    market_cap_6h_usd: float | None
    change_6h_pct: float | None
    market_cap_24h_usd: float | None
    change_24h_pct: float | None
    market_cap_7d_usd: float | None
    change_7d_pct: float | None
    survived_24h: bool | None
    survived_7d: bool | None
    peak_market_cap_usd: float | None
    peak_multiple: float | None
    peak_minutes_after_bond: float | None
    reached_2x: bool | None
    minutes_to_2x: float | None


class DeployerTokenMarket(TypedDict, total=False):
    """Market values right after a migration can be None until the pool trades."""

    pool_empty: bool
    price_usd: float | None
    market_cap_usd: float | None
    market_cap: float | None
    market_cap_currency: Currency
    ath_market_cap_usd: float | None
    ath_at: str | None
    drawdown_from_ath_pct: float | None
    liquidity_usd: float | None
    holders_count: int | None
    volume_24h_usd: float | None
    buy_txn_24h: int | None
    sell_txn_24h: int | None
    traders_24h: int | None
    price_change_1h_pct: float | None
    price_change_24h_pct: float | None
    total_fees_usd: float | None
    last_trade_at: str | None


class TokenDistribution(TypedDict, total=False):
    """Share of the supply, in percent."""

    top10_pct: float | None
    dev_pct: float | None
    insiders_pct: float | None
    insiders_count: int | None
    bundlers_pct: float | None
    bundlers_count: int | None
    snipers_pct: float | None
    snipers_count: int | None
    launch_top10_pct: float | None
    launch_dev_pct: float | None
    launch_bundlers_pct: float | None
    launch_snipers_pct: float | None


class TokenSecurity(TypedDict, total=False):
    """Fields a chain does not have are None."""

    mint_authority_revoked: bool | None
    freezable: bool | None
    transfer_pausable: bool | None
    buy_tax_pct: float | None
    sell_tax_pct: float | None
    dexscreener_paid: bool | None
    twitter_reuse_count: int | None


class DeployerPosition(TypedDict, total=False):
    """The dev's own trades in one token."""

    invested: float
    invested_usd: float | None
    sold_value: float
    sold_value_usd: float | None
    realized_pnl: float
    realized_pnl_usd: float | None
    unrealized_pnl_usd: float | None
    bought_tokens: float
    sold_tokens: float
    held: float
    held_usd: float | None
    supply_pct: float | None
    bag_pct: float | None
    sold_all: bool
    buy_txn: int
    sell_txn: int
    first_trade_at: str | None
    last_trade_at: str | None


class FirstBuyer(TypedDict, total=False):
    wallet: str
    name: str
    type: WalletType


class TokenTrackedWallets(TypedDict, total=False):
    """KOL and Smart Money buys and sells on one token."""

    kol_count: int
    smart_count: int
    total_buy: float
    total_buy_usd: float | None
    total_sell: float
    total_sell_usd: float | None
    first_buy_at: str | None
    first_buyer: FirstBuyer | None


class DeployerToken(TypedDict, total=False):
    """A token created by a deployer. Shorter on tokens.deployer and the feed."""

    mint: str
    token_name: str
    token_symbol: str
    image_url: str | None
    launchpad: str | None
    launchpad_url: str | None
    launched_at: str | None
    token_supply: float | None
    token_decimals: int | None
    socials: TokenSocials
    bonding: TokenBonding
    market: DeployerTokenMarket | None
    distribution: TokenDistribution | None
    security: TokenSecurity | None
    deployer_position: DeployerPosition | None
    tracked_wallets: TokenTrackedWallets
    start_market_cap_usd: float | None
    rug: TokenRug | None
    fee_sharing: TokenFeeSharing | None
    deployer_balance_at_launch: BalanceAtLaunch | None
    after_bond: TokenAfterBond | None


class DeployerTokensResponse(TypedDict, total=False):
    """data of deployers.tokens. Paginated by cursor."""

    wallet: str
    blockchain: DeployerChain
    currency: Currency
    tokens: list[DeployerToken]
    pending: list[str]


class DevTradesScope(TypedDict, total=False):
    tokens_read: list[str]
    note: str
    complete: bool
    pending_tokens: list[str]


class DeployerActivityEvent(TypedDict, total=False):
    type: DeployerActivityType
    timestamp: str
    mint: str | None
    token_symbol: str | None
    value: float | None
    value_usd: float | None
    token_amount: float | None
    supply_pct: float | None
    counterparty: str | None
    paid_in: str | None
    instant: bool
    protocol: str | None
    signature: str | None


class DeployerActivityResponse(TypedDict, total=False):
    """data of deployers.activity. Paginated by cursor."""

    wallet: str
    blockchain: DeployerChain
    currency: Currency
    dev_trades_scope: DevTradesScope
    events: list[DeployerActivityEvent]


class DeployerCard(TypedDict, total=False):
    """Short deployer record on tokens.deployer, the feed and the deployer stream."""

    wallet: str
    profile: DeployerProfileCard
    tier: DeployerTier
    tier_confidence: TierConfidence
    quality_reasons: list[str]
    total_launches: int
    migrated_count: int
    instant_bond_count: int
    bond_rate_pct: float | None
    recent_bond_rate_pct: float | None
    last_launch_at: str | None
    last_bond_at: str | None
    labels: list[str]
    rug_count: int
    rug_rate_pct: float | None


class OtherDeployerToken(TypedDict, total=False):
    mint: str
    token_symbol: str
    launched_at: str | None
    bonding_status: TokenBondingStatus
    ath_market_cap_usd: float | None


class TokenDeployerResponse(TypedDict, total=False):
    """data of tokens.deployer."""

    token: DeployerToken
    deployer: DeployerCard
    deployer_position: DeployerPosition | None
    tracked_wallets: TokenTrackedWallets
    other_tokens: list[OtherDeployerToken]
    pending: list[str]


class LeaderboardBondingStats(TypedDict, total=False):
    launchpad_launches: int
    migrated_count: int
    instant_bond_count: int
    bond_rate_pct: float | None
    recent_bond_rate_pct: float | None
    median_time_to_bond_minutes: float | None
    last_bond_at: str | None
    trend: BondTrend | None


class DeployerPeriodStats(TypedDict, total=False):
    launchpad_launches: int
    migrated_count: int
    bond_rate_pct: float | None


class DeployerLeaderboardEntry(TypedDict, total=False):
    rank: int
    wallet: str
    profile: DeployerProfileCard
    tier: DeployerTier
    tier_confidence: TierConfidence
    total_launches: int
    last_launch_at: str | None
    bonding_stats: LeaderboardBondingStats
    period_stats: DeployerPeriodStats


class DeployerCoverage(TypedDict, total=False):
    deployers_known: int
    tracking_since: str | None


class DeployerLeaderboardResponse(TypedDict, total=False):
    """data of deployers.leaderboard."""

    blockchain: DeployerChain
    currency: Currency
    period: DeployerPeriod
    sort: DeployerSort
    coverage: DeployerCoverage
    leaderboard: list[DeployerLeaderboardEntry]


class DeployerFeedItem(TypedDict, total=False):
    event: Literal["launch", "migration"]
    timestamp: str
    token: DeployerToken
    deployer: DeployerCard
    tracked_wallets: TokenTrackedWallets | None


class DeployerFeedResponse(TypedDict, total=False):
    """data of deployers.feed. Paginated by cursor."""

    blockchain: DeployerChain
    currency: Currency
    events: list[DeployerFeedItem]


class DeployerHistoryDay(TypedDict, total=False):
    """The record at the end of a day plus what happened that day."""

    date: str
    tier: DeployerTier | None
    tier_confidence: TierConfidence | None
    total_launches: int
    launchpad_launches: int
    migrated_count: int
    bond_rate_pct: float | None
    recent_bond_rate_pct: float | None
    rug_count: int
    rug_rate_pct: float | None
    launched: int
    migrated: int
    rugged: int


#: ``from`` is None on the day of the first launch.
DeployerTierChange = TypedDict(
    "DeployerTierChange",
    {"date": str, "from": DeployerTier | None, "to": DeployerTier | None},
    total=False,
)


class DeployerHistoryResponse(TypedDict, total=False):
    """data of deployers.history. ``date`` and ``record`` only when you asked for a date."""

    wallet: str
    blockchain: DeployerChain
    first_launch_at: str | None
    complete: bool
    launches_known: int
    launches_total: int
    days: int
    current_tier: DeployerTier | None
    tier_changes: list[DeployerTierChange]
    history: list[DeployerHistoryDay]
    date: str
    record: dict[str, Any] | None


#: The first transfer into the wallet. A "service" (an exchange, a bridge) links nobody.
LinkedFunding = TypedDict(
    "LinkedFunding",
    {
        "from": str | None,
        "tag": str | None,
        "type": Literal["wallet", "service"] | None,
        "amount": float | None,
        "currency": Currency | None,
        "funded_at": str | None,
        "tx": str | None,
    },
    total=False,
)


class LinkedGroup(TypedDict, total=False):
    total_launches: int
    migrated_count: int
    rug_count: int
    rugger_count: int


class LinkedDeployer(DeployerCard, total=False):
    relation: Literal["same_funding_source", "funded_this_deployer", "funded_by_this_deployer"]


class LinkedDeployersResponse(TypedDict, total=False):
    """data of deployers.linked."""

    wallet: str
    blockchain: DeployerChain
    funding: LinkedFunding | None
    linked_count: int
    group: LinkedGroup | None
    linked_deployers: list[LinkedDeployer]
    pending: list[str]


class BestToken(TypedDict, total=False):
    rank: int
    mint: str
    token_name: str
    token_symbol: str
    image_url: str | None
    launchpad: str | None
    launched_at: str | None
    bonded_at: str | None
    ath_market_cap_usd: float | None
    start_market_cap_usd: float | None
    ath_multiple: float | None
    rugged: bool
    kol_count: int
    smart_count: int
    after_bond: TokenAfterBond | None
    deployer: DeployerCard


class BestTokensResponse(TypedDict, total=False):
    """data of deployers.best_tokens."""

    blockchain: DeployerChain
    period: DeployerPeriod
    sort: BestTokensSort
    tiers: list[DeployerTier]
    updated_at: str
    tokens: list[BestToken]


class LaunchMultiples(TypedDict, total=False):
    launches: int
    migrated_count: int
    bond_rate_pct: float | None
    measured: int
    reached_2x_pct: float | None
    reached_5x_pct: float | None
    reached_10x_pct: float | None
    reached_50x_pct: float | None
    median_multiple: float | None


class LaunchpadStats(TypedDict, total=False):
    name: str
    launches: int
    migrated_count: int
    bond_rate_pct: float | None
    rug_count: int
    deployers: int


class DeployerStatsResponse(TypedDict, total=False):
    """data of deployers.stats."""

    blockchain: DeployerChain
    period: DeployerStatsPeriod
    updated_at: str
    launches: int
    launchpad_launches: int
    active_deployers: int
    migrated_count: int
    bond_rate_pct: float | None
    median_time_to_bond_minutes: float | None
    rug_count: int
    rug_rate_pct: float | None
    after_bond: AfterBondStats
    deployers_by_tier: dict[str, int]
    launch_multiples_by_tier: dict[str, LaunchMultiples]
    launchpads: list[LaunchpadStats]


class AlmostBondedToken(TypedDict, total=False):
    mint: str
    token_name: str
    token_symbol: str
    image_url: str | None
    launchpad: str | None
    launched_at: str | None
    progress_pct: float
    progress_source: Literal["chain", "market_data"]
    velocity_pct_per_min: float | None
    eta_minutes: float | None
    stalled: bool | None
    market_cap_usd: float | None
    volume_24h_usd: float | None
    holders_count: int | None
    deployer: DeployerCard | None


class AlmostBondedResponse(TypedDict, total=False):
    """data of tokens.almost_bonded."""

    blockchain: AlmostBondedChain
    min_progress: float
    updated_at: str
    count: int
    tokens: list[AlmostBondedToken]


class DevTrade(TypedDict, total=False):
    """A dev's trade in their own token, on dev_buy and dev_sell."""

    id: str
    type: Literal["buy", "sell"]
    signature: str
    block: int
    wallet: str
    signer: str | None
    recipient: str | None
    token_amount: float | None
    supply_pct: float | None
    value: float | None
    value_usd: float | None
    paid_in: dict[str, Any] | None
    price_usd: float | None
    price: float | None
    market_cap_usd: float | None
    price_after_usd: float | None
    market_cap_after_usd: float | None
    pool: str | None
    pool_address: str | None
    fees_usd: float | None
    seconds_since_launch: int | None
    swaps_in_transaction: int


class DevHolding(TypedDict, total=False):
    """What the dev holds around the trade. Solana only."""

    balance_before: float | None
    balance_after: float | None
    supply_pct_after: float | None
    sold_pct: float | None
    sold_all: bool | None


class DeployerStreamData(TypedDict, total=False):
    """data of an event on the deployer stream. ``trade`` and ``holding`` come with
    dev_buy and dev_sell only; there ``token.rug`` is a bool.

    ``tracked_wallets`` is filled for migrations and None for launches.
    """

    blockchain: DeployerChain
    currency: Currency
    timestamp: str
    token: DeployerToken
    deployer: DeployerCard
    tracked_wallets: TokenTrackedWallets | None
    trade: DevTrade
    holding: DevHolding | None


class DeployerStreamMessage(TypedDict, total=False):
    success: bool
    channel: str
    event: DeployerStreamEvent
    data: DeployerStreamData


# ── snipers ──────────────────────────────────────────────────────────────────


class SniperCoverage(TypedDict, total=False):
    """Data starts at ``tracking_since``: longer periods only hold data since then."""

    tracking_since: str | None


class SniperWalletInfo(TypedDict, total=False):
    """Where the wallet got its first money from. Only ``status`` is set while it is pending."""

    status: Literal["pending", "ready", "not_found"]
    funded_by: str | None
    funded_by_name: str | None
    funded_by_type: str | None
    funded_by_deployer: bool | None
    funded_at: str | None
    funded_amount: float | None
    funded_currency: str | None
    wallet_age_days: int | None
    platform: str | None
    platform_source: str | None
    checked_at: str | None


#: The first buy. Written as a call because ``class`` is a reserved word in Python.
SnipeEntry = TypedDict(
    "SnipeEntry",
    {
        "class": "SniperClass | None",
        "seconds_after_launch": "float | None",
        "blocks_after_launch": "int | None",
        "time_source": "str | None",
        "buyer_rank": "int | None",
        "block": "int | None",
        "signature": "str | None",
        "timestamp": "str | None",
        "amount": "float | None",
        "invested": "float | None",
        "invested_usd": "float | None",
        "price_usd": "float | None",
        "market_cap_usd": "float | None",
        "supply_pct": "float | None",
    },
    total=False,
)


class SnipeTotals(TypedDict, total=False):
    buys: int
    sells: int
    amount_bought: float | None
    amount_sold: float | None
    sold_pct: float | None
    invested: float | None
    invested_usd: float | None
    proceeds: float | None
    proceeds_usd: float | None
    avg_buy_price_usd: float | None
    avg_sell_price_usd: float | None
    net_flow_usd: float | None


class SnipeHolding(TypedDict, total=False):
    status: SniperStatus
    balance: float | None
    balance_source: str | None
    held_by: str | None
    supply_pct: float | None
    value_usd: float | None
    price_at: str | None


class SnipePnl(TypedDict, total=False):
    """Proceeds minus invested of the tracked trades. ``net_usd`` is realized minus fees."""

    realized: float | None
    realized_usd: float | None
    unrealized_usd: float | None
    total_usd: float | None
    fees_usd: float | None
    net_usd: float | None
    roi_pct: float | None


class SnipeTiming(TypedDict, total=False):
    """``hold_seconds`` is None until everything is sold, ``holding_since_seconds`` after that."""

    first_buy_at: str | None
    last_buy_at: str | None
    first_sell_at: str | None
    last_sell_at: str | None
    first_sell_after_seconds: float | None
    hold_seconds: float | None
    holding_since_seconds: float | None


class SniperTrade(TypedDict, total=False):
    """``value`` is in the currency of the chain. ``realized_usd`` is there on sells."""

    type: Literal["buy", "sell"]
    signature: str | None
    block: int | None
    timestamp: str
    amount: float | None
    value: float | None
    value_usd: float | None
    price_usd: float | None
    fees_usd: float | None
    seconds_after_launch: float | None
    realized_usd: float | None


class SnipedToken(TypedDict, total=False):
    """``launchpad`` can be None, mostly on bnb and eth."""

    mint: str
    token_name: str | None
    token_symbol: str | None
    image_url: str | None
    launchpad: str | None
    launched_at: str | None
    migrated: bool | None
    rugged: bool | None
    total_supply: float | None
    market_cap_usd: float | None
    ath_market_cap_usd: float | None


class SniperTokenRef(TypedDict, total=False):
    mint: str
    token_symbol: str | None
    launchpad: str | None


class SnipedDeployer(TypedDict, total=False):
    """``sniped_launches_of_this_dev`` is there on snipes, ``launches_total`` on
    deployers.snipers instead of ``launches``."""

    wallet: str | None
    tier: DeployerTier | None
    launches: int | None
    launches_total: int
    sniped_launches_of_this_dev: int


class SnipeResult(TypedDict, total=False):
    mint: str
    token_symbol: str | None
    realized_usd: float | None
    roi_pct: float | None


class SniperSummary(TypedDict, total=False):
    """Numbers of one wallet within the period. ``first_seen_at``, ``open_positions``
    and ``tracked_since`` are only there on the profile."""

    confirmed_sniper: bool
    snipes: int
    distinct_deployers: int
    trades: int
    invested_usd: float | None
    proceeds_usd: float | None
    volume_usd: float | None
    realized_pnl_usd: float | None
    net_pnl_usd: float | None
    unsold_value_usd: float | None
    roi_pct: float | None
    win_rate_pct: float | None
    win_rate_incl_unsold_pct: float | None
    avg_buy_usd: float | None
    median_hold_seconds: float | None
    median_entry_seconds: float | None
    block_0_pct: float | None
    top_snipes: list[SnipeResult]
    labels: list[str]
    funded_by_name: str | None
    platform: str | None
    last_active_at: str | None
    first_seen_at: str | None
    open_positions: int
    tracked_since: str | None


class SniperLeaderboardEntry(SniperSummary, total=False):
    rank: int
    wallet: str


class SniperLeaderboardResponse(TypedDict, total=False):
    blockchain: SniperChain
    currency: Currency
    period: SniperPeriod
    sort: SniperSort
    generated_at: str | None
    coverage: SniperCoverage
    leaderboard: list[SniperLeaderboardEntry]


class SniperProfileResponse(TypedDict, total=False):
    blockchain: SniperChain
    currency: Currency
    wallet: str
    generated_at: str
    period: SniperPeriod
    summary: SniperSummary
    speed: dict[str, float | None]
    holding: dict[str, float | None]
    size: dict[str, float | None]
    distribution: dict[str, dict[str, int]]
    performance: dict[str, Any]
    highlights: dict[str, dict[str, Any] | None]
    behaviour: dict[str, Any]
    identity: dict[str, Any]
    wallet_info: SniperWalletInfo | None


class Snipe(TypedDict, total=False):
    """One token the wallet sniped. ``trades`` only with ``include="trades"``."""

    token: SnipedToken
    deployer: SnipedDeployer
    entry: SnipeEntry
    totals: SnipeTotals
    holding: SnipeHolding
    pnl: SnipePnl
    timing: SnipeTiming
    data_quality: str
    trades: list[SniperTrade]


class SnipesResponse(TypedDict, total=False):
    blockchain: SniperChain
    currency: Currency
    wallet: str
    snipes: list[Snipe]


class SniperActivityEvent(SniperTrade, total=False):
    """``sold_pct`` and ``hold_seconds`` are there on sells."""

    event: SniperEvent
    wallet: str
    token: SniperTokenRef
    market_cap_usd: float | None
    dex: str | None
    sold_pct: float | None
    hold_seconds: float | None


class SniperActivityResponse(TypedDict, total=False):
    blockchain: SniperChain
    currency: Currency
    events: list[SniperActivityEvent]


class SniperCalendarDay(TypedDict, total=False):
    date: str
    snipes: int
    buys: int
    sells: int
    volume_usd: float | None
    invested_usd: float | None
    proceeds_usd: float | None
    realized_pnl_usd: float | None
    wins: int
    losses: int
    cumulative_pnl_usd: float | None


class SniperCalendarResponse(TypedDict, total=False):
    blockchain: SniperChain
    currency: Currency
    wallet: str
    days: list[SniperCalendarDay]


class LinkedSniper(TypedDict, total=False):
    wallet: str
    link_reasons: list[Literal["same_private_funder", "buys_together"]]
    shared_tokens: int
    same_block_tokens: int
    similarity_pct: float | None
    same_private_funder: bool
    funded_by: str | None
    funded_by_type: str | None
    funder_wallets: int | None
    funder_high_activity: bool | None
    last_together_at: str | None


class LinkedSnipersResponse(TypedDict, total=False):
    blockchain: SniperChain
    currency: Currency
    wallet: str
    linked_snipers: list[LinkedSniper]


class SniperStatsResponse(TypedDict, total=False):
    blockchain: SniperChain
    currency: Currency
    period: SniperPeriod
    generated_at: str | None
    coverage: SniperCoverage
    launches: int
    sniped_launches: int
    sniped_pct: float | None
    snipes: int
    active_snipers: int
    invested_usd: float | None
    realized_pnl_usd: float | None
    win_rate_pct: float | None
    median_hold_seconds: float | None
    by_launchpad: list[dict[str, Any]]
    by_deployer_tier: list[dict[str, Any]]


class TokenSniperSummary(TypedDict, total=False):
    """All snipers of one token added up."""

    snipers_total: int
    confirmed_snipers: int
    block_0: int
    under_1s: int
    under_3s: int
    still_holding: int
    bought_more: int
    sold_partial: int
    sold_all: int
    initial_supply_pct: float | None
    held_supply_pct: float | None
    peak_supply_pct: float | None
    peak_at: str | None
    invested_usd: float | None
    proceeds_usd: float | None
    realized_pnl_usd: float | None
    median_entry_seconds: float | None
    same_block_buyers: int
    funded_by_deployer: int
    kols: int


class TokenSniper(TypedDict, total=False):
    wallet: str
    role: Literal["sniper"]
    confirmed_sniper: bool
    win_rate_pct: float | None
    labels: list[str]
    wallet_info: SniperWalletInfo | None
    entry: SnipeEntry
    totals: SnipeTotals
    holding: SnipeHolding
    pnl: SnipePnl
    timing: SnipeTiming
    data_quality: str
    trades: list[SniperTrade]


class TokenSnipersResponse(TypedDict, total=False):
    blockchain: SniperChain
    currency: Currency
    token: SnipedToken
    deployer: SnipedDeployer
    summary: TokenSniperSummary
    snipers: list[TokenSniper]


class TokenFirstBuyer(TypedDict, total=False):
    rank: int
    wallet: str
    role: FirstBuyerRole
    labels: list[str]
    win_rate_pct: float | None
    entry: SnipeEntry
    totals: SnipeTotals
    holding: SnipeHolding
    pnl: SnipePnl
    timing: SnipeTiming
    data_quality: str


class FirstBuyersSummary(TypedDict, total=False):
    total: int
    holding: int
    bought_more: int
    sold_partial: int
    sold_all: int
    held_supply_pct: float | None


class FirstBuyersResponse(TypedDict, total=False):
    blockchain: SniperChain
    currency: Currency
    token: SnipedToken
    summary: FirstBuyersSummary
    buyers: list[TokenFirstBuyer]


class SniperChartPoint(TypedDict, total=False):
    time: str
    held_supply_pct: float | None
    holders: int
    buy_volume_usd: float | None
    sell_volume_usd: float | None
    buyers: int
    sellers: int


class SniperChartResponse(TypedDict, total=False):
    """``token`` is the token address."""

    blockchain: SniperChain
    currency: Currency
    token: str
    interval: SniperChartInterval
    points: list[SniperChartPoint]


class TokenSnipersBatchItem(TypedDict, total=False):
    """``found`` is False and ``summary`` None for tokens not tracked since their launch."""

    mint: str
    found: bool
    summary: TokenSniperSummary | None


class TokenSnipersBatchResponse(TypedDict, total=False):
    blockchain: SniperChain
    currency: Currency
    tokens: list[TokenSnipersBatchItem]


class DeployerSniper(TypedDict, total=False):
    wallet: str
    sniped_launches: int
    launches_total: int
    share_pct: float | None
    median_entry_seconds: float | None
    median_hold_seconds: float | None
    realized_pnl_usd: float | None
    only_this_dev: bool
    funded_by_deployer: bool | None


class DeployerSnipersResponse(TypedDict, total=False):
    blockchain: SniperChain
    currency: Currency
    deployer: SnipedDeployer
    snipers: list[DeployerSniper]


class WalletClassification(TypedDict, total=False):
    """``observed`` is False when the wallet was never seen as a sniper on this chain."""

    wallet: str
    observed: bool
    is_sniper: bool
    confirmed_sniper: bool
    snipes_30d: int
    distinct_deployers_30d: int
    win_rate_pct: float | None
    realized_pnl_usd: float | None
    median_hold_seconds: float | None
    is_kol: bool
    is_smart_money: bool
    is_deployer: bool
    deployer_tier: DeployerTier | None
    wallet_info: SniperWalletInfo | None


class ClassifyWalletsResponse(TypedDict, total=False):
    blockchain: SniperChain
    currency: Currency
    wallets: list[WalletClassification]


class SniperStreamStats(TypedDict, total=False):
    confirmed_sniper: bool
    snipes_30d: int
    win_rate_pct: float | None
    median_hold_seconds: float | None


class SniperStreamData(TypedDict, total=False):
    """data of an event on the sniper stream and of a sniper webhook.

    snipe: ``deployer``, ``entry``, ``sniper``, ``wallet_info``. sniper_buy: ``trade``,
    ``totals``, ``holding``. sniper_sell: ``trade``, ``holding``, ``sold_pct``,
    ``proceeds_usd``, ``realized_usd``, ``hold_seconds``, ``previous_supply_pct``,
    ``total_sniper_supply_pct``. sniper_exit: ``exit_type``, ``trade``, ``totals``,
    ``pnl``, ``timing``.
    """

    blockchain: SniperChain
    timestamp: str
    wallet: str
    token: SniperTokenRef | None
    deployer: SnipedDeployer
    entry: SnipeEntry
    sniper: SniperStreamStats
    wallet_info: SniperWalletInfo | None
    trade: SniperTrade
    totals: SnipeTotals
    holding: SnipeHolding
    sold_pct: float | None
    proceeds_usd: float | None
    realized_usd: float | None
    hold_seconds: float | None
    previous_supply_pct: float | None
    total_sniper_supply_pct: float | None
    exit_type: Literal["sold_all"]
    pnl: SnipePnl
    timing: SnipeTiming


class SniperStreamMessage(TypedDict, total=False):
    success: bool
    channel: str
    event: SniperEvent
    data: SniperStreamData


# ── webhooks ─────────────────────────────────────────────────────────────────


class DeployerWebhook(TypedDict, total=False):
    """A webhook of either ``type``. ``min_tier`` and ``deployers`` are there on type
    deployer, ``address`` on type sniper. ``secret`` is only there on create and
    rotate_secret, ``recent_deliveries`` only on get."""

    id: str
    type: WebhookType
    label: str
    url: str
    status: str
    events: list[WebhookEvent | SniperEvent]
    chains: list[DeployerChain]
    min_tier: DeployerMinTier
    deployers: list[str]
    address: str
    delivered_count: int
    consecutive_failures: int
    last_success_at: str | None
    last_error: str | None
    last_error_at: str | None
    created_at: str
    secret: str
    recent_deliveries: list[dict[str, Any]]


class DeployerWebhooksResponse(TypedDict, total=False):
    """data of webhooks.list. ``limit`` is how many webhooks the account can have."""

    webhooks: list[DeployerWebhook]
    limit: int


class DeployerWebhookEvent(TypedDict, total=False):
    """The body of a deployer webhook call. ``id`` stays the same on every retry.

    ``data`` has blockchain, timestamp, token and deployer. A rug adds ``token.rug``,
    almost_bonded adds ``token.almost_bonded``.
    """

    id: str
    event: WebhookEvent
    created_at: str
    test: bool
    data: dict[str, Any]


class SniperWebhookEvent(TypedDict, total=False):
    """The body of a sniper webhook call. ``data`` is the same as in the sniper stream.

    A test can show another wallet; ``token`` is None when there was no recent event.
    """

    id: str
    event: SniperEvent
    created_at: str
    test: bool
    data: SniperStreamData


# ── calls ────────────────────────────────────────────────────────────────────


class CallToken(TypedDict, total=False):
    mint: str
    symbol: str
    name: str
    logo: str | None


class CallWallet(TypedDict, total=False):
    address: str
    type: Literal["kol", "smart"]
    name: str
    amount_native: float
    bought_at: str


class CallTrigger(TypedDict, total=False):
    """Big Token calls carry the counts only, without wallets."""

    kol_count: int
    smart_count: int
    native_symbol: str
    total_native: float
    wallets: list[CallWallet]


class CallPerformance(TypedDict, total=False):
    """Every multiple is a price divided by the price at the call."""

    status: Literal["pending", "ok", "no_data", "not_evaluated"]
    peak_multiple: float | None
    peak_market_cap: float | None
    minutes_to_peak: int | None
    multiple_30s: float | None
    multiple_1m: float | None
    multiple_5m: float | None
    multiple_1h: float | None
    close_24h_multiple: float | None
    evaluated_at: str | None


class Call(TypedDict, total=False):
    """A curated call. ``performance`` is not part of the call stream."""

    call_id: str
    blockchain: CallChain
    tier: CallTier
    tier_label: str
    called_at: str
    timestamp: str
    token: CallToken
    market_cap_at_call: float | None
    trigger: CallTrigger
    performance: CallPerformance
    links: dict[str, str]


# ── system ───────────────────────────────────────────────────────────────────


class HealthResponse(TypedDict, total=False):
    status: Literal["ok", "degraded"]
    version: str
    components: dict[str, Any]
    latency_ms: float


class MetaResponse(TypedDict, total=False):
    chains: list[Chain]
    wallet_types: list[WalletType]
    periods: list[str]
    currencies: dict[str, str]
    wallet_counts: dict[str, dict[str, int]]
    limits: dict[str, int]
