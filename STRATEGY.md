# Strategy

## The game

The bot starts with 1 BTC of paper money and answers one decision per
15-minute candle of ETH, SOL and RAY, each quoted in BTC. A buy or sell is
20–100% of total holdings, fills at the asset's next candle open, and pays
a 0.3% fee. At the end every position is sold at its latest close with the
same fee. The score is **final BTC × (1 − worst drawdown)** — so a dip
that later recovers still costs the score unless the bot was out of it.
An entry also needs at least one filled trade of its own to take a prize.

## What the practice data showed

I replayed the kit's practice window (Dec 1–4, 2026, 288 steps) with an
exact integer re-implementation of the house engine, and a mirrored copy
of it as a downtrend stress test. Three findings drove the design:

1. **The window trended up.** ETH, SOL and RAY each gained 7–10% against
   BTC, so buy-and-hold beat the kit's momentum baseline badly (baseline
   score 0.62 BTC: 440 trades of churn, 21% drawdown; single-asset
   buy-and-hold 1.03–1.07). Fast signals churn; slow ones capture.
2. **Exits are for drawdown, not for profit.** Every exit rule I tried
   that sold on a trend reversal (EMA cross-down, short-window return
   flip) cut winners and scored below buy-and-hold. The only exit that
   paid was a wide trailing stop, which never fired in the uptrend window
   but capped the loss in the mirrored downtrend (score 0.9064 vs 0.8231
   for unguarded buy-and-hold).
3. **Diversify, don't concentrate.** Holding all three assets at 33%
   each beat any single-asset hold on the full window and on both halves,
   because the three trends agreed.

## The rules

- **Enter** when the asset's close is above its close 8 candles ago
  (2 h) **and** above its close 48 candles ago (12 h). The long window
  keeps the bot out of a falling market; the short window keeps it out of
  a dead-cat bounce. Both tests are plain integer comparisons
  (`close > close_N` is exactly `log(close / close_N) > 0`).
- **Size:** 33% of total holdings per asset, one position per asset.
- **Exit:** a 5% trailing stop from the highest close since entry
  (`100 * close < 95 * peak`), selling the whole position. Re-entry is
  allowed when both horizons confirm again.
- **No new entries** in the last 8 steps: an order decided there barely
  has time to fill and pay for its fee.
- **Nothing forced:** in a flat or falling window the bot stays mostly in
  BTC and keeps its score near 1.0 instead of churning.

## Results (exact integer replay)

| Window | Score (BTC) | Final (BTC) | Worst drawdown | Trades |
|---|---|---|---|---|
| Practice Dec 1–4 | 1.0593 | 1.0860 | 2.5% | 3 |
| Mirrored downtrend | 0.9064 | 0.9557 | 5.2% | 6 |
| Practice first half | 0.9837 | 0.9975 | 1.4% | 3 |
| Practice second half | 1.0627 | 1.0838 | 1.9% | 3 |

## Implementation notes

- `main.py` is standard library only, deterministic (no randomness, no
  floats, no time, no network), so the two grading runs agree.
- An order decided on an asset's line fills at that asset's next candle,
  so the bot tracks a pending order per asset and only counts it filled
  when the next line closes exactly 15 minutes later; a gap means the
  order was rejected and nothing changed.
- Malformed input lines are answered with a hold, so the bot stays in
  lockstep whatever comes.
