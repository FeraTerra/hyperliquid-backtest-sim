# Hyperliquid Backtest Simulator & ALO Execution Starter

[![Hyperliquid L3 FIFO Backtest CI](https://github.com/FeraTerra/hyperliquid-backtest-sim/actions/workflows/ci.yml/badge.svg)](https://github.com/FeraTerra/hyperliquid-backtest-sim/actions/workflows/ci.yml)
[![PyPI - feraterra](https://img.shields.io/pypi/v/feraterra.svg)](https://pypi.org/project/feraterra/)
[![License: MIT](https://img.shields.io/badge/License-MIT-emerald.svg)](LICENSE)
[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/FeraTerra/hyperliquid-backtest-sim/blob/main/hyperliquid_fifo_backtest.ipynb)

Reproducible Python starter for **Hyperliquid perpetuals backtesting** and **local Shadow-CLOB execution simulation** powered by [`feraterra`](https://pypi.org/project/feraterra/) ([feraterra.app](https://feraterra.app)).

## Why OHLCV & Mid-Price Hyperliquid Backtesters Fail Live

Hyperliquid runs an on-chain L1 Central Limit Order Book (CLOB) with strict price-time (FIFO) priority, `Alo` (`Add Liquidity Only` / post-only) maker orders, and millisecond cancel races:

1. **Queue Starvation on Benign Moves:** Joining best bid behind `15+ ETH` or `$25k+ BTC` means small taker prints do not reach your `sequence_num`.
2. **Adverse Selection in the Cancel Window:** When `ETH-PERP` or `BTC-PERP` breaks through support, toxic sweeps clear the entire level *after* your bot emits a cancel request but *before* `t + cancel_latency_ms`.
3. **ALO Post-Only Rejections:** Fast spread compressions reject crossing `Alo` quotes instead of gifting maker rebates.

---

## 30-Second Quickstart (Free Local Hobby Tier — Zero API Keys)

```bash
git clone https://github.com/FeraTerra/hyperliquid-backtest-sim.git
cd hyperliquid-backtest-sim
pip install -r requirements.txt

# Check local C++23 engine & replay ETH-PERP funding squeeze + BTC-PERP 5-sigma crash:
feraterra doctor
python run_hl_backtest.py
```

Included deterministic L2 + trade-sweep `.trace.jsonl` tapes:
- `traces/hyperliquid_eth_funding_squeeze.trace.jsonl` — `ETH-PERP` `+4.0%` short squeeze followed by `-4.5%` mean-reversion whipsaw.
- `traces/hyperliquid_btc_flash_crash.trace.jsonl` — `BTC-PERP` `-8.5%` 5-sigma liquidation waterfall with toxic sweeps.

---

## Live Hyperliquid Shadow Paper-Trading (`/info` & `/exchange` Proxy)

Test any existing Python, Rust, or TypeScript Hyperliquid bot against **live** Hyperliquid L2 + trade streams without risking mainnet or fighting broken testnet liquidity:

```bash
feraterra up --venue hyperliquid --symbols ETH-PERP
```

Point your bot's base URL to `http://127.0.0.1:8085` (`/info` and `/exchange` with `{"limit": {"tif": "Alo"}}` support) and open `http://127.0.0.1:8090` for live FIFO vs. Naive PnL markout curves.

## Import Historical Tardis / S3 `hyperliquid-archive` Tapes or Record Live Books

```bash
# Import Tardis.dev book_snapshot_25 + trades (.csv.gz) or decompressed s3://hyperliquid-archive/.../l2Book/<COIN>
feraterra import --input tardis_sol_book25.csv.gz --trades tardis_sol_trades.csv.gz --out traces/sol_hist.trace.jsonl

# Or record live Hyperliquid L2 + prints directly from your IP
feraterra record --venue hyperliquid --symbol SOL --duration-sec 300 --out traces/sol_live.trace.jsonl
feraterra replay --trace traces/sol_live.trace.jsonl --bot bots/hyperliquid_alo_mm.py --cancel-latency-ms 100 --html-out sol_report.html
```

## Deep-Dive Guides

- [How to Backtest Hyperliquid Perpetual Bots Against L3 Queue Priority & Funding Squeezes](https://feraterra.app/guides/hyperliquid-backtest-simulator)
- [Why Mid-Price Backtests Lie: L3 FIFO Queue Position & Markout Math](https://feraterra.app/guides/orderbook-queue-position-backtesting)
- [Fera Terra Benchmarks & CI Gates](https://github.com/FeraTerra/feraterra-benchmarks)

---

## Live `l2Book` Funding Carry Scanner, `0x` Auto-Tuner & Two-Book Spot–Perp Simulator (`v1.2.0+`)

Walk live Hyperliquid perpetual `l2Book` ladders to compute net 7-day funding carry after round-trip book impact at **[https://feraterra.app/tools/live-market-scanner](https://feraterra.app/tools/live-market-scanner)**, audit real fee drag & 60-second adverse selection on any public `0x` address at **[https://feraterra.app/audit](https://feraterra.app/audit)**, or simulate synchronized Spot–Perp basis legging risk at **[https://feraterra.app/tools/arbitrage-legging-calculator](https://feraterra.app/tools/arbitrage-legging-calculator)**:

```bash
# 0. Scan live Hyperliquid perps with exact L2 book-walk impact & net 7-day cash-and-carry ranking
feraterra scan --venue hyperliquid --direction positive --clip-usd 5000

# 1. Audit real Hyperliquid fills + empirical taker->maker fee delta & breakeven half-spread bps
feraterra audit 0xYourWalletAddress --venue hyperliquid

# 2. Closed-loop C++23 Auto-Tuner: audit 0x wallet -> pull #1 bleeding perp tape -> sweep half-spreads
feraterra tune 0xYourWalletAddress --venue hyperliquid

# 3. Simulate two-book Spot + Perp basis carry & funding accrual (or add --live --symbol ETH)
python run_basis_carry_benchmark.py
feraterra arb-sim --scenario hyperliquid_basis_carry --live --symbol ETH

# 4. Run a local 127.0.0.1:8087 live order-book circuit breaker (QUOTE | WIDEN | PAUSE)
feraterra guard --venue hyperliquid --symbols BTC --port 8087
```

Need C++23 wallet auto-tuning (`feraterra tune`), full 170+ market L2 radar (`feraterra scan --top 100 --watch`), 2,000-fill wallet audits, two-book `hyperliquid_basis_carry` CLI runs, and 7-day continuous `guard` without a monthly subscription? Grab the **$9 one-time 7-Day Pro Pass** (zero auto-renewal) at **[https://feraterra.app/#pricing](https://feraterra.app/#pricing)**.
