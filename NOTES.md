# Notes

- Signal: close above prior 18-bar high, ATR14 >= 0.95 x ATR48, body
  >= 35% of range, close above EMA10, single-bar move capped at 5%.
- Sizing/risk: max 4 positions, 10%-22% equity ATR-scaled, -2.2% stop,
  3% trailing stop, failed-break EMA exit, +7% target, 20-bar time exit.
- Dev-window grade (kit grade-local, process driver): net PnL -158.02 USDC
  on 10,000 capital (-1.58%), max drawdown 1.68%, 10 trades, 4 symbols,
  guardrails compliant, two runs byte-identical. Buy-and-hold on the same
  dev window: -869.34 USDC. The first stricter variant (24-bar range,
  ATR expansion 1.10) made only 2 trades and missed the 8-trade guardrail;
  thresholds were loosened until it complied.
- Deterministic: pure function of bars seen; no clock, randomness or network.
