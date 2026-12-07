"""Replay Hyperliquid ETH-PERP funding whipsaw & BTC-PERP flash crash in C++23 L3 FIFO."""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
ETH_TRACE = ROOT / "traces" / "hyperliquid_eth_funding_squeeze.trace.jsonl"
BTC_TRACE = ROOT / "traces" / "hyperliquid_btc_flash_crash.trace.jsonl"
BOT_PATH = ROOT / "bots" / "hyperliquid_alo_mm.py"


def _fmt_usd(val: float) -> str:
    return f"-${abs(val):.2f}" if val < 0.0 else f"+${val:.2f}"


def run_case(label: str, trace_path: pathlib.Path, order_ms: int, cancel_ms: int, slug: str) -> dict:
    json_out = ROOT / f"hl_{slug}_report.json"
    html_out = ROOT / f"hl_{slug}_report.html"
    cmd = [
        sys.executable,
        "-m",
        "feraterra",
        "replay",
        "--trace",
        str(trace_path),
        "--bot",
        str(BOT_PATH),
        "--order-latency-ms",
        str(order_ms),
        "--cancel-latency-ms",
        str(cancel_ms),
        "--json-out",
        str(json_out),
        "--html-out",
        str(html_out),
    ]
    subprocess.run(cmd, check=True)
    report = json.loads(json_out.read_text(encoding="utf-8"))
    report["_label"] = label
    return report


def main() -> None:
    rows = [
        run_case("ETH-PERP Funding Squeeze (20ms cancel)", ETH_TRACE, 12, 20, "eth_20ms"),
        run_case("ETH-PERP Funding Squeeze (150ms cancel)", ETH_TRACE, 35, 150, "eth_150ms"),
        run_case("BTC-PERP 5-Sigma Crash  (150ms cancel)", BTC_TRACE, 35, 150, "btc_150ms"),
    ]
    print("\n=== Hyperliquid Perp Backtest: Naive Paper vs. C++23 L3 FIFO ===")
    header = (
        f"{'Scenario / Latency':<40} | {'Naive PnL':>10} | {'L3 FIFO PnL':>11} | "
        f"{'Illusion Gap':>12} | {'Fills (FIFO/Naive)':>18} | {'Cancel Snipes':>13}"
    )
    print(header)
    print("-" * len(header))
    for r in rows:
        fills = f"{r['real_fifo_fills']}/{r['naive_paper_fills']}"
        print(
            f"{r['_label']:<40} | "
            f"{_fmt_usd(r['naive_paper_net_pnl_usd']):>10} | "
            f"{_fmt_usd(r['real_fifo_net_pnl_usd']):>11} | "
            f"{_fmt_usd(r['backtest_illusion_gap_usd']):>12} | "
            f"{fills:>18} | "
            f"{r['cancel_lag_snipes']:>13}"
        )
    print("\nSaved interactive HTML tearsheet -> hl_eth_150ms_report.html")


if __name__ == "__main__":
    main()
