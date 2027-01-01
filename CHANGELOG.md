# Changelog

## 0.10.0 — 2027-01-01

Swaps, transfers, liquidity moves and trading fees. Nothing is renamed or removed.

New
- `wallets.movements`, `tokens.movements` and `transactions.movements`, each with `iter_movements`: swaps, transfers, liquidity and other moves of KOL and smart money wallets
- Stream `activity` with the event `wallet_activity`
- Trades have `category`, `subcategory`, `paid_with`, `paid_amount`, `network_fee`, `tip`, `platform_fee` and `value_without_fees`. They are `None` for older trades

## 0.9.1 — 2027-01-01

New README and package description with every data product and current numbers. No code changes.

## 0.9.0 — 2027-01-01

The Sniper API: wallets whose first buy of a token lands within 3 seconds of its first trade. Chains: `solana`, `bnb`, `base`, `eth`, `rh`. Tracking started on 2026-12-29.

New
- `client.snipers`: `leaderboard`, `profile`, `snipes`, `activity`, `calendar`, `linked` and `stats`, with `iter_leaderboard`, `iter_snipes` and `iter_activity`.
- `tokens.snipers`, `tokens.first_buyers`, `tokens.sniper_chart` and `tokens.snipers_batch`.
- `deployers.snipers`: wallets that snipe a dev again and again.
- `wallets.classify`: is a wallet a sniper, KOL, smart money wallet or deployer, up to 100 per request.
- Stream `sniper` with `snipe`, `sniper_buy`, `sniper_sell` and `sniper_exit`, and the filters `wallets`, `mints`, `deployers`, `confirmed_only`, `min_value_usd`, `max_entry_seconds` and `min_win_rate`. Every event is also emitted as `sniper`. An empty list is refused, because the gateway would read it as "everything".
- Webhooks of type `sniper` follow one wallet: `webhooks.create(type="sniper", url=..., address=...)`. `verify_webhook_signature` checks them too.
- Types for all sniper answers and events.

Changed types
- `verify_webhook_signature` returns `DeployerWebhookEvent | SniperWebhookEvent`, told apart by `event`.

## 0.8.0 — 2026-12-29

Everything the deployer API offers, webhooks, and all filters.

New
- `client.webhooks`: `create`, `list`, `get`, `update`, `delete`, `test` and `rotate_secret` for signed calls on launches, migrations, almost bonded tokens and rugs. `verify_webhook_signature` checks them in your receiver.
- `tokens.almost_bonded`: tokens close to completing their curve (`solana`, `bnb`, `rh`).
- `deployers.history`, `deployers.linked`, `deployers.best_tokens` and `deployers.stats`.
- `deployers.feed`: `launchpad`, `min_kols`, `min_ath_usd`, `from_` and `to`. `deployers.leaderboard`: `cursor`.
- `signals.list` and `signals.history` have named arguments for all gated filters, which also take lists. `signals.history`: `min_wallets`. `wallets.history`: `type`.
- Deployer stream: `dev_buy` and `dev_sell`, `mints` and `min_value_usd`. `subscribe` has named arguments for every option of every stream.
- Iterators over all pages: `tokens.iter_transactions`, `calls.iter_calls`, `deployers.iter_tokens`, `iter_activity`, `iter_leaderboard` and `iter_feed`.
- `Envelope.credits_charged` and `client.last_credits_charged`.
- `ConflictError` for status 409.
- Types for calls, rugs, fee sharing, after-bond data, dev trades, webhooks and the new routes.

Fixed
- Valid values were rejected before the request: tier `rugger`, token statuses `unknown` and `no_curve`, stream events `dev_buy` and `dev_sell`.
- `MARKETCAP_CHAINS_REST` lists every chain: the token endpoints return market cap and price on all of them. New `UNREALIZED_PNL_CHAINS_REST` lists the chains with unrealized PnL over REST (Solana). If you used the first one to decide whether to show unrealized PnL, switch to the second.
- `mode` and `mc_interval` are checked on the holder stream too.
- Texts: rate limits count per second, every proven bond counts, the bundle event carries `bundles[]`, `BundleEntry.confidence` is a string.

## 0.7.2 — 2026-12-29

- Fixed: the realtime client now reconnects after the server closes the connection normally (codes 1000 and 1001), for example during a server restart. Before, it stopped without a `close` event and no more data arrived. Please update if you use the streams.
- Fixed: after a reconnect the ping task of the old connection kept running. There is now always exactly one.
- Fixed: channels subscribed with `subscribe_channel()` are sent again after a reconnect. New: `unsubscribe_channel()`.
- Long outages no longer build up a deep call stack, and the wait between attempts only starts over once the server has sent something.

## 0.7.1 — 2026-12-15

- Fixed: the reply to `list_subscriptions()` now arrives as `"ack"`, as documented. Before, the SDK dropped it.
- `list_subscriptions(stream=None)` takes an optional stream (`"deployer"`, `"signal"`, `"bundle"`, `"holder"`, `"call"`, `"marketcap"`) to list that stream's subscriptions with their filters.

## 0.7.0 — 2026-12-15

Token deployers: the wallets that create tokens, with tier, bond rate, launch history and the dev's own trades. Chains `solana`, `bnb`, `base`, `eth`, `rh`.

- `deployers.profile` — tier, launch and bonding stats, token performance, the dev's trading, creator fees, funding source and tracked KOL / Smart Money buyers.
- `deployers.tokens` — every token a deployer created, filterable by `status`, cursor paginated.
- `deployers.activity` — launches, migrations, dev buys and sells, transfers and fee claims, filterable by `types` and `mint`, cursor paginated.
- `deployers.leaderboard` — best deployers by `sort`, `period` and `tier`.
- `deployers.feed` — recent launches and migrations with `event`, `min_tier` and `include_instant`, cursor paginated.
- `tokens.deployer` — who created a token.
- `deployer` stream: `subscribe(stream="deployer", blockchain=..., events=[...], min_tier=..., deployers=[...], include_instant=...)`, sent as channel `deployer.<chain>` or `deployer.*`. Events arrive as `launch` and `migration`, and are also emitted as `deployer`. New helper `is_deployer_event`.
- TypedDicts for every deployer response (`DeployerProfileResponse`, `DeployerTokensResponse`, `DeployerActivityResponse`, `TokenDeployerResponse`, `DeployerLeaderboardResponse`, `DeployerFeedResponse`, `DeployerStreamMessage`, …) and constants (`DEPLOYER_CHAINS`, `DEPLOYER_TIERS`, …). Unknown chains and enum values are rejected before the request.
- Fixed: `unsubscribe(stream="call")` without a blockchain now forgets the subscription, so it is not re-sent after a reconnect.
- The `User-Agent` now reports the current SDK version.

## 0.6.0 — 2026-12-03

- Elysium chain (`elysium`, currency HYPE).

## 0.5.1 — 2026-12-03

- Smart money wallets on Ethereum.

## 0.5.0 — 2026-11-15

- `since` and `cursor` for `tokens.transactions`, `cursor` for `tokens.holders`.

## 0.4.1 — 2026-10-26

- The package imports without the optional `websockets` dependency.

## 0.4.0 — 2026-10-26

- Curated calls: `calls.list`, `calls.stats` and the `call` stream.

## 0.3.0 — 2026-10-07

- Public demo access: `CabalSpy.demo()`, `DemoLimitError`, `last_demo`.

## 0.2.1 — 2026-10-02

- Links to cabalspy.xyz and related projects.
