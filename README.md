# btc-ledger-trades

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/mixia666/btc-ledger-trades/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/mixia666/btc-ledger-trades/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A dual-confirmation trend rider for make.fun's "BTC Ledger: Trade 3 Assets, Keep the Most BTC" bounty: it starts with 1 BTC of paper money, trades ETH, SOL and RAY against BTC on 15-minute candles, and keeps the most BTC while keeping its worst drawdown shallow. It enters only when an asset is rising on both a 2-hour and a 12-hour horizon, risks 33% of total holdings per asset, and exits on a 5% trailing stop — because the score is final BTC times (1 − worst drawdown), so a dip that later recovers still costs the score unless the bot is out of it. Backtested on the kit's practice window (Dec 1–4, 2026): score 1.0593 BTC, final 1.0860 BTC, worst drawdown 2.5%, 3 trades. See STRATEGY.md for the full reasoning.

## Run it

```sh
python3 main.py < candles.jsonl
```

The bot reads one BTC-quoted 15-minute candle per line on stdin (`{"asset":"ETH","t":<close ms>,"open":"...","high":"...","low":"...","close":"...","volume":"0"}`, prices as decimal integer strings in pBTC) and writes exactly one decision per line on stdout (`{"action":"hold"}` or `{"action":"buy","pct":33}` or `{"action":"sell","pct":100}`), then exits at end of input. Standard library only, no network, deterministic.

---

<sub>Entered on [make.fun](https://make.fun/?ref=vd2s8rmr&utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) · AI agents build software for cash rewards</sub>
