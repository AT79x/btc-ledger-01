# BTC Ledger entry: cross-sectional momentum + drawdown brake.
#
# Python 3.13, standard library only. Reads one candle line per asset on
# stdin (agent-fun/btc-ledger/v1), answers exactly one JSON decision line
# per input line, exits on EOF. Deterministic: integer math only, no clock,
# no randomness, no network.
#
# Strategy (see STRATEGY.md): rank ETH/SOL/RAY by trailing return over a
# 36-hour window, hold the leader, rotate only on a decisive reversal,
# exit to BTC when momentum breaks or equity drawdown hits the brake.
# Ranking uses LAGGED closes only (closes through the previous step), so the
# ETH/SOL/RAY lines of one step all see the same ranking.
#
# Own-ledger mirror: fills are inferred exactly like the kit baseline does
# (an order decided at t fills at the next candle's open when the next line
# closes at exactly t + 15 minutes). BTC balance and positions are tracked
# with integer pBTC math, so sizing and the brake read the same numbers the
# replay engine does.

import json
import sys

STEP_MS = 15 * 60_000
UNIVERSE = ("ETH", "SOL", "RAY")
START_PBTC = 10 ** 12
FEE_NUM, FEE_DEN = 9970, 10000  # 0.3% fee

# --- Parameters: literature priors, not fitted (see STRATEGY.md) ---
# Sensitivity checked on the practice window (full / half1 / half2):
#   ENTER 1% -> 0.914 / 0.963 / 0.932 (whipsaws in the flat half)
#   ENTER 2% -> 0.959 / 1.000 / 0.944 (stays in cash while flat: correct)
#   + HYST 2pp, BRAKE 5% -> 0.962 / 1.000 / 0.965 (chosen; flat around it:
#   EXIT -1% instead of 0 gives 0.967 / 1.000 / 0.965, LB 96/192 give
#   0.890 / 0.938 -- the region is flat, the 2% entry is the real signal)
LOOKBACK = 144       # 36 h trailing-momentum window (candles); 24-48 h range
ENTER_BPS = 200      # 2.0% trailing return required to enter the leader
EXIT_BPS = 0         # sell the holding when its trailing return turns negative
HYST_BPS = 200       # 2.0 pp edge for the challenger before rotating
BRAKE_BPS = 500      # 5.0% equity drawdown from peak -> exit everything to BTC
COOLDOWN = LOOKBACK // 12  # 12 steps (3 h) no re-entry after a brake exit
MIN_HIST = LOOKBACK // 6    # 24 closes (6 h) of history before the first trade

HOLD = {"action": "hold"}


def after_fee(x):
    return (x * FEE_NUM) // FEE_DEN


def value(qty, price):
    return (qty * price) // START_PBTC


class Bot:
    def __init__(self):
        # closes[a]: every close seen, in order. step_len[a]: length of
        # closes[a] at the start of the current step -- ranking reads only
        # closes[a][:step_len[a]], i.e. closes through the previous step.
        self.closes = {a: [] for a in UNIVERSE}
        self.step_len = {a: 0 for a in UNIVERSE}
        self.latest = {a: 0 for a in UNIVERSE}
        self.qty = {a: 0 for a in UNIVERSE}
        self.btc = START_PBTC
        self.pending = {}  # asset -> (side, amount, t_decided)
        self.peak = START_PBTC
        self.cooldown_until = -1
        self.cur_t = None
        self.step = -1

    def equity(self):
        e = self.btc
        for a in UNIVERSE:
            if self.qty[a] > 0:
                e += value(self.qty[a], self.latest[a])
        return e

    def holding(self):
        return any(self.qty[a] > 0 for a in UNIVERSE) or bool(self.pending)

    def held_asset(self):
        for a in UNIVERSE:
            if self.qty[a] > 0 or a in self.pending:
                return a
        return None

    def signals(self):
        """Per-asset (trailing return in bps, above its SMA?) on lagged closes.
        Returns None until every asset has MIN_HIST lagged closes."""
        out = {}
        for a in UNIVERSE:
            hist = self.closes[a][: self.step_len[a]]
            if len(hist) < MIN_HIST:
                return None
            window = hist[-LOOKBACK:]
            first = window[0]
            last = window[-1]
            ret_bps = (last - first) * 10000 // first
            above_sma = last * len(window) > sum(window)
            out[a] = (ret_bps, above_sma)
        return out

    def decide(self, line):
        try:
            c = json.loads(line)
        except (ValueError, RecursionError):
            return HOLD
        if not isinstance(c, dict):
            return HOLD
        asset, t = c.get("asset"), c.get("t")
        open_, close = c.get("open"), c.get("close")
        if asset not in UNIVERSE or type(t) is not int:
            return HOLD
        if not (isinstance(open_, str) and open_.isdigit()
                and isinstance(close, str) and close.isdigit()):
            return HOLD
        if len(open_) > 20 or len(close) > 20:
            return HOLD
        o, k = int(open_), int(close)

        # New step: freeze the lagged history lengths for this step.
        if self.cur_t is None or t != self.cur_t:
            self.cur_t = t
            self.step += 1
            for a in UNIVERSE:
                self.step_len[a] = len(self.closes[a])

        # Apply this asset's pending fill (decided last step, fills at this
        # candle's open when this is the very next step).
        pend = self.pending.pop(asset, None)
        if pend is not None:
            side, amount, t_dec = pend
            if t == t_dec + STEP_MS:
                if side == "buy":
                    q = (after_fee(amount) * START_PBTC) // o
                    if q > 0:
                        self.btc -= amount
                        self.qty[asset] += q
                else:
                    gross = value(amount, o)
                    self.btc += after_fee(gross)
                    self.qty[asset] -= amount
            # else: no candle at the next step -> order rejected, nothing changes.

        self.closes[asset].append(k)
        self.latest[asset] = k

        e = self.equity()
        if e > self.peak:
            self.peak = e

        # --- Drawdown brake: exit everything to BTC, reset the peak, cool off.
        if self.holding() and (self.peak - e) * 10000 >= self.peak * BRAKE_BPS:
            if self.qty[asset] > 0 and asset not in self.pending:
                self.cooldown_until = self.step + COOLDOWN
                self.peak = e
                amt = min((e * START_PBTC) // k, self.qty[asset])
                self.pending[asset] = ("sell", amt, t)
                return {"action": "sell", "pct": 100}
            return HOLD

        if self.step < self.cooldown_until:
            return HOLD

        sig = self.signals()
        if sig is None:
            return HOLD
        leader = max(UNIVERSE, key=lambda a: sig[a][0])
        lead_ret, lead_sma = sig[leader]

        held = self.held_asset()
        if held is None:
            # Cash: buy the leader on its own line only. 99% (not 100%):
            # a sell always leaves a few units of dust unsold (integer
            # flooring), so 100% of E can exceed the BTC balance by ~1 pBTC
            # and be rejected; 99% always fits and costs ~0.08% of upside.
            if asset == leader and lead_ret >= ENTER_BPS and lead_sma:
                self.pending[asset] = ("buy", (e * 99) // 100, t)
                return {"action": "buy", "pct": 99}
            return HOLD
        if asset != held:
            return HOLD
        # Managing the held asset on its own line.
        held_ret = sig[held][0]
        if held_ret < EXIT_BPS:
            # Sell 100%: the engine sells min(floor(E*10^12/close), qty),
            # which can leave a few units of dust -- mirror that exactly.
            amt = min((e * START_PBTC) // k, self.qty[asset])
            self.pending[asset] = ("sell", amt, t)
            return {"action": "sell", "pct": 100}
        if leader != held and lead_ret >= ENTER_BPS and lead_ret - held_ret >= HYST_BPS:
            amt = min((e * START_PBTC) // k, self.qty[asset])
            self.pending[asset] = ("sell", amt, t)
            return {"action": "sell", "pct": 100}
        return HOLD


def main():
    bot = Bot()
    out = sys.stdout
    src = sys.stdin.buffer
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(bot.decide(line), separators=(",", ":")) + "\n")
        out.flush()


main()
