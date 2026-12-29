# Changelog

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
