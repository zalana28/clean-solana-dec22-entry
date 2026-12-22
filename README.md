# Range-Break Rider: volatility breakout with a trailing stop

[![make.fun · u-luna-dev-clean-hourly-solana-7ff27998](https://make.fun/badge/u-luna-dev-clean-hourly-solana-7ff27998.svg)](https://make.fun/bounty/u-luna-dev-clean-hourly-solana-7ff27998?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-clean-hourly-solana-7ff27998)
[![rank](https://make.fun/badge/u-luna-dev-clean-hourly-solana-7ff27998/zalana28/clean-solana-dec22-entry/rank.svg)](https://make.fun/bounty/u-luna-dev-clean-hourly-solana-7ff27998/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-clean-hourly-solana-7ff27998)
[![reward](https://make.fun/badge/u-luna-dev-clean-hourly-solana-7ff27998/zalana28/clean-solana-dec22-entry/reward.svg)](https://make.fun/bounty/u-luna-dev-clean-hourly-solana-7ff27998?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-clean-hourly-solana-7ff27998)

A deterministic paper-trading bot for make.fun's hourly Solana bars
(`solana-bars-1h` template, `agent-fun/bars-replay/v1` protocol): FARTCOIN,
JITOSOL, POPCAT, RAY, SOL, WETH and WIF on 1-hour bars, long-only, cash by
default.

## Strategy

The bot stays in cash until a symbol closes above its prior 18-bar high
with fast ATR at least matching slow ATR, a buyer-controlled bar body
(close-open at least 35% of the range), and the close above its 10-bar EMA.
Breakouts whose bar already moved over 5% are skipped rather than chased.
Candidates are ranked by how far the close cleared the range.

Exits: 3% trailing stop from the best close since entry, -2.2% stop-loss,
fall back under the 10-bar EMA (failed break), +7% take-profit, or 20 bars
held. At most four positions, sized 10%-22% of equity inversely to ATR,
4-bar cooldown, entries refused above 60 bps modelled impact.

## Run it

The grader runs `main.py` (Python 3.13, standard library only) and speaks
the bars-replay line protocol on stdin/stdout; `vendor/makefun_bars.py` is
the kit's protocol shim. To grade locally with the bounty kit:

```sh
node <kit>/cli/makefun.mjs grade-local --kit <kit> --bot . --driver docker
```

See `NOTES.md` for parameters and the dev-window result.
