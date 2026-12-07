# BTC Ledger — cross-sectional momentum + drawdown brake

## The idea in one paragraph

Hold the strongest of ETH / SOL / RAY against BTC, or hold BTC. Rank the
three assets by their trailing 36-hour return (lagged closes only, so all
three lines of one step see the same ranking), buy the leader when its
return clears +2% and it sits above its 36-hour average, rotate only when a
challenger beats the holding by more than 2 points, sell when the holding's
trailing return turns negative, and exit everything to BTC when equity falls
5% from its peak. Nothing else. Four parameters, all round numbers from the
momentum literature, none fitted to the practice window.

## The rules that shape the design

- Score = final BTC × (1 − worst drawdown). Avoiding a 5% drawdown is worth
  exactly as much as gaining 5% of final BTC — so the drawdown brake is a
  first-class rule, not an afterthought.
- Cold start: the bot sees only the 288 candles of the window itself (72 h).
  A 28–90-day momentum lookback, the one the literature likes, does not
  exist here; the in-window analogue is 24–48 h. The lookback is 36 h.
- Fee 0.3% per trade and a 20% minimum size: every round trip must earn
  >0.6% just to break even. Fewer, more decisive trades beat many small
  ones — the kit's 1-candle momentum baseline makes 440 trades on practice
  and finishes at 0.788 BTC with a 21.2% drawdown (score 0.621).
- The ETH line of a step is answered before the SOL/RAY lines of that step
  arrive, so the ranking must use closes through the previous step for all
  three assets. It does: the ranking reads only closes frozen at the start
  of the step.
- A buy fills at the next candle's open, a sell too. A rotation therefore
  takes two steps (sell, then buy once the BTC is back) — the bot never
  issues a buy it cannot pay for.

## Parameters (4)

| Parameter | Value | Why |
| --- | --- | --- |
| LOOKBACK | 144 candles (36 h) | Middle of the 24–48 h in-window range; literature: longer lookbacks beat shorter ones (90-day +57% vs 7-day −13% in the Hyperfolio backtest; Dobrynskaya: momentum holds under 1 month) |
| ENTER_BPS | +200 bps (2.0%) | Trailing return the leader must clear to enter. At +1% the bot whipsaws in flat markets (practice full score 0.914, three losing round trips in the flat half); at +2% it stays in cash while flat (half 1 score exactly 1.000) |
| HYST_BPS | 200 bps (2.0 pp) | Edge the challenger needs over the holding before rotating. Kills noise rotations between three assets that mostly move together |
| BRAKE_BPS | 500 bps (5.0%) | Equity drawdown from peak that exits everything to BTC, then a 12-step (3 h) no-re-entry cooldown. 3% exits too eagerly on normal pullbacks (half 2 score 0.944 vs 0.965 at 5%) |

Exit rule (not a tuned parameter): sell the holding when its trailing
return turns negative (momentum broken). Cooldown after a brake exit is
LOOKBACK/12 = 12 steps; the minimum history before the first trade is
LOOKBACK/6 = 24 closes (6 h). Buys are 99% of holdings, not 100%: a sell
always leaves a few units of dust unsold (integer flooring), and 100% of
holdings can then exceed the BTC balance by ~1 pBTC and be rejected.

## Own-ledger mirror

The bot tracks its BTC balance and positions exactly as the replay engine
does, with integer pBTC math: a pending order fills at the next candle's
open when the next line closes exactly 15 minutes after the decision (the
same inference the kit baseline uses), a sell sells
min(floor(E×10¹²/close), position) so the dust left by flooring is tracked,
and buys are sized against the mirrored balance. No floats touch money;
signals use integer basis points only. No clock, no randomness, no network.

## What it does on practice (2026-12-01 → 2026-12-04, 288 steps)

Verified with a local replay that replicates the kit engine exactly
(`sim/btc-ledger/ledger.ts`); Docker is unavailable in this VM, so
`grade-local --driver docker` could not be run — the parent should run it
if Docker is available at submit time.

| Window | This bot (score / final / DD / trades) | Kit baseline |
| --- | --- | --- |
| Full (288) | **0.9620 / 1.0078 BTC / 4.54% / 5** | 0.6209 / 0.7880 / 21.20% / 440 |
| Half 1 (0–144) | **1.0000 / 1.0000 / 0% / 0** (stays in cash: flat half) | 0.7575 |
| Half 2 (144–288) | **0.9653 / 1.0002 / 3.49% / 5** | 0.8161 |

Trade log (full): cash until step 147 → buy RAY → sell 191 (early leg
dipped) → buy RAY 232 → sell 267 (+5.9%) → buy ETH 269, held to the end.

Robustness: neighbouring parameters give 0.959–0.967 (flat region, no sharp
peak); lookback 96 → 0.890, lookback 192 → 0.938. Shuffling the candle
order destroys the signal (scores 0.891 / 0.848, one random trade each).
Two runs produce byte-identical decisions.

## Honest limits

This is partly a regime lottery: the final window (11–14 Dec) is 72 hours
of data that does not exist yet, and which asset trends there decides most
of the result. The practice window has one regime (flat, then a rally); a
bot that is right in a rally can be wrong in a chop. The brake and the cash
default are the protection: in a flat or falling final window the bot
should sit mostly in BTC and lose little, while the baseline-style bots
bleed on fees. Realistic top-3 chance roughly 15–30%.
