"""Reproducible two-book Hyperliquid Spot + Perp basis & C++23 funding carry legging benchmark.

Drives synchronized `BTC-SPOT` + `BTC-PERP` order books inside a shared C++23 `ArenaShadowClob`
with real `funding_delta_phi` short-perp funding accruals and competing 12 ms basis snipers.

Pass `--live --symbol ETH` to pull live Hyperliquid `metaAndAssetCtxs` funding/oracle + L2 depth.
"""

from __future__ import annotations

import argparse
from arenatwin.arb_simulator import format_arb_terminal, run_arbitrage_simulation


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="Hydrate from live Hyperliquid metaAndAssetCtxs + l2Book + 1m candles")
    ap.add_argument("--symbol", default="ETH", help="Hyperliquid coin symbol when --live is set (e.g., BTC, ETH, SOL, HYPE)")
    ns = ap.parse_args()

    if ns.live:
        live_res = run_arbitrage_simulation(
            scenario="hyperliquid_basis_carry",
            execution_mode="simultaneous_ioc",
            order_latency_ms=25.0,
            min_edge_bps=4.0,
            live=True,
            symbol=ns.symbol,
            minutes=30,
        )
        print(format_arb_terminal(live_res))
        return

    res = run_arbitrage_simulation(
        scenario="hyperliquid_basis_carry",
        execution_mode="simultaneous_ioc",
        steps=52,
        order_latency_ms=30.0,
        sniper_latency_ms=12.0,
        min_edge_bps=15.0,
        clip_lots=20,
    )
    print(format_arb_terminal(res))
    assert res["arb_attempts"] > 0 and res["real_fills_count"] > 0


if __name__ == "__main__":
    main()
