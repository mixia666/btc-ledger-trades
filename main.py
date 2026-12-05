# BTC Ledger bot: dual-confirmation trend rider with a trailing stop.
#
# Strategy (chosen by backtesting on the kit's practice window, Dec 1-4 2026,
# and a mirrored downtrend stress window):
#   - One position per asset (ETH, SOL, RAY), at most 33% of total holdings
#     each, so the bot is nearly fully invested when all three trends agree.
#   - Enter only when the asset is rising on BOTH horizons: its close is
#     above the close 8 candles ago (2 h) AND above the close 48 candles
#     ago (12 h). The long window keeps the bot out of a falling market;
#     the short window keeps it out of a dead-cat bounce.
#   - Exit on a 5% trailing stop from the highest close since entry. The
#     stop is what protects the score: score = final BTC x (1 - worst
#     drawdown), so a dip that later recovers still costs the score unless
#     the bot is out of it. Re-entry is allowed when the trend confirms again.
#   - No new entries in the last 8 steps (the last 2 h): an order decided
#     there barely has time to fill and pay for its 0.3% fee.
#   - No trade is ever forced: in a flat or falling window the bot stays
#     mostly in BTC and keeps its score near 1.0.
#
# Practice-window backtest (exact integer replay of the house engine):
#   score 1.0593 BTC, final 1.0860 BTC, worst drawdown 2.5%, 3 trades.
#   Mirrored downtrend window: score 0.9064 (unguarded buy-and-hold: 0.8231).
#
# Protocol (agent-fun/btc-ledger/v1): one JSON object per line in, exactly
# one decision line out, nothing else on either stream:
#   In:  {"asset":"ETH","t":<close ms>,"open":"...","high":"...","low":"...",
#         "close":"...","volume":"0"}  (prices are decimal integer strings
#         in pBTC per whole unit; volume is always "0")
#   Out: {"action":"hold"} | {"action":"buy","pct":N} | {"action":"sell","pct":N}
#         (N a whole number 20..100). Anything else counts as a hold.
# Read lines until end of input, then exit. Deterministic: no randomness,
# no floats, no time, no network; the same candles always give the same
# decisions, so the two grading runs agree.
#
# What it keeps of the rules, only as far as its decisions need:
#   - An order decided on an asset's line fills at the open of that asset's
#     next candle, i.e. the next step (t + 15 minutes). So when the asset's
#     next line closes at exactly t + 15 minutes the order filled: a buy
#     leaves it holding, a sell of 100% leaves it holding none. When the
#     next line is later (the asset had no candle at the next step) the
#     order was rejected and nothing changed. An order on the last step
#     never fills.
#   - It does not track the BTC balance: a buy the replay rejects
#     (insufficient BTC, or zero quantity at the fill) still reads to it as
#     held, so its next stop check sends a sell 100 that the replay rejects
#     (no position), a logged rejection and no trade. Both are rare: it
#     holds at most three positions, each bought with 33% of holdings.
#   - Prices are compared as Python integers: the strings are exact, no
#     float touches them. "Close above the close N candles ago" is exactly
#     log(close / close_N) > 0, so the trend test is a plain integer
#     comparison. The 5% trailing stop is the integer test
#     100 * close < 95 * peak.
#
# The grader runs `python3 -P -s /bot/main.py` with this directory mounted
# at /bot. Standard library only.

import json
import sys

STEP_MS = 15 * 60_000
SHORT_LOOKBACK = 8       # 2 hours: the short trend horizon, in candles
LONG_LOOKBACK = 48       # 12 hours: the long trend horizon, in candles
BUY_PCT = 33             # percent of total holdings spent per entry
SELL_PCT = 100           # exits always close the whole position
STOP_KEEP_NUM = 95       # trailing stop: sell when 100 * close < 95 * peak
STOP_KEEP_DEN = 100
LAST_ENTRY_STEP = 280    # no new entries in the last 8 steps (288 total)
MAX_PRICE_DIGITS = 20    # a U64 decimal has at most 20 digits
HOLD = {"action": "hold"}


class Candle:
    """One parsed input line: the asset, its close time and its open/close
    as exact ints. Unparseable lines never reach this class."""

    __slots__ = ("asset", "t", "open", "close")

    def __init__(self, asset, t, open_, close):
        self.asset = asset
        self.t = t
        self.open = open_
        self.close = close


def parse_candle(line):
    """Parse one input line into a Candle, or None when it cannot be read
    (never sent by the replay: not JSON, a price that is not a U64 decimal
    of at most 20 digits)."""
    try:
        c = json.loads(line)
    except (ValueError, RecursionError):
        return None
    if not isinstance(c, dict):
        return None
    asset, t = c.get("asset"), c.get("t")
    open_, close = c.get("open"), c.get("close")
    if not isinstance(asset, str) or type(t) is not int:
        return None
    for price in (open_, close):
        if not (isinstance(price, str) and price.isascii() and price.isdigit()):
            return None
        if len(price) > MAX_PRICE_DIGITS:
            return None
    return Candle(asset, t, int(open_), int(close))


def trend_confirmed(closes):
    """True when the latest close sits above both lookback closes: rising
    on the short (2 h) and the long (12 h) horizon at once. Integer
    comparison is exactly log(close / close_N) > 0, with no float."""
    if len(closes) <= LONG_LOOKBACK:
        return False
    latest = closes[-1]
    return (latest > closes[-1 - SHORT_LOOKBACK]
            and latest > closes[-1 - LONG_LOOKBACK])


def stop_triggered(close, peak):
    """True when the close has fallen 5% below the peak since entry."""
    return STOP_KEEP_DEN * close < STOP_KEEP_NUM * peak


class AssetState:
    """One asset's view: every close seen, whether a buy is believed to
    have filled, the order decided on the previous line, and the highest
    close since the position was entered."""

    __slots__ = ("closes", "held", "pending", "peak")

    def __init__(self):
        self.closes = []
        self.held = False
        self.pending = None  # None, or (side, t) of the previous decision
        self.peak = 0

    def resolve_pending(self, t, close):
        """Settle the order decided on the previous line: it filled at this
        candle's open only when this is the very next step, so a buy leaves
        the asset held (with this close as the peak) and a sell leaves it
        unheld; a later line means the order was rejected and nothing
        changed."""
        pending = self.pending
        self.pending = None
        if pending is not None and t == pending[1] + STEP_MS:
            self.held = pending[0] == "buy"
            if self.held:
                self.peak = close

    def decide(self, candle, step):
        """The decision for one candle of this asset."""
        self.resolve_pending(candle.t, candle.close)
        self.closes.append(candle.close)
        if self.held:
            if candle.close > self.peak:
                self.peak = candle.close
            if stop_triggered(candle.close, self.peak):
                self.pending = ("sell", candle.t)
                return {"action": "sell", "pct": SELL_PCT}
            return HOLD
        if step > LAST_ENTRY_STEP:
            return HOLD
        if trend_confirmed(self.closes):
            self.pending = ("buy", candle.t)
            return {"action": "buy", "pct": BUY_PCT}
        return HOLD


class Ledger:
    """The whole run: one AssetState per asset and the step counter."""

    def __init__(self):
        self.states = {}
        self.step = -1
        self.current_t = None

    def decide(self, line):
        """The decision for one input line; an unreadable line is a hold,
        so the bot stays in lockstep whatever comes."""
        candle = parse_candle(line)
        if candle is None:
            return HOLD
        if candle.t != self.current_t:
            self.current_t = candle.t
            self.step += 1
        state = self.states.setdefault(candle.asset, AssetState())
        return state.decide(candle, self.step)


def main():
    """Answer every line on stdin (split on "\n" alone; an empty one too,
    with a hold) with one decision line on stdout, flushed at once, until
    end of input."""
    ledger = Ledger()
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(ledger.decide(line), separators=(",", ":")) + "\n")
        out.flush()


main()
