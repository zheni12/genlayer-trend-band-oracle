# TrendBandOracle — Consensus BTC/USD Trend-Band Oracle

An Intelligent Contract on GenLayer that agrees on the current **BTC/USD
price band** (in $500 steps) through validator consensus — and, unlike a
plain price-band oracle, also stores the **trend direction**: whether the
band moved up, down, or stayed flat since the previous update. A reusable
DeFi primitive: trend-following triggers, range-breakout alerts and lending
risk signals need an agreed band *and* an agreed direction, not an exact
price — exact prices can never reach consensus, because validators fetch
the live price at slightly different moments.

## Why bands + direction, not exact prices

Every GenLayer validator independently executes the non-deterministic
fetch. Two validators fetching BTC/USD one second apart can see prices
tens of dollars apart, so `strict_eq` on a raw price would almost never
agree. The contract therefore rounds the fetched price down to the nearest
**$500 band** (`int(price // 500) * 500`) *inside* the non-deterministic
block, and consensus is taken on the band via `gl.eq_principle.strict_eq`.
On every update the contract then compares the new band with the previous
one and stores the direction: `0 = down`, `1 = flat`, `2 = up`. A band only
changes when the price crosses a $500 boundary, which makes agreement
robust while the value stays useful — and the direction turns a static
snapshot into a trend signal a downstream contract can branch on
(`is_trending_up()` / `is_trending_down()`).

This is deliberately distinct from the sibling ETH-only BandOracle
($100 bands, no direction state): different asset (BTC), different band
width ($500, matched to BTC's price scale and volatility), and new state
(`prev_band` + `direction`) with new view methods.

## Sources (fallback chain, in order)

1. Binance public ticker — `api.binance.com/api/v3/ticker/price?symbol=BTCUSDT`
2. CoinGecko simple price — `api.coingecko.com/api/v3/simple/price?ids=bitcoin&vs_currencies=usd`
3. Coinbase exchange rates — `api.coinbase.com/v2/exchange-rates?currency=BTC`

The first source that parses wins. If a source is unreachable or
geo-blocked (Binance returns "restricted location" from some egress
networks — observed live at deploy time), the next one is tried. If all
three fail, the agreed value is `0` (no-data sentinel); `update_price`
does not overwrite a good band with `0`, and does not touch `prev_band`
or `direction` on a no-data round.

## State and methods

| Item | Type | Meaning |
|---|---|---|
| `last_band` | `bigint` | Agreed BTC/USD band, e.g. `61500` = $61,500–$61,999 |
| `prev_band` | `bigint` | Band before the latest update |
| `direction` | `bigint` | `0` = down, `1` = flat, `2` = up (vs `prev_band`) |
| `update_count` | `bigint` | Number of successful updates (1 at deploy) |
| `update_price()` | write | Re-fetches, re-agrees a band, updates direction; no-op on no-data |
| `get_last_band()` | view | Current agreed band |
| `get_prev_band()` | view | Previous agreed band |
| `get_direction()` | view | Trend direction code (0/1/2) |
| `get_band_size()` | view | Always `500` |
| `get_update_count()` | view | Update counter |
| `is_band_in_range(low, high)` | view | `low <= last_band < high` |
| `is_trending_up()` | view | `direction == 2` |
| `is_trending_down()` | view | `direction == 0` |

## Deployments (Studionet, chain 61999, gasless)

### W1 — pulu (`0x0F3BFB89038900ad0d94EAa5085664A5D0cB90fA`)

- Contract: `0x4D697Bc96F27718d24B1ed91A2641a937555DD1D`
- Deploy tx: `0x2e48d9f796104401fc939d99f14902cda39ce2b82ac7c06baca8442f54ccdb1a`
- Studio import: https://studio.genlayer.com/?import-contract=0x4D697Bc96F27718d24B1ed91A2641a937555DD1D

### Verification (live, 2026-11-27 ~17:30 WIB)

- `get_last_band()` → `61500`; `get_prev_band()` → `61500`;
  `get_direction()` → `1` (flat — correct at deploy, prev == last);
  `get_band_size()` → `500`; `get_update_count()` → `1`
- CoinGecko at the same minute: BTC **$61,595** → band $61,500. Correct.
  (Coinbase agreed: $61,577.31. Binance geo-blocked from the deploy
  network, so the fallback chain carried the round.)
- `update_price()` tx `0xc2d65e098052a8b1b88d2453f4cd42d1d8109a1db2ee2f823b0958983cd7dd44`
  → SUCCESS, band stayed `61500`, `prev_band` stayed `61500`,
  `direction` stayed `1` (flat — correct, BTC $61,592 at that minute),
  `update_count` → `2`. The oracle is live, not a one-shot deploy.
- `is_band_in_range(60000, 62000)` → `true` (correct);
  `is_trending_up()` → `false`; `is_trending_down()` → `false`.

## How to use

```python
# any GenLayer client can read the band + trend, or refresh it:
oracle.update_price()              # refresh (anyone may call)
band = oracle.get_last_band()      # e.g. 61500
if oracle.is_trending_up():        # band crossed upward since last update
    trigger_long_entry()
assert oracle.is_band_in_range(60000, 62000)  # True
```

## Limitations (honest)

- **Single asset, fixed band size.** BTC/USD and $500 bands are hardcoded;
  generalising to other assets/bands is a one-line change per deploy.
- **Boundary risk.** If BTC sits exactly on a $500 boundary during a
  consensus round, validators can disagree and the update reverts — retry
  later. This is inherent to band oracles and is why the band exists.
- **Direction is band-granular, not price-granular.** A $400 rally inside
  one band reads as flat; direction only flips when a $500 boundary is
  crossed. That is the price of consensus.
- **Up/down branches verified by code path, not live yet.** The live
  verification above exercised the flat branch (direction stayed `1`);
  the up (`2`) and down (`0`) branches trigger only when BTC crosses a
  $500 boundary between updates.
- **Source trust.** The oracle trusts public price APIs; it does not
  verify the sources against each other beyond the fallback order.
- **No on-chain history.** Band history is reconstructible from
  transactions; only the latest two bands are stored on-chain.

## Files

- `trend_band_oracle.py` — the contract (v0.4.0 API, single canonical runner pin)
- `README.md` — this file
