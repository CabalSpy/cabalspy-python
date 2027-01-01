# CabalSpy Python SDK: KOL, Smart Money, Deployer, Sniper & Insider API

**The official Python SDK for [CabalSpy](https://www.cabalspy.xyz/), the labeled wallet API.** See who is behind a trade: KOLs, smart money, whales, token deployers (devs), snipers and insiders, in real time on **Solana, BNB Chain, Base, Ethereum, Robinhood Chain and Elysium**.

```bash
pip install cabalspy
pip install "cabalspy[realtime]"   # with the WebSocket streams
```

40+ REST endpoints, 10 WebSocket streams and webhooks, sync and async. Free plan, no credit card. [Website](https://www.cabalspy.xyz/) · [Docs](https://docs.cabalspy.xyz/) · [Free API key](https://apidashboard.cabalspy.xyz/register) · [Pricing](https://www.cabalspy.xyz/pricing/)

## What you get

| Data | What you get | Chains |
|---|---|---|
| **[KOL API](https://www.cabalspy.xyz/kol-api/)** | 3,400+ KOL wallets with name, picture and X profile: live trades, holdings, PnL, win rate, leaderboards | all 6 |
| **[Smart Money API](https://www.cabalspy.xyz/smart-money-api/)** | 3,200+ smart money wallets, picked by their on-chain track record, with the same data | all 6 |
| **Whale wallets** | 25+ whales with trades, holdings and PnL | Solana |
| **[Token Deployer API](https://www.cabalspy.xyz/deployer-api/)** | The dev behind any token: 546,000+ deployer wallets and 3.3M+ launches with tier, bond rate, rug ratio, linked wallets, dev sells and almost bonded tokens | all except Elysium |
| **[Sniper API](https://www.cabalspy.xyz/sniper-api/)** | 37,000+ sniper wallets that buy within 3 seconds of a token's first trade: PnL, win rate, entry speed, hold time, and the first buyers of any token | all except Elysium |
| **[Insider API](https://www.cabalspy.xyz/insider-api/)** | How many insiders hold a token and how much of the supply they own | all 6 (supply share: not Elysium) |
| **Token data** | Holders, trades, buy pressure, price and market cap of any token that tracked wallets trade | all 6 |
| **[Signals](https://www.cabalspy.xyz/use-cases/kol-signals/)** | Cluster buys, entries and exits of KOL and smart money wallets | all 6 |
| **[Bundle detection](https://www.cabalspy.xyz/use-cases/kol-bundle-detection/)** | KOLs that buy together with hidden side wallets | Solana |
| **[Crypto Calls API](https://www.cabalspy.xyz/calls-api/)** | Curated token calls with measured 24-hour performance | Solana, BNB Chain, Ethereum, Robinhood Chain |
| **Live data** | 10 WebSocket streams and signed webhooks for launches, bonds, rugs and the trades of a sniper wallet | see [docs](https://docs.cabalspy.xyz/get-started) |

Tier and bond rate exist on Solana, BNB Chain and Robinhood Chain, almost bonded tokens too. Snipers are tracked since December 29, 2026.

## What you can build

- **[Copy trading bots](https://www.cabalspy.xyz/use-cases/kol-signals/)** that react when several KOL or smart money wallets buy the same token
- **[Dev checks](https://www.cabalspy.xyz/use-cases/dev-check/)** and **[sniper checks](https://www.cabalspy.xyz/use-cases/sniper-check/)** for token pages: who launched it, who sniped it, who still holds
- **[Launch and rug alerts](https://www.cabalspy.xyz/use-cases/launch-alerts/)** for Telegram, Discord or your own app
- **[Wallet trackers](https://www.cabalspy.xyz/use-cases/kol-wallet-tracking/)** and **[leaderboards](https://www.cabalspy.xyz/use-cases/kol-leaderboard/)** with PnL and win rate
- **[Holder tables](https://www.cabalspy.xyz/use-cases/kol-holders-table/)** and **[chart markers](https://www.cabalspy.xyz/use-cases/kol-chart-events/)** for trading terminals

CabalSpy data runs in production at Axiom, Genius Terminal, Trojan and o1.exchange.

## Try it without signing up

The public demo key works on the REST endpoints and on the websocket, with no account. Webhooks need your own key.

```python
from cabalspy import CabalSpy

client = CabalSpy.demo()
wallets = client.wallets.list(blockchain="solana", type="kol")
print(client.last_demo["remaining_today"])
```

Or keyless, straight from a terminal:

```bash
curl "https://demo-api.cabalspy.xyz/v1/wallets?blockchain=solana&type=kol"
```

- 20 requests per IP per UTC day, shared between REST and WebSocket (each connection counts as 1)
- Data is 15 minutes delayed, at most 5 rows per list, no pagination
- WebSocket: 1 connection per IP, up to 3 subscriptions, closed after 30 minutes

Every demo response carries a `demo` object (`notice`, `remaining_today`, `upgrade`), exposed as `client.last_demo` and `Envelope.demo`. A spent budget raises `DemoLimitError` with `.resets_in_seconds` and `.upgrade`. For real-time data, get a free test key (1,000 requests per month) at [apidashboard.cabalspy.xyz](https://apidashboard.cabalspy.xyz/), or pay per call with x402 via [`cabalspy-x402`](https://pypi.org/project/cabalspy-x402/).

## Quick start

```python
from cabalspy import CabalSpy

client = CabalSpy()  # reads CABALSPY_API_KEY

# Who is this wallet? Searches every chain and wallet type.
wallet = client.wallets.lookup("As7HjL7dzzvbRbaD3WCun47robib2kmAKRXMvjHkSMB5")
print(wallet["name"], wallet["type"])

# Best KOL wallets on Solana over 7 days
board = client.wallets.leaderboard(blockchain="solana", type="kol", period="7d", limit=25)

# Live cluster signals: 5+ KOLs buying the same token within an hour
signals = client.signals.list(
    blockchain="solana", type="kol", mode="cluster", min_wallets=5, hours=1
)
for signal in signals["signals"]:
    print(signal["token"]["token_name"], signal["window"]["wallet_count"])

# Curated calls (the ones posted in the CabalSpy Discord) and how they performed
calls = client.calls.list(blockchain="solana", tier=["good", "moderate"])
stats = client.calls.stats(period="30d")
print(stats["totals"]["hit_rate"]["2x"], "% of calls reached 2x within 24 h")
```

## Deployers

Token deployers are the wallets that create tokens. CabalSpy tracks 546,000+ of them with 3.3M+ launches on `solana`, `bnb`, `base`, `eth` and `rh`. They are detected automatically and come on top of the 6,700+ labeled wallets.

Every deployer has a tier. `elite`, `good`, `moderate`, `rising`, `cold` and `new` come from its bond history: every bond proven on chain counts, however fast it was, and elite also needs a record without a single rug. These tiers exist on Solana, BNB Chain and Robinhood Chain. On Base and Ethereum a deployer is `unrated` or `rugger`. `rugger` means that more than 75% of all launches rugged.

```python
# Who created this token, and is the dev any good?
info = client.tokens.deployer(blockchain="solana", mint="TOKEN_MINT")
dev = info["deployer"]
position = info["deployer_position"]  # None when the dev never traded the token
print(dev["tier"], dev["bond_rate_pct"], "dev sold out:", position and position["sold_all"])

# The full record of one deployer
profile = client.deployers.profile(blockchain="solana", address=dev["wallet"])
print(profile["quality"]["reasons"], profile["bonding_stats"]["rug_rate_pct"])

# Their tokens, their activity (dev sells, transfers, fee claims), the best devs, the latest migrations
tokens = client.deployers.tokens(blockchain="solana", address=dev["wallet"], status="migrated")
sells = client.deployers.activity(blockchain="solana", address=dev["wallet"], types=["dev_sell", "dev_transfer_out"])
board = client.deployers.leaderboard(blockchain="solana", period="7d", tier=["elite", "good"])
feed = client.deployers.feed(blockchain="solana", event="migration", min_tier="good")

# How the rating developed, and who else was funded by the same wallet
history = client.deployers.history(blockchain="solana", address=dev["wallet"], days=90)
linked = client.deployers.linked(blockchain="solana", address=dev["wallet"])

# The best tokens of top devs, and the numbers of the whole chain to compare with
best = client.deployers.best_tokens(blockchain="solana", period="30d", sort="after_bond")
chain = client.deployers.stats(blockchain="solana", period="7d")
print(chain["launches"], chain["bond_rate_pct"], chain["rug_rate_pct"])

# Launches since a date that at least 3 KOLs bought, over all pages
for event in client.deployers.iter_feed(blockchain="solana", event="launch", min_kols=3, from_="2026-12-20"):
    print(event["timestamp"], event["token"]["token_symbol"], event["deployer"]["tier"])
```

Some answers carry `pending`, a list of parts that were still loading. Ask again after a few seconds.

### Almost bonded tokens

Tokens close to completing their curve, on `solana`, `bnb` and `rh`:

```python
data = client.tokens.almost_bonded(blockchain="solana", min_progress=85, sort="eta", include_stalled=False)
for token in data["tokens"]:
    print(token["token_symbol"], token["progress_pct"], token["eta_minutes"])
```

### Deployer stream

Launches, migrations and dev trades as they happen:

```python
rt = client.realtime()  # on AsyncCabalSpy

@rt.on("deployer")  # every event; or listen to "launch", "migration", "dev_buy", "dev_sell"
def on_deployer(msg):
    data = msg["data"]
    print(msg["event"], data["token"]["token_symbol"], data["deployer"]["tier"])

await rt.connect()
await rt.subscribe(stream="deployer", blockchain="solana", events=["migration", "dev_sell"], min_tier="good", min_value_usd=100)
await rt.subscribe(stream="deployer", blockchain="bnb", deployers=["0xfdca..."])  # a watch list, up to 500
```

`dev_buy` and `dev_sell` are only sent when you list them in `events`. `mints=[...]` keeps up to 500 tokens, `min_value_usd` leaves out small dev trades. Omit `blockchain` for every chain (`deployer.*`). One subscription per chain: subscribing again replaces its filters. `include_instant=False` leaves out tokens that bonded within 60 seconds of launch.

## Snipers

A sniper is a wallet whose first buy of a token lands within 3 seconds of the token's first trade (on Ethereum: in the launch block) and is worth at least $1. Every later trade of the wallet in that token is tracked too. Chains: `solana`, `bnb`, `base`, `eth`, `rh`. Tracking started on 2026-12-29, so longer periods only hold data since then.

```python
# The best snipers this week, without KOL wallets
board = client.snipers.leaderboard(blockchain="solana", period="7d", min_snipes=20, exclude_kol=True)
wallet = board["leaderboard"][0]["wallet"]

# How does one of them work, and what is it still holding?
profile = client.snipers.profile(blockchain="solana", address=wallet)
print(profile["speed"]["median_entry_seconds"], profile["holding"]["median_hold_seconds"])
open_snipes = client.snipers.snipes(blockchain="solana", address=wallet, status="holding")
days = client.snipers.calendar(blockchain="solana", address=wallet)
linked = client.snipers.linked(blockchain="solana", address=wallet)

# Who sniped this token, and how much do they still hold?
token = client.tokens.snipers(blockchain="solana", mint="TOKEN_MINT", include="trades")
print(token["summary"]["snipers_total"], "snipers hold", token["summary"]["held_supply_pct"], "%")
buyers = client.tokens.first_buyers(blockchain="solana", mint="TOKEN_MINT", role="same_block_group")
chart = client.tokens.sniper_chart(blockchain="solana", mint="TOKEN_MINT", interval="1m")

# Many tokens or wallets at once, and the wallets that follow one dev
summaries = client.tokens.snipers_batch(blockchain="solana", mints=["MINT_1", "MINT_2"])
kinds = client.wallets.classify(blockchain="solana", addresses=["WALLET_1", "WALLET_2"])
fans = client.deployers.snipers(blockchain="solana", address="DEV_WALLET")

# Every exit above $100 since a date, over all pages
for event in client.snipers.iter_activity(blockchain="solana", type="sniper_exit", min_value_usd=100, since="2026-12-31"):
    print(event["wallet"], event["token"]["token_symbol"], event["realized_usd"])
```

`confirmed_sniper` means at least 10 snipes at 10 different devs within 30 days. PnL is proceeds minus invested of the tracked trades; `None` means not known.

### Sniper stream

```python
@rt.on("sniper")  # every event; or "snipe", "sniper_buy", "sniper_sell", "sniper_exit"
def on_sniper(msg):
    print(msg["event"], msg["data"]["wallet"], msg["data"]["token"]["token_symbol"])

await rt.subscribe(stream="sniper", blockchain="solana", events=["sniper_exit"], confirmed_only=True, min_value_usd=100)
await rt.subscribe(stream="sniper", blockchain="bnb", wallets=["0xabc..."])  # a watch list, up to 500
```

More filters: `mints`, `deployers` (up to 500 each), `max_entry_seconds` and `min_win_rate`. Each delivered event costs 1 credit. Without filters Solana sends about 6 to 10 events per second, so use filters. One subscription per chain: subscribing again replaces its filters.

## Webhooks

Get a signed HTTPS call when a dev launches a token (`launch`), a token bonds (`migration`), gets close to its bond (`almost_bonded`) or rugs (`rug`). Each delivered event costs 1 credit. Managing webhooks is free, and an account can have 10.

```python
hook = client.webhooks.create(
    url="https://yourapp.com/hooks/cabalspy",
    events=["migration", "rug"],
    chains=["solana"],
    min_tier="good",
)
secret = hook["secret"]  # shown only here, so store it

# Or follow the trades of one sniper wallet. The type cannot be changed later.
client.webhooks.create(
    type="sniper",
    url="https://yourapp.com/hooks/cabalspy",
    address="SNIPER_WALLET",
    events=["snipe", "sniper_exit"],  # default: all four
)

client.webhooks.test(hook["id"])                      # send a real event, marked "test": true
client.webhooks.update(hook["id"], status="paused")   # or "active", or any field from create
client.webhooks.get(hook["id"])["recent_deliveries"]
client.webhooks.rotate_secret(hook["id"])             # the old secret stops working at once
client.webhooks.list()["webhooks"]
client.webhooks.delete(hook["id"])
```

Check the signature before you trust a call. Pass the raw body, not the parsed JSON:

```python
from cabalspy import WebhookVerificationError, verify_webhook_signature

# Flask
@app.post("/hooks/cabalspy")
def hook():
    try:
        event = verify_webhook_signature(request.get_data(), request.headers, SECRET)
    except WebhookVerificationError:
        return "", 400
    if event["event"] == "rug":
        print(event["data"]["token"]["token_symbol"], "rugged")
    return "", 204
```

Answer with a 2xx status within 10 seconds. Retries carry the same `event["id"]`, so use it to skip duplicates.

## Async

Every method exists on `AsyncCabalSpy` with the same signature.

```python
import asyncio
from cabalspy import AsyncCabalSpy

async def main():
    async with AsyncCabalSpy() as client:
        stats = await client.tokens.stats(blockchain="solana", mint="5ti9ASui...")
        print(stats["total_holders"])

asyncio.run(main())
```

## Realtime

One socket carries every stream. If the connection drops or the server restarts, the client reconnects and sends your subscriptions again.

```python
import asyncio
from cabalspy import AsyncCabalSpy, is_tx_position_update

async def main():
    async with AsyncCabalSpy() as client:
        rt = client.realtime()

        @rt.on("position_update")
        def on_trade(msg):
            if is_tx_position_update(msg):
                data = msg["data"]
                print(data["profile"]["name"], data["transaction"]["action"], data["token"]["mint"])

        @rt.on("kol_bundle")
        def on_bundle(msg):
            for bundle in msg["data"]["bundles"]:
                print("bundle", bundle["kol_wallet"], bundle["wallet_count"], bundle["confidence"])

        @rt.on("call")
        def on_call(msg):
            print("call", msg["data"]["tier_label"], msg["data"]["token"]["symbol"])

        await rt.connect()
        await rt.subscribe(stream="tx", blockchain="solana", type="kol", token="*")
        await rt.subscribe(stream="bundle", token="MINT_ADDRESS", mode="full", mc_interval=5)
        await rt.subscribe(
            stream="signal",
            blockchain="solana",
            kol={"min_buy": 2, "entry_at": [3, 5, 10], "exit_at": [2, 0]},
        )
        await rt.subscribe(stream="activity", blockchain="solana", type="kol", category="swap")  # event: wallet_activity
        await rt.subscribe(stream="call", blockchain="solana", tiers=["good"])  # omit blockchain for every chain
        await rt.subscribe(stream="holder", blockchain="bnb", token="0xTOKEN", mode="events")
        await rt.run_forever()

asyncio.run(main())
```

The `holder` and `bundle` streams take `mode` and `mc_interval`, the main control over the credits they use. `mode="full"` (default) also sends an update when the market cap moves, at most one every `mc_interval` seconds (1 to 30). `mode="events"` sends real trades only.

> **`position_update` arrives on two channels with two different payloads.**
> `tx.<chain>.<type>` sends one wallet and one trade. `holder.<chain>` sends every holder of a
> token. Use `is_tx_position_update()` and `is_holder_position_update()` to tell them apart.

## Chain coverage

| Chain | Identifier | Currency | Wallet types |
|---|---|---|---|
| Solana | `solana` | SOL | `kol`, `smart`, `whale` |
| BNB Chain | `bnb` | BNB | `kol`, `smart` |
| Base | `base` | ETH | `kol`, `smart` |
| Ethereum | `eth` | ETH | `kol`, `smart` |
| Robinhood Chain | `rh` | ETH | `kol`, `smart` |
| Elysium | `elysium` | HYPE | `kol`, `smart` |

Impossible combinations are rejected before a request goes out, so a typo costs no credits:

```python
client.wallets.list(blockchain="eth", type="whale")
# BadRequestError: eth supports only: kol, smart (code=invalid_parameter, parameter=type)
```

> **Market cap and unrealized PnL**
>
> On **REST**, market cap and price of a token are filled on every chain; `market_cap_source` says
> whether the value is live or from the last tracked trade. `unrealized_pnl_*`, `remaining_*` and
> `entry_market_cap*` are filled on Solana only and are `None` elsewhere. Realized PnL, invested
> amounts, holdings and counters work everywhere.
>
> The **holder stream** carries unrealized PnL and remaining value on every chain.

### KOL tracking API for Solana

The deepest coverage of the six. Solana is the only chain with `whale` wallets, pump.fun bonding curve progress, and the `bundle` endpoint that detects KOL wallets buying through Jito bundles alongside side wallets.

```python
client.bundle.get(mint="MINT_ADDRESS")
```

### KOL tracking API for BNB Chain, Base and Robinhood Chain

All three carry `kol` and `smart` wallets. Robinhood Chain is Robinhood's Ethereum L2 on the Arbitrum Orbit stack, with ETH as the gas token.

```python
client.transactions.volume(blockchain="rh", type="kol", hours=24)
client.wallets.leaderboard(blockchain="bnb", type="kol", period="7d")
```

### KOL and smart money tracking API for Ethereum

Ethereum mainnet carries `kol` and `smart` wallets, denominated in ETH.

```python
client.wallets.leaderboard(blockchain="eth", type="smart", period="7d")
```

### KOL and smart money tracking API for Elysium

Elysium, the Hyperliquid L2, carries `kol` and `smart` wallets, denominated in HYPE. Calls, deployer and sniper data do not cover it.

```python
client.wallets.leaderboard(blockchain="elysium", type="kol", period="7d")
```

## Endpoints

**Wallets** — `list`, `history`, `lookup`, `leaderboard`, `tracker`, `holdings`, `pnl_calendar`, `connections`, `batch`, `classify`

**Tokens** — `transactions`, `stats`, `holders`, `batch`, `deployer`, `almost_bonded`, `snipers`, `first_buyers`, `sniper_chart`, `snipers_batch` (`transactions` takes `since` to poll for new trades only, free when nothing is new; `transactions` and `holders` take `cursor`)

**Transactions** — `latest`, `timerange` (max 60 min), `count`, `volume` (max 24 h)

**Signals** — `list` (modes `cluster`, `entry`, `exit`), `history` (7, 30, 90 days or `"all"`)

**Analytics** — `get` (modes `volume_trend`, `most_traded`, `win_rate`, `top_performers`)

**Bundles** — `get` (Solana only)

**Calls** — `list` (chains `solana`, `bnb`, `eth`, `rh`; tiers `gamble`, `moderate`, `good`, `big`, `whale`), `stats` (periods `1d`, `7d`, `30d`, `90d`). Walk every call with `iter_calls`. `performance.status` is `"pending"` for about two days, until the call has been measured over 24 h. After that it also has `multiple_30s`, `multiple_1m`, `multiple_5m` and `multiple_1h`.

**Deployers** — `profile`, `tokens` (status `all`, `migrated`, `bonding`, `unconfirmed`, `unknown`, `no_curve`, `no_launchpad`), `activity` (types `launch`, `migration`, `dev_buy`, `dev_sell`, `dev_transfer_in`, `dev_transfer_out`, `fee_claim`), `history` (rating day by day), `linked` (devs connected by funding), `best_tokens` (sort `ath`, `multiple`, `after_bond`), `stats` (periods `24h`, `7d`, `30d`, `all`), `leaderboard` (sort `tier`, `migrated`, `bond_rate`, `recent`; periods `7d`, `30d`, `90d`, `all`), `feed` (event `launch`, `migration`; `min_tier`, `launchpad`, `min_kols`, `min_ath_usd`, `from_`, `to`), `snipers` (wallets that snipe a dev again and again); plus `tokens.deployer` for the creator of a token. Chains `solana`, `bnb`, `base`, `eth`, `rh`; `tokens.almost_bonded` covers `solana`, `bnb`, `rh`.

**Snipers** — `leaderboard` (sort `realized_pnl`, `net_pnl`, `roi`, `win_rate`, `snipes`, `volume`), `profile`, `snipes` (status `holding`, `bought_more`, `sold_partial`, `sold_all`, `unknown`; `class_` `block_0`, `under_1s`, `under_3s`), `activity` (type `buy`, `sell`, `snipe`, `sniper_buy`, `sniper_sell`, `sniper_exit`), `calendar`, `linked`, `stats`. Periods `1d`, `7d`, `30d`, `all`. Chains `solana`, `bnb`, `base`, `eth`, `rh`.

**Webhooks** — `create`, `list`, `get`, `update`, `delete`, `test`, `rotate_secret`; plus `verify_webhook_signature` for your receiver

**System** — `health`, `meta`

Batch endpoints take at most 100 addresses or mints, `tokens.snipers_batch` 50. `wallets.list` and `wallets.leaderboard` return everything when `limit` is omitted.

Setting any gated filter on `signals.list` or `signals.history` (`kol`, `smart`, `kol_min_buy`, `kol_max_buy`, `kol_exit`, the same for `smart_`, `include_wallets`, `exclude_wallets`, `min_win_rate`, `min_token_age`, `max_token_age`) switches the server into gated mode, which applies an AND gate across wallet types.

## Errors

```python
from cabalspy import NotFoundError, RateLimitError, InsufficientCreditsError

try:
    client.wallets.tracker(blockchain="solana", address=addr)
except NotFoundError:
    ...                                  # wallet is not tracked
except InsufficientCreditsError:
    ...                                  # billing
except RateLimitError as exc:
    print(exc.retry_after)
```

| Class | Status | Codes |
|---|---|---|
| `BadRequestError` | 400 | `missing_parameter`, `invalid_parameter`, `invalid_body` |
| `AuthenticationError` | 401 | `missing_api_key` |
| `PermissionError` | 403 | `invalid_api_key` |
| `InsufficientCreditsError` | 403 | `insufficient_credits` |
| `NotFoundError` | 404 | `wallet_not_found`, `token_not_found`, `deployer_not_found`, `webhook_not_found` |
| `ConflictError` | 409 | `webhook_limit_reached` |
| `RateLimitError` | 429 | `rate_limit_exceeded` |
| `DemoLimitError` | 429 | `demo_limit_reached` (subclass of `RateLimitError`) |
| `ServerError` | 5xx | `internal_error`, `service_unavailable` |
| `APIConnectionError` | – | network failure, timeout |
| `WebhookVerificationError` | – | `invalid_signature`, `invalid_timestamp`, `missing_headers`, `invalid_payload`, `invalid_secret` |

Every error carries `.code`, `.request_id` and `.docs`; `BadRequestError` also carries `.parameter` and `.allowed`.

`429` (except `demo_limit_reached`), `5xx` and network errors are retried automatically with exponential backoff and jitter. A server-sent `Retry-After` wins over the SDK's own backoff. Creating, testing and rotating a webhook is only repeated after a `429`, so nothing happens twice.

Rate limits count requests **per second**, depending on your [plan](https://docs.cabalspy.xyz/pricing).

```python
client = CabalSpy(max_retries=3, timeout=15.0)
client.wallets.lookup(addr)
print(client.last_rate_limit)        # RateLimit(limit=..., remaining=..., reset=...)
print(client.last_credits_charged)   # credits the last request cost
```

## Timestamps

Timestamps inside `data` come back as `"YYYY-MM-DD HH:MM:SS"` with no timezone. `datetime.fromisoformat` and friends read those as **local time**, which silently shifts every value. Use the helper:

```python
from cabalspy import parse_api_date

parse_api_date("2026-07-25 21:33:14")   # 2026-07-25 21:33:14+00:00, always UTC
parse_api_date("2026-07-25T21:33:14Z")  # ISO works too
```

`meta.timestamp` and all timestamps on the call, deployer and webhook routes are proper ISO 8601.

## A note on `realized_pnl`

It is computed as `total_sell - total_buy`. A wallet that has bought and not yet sold therefore reports its whole investment as a loss, with `realized_pnl_percentage: -100`. Check `still_holding` before showing that number to a user.

## Pagination

The `iter_` methods yield single items over all pages and take the same filters as the method they belong to: `tokens.iter_transactions`, `calls.iter_calls`, `deployers.iter_tokens`, `iter_activity`, `iter_leaderboard` and `iter_feed`. Every page is a request; `max_pages` (default 100) sets the limit.

```python
for sell in client.deployers.iter_activity(blockchain="solana", address=addr, types="dev_sell"):
    print(sell["timestamp"], sell["value_usd"])

# On AsyncCabalSpy
async for call in client.calls.iter_calls(blockchain="solana"):
    ...
```

`pages()` works for every route and yields whole envelopes, since the key holding the array differs per endpoint.

```python
for page in client.pages("/wallets/history", {"blockchain": "solana", "address": addr, "limit": 20}):
    print(page.pagination["total"], len(page.data["token_overview"]))
```

`/wallets/history` nests its pagination inside `data` rather than on the envelope; `pages()` handles both, so callers do not have to care.

## Configuration

```python
CabalSpy(
    api_key=None,                          # falls back to CABALSPY_API_KEY
    base_url="https://api.cabalspy.xyz/v1",
    ws_url="wss://stream.cabalspy.xyz",
    timeout=30.0,
    max_retries=2,
    headers={},
    http_client=None,                      # bring your own httpx.Client
)
```

Read the key from the environment or a secret manager, never from source. Use the SDK server side: in a client-side application the key would be readable by anyone.

## Raw access

For endpoints not yet wrapped, or when you want the full envelope:

```python
env = client.get_raw("/wallets/leaderboard", {"blockchain": "bnb", "period": "30d"})
print(env.status, env.meta["cached"], env.rate_limit.remaining, env.pagination)

data = client.post_raw("/some/new/endpoint", {"foo": "bar"}).data
```

## Docs and support

Full API reference: [docs.cabalspy.xyz](https://docs.cabalspy.xyz) · free API key: [apidashboard.cabalspy.xyz](https://apidashboard.cabalspy.xyz/)

## Related

- [SDK overview](https://www.cabalspy.xyz/sdks/) on cabalspy.xyz · [KOL API](https://www.cabalspy.xyz/kol-api/) · [Smart Money API](https://www.cabalspy.xyz/smart-money-api/) · [Deployer API](https://docs.cabalspy.xyz/deployer-profile) · [use cases](https://www.cabalspy.xyz/use-cases/)
- SDKs: [TypeScript](https://www.npmjs.com/package/cabalspy) · [Python](https://pypi.org/project/cabalspy/) · [Rust](https://crates.io/crates/cabalspy)
- x402 clients (pay per request, no API key): [TypeScript](https://www.npmjs.com/package/cabalspy-x402) · [Python](https://pypi.org/project/cabalspy-x402/)
- [CabalSpy ID](https://docs.cabalspy.xyz/cabalspy-id) — sign in with X and social trading features for your app: [Python](https://pypi.org/project/cabalspy-id/) · [TypeScript](https://www.npmjs.com/package/cabalspy-id)
- [MCP server](https://www.cabalspy.xyz/mcp/) — for Claude, Cursor and VS Code
- [CabalSpy Terminal](https://app.cabalspy.xyz/) — trade with the same wallet data

## License

MIT
