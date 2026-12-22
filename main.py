"""Volatility-breakout bot for hourly Solana bars (agent-fun/bars-replay/v1).

Idea: most hourly bars are noise inside a range; the profitable hours are
the ones that escape it. This bot stays in cash until a symbol closes above
its prior 18-bar high with an expanding true range and a strong bar body --
a genuine range break, not a wick -- then rides it with a trailing stop.
Breakouts that arrive already extended (a huge single bar) are skipped:
chasing them pays the slippage and the reversal.

Risk rules: at most four positions, size inversely proportional to recent
ATR (10%-22% of equity), a hard stop, a 3% trailing stop from the best
close since entry, an exit when price falls back under its 10-bar EMA, a
take-profit, and a 20-bar time exit. Pure function of the bars seen: no
clock, no randomness, no network.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

RANGE_WIN = 18          # bars in the Donchian range that must break
MIN_HISTORY = 20
BREAK_MARGIN = 0.000    # close must clear the prior high
MAX_CHASE = 0.050       # skip breakouts whose bar already moved over 5%
MIN_BODY = 0.35         # (close-open)/(high-low) must show buyers in control
ATR_FAST = 14
ATR_SLOW = 48
ATR_EXPANSION = 0.95    # fast ATR must at least match the slow ATR
MAX_POSITIONS = 4
STOP_LOSS = -0.022
TRAIL_STOP = -0.030
TAKE_PROFIT = 0.070
MAX_HOLD_BARS = 20
COOLDOWN_BARS = 4
MAX_IMPACT_BPS = 60
BUY_SLIPPAGE_BPS = 250
SELL_SLIPPAGE_BPS = 300

bars = {}          # symbol -> [(open, high, low, close), ...]
opened_at = {}     # symbol -> seq its position was first seen
opened_price = {}  # symbol -> close then (fill proxy)
best_close = {}    # symbol -> highest close since entry
rest_until = {}    # symbol -> cooldown end seq
buy_sent = {}      # symbol -> seq a buy was sent
sell_sent = {}     # symbol -> seq a sell was sent


def atr(hist, window):
    """Mean true range over the last `window` bars, as a fraction of price."""
    if len(hist) < 3:
        return 0.0
    trs = []
    for i in range(max(1, len(hist) - window), len(hist)):
        _, h, l, c = hist[i]
        prev_c = hist[i - 1][3]
        trs.append(max(h - l, abs(h - prev_c), abs(l - prev_c)))
    last = hist[-1][3]
    if not trs or last <= 0:
        return 0.0
    return (sum(trs) / len(trs)) / last


def ema_close(hist, span):
    k = 2.0 / (span + 1.0)
    out = hist[0][3]
    for bar in hist[1:]:
        out = bar[3] * k + out * (1.0 - k)
    return out


def is_breakout(hist):
    """Range break with expanding volatility and a buyer-controlled body."""
    if len(hist) < MIN_HISTORY:
        return False
    o, h, l, c = hist[-1]
    prior_high = max(b[1] for b in hist[-RANGE_WIN - 1:-1])
    if c <= prior_high * (1.0 + BREAK_MARGIN):
        return False
    if o > 0 and c / o - 1.0 > MAX_CHASE:
        return False
    span = h - l
    if span <= 0 or (c - o) / span < MIN_BODY:
        return False
    fast, slow = atr(hist, ATR_FAST), atr(hist, ATR_SLOW)
    if slow > 0 and fast < slow * ATR_EXPANSION:
        return False
    # The break must also hold above the short trend, not spike through it.
    return c > ema_close(hist, 10)


def track(state):
    held = set(state.positions)
    for sym in list(opened_at):
        if sym not in held:
            opened_at.pop(sym, None)
            opened_price.pop(sym, None)
            best_close.pop(sym, None)
            sell_sent.pop(sym, None)
            rest_until[sym] = state.seq + COOLDOWN_BARS
    for sym in held:
        buy_sent.pop(sym, None)
        hist = bars.get(sym, [])
        last = hist[-1][3] if hist else 0.0
        if sym not in opened_at:
            opened_at[sym] = state.seq
            opened_price[sym] = last
            best_close[sym] = last
        elif last > best_close.get(sym, 0.0):
            best_close[sym] = last
    for book in (buy_sent, sell_sent):
        for sym, sent in list(book.items()):
            if state.seq - sent >= 3:
                del book[sym]


def exits(state):
    orders = []
    for sym in sorted(state.positions):
        if sym in sell_sent:
            continue
        hist = bars.get(sym, [])
        if not hist or opened_price.get(sym, 0) <= 0:
            continue
        last = hist[-1][3]
        pnl = last / opened_price[sym] - 1.0
        from_best = last / best_close[sym] - 1.0 if best_close.get(sym, 0) > 0 else 0.0
        age = state.seq - opened_at.get(sym, state.seq)
        failed_break = age >= 2 and last < ema_close(hist, 10)
        if (pnl <= STOP_LOSS or pnl >= TAKE_PROFIT or from_best <= TRAIL_STOP
                or age >= MAX_HOLD_BARS or failed_break):
            orders.append({
                "side": "sell",
                "symbol": sym,
                "qty": state.positions[sym].qty,
                "max_slippage_bps": SELL_SLIPPAGE_BPS,
            })
            sell_sent[sym] = state.seq
    return orders


def entries(state, slots):
    orders = []
    spent = 0
    # Strongest break first: rank by how far the close cleared the range.
    ranked = []
    for sym in sorted(bars):
        hist = bars[sym]
        if sym in state.positions or sym in buy_sent or sym in sell_sent:
            continue
        if state.seq < rest_until.get(sym, -1):
            continue
        if not is_breakout(hist):
            continue
        prior_high = max(b[1] for b in hist[-RANGE_WIN - 1:-1])
        ranked.append((hist[-1][3] / prior_high - 1.0, sym))
    ranked.sort(reverse=True)
    for _, sym in ranked:
        if len(orders) >= slots:
            break
        vol = atr(bars[sym], ATR_FAST)
        frac = 0.16 * (0.012 / max(vol, 0.005))
        frac = max(0.10, min(0.22, frac))
        notional = int(state.equity * frac)
        notional = min(notional, state.cash - spent, state.weight_room(sym))
        if notional < 2_000_000:
            continue
        impact = state.impact_bps(sym, notional)
        if impact is not None and impact > MAX_IMPACT_BPS:
            continue
        orders.append({
            "side": "buy",
            "symbol": sym,
            "notional_quote_units": notional,
            "max_slippage_bps": BUY_SLIPPAGE_BPS,
        })
        buy_sent[sym] = state.seq
        spent += notional
    return orders


def on_batch(state, batch):
    for bar in batch["bars"]:
        bars.setdefault(bar["symbol"], []).append(
            (float(bar["o"]), float(bar["h"]), float(bar["l"]), float(bar["c"]))
        )
    track(state)
    if state.warming_up:
        return []
    orders = exits(state)
    slots = MAX_POSITIONS - (len(state.positions) - len(orders) + len(buy_sent))
    if slots > 0:
        orders += entries(state, slots)
    return orders[:16]


if __name__ == "__main__":
    makefun_bars.run(on_batch)
