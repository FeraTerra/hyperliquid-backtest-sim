"""Reference Hyperliquid ALO Post-Only Perpetuals Market Maker for Fera Terra.

Tests Hyperliquid perp strategies against:
1. True L3 FIFO resting queue priority behind existing book liquidity.
2. ALO (`Add Liquidity Only` / `post_only=True`) cross rejections during volatile sweeps.
3. Cancel-latency adverse selection (`cancel_latency_ms`) during funding squeezes.
"""

from __future__ import annotations

import contextlib
import json
import urllib.request
from typing import Dict, Optional

from arenatwin.proxy_gateway import FaultInjectedError, SimulationSession
from arenatwin.types import MarketSpec


class ArenaTwinBot:
    """Two-sided Hyperliquid ALO maker with linear inventory skew and non-self BBO."""

    def __init__(
        self,
        *,
        half_spread_ticks: int = 1,
        quote_size_lots: int = 40,
        requote_threshold_ticks: int = 2,
        max_inventory_lots: int = 320,
    ) -> None:
        self.half_spread_ticks = int(half_spread_ticks)
        self.quote_size_lots = int(quote_size_lots)
        self.requote_threshold_ticks = int(requote_threshold_ticks)
        self.max_inventory_lots = int(max_inventory_lots)
        self._active_bid_coid: Optional[str] = None
        self._active_ask_coid: Optional[str] = None
        self._quoted_mid_ticks: Optional[int] = None

    def _net_inventory_lots(self, session: SimulationSession, market_id: int) -> int:
        inv = 0
        for fill in session.real_fills:
            if fill.market_id == market_id:
                inv += fill.qty_lots if fill.side == "bid" else -fill.qty_lots
        return inv

    def on_tick(
        self,
        session: SimulationSession,
        spec: MarketSpec,
        best_bid_usd: float,
        best_ask_usd: float,
        mid_usd: float,
        step_idx: int,
    ) -> None:
        active_bid_tr = None
        if self._active_bid_coid:
            tr = session.orders_by_client_id.get(self._active_bid_coid)
            if tr is None or tr.status != "open":
                self._active_bid_coid = None
            else:
                active_bid_tr = tr

        active_ask_tr = None
        if self._active_ask_coid:
            tr = session.orders_by_client_id.get(self._active_ask_coid)
            if tr is None or tr.status != "open":
                self._active_ask_coid = None
            else:
                active_ask_tr = tr

        eff_bb = best_bid_usd
        eff_ba = best_ask_usd
        if active_bid_tr is not None or active_ask_tr is not None:
            bk = session.shadow.get_l3_book(spec.market_id, depth=4, l3_depth=16)
            if active_bid_tr is not None:
                rem_b = max(0, active_bid_tr.qty_lots - active_bid_tr.filled_lots_real)
                b_lvls = bk.get("bids") or []
                if len(b_lvls) >= 2 and int(b_lvls[0][0]) == active_bid_tr.price_ticks and int(b_lvls[0][1]) <= rem_b:
                    eff_bb = spec.ticks_to_price(int(b_lvls[1][0]))
            if active_ask_tr is not None:
                rem_a = max(0, active_ask_tr.qty_lots - active_ask_tr.filled_lots_real)
                a_lvls = bk.get("asks") or []
                if len(a_lvls) >= 2 and int(a_lvls[0][0]) == active_ask_tr.price_ticks and int(a_lvls[0][1]) <= rem_a:
                    eff_ba = spec.ticks_to_price(int(a_lvls[1][0]))
            if eff_bb > 0.0 and eff_ba > 0.0:
                mid_usd = 0.5 * (eff_bb + eff_ba)

        mid_t = spec.price_to_ticks(mid_usd)
        inv_lots = self._net_inventory_lots(session, spec.market_id)

        need_requote = (
            self._quoted_mid_ticks is None
            or abs(mid_t - self._quoted_mid_ticks) >= self.requote_threshold_ticks
            or (self._active_bid_coid is None and self._active_ask_coid is None)
        )
        if not need_requote:
            return

        for coid in (self._active_bid_coid, self._active_ask_coid):
            if coid is not None:
                with contextlib.suppress(FaultInjectedError):
                    session.cancel_order(client_order_id=coid)
        self._active_bid_coid = None
        self._active_ask_coid = None

        skew_ticks = int(round(-2.0 * (inv_lots / max(1, self.max_inventory_lots))))
        reservation_t = mid_t + skew_ticks

        bb_t = spec.price_to_ticks(eff_bb) if eff_bb > 0 else (reservation_t - self.half_spread_ticks)
        ba_t = spec.price_to_ticks(eff_ba) if eff_ba > 0 else (reservation_t + self.half_spread_ticks)
        bid_t = min(bb_t, reservation_t - self.half_spread_ticks + 1)
        ask_t = max(ba_t, reservation_t + self.half_spread_ticks - 1)
        if ask_t <= bid_t:
            ask_t = bid_t + 1

        sz = spec.lots_to_size(self.quote_size_lots)
        if inv_lots < self.max_inventory_lots:
            with contextlib.suppress(FaultInjectedError):
                r_b = session.submit_order(
                    symbol=spec.symbol,
                    side="bid",
                    price_usd=spec.ticks_to_price(bid_t),
                    size=sz,
                    post_only=True,
                )
                if r_b.get("ok"):
                    self._active_bid_coid = str(r_b["client_order_id"])

        if inv_lots > -self.max_inventory_lots:
            with contextlib.suppress(FaultInjectedError):
                r_a = session.submit_order(
                    symbol=spec.symbol,
                    side="ask",
                    price_usd=spec.ticks_to_price(ask_t),
                    size=sz,
                    post_only=True,
                )
                if r_a.get("ok"):
                    self._active_ask_coid = str(r_a["client_order_id"])

        self._quoted_mid_ticks = mid_t


def submit_hyperliquid_alo_http(proxy_url: str = "http://127.0.0.1:8085", coin: str = "ETH") -> Dict[str, object]:
    """Example posting a Hyperliquid-formatted ALO order to `feraterra up`."""
    info_req = urllib.request.Request(
        f"{proxy_url}/info",
        data=json.dumps({"type": "l2Book", "coin": coin}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(info_req, timeout=5) as resp:
        book = json.loads(resp.read().decode("utf-8"))
    bids = (book.get("levels") or [[], []])[0]
    best_bid = str(bids[0]["px"]) if bids else "2000.0"

    exch_req = urllib.request.Request(
        f"{proxy_url}/exchange",
        data=json.dumps(
            {
                "action": {
                    "type": "order",
                    "orders": [
                        {
                            "coin": coin,
                            "is_buy": True,
                            "limit_px": best_bid,
                            "sz": "0.10",
                            "order_type": {"limit": {"tif": "Alo"}},
                        }
                    ],
                }
            }
        ).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(exch_req, timeout=5) as resp:
        return json.loads(resp.read().decode("utf-8"))
