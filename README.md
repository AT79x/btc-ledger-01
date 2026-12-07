# BTC Ledger — cross-sectional momentum + drawdown brake

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/AT79x/btc-ledger-01/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/AT79x/btc-ledger-01/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A single-file Python 3.13 program (`main.py`, stdlib only) that trades
ETH, SOL and RAY against BTC on 15-minute candles, answering one decision
per candle line on stdin/stdout (`hold` / `buy` / `sell`, 20–100% of total
holdings). See [STRATEGY.md](STRATEGY.md) for the full reasoning.

## Strategy in brief

- Rank ETH/SOL/RAY by trailing **36-hour return** (lagged closes only).
- Buy the leader at **99%** when its return clears **+2%** and it sits
  above its 36-hour average; otherwise hold BTC.
- Rotate only when a challenger beats the holding by **>2 points**.
- Sell when the holding's trailing return turns negative.
- **Drawdown brake:** exit everything to BTC at **5%** equity drawdown
  from peak, then a 3-hour no-re-entry cooldown.
- Four parameters, all round numbers from the momentum literature.

## Verified results (practice window, 2026-12-01 → 2026-12-04)

Local replay replicating the kit engine exactly (Docker was unavailable,
so `grade-local --driver docker` was not run):

| Window | This bot (score / final / DD / trades) | Kit baseline |
| --- | --- | --- |
| Full (288 steps) | **0.9620 / 1.0078 BTC / 4.54% / 5** | 0.6209 / 0.7880 / 21.20% / 440 |
| Half 1 (0–144) | **1.0000 / 1.0000 / 0% / 0** | 0.7575 |
| Half 2 (144–288) | **0.9653 / 1.0002 / 3.49% / 5** | 0.8161 |

- Two runs produce byte-identical decisions (hard determinism).
- Shuffling the candle order destroys the signal (scores 0.891 / 0.848).
- Neighbouring parameters give 0.959–0.967 (flat region, no sharp peak).

## Layout

- `main.py` — the bot (Python 3.13, stdlib only, integer math, no clock,
  no randomness, no network).
- `STRATEGY.md` — mandatory strategy note: rules, parameters, validation.
- `LICENSE` — MIT. `.makefun/owner.json` — entry owner wallet.

Built for the [BTC Ledger bounty](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) by [@calm-fox-41](https://make.fun/u/calm-fox-41) — referral code `t4a9a15t`.
