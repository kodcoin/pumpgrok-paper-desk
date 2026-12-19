#!/usr/bin/env python3
"""PumpGrok-style 10-seat Solana memecoin paper desk with LIVE market data.

PAPER / SIMULATION ONLY.  This runner never signs, never sends a transaction, and
never touches a private key or wallet.  It reads public Solana market data and
writes its own SQLite paper ledger under ``var/paper_desk/``.

Why this file exists
--------------------
Upstream PumpGrok (``pumpgrok`` CLI) is a read-only desk instruction pack: its
``paper buy`` / ``paper sell`` verbs are stubbed out (README: refuse with
``unavailable`` until the curve reader is verified) and ``scout pipeline`` is
not implemented.  Its read-only helpers (``check_mint``, ``holder_snapshot``)
do work live, and its desk rules are used here as the model:

    SCOUT  discovers new Solana memecoins from live public APIs
    RISK   liquidity >= 10x intended buy size (else VETO)
    RUG    mint authority / freeze authority must be revoked (RPC), plus
           dangerous Token-2022 extensions (transfer fee, hook, delegate...)
    WHALE  top-10 holders (LP/pool/protocol accounts excluded) <= 22% of supply
    SIGNAL 0-100 score: volume surge + buy/sell pressure + price momentum
    SNIPER paper entry with $145 starting capital, $20 default position size
    EXIT   -15% hard stop loss; +80% take profit sells 50%;
           -15% trailing stop from peak on the remaining 50%
    JOURNAL every scan, veto reason with actual numbers, and every paper trade

The rules above intentionally follow this task's brief (the brief's -15% / +80%
/ trailing -15% exits differ from upstream paper.toml defaults of 30 / 120 / 35).

Data sources (all public, keyless, read-only)
---------------------------------------------
* Jupiter  https://lite-api.jup.ag/tokens/v2/recent   (recent tokens, stats, audit hints)
* GeckoTerminal https://api.geckoterminal.com/api/v2/networks/solana/new_pools
* DexScreener https://api.dexscreener.com/token-profiles/latest/v1 + /tokens/v1/solana/{mints}
* Solana JSON-RPC:
    - https://api.mainnet-beta.solana.com (getAccountInfo, getTokenSupply,
      getMultipleAccounts; note: the free tier disables getTokenLargestAccounts
      with x-ratelimit-method-limit: 0)
    - https://solana-mainnet.gateway.tatum.io (getTokenLargestAccounts first,
      anonymous limit 5 requests/minute; on 429 we fall back to RugCheck)
* RugCheck https://api.rugcheck.xyz/v1/tokens/{mint}/report (pool/known-account
  classification, and holder-distribution fallback when RPC is rate-limited)

Usage
-----
    python3 paper_desk.py run --capital 145 --position-size 20 --limit 20
    python3 paper_desk.py status
    python3 paper_desk.py run --reset        # archives the old ledger first

Exit codes: 0 on a completed cycle, 1 on a fatal error.
"""

from __future__ import annotations

import argparse
import json
import math
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parent
VAR_DIR = ROOT / "var" / "paper_desk"
DB_PATH = VAR_DIR / "paper_ledger.sqlite"
LATEST_JSON = VAR_DIR / "latest_run.json"
LATEST_MD = VAR_DIR / "latest_report.md"
RUNS_DIR = VAR_DIR / "runs"

KST = timezone(timedelta(hours=9))

# ---------------------------------------------------------------------------
# Desk parameters (from the task brief)
# ---------------------------------------------------------------------------
STARTING_CAPITAL_USD = 145.00
DEFAULT_POSITION_SIZE_USD = 20.00
MIN_LIQUIDITY_MULTIPLE = 10.0
MAX_TOP10_PCT = 22.0
STOP_LOSS_PCT = 15.0
TAKE_PROFIT_PCT = 80.0
TAKE_PROFIT_SELL_FRACTION = 0.50
TRAILING_STOP_PCT = 15.0
DEFAULT_MIN_SIGNAL_SCORE = 55.0
DEFAULT_MAX_OPEN_POSITIONS = 3
DAILY_LOSS_HALT_PCT = 5.0
# Fallback price sources (DexScreener / GeckoTerminal) can quote absurd prices
# from dust pools (e.g. an $8-liquidity pool quoting $0.25 for a dead token).
# Only trust a fallback quote when the pool's liquidity clears the desk's own
# entry gate (10x the default position size = $200); otherwise treat the
# token as having no live price (MARK_BLIND) instead of marking/exiting on it.
MIN_FALLBACK_PRICE_LIQUIDITY_USD = MIN_LIQUIDITY_MULTIPLE * DEFAULT_POSITION_SIZE_USD

# ---------------------------------------------------------------------------
# Public endpoints
# ---------------------------------------------------------------------------
MAINNET_RPC = "https://api.mainnet-beta.solana.com"
TATUM_RPC = "https://solana-mainnet.gateway.tatum.io"
RPC_ENDPOINTS = [MAINNET_RPC, TATUM_RPC]
LARGEST_ACCOUNTS_ENDPOINTS = [TATUM_RPC, MAINNET_RPC]
RUGCHECK_URL = "https://api.rugcheck.xyz/v1/tokens/{mint}/report"
JUPITER_RECENT_URL = "https://lite-api.jup.ag/tokens/v2/recent"
JUPITER_PRICE_URL = "https://lite-api.jup.ag/price/v3?ids={mints}"
GECKO_NEW_POOLS_URL = (
    "https://api.geckoterminal.com/api/v2/networks/solana/new_pools?page={page}"
)
GECKO_TOKEN_URL = "https://api.geckoterminal.com/api/v2/networks/solana/tokens/{mint}"
DEX_PROFILES_URL = "https://api.dexscreener.com/token-profiles/latest/v1"
DEX_TOKENS_URL = "https://api.dexscreener.com/tokens/v1/solana/{mints}"

EXCLUDED_MINTS = {
    "So11111111111111111111111111111111111111112",  # wrapped SOL
    "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC
    "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB",  # USDT
}
EXCLUDED_SYMBOLS = {"SOL", "WSOL", "USDC", "USDT", "USD1", "USDE"}

# Accounts owned by these programs are protocol/pool vaults, not retail holders.
KNOWN_POOL_PROGRAMS = {
    "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P": "pump.fun bonding curve",
    "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8": "Raydium AMM v4",
    "CAMMCzo5YL8w4VFF8KVHrK22GGUsp5VTaW7grrKgrWqK": "Raydium CLMM",
    "CPMMoo8L3F4NbTegBCKVNunggL7H1ZpdTHKxQB5qKP1C": "Raydium CPMM",
    "whirLbMiicVdio4qvUfM5KAg6Ct8VwpYzGff3uctyCc": "Orca Whirlpool",
    "LBUZKhRxPF3XUpBCjp4YzTKgLccjZhTSDM9YuVaPwxo": "Meteora DLMM",
    "Eo7WjKq67rjJQSZxS6z3YkapzY3eMj6Xy8X5EQVn5UaB": "Meteora Pools",
}
PROTOCOL_KNOWN_TYPES = {
    "AMM",
    "LP",
    "POOL",
    "BONDING_CURVE",
    "LOCKER",
    "BURN",
    "SYSTEM",
    "PROTOCOL",
}
BURN_ADDRESSES = {
    "1nc1nerator11111111111111111111111111111111",
    "11111111111111111111111111111111",
}


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso_utc(dt: datetime | None = None) -> str:
    return (dt or now_utc()).strftime("%Y-%m-%dT%H:%M:%SZ")


def iso_kst(dt: datetime | None = None) -> str:
    return (dt or now_utc()).astimezone(KST).strftime("%Y-%m-%d %H:%M:%S KST")


def parse_iso(text: str | None) -> datetime | None:
    if not text:
        return None
    try:
        return datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None


def iso_from_ms(ms: Any) -> str | None:
    try:
        return datetime.fromtimestamp(float(ms) / 1000.0, timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def opt_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if math.isfinite(out) else None


def opt_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def r2(value: float | None, digits: int = 2) -> float | None:
    if value is None or not math.isfinite(value):
        return None
    return round(float(value), digits)


def clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def short_host(url: str) -> str:
    return urllib.parse.urlparse(url).netloc or url


class HttpError(RuntimeError):
    def __init__(self, url: str, status: int, body: str, retry_after: str | None = None):
        super().__init__(f"HTTP {status} from {short_host(url)}")
        self.url = url
        self.status = status
        self.body = body
        self.retry_after = retry_after


class RpcUnavailable(RuntimeError):
    pass


def http_json(
    url: str,
    *,
    method: str = "GET",
    payload: Any = None,
    headers: dict[str, str] | None = None,
    timeout: float = 20.0,
) -> Any:
    hdrs = {
        "Accept": "application/json",
        "User-Agent": "pumpgrok-paper-desk/1.0 (read-only; paper simulation)",
    }
    if headers:
        hdrs.update(headers)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            return json.loads(body) if body else None
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:600]
        retry_after = exc.headers.get("Retry-After") if exc.headers else None
        raise HttpError(url, exc.code, body, retry_after) from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"{type(exc).__name__} calling {short_host(url)}") from exc


def rpc_call(
    method: str,
    params: list[Any],
    *,
    endpoints: list[str] | None = None,
    timeout: float = 25.0,
) -> tuple[Any, str]:
    """JSON-RPC call with ordered failover. Returns (result, endpoint)."""
    endpoints = endpoints or RPC_ENDPOINTS
    errors: list[str] = []
    for ep in endpoints:
        try:
            res = http_json(
                ep,
                method="POST",
                payload={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
                timeout=timeout,
            )
        except HttpError as exc:
            errors.append(f"{short_host(ep)}: HTTP {exc.status}")
            continue
        except Exception as exc:  # noqa: BLE001 - failover records the reason
            errors.append(f"{short_host(ep)}: {type(exc).__name__}")
            continue
        if isinstance(res, dict) and res.get("error"):
            err = res["error"]
            errors.append(f"{short_host(ep)}: {err.get('code')} {err.get('message')}")
            continue
        if isinstance(res, dict) and "result" in res:
            return res["result"], ep
        errors.append(f"{short_host(ep)}: malformed response")
    raise RpcUnavailable(f"{method} failed on {len(endpoints)} endpoint(s): " + "; ".join(errors))


def _pause(seconds: float = 0.25) -> None:
    time.sleep(seconds)


# ---------------------------------------------------------------------------
# SCOUT: live token discovery
# ---------------------------------------------------------------------------
def _stats_volume(stats: dict[str, Any] | None) -> float | None:
    if not isinstance(stats, dict):
        return None
    buy = opt_float(stats.get("buyVolume")) or 0.0
    sell = opt_float(stats.get("sellVolume")) or 0.0
    if stats.get("buyVolume") is None and stats.get("sellVolume") is None:
        return None
    return buy + sell


def discover_jupiter() -> list[dict[str, Any]]:
    data = http_json(JUPITER_RECENT_URL, timeout=20)
    out: list[dict[str, Any]] = []
    for tok in data or []:
        if not isinstance(tok, dict) or not tok.get("id"):
            continue
        s5 = tok.get("stats5m") or {}
        s1 = tok.get("stats1h") or {}
        s24 = tok.get("stats24h") or {}
        first_pool = tok.get("firstPool") or {}
        out.append(
            {
                "source": "jupiter",
                "mint": tok.get("id"),
                "symbol": tok.get("symbol"),
                "name": tok.get("name"),
                "price_usd": opt_float(tok.get("usdPrice")),
                "liquidity_usd": opt_float(tok.get("liquidity")),
                "fdv_usd": opt_float(tok.get("fdv")),
                "market_cap_usd": opt_float(tok.get("mcap")),
                "volume_m5": _stats_volume(s5),
                "volume_h1": _stats_volume(s1),
                "volume_h24": _stats_volume(s24),
                "price_change_m5": opt_float(s5.get("priceChange")),
                "price_change_h1": opt_float(s1.get("priceChange")),
                "price_change_h24": opt_float(s24.get("priceChange")),
                "buys_m5": opt_int(s5.get("numBuys")),
                "sells_m5": opt_int(s5.get("numSells")),
                "buys_h1": opt_int(s1.get("numBuys")),
                "sells_h1": opt_int(s1.get("numSells")),
                "created_at": tok.get("createdAt"),
                "holder_count": opt_int(tok.get("holderCount")),
                "token_program": tok.get("tokenProgram"),
                "launchpad": tok.get("launchpad"),
                "pool_address": first_pool.get("id"),
                "dex": None,
                "audit": tok.get("audit"),
            }
        )
    return out


def discover_geckoterminal(pages: int = 2) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for page in range(1, pages + 1):
        try:
            data = http_json(GECKO_NEW_POOLS_URL.format(page=page), timeout=20)
        except Exception:
            if page == 1:
                raise
            break
        for item in (data or {}).get("data") or []:
            attrs = item.get("attributes") or {}
            rel = item.get("relationships") or {}
            base = ((rel.get("base_token") or {}).get("data") or {}).get("id") or ""
            quote = ((rel.get("quote_token") or {}).get("data") or {}).get("id") or ""
            if not base.startswith("solana_"):
                continue
            mint = base.split("_", 1)[1]
            if quote == base:
                continue
            pool_name = str(attrs.get("name") or "")
            symbol = pool_name.split(" / ")[0].strip() if " / " in pool_name else pool_name
            vol = attrs.get("volume_usd") or {}
            pc = attrs.get("price_change_percentage") or {}
            tx = attrs.get("transactions") or {}

            def _tx(win: str, key: str) -> int | None:
                node = tx.get(win) or {}
                return opt_int(node.get(key)) if isinstance(node, dict) else None

            out.append(
                {
                    "source": "geckoterminal",
                    "mint": mint,
                    "symbol": symbol,
                    "name": pool_name,
                    "price_usd": opt_float(attrs.get("base_token_price_usd")),
                    "liquidity_usd": opt_float(attrs.get("reserve_in_usd")),
                    "fdv_usd": opt_float(attrs.get("fdv_usd")),
                    "market_cap_usd": opt_float(attrs.get("market_cap_usd")),
                    "volume_m5": opt_float(vol.get("m5")),
                    "volume_h1": opt_float(vol.get("h1")),
                    "volume_h24": opt_float(vol.get("h24")),
                    "price_change_m5": opt_float(pc.get("m5")),
                    "price_change_h1": opt_float(pc.get("h1")),
                    "price_change_h24": opt_float(pc.get("h24")),
                    "buys_m5": _tx("m5", "buys"),
                    "sells_m5": _tx("m5", "sells"),
                    "buys_h1": _tx("h1", "buys"),
                    "sells_h1": _tx("h1", "sells"),
                    "created_at": attrs.get("pool_created_at"),
                    "holder_count": None,
                    "token_program": None,
                    "launchpad": None,
                    "pool_address": attrs.get("address"),
                    "dex": ((rel.get("dex") or {}).get("data") or {}).get("id"),
                    "audit": None,
                }
            )
        _pause(0.15)
    return out


def discover_dexscreener() -> list[dict[str, Any]]:
    profiles = http_json(DEX_PROFILES_URL, timeout=20) or []
    mints: list[str] = []
    for p in profiles:
        if not isinstance(p, dict) or p.get("chainId") != "solana":
            continue
        addr = p.get("tokenAddress")
        if addr and addr not in mints and addr not in EXCLUDED_MINTS:
            mints.append(addr)
    out: list[dict[str, Any]] = []
    if not mints:
        return out
    pairs = http_json(DEX_TOKENS_URL.format(mints=",".join(mints[:30])), timeout=20) or []
    by_mint: dict[str, list[dict[str, Any]]] = {}
    wanted = set(mints[:30])
    for pair in pairs:
        if not isinstance(pair, dict):
            continue
        base = pair.get("baseToken") or {}
        mint = base.get("address")
        if mint in wanted and pair.get("priceUsd") is not None:
            by_mint.setdefault(mint, []).append(pair)
    for mint, plist in by_mint.items():
        pair = max(
            plist,
            key=lambda x: opt_float((x.get("liquidity") or {}).get("usd")) or 0.0,
        )
        base = pair.get("baseToken") or {}
        vol = pair.get("volume") or {}
        pc = pair.get("priceChange") or {}
        tx = pair.get("txns") or {}

        def _tx(win: str, key: str) -> int | None:
            node = tx.get(win) or {}
            return opt_int(node.get(key)) if isinstance(node, dict) else None

        out.append(
            {
                "source": "dexscreener",
                "mint": mint,
                "symbol": base.get("symbol"),
                "name": base.get("name"),
                "price_usd": opt_float(pair.get("priceUsd")),
                "liquidity_usd": opt_float((pair.get("liquidity") or {}).get("usd")),
                "fdv_usd": opt_float(pair.get("fdv")),
                "market_cap_usd": opt_float(pair.get("marketCap")),
                "volume_m5": opt_float(vol.get("m5")),
                "volume_h1": opt_float(vol.get("h1")),
                "volume_h24": opt_float(vol.get("h24")),
                "price_change_m5": opt_float(pc.get("m5")),
                "price_change_h1": opt_float(pc.get("h1")),
                "price_change_h24": opt_float(pc.get("h24")),
                "buys_m5": _tx("m5", "buys"),
                "sells_m5": _tx("m5", "sells"),
                "buys_h1": _tx("h1", "buys"),
                "sells_h1": _tx("h1", "sells"),
                "created_at": iso_from_ms(pair.get("pairCreatedAt")),
                "holder_count": None,
                "token_program": None,
                "launchpad": None,
                "pool_address": pair.get("pairAddress"),
                "dex": pair.get("dexId"),
                "audit": None,
            }
        )
    return out


SOURCE_PRIORITY = {"geckoterminal": 0, "dexscreener": 1, "jupiter": 2}
METRIC_FIELDS = [
    "volume_m5",
    "volume_h1",
    "volume_h24",
    "price_change_m5",
    "price_change_h1",
    "price_change_h24",
    "buys_m5",
    "sells_m5",
    "buys_h1",
    "sells_h1",
    "fdv_usd",
    "market_cap_usd",
]


def merge_candidates(records: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Merge multi-source records by mint into one candidate per token."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for rec in records:
        mint = rec.get("mint")
        symbol = str(rec.get("symbol") or "").strip().upper()
        if not mint or mint in EXCLUDED_MINTS or symbol in EXCLUDED_SYMBOLS:
            continue
        grouped.setdefault(mint, []).append(rec)

    merged: list[dict[str, Any]] = []
    for mint, recs in grouped.items():
        recs = sorted(recs, key=lambda r: SOURCE_PRIORITY.get(r.get("source", ""), 99))
        cand: dict[str, Any] = {
            "mint": mint,
            "sources": sorted({r.get("source", "") for r in recs}),
        }
        for field_name in ("symbol", "name", "launchpad", "token_program", "holder_count", "dex"):
            cand[field_name] = next(
                (r.get(field_name) for r in recs if r.get(field_name) not in (None, "")),
                None,
            )
        cand["price_usd"] = next(
            (
                opt_float(r.get("price_usd"))
                for r in recs
                if (opt_float(r.get("price_usd")) or 0) > 0
            ),
            None,
        )
        liq_by_source = {}
        for r in recs:
            val = opt_float(r.get("liquidity_usd"))
            if val is not None and val > 0:
                liq_by_source[r.get("source", "?")] = val
        cand["liquidity_by_source"] = liq_by_source
        if liq_by_source:
            # Best available pool-depth estimate across sources; per-source values are kept.
            cand["liquidity_usd"] = max(liq_by_source.values())
        else:
            zeros = [opt_float(r.get("liquidity_usd")) for r in recs]
            cand["liquidity_usd"] = 0.0 if any(z == 0.0 for z in zeros) else None
        for field_name in METRIC_FIELDS:
            cand[field_name] = next(
                (r.get(field_name) for r in recs if r.get(field_name) is not None),
                None,
            )
        cand["metrics_source"] = next(
            (
                r.get("source")
                for r in recs
                if any(
                    r.get(f) is not None
                    for f in (
                        "volume_m5",
                        "volume_h1",
                        "price_change_m5",
                        "price_change_h1",
                        "buys_m5",
                        "sells_m5",
                    )
                )
            ),
            None,
        )
        pools = sorted({r.get("pool_address") for r in recs if r.get("pool_address")})
        cand["pool_addresses"] = pools
        cand["pool_address"] = pools[0] if pools else None
        dates = [parse_iso(r.get("created_at")) for r in recs if r.get("created_at")]
        dates = [d for d in dates if d is not None]
        cand["created_at"] = (
            min(dates).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            if dates
            else None
        )
        cand["audit_hint"] = next((r.get("audit") for r in recs if r.get("audit")), None)
        cand["raw_sources"] = {
            r.get("source", "?"): {
                "liquidity_usd": r.get("liquidity_usd"),
                "volume_m5": r.get("volume_m5"),
                "volume_h1": r.get("volume_h1"),
                "price_usd": r.get("price_usd"),
                "pool_address": r.get("pool_address"),
            }
            for r in recs
        }
        merged.append(cand)

    merged.sort(
        key=lambda x: (
            x.get("liquidity_usd") is not None,
            x.get("liquidity_usd") or 0.0,
            x.get("volume_h1") or 0.0,
        ),
        reverse=True,
    )
    return merged


def discover_all(sources: list[str]) -> tuple[list[dict[str, Any]], dict[str, int], dict[str, str]]:
    records: list[dict[str, Any]] = []
    per_source: dict[str, int] = {}
    errors: dict[str, str] = {}
    if "jupiter" in sources:
        try:
            rows = discover_jupiter()
            per_source["jupiter"] = len(rows)
            records.extend(rows)
        except Exception as exc:  # noqa: BLE001 - discovery fails over by source
            per_source["jupiter"] = 0
            errors["jupiter"] = f"{type(exc).__name__}: {exc}"
    if "geckoterminal" in sources:
        try:
            rows = discover_geckoterminal()
            per_source["geckoterminal"] = len(rows)
            records.extend(rows)
        except Exception as exc:  # noqa: BLE001
            per_source["geckoterminal"] = 0
            errors["geckoterminal"] = f"{type(exc).__name__}: {exc}"
    if "dexscreener" in sources:
        try:
            rows = discover_dexscreener()
            per_source["dexscreener"] = len(rows)
            records.extend(rows)
        except Exception as exc:  # noqa: BLE001
            per_source["dexscreener"] = 0
            errors["dexscreener"] = f"{type(exc).__name__}: {exc}"
    return merge_candidates(records), per_source, errors


# ---------------------------------------------------------------------------
# RISK / RUG / WHALE gates (pure logic)
# ---------------------------------------------------------------------------
@dataclass
class GateCheck:
    gate: str
    passed: bool
    reason: str
    numbers: dict[str, Any] = field(default_factory=dict)


@dataclass
class GateResult:
    passed: bool
    checks: list[GateCheck]
    veto_reasons: list[str]


def check_liquidity(
    liquidity_usd: float | None, buy_size_usd: float, min_multiple: float = MIN_LIQUIDITY_MULTIPLE
) -> GateCheck:
    threshold = buy_size_usd * min_multiple
    if liquidity_usd is None or not math.isfinite(liquidity_usd):
        return GateCheck(
            "RISK_LIQUIDITY",
            False,
            f"RISK: BLIND — liquidity unavailable; cannot prove >= {min_multiple:.0f}x ${buy_size_usd:.2f} = ${threshold:.2f}",
            {"liquidity_usd": None, "buy_size_usd": buy_size_usd, "threshold_usd": threshold},
        )
    multiple = liquidity_usd / buy_size_usd if buy_size_usd > 0 else 0.0
    nums = {
        "liquidity_usd": r2(liquidity_usd),
        "buy_size_usd": r2(buy_size_usd),
        "threshold_usd": r2(threshold),
        "liquidity_multiple": r2(multiple),
    }
    if multiple < min_multiple:
        return GateCheck(
            "RISK_LIQUIDITY",
            False,
            f"RISK: liquidity ${liquidity_usd:,.2f} < {min_multiple:.0f}x buy size ${threshold:,.2f} "
            f"(only {multiple:.2f}x; buy ${buy_size_usd:.2f})",
            nums,
        )
    return GateCheck(
        "RISK_LIQUIDITY",
        True,
        f"RISK: liquidity ${liquidity_usd:,.2f} = {multiple:.2f}x buy size ${buy_size_usd:.2f} (>= {min_multiple:.0f}x)",
        nums,
    )


def token2022_risks(extensions: list[dict[str, Any]] | None) -> list[str]:
    """Dangerous Token-2022 extensions from getAccountInfo jsonParsed."""
    risks: list[str] = []
    if not extensions:
        return risks
    for ext in extensions:
        if not isinstance(ext, dict):
            continue
        name = ext.get("extension") or ext.get("type")
        state = ext.get("state") or {}
        if not isinstance(state, dict):
            continue
        if name == "transferFeeConfig":
            bps_candidates: list[float] = []
            cfg = state.get("transferFeeConfig")
            layers = [cfg] if isinstance(cfg, dict) else [state]
            for layer in layers:
                if not isinstance(layer, dict):
                    continue
                bps = opt_float(layer.get("transferFeeBasisPoints"))
                if bps is not None:
                    bps_candidates.append(bps)
                for key in ("olderTransferFee", "newerTransferFee"):
                    node = layer.get(key)
                    if isinstance(node, dict):
                        bps2 = opt_float(node.get("transferFeeBasisPoints"))
                        if bps2 is not None:
                            bps_candidates.append(bps2)
            max_bps = max(bps_candidates) if bps_candidates else 0.0
            if max_bps > 500.0:
                risks.append(
                    f"Token-2022 transfer fee {max_bps:.0f} bps ({max_bps / 100:.1f}%) > 5% hard fail"
                )
        elif name == "transferHook":
            program = state.get("programId") or state.get("program")
            if program or state.get("authority"):
                risks.append(f"Token-2022 transferHook active (programId={program})")
        elif name == "permanentDelegate":
            delegate = state.get("delegate")
            if delegate:
                risks.append(f"Token-2022 permanentDelegate active ({delegate})")
        elif name == "defaultAccountState":
            state_val = state.get("accountState") or state.get("state")
            if str(state_val).lower() == "frozen":
                risks.append("Token-2022 defaultAccountState=frozen (accounts can be frozen)")
        elif name == "nonTransferable":
            if state.get("nonTransferable") or ext.get("nonTransferable"):
                risks.append("Token-2022 nonTransferable token (cannot sell)")
    return risks


def check_authorities(
    *,
    authorities_ok: bool,
    mint_authority: str | None,
    freeze_authority: str | None,
    extensions: list[dict[str, Any]] | None = None,
) -> GateCheck:
    if not authorities_ok:
        return GateCheck(
            "RUG_AUTHORITY",
            False,
            "RUG: BLIND — could not read mint/freeze authority from Solana RPC (fail-closed VETO)",
            {"authorities_ok": False},
        )
    problems: list[str] = []
    if mint_authority:
        problems.append(f"mint_authority active ({mint_authority})")
    if freeze_authority:
        problems.append(f"freeze_authority active ({freeze_authority})")
    ext_risks = token2022_risks(extensions)
    problems.extend(ext_risks)
    nums = {
        "mint_authority": mint_authority,
        "freeze_authority": freeze_authority,
        "token2022_risks": ext_risks,
    }
    if problems:
        return GateCheck("RUG_AUTHORITY", False, "RUG: " + "; ".join(problems), nums)
    return GateCheck(
        "RUG_AUTHORITY",
        True,
        "RUG: mint_authority=null, freeze_authority=null"
        + (", no dangerous Token-2022 extensions" if extensions is not None else ""),
        nums,
    )


def check_whale(
    top10_ex_lp_pct: float | None,
    top10_raw_pct: float | None = None,
    holder_source: str | None = None,
    max_top10_pct: float = MAX_TOP10_PCT,
) -> GateCheck:
    nums = {
        "top10_pct_ex_lp": r2(top10_ex_lp_pct),
        "top10_pct_raw": r2(top10_raw_pct),
        "holder_source": holder_source,
        "max_top10_pct": max_top10_pct,
    }
    if top10_ex_lp_pct is None or not math.isfinite(top10_ex_lp_pct):
        return GateCheck(
            "WHALE_TOP10",
            False,
            f"WHALE: BLIND — top-10 holder concentration unavailable (fail-closed VETO, limit {max_top10_pct:.0f}%)",
            nums,
        )
    raw_note = (
        f" (raw incl. LP/pool {top10_raw_pct:.2f}%)" if top10_raw_pct is not None else ""
    )
    src_note = f" [source: {holder_source}]" if holder_source else ""
    if top10_ex_lp_pct > max_top10_pct:
        return GateCheck(
            "WHALE_TOP10",
            False,
            f"WHALE: top-10 holders ex-LP {top10_ex_lp_pct:.2f}% > {max_top10_pct:.0f}%{raw_note}{src_note}",
            nums,
        )
    return GateCheck(
        "WHALE_TOP10",
        True,
        f"WHALE: top-10 holders ex-LP {top10_ex_lp_pct:.2f}% <= {max_top10_pct:.0f}%{raw_note}{src_note}",
        nums,
    )


def evaluate_gates(
    *,
    buy_size_usd: float,
    liquidity_usd: float | None,
    authorities_ok: bool,
    mint_authority: str | None,
    freeze_authority: str | None,
    token_extensions: list[dict[str, Any]] | None = None,
    holders_checked: bool = True,
    top10_ex_lp_pct: float | None = None,
    top10_raw_pct: float | None = None,
    holder_source: str | None = None,
) -> GateResult:
    checks: list[GateCheck] = []
    checks.append(check_liquidity(liquidity_usd, buy_size_usd))
    checks.append(
        check_authorities(
            authorities_ok=authorities_ok,
            mint_authority=mint_authority,
            freeze_authority=freeze_authority,
            extensions=token_extensions,
        )
    )
    if holders_checked:
        checks.append(
            check_whale(
                top10_ex_lp_pct=top10_ex_lp_pct,
                top10_raw_pct=top10_raw_pct,
                holder_source=holder_source,
            )
        )
    veto_reasons = [c.reason for c in checks if not c.passed]
    return GateResult(passed=not veto_reasons, checks=checks, veto_reasons=veto_reasons)


# ---------------------------------------------------------------------------
# SIGNAL scoring (0-100)
# ---------------------------------------------------------------------------
@dataclass
class SignalResult:
    score: float
    breakdown: dict[str, Any]


def compute_signal_score(
    *,
    volume_m5: float | None,
    volume_h1: float | None,
    buys_m5: int | None,
    sells_m5: int | None,
    price_change_m5: float | None,
    price_change_h1: float | None,
    price_change_h24: float | None,
    buys_h1: int | None = None,
    sells_h1: int | None = None,
) -> SignalResult:
    """Score 0-100 = volume surge (35) + buy/sell pressure (30) + momentum (35)."""
    # 1) Volume surge: run-rate of 5m volume vs 1h volume (1.0 = steady, 3.0+ = 3x burst)
    if (
        volume_m5 is not None
        and volume_h1 is not None
        and volume_h1 > 0
        and volume_m5 >= 0
    ):
        surge_ratio = (volume_m5 * 12.0) / volume_h1
        vol_score = 35.0 * clamp(surge_ratio / 3.0, 0.0, 1.0)
    else:
        surge_ratio = None
        vol_score = 0.0

    # 2) Buy/sell pressure from transaction counts (5m preferred, else 1h)
    basis = "m5"
    buys, sells = buys_m5, sells_m5
    if (buys is None or sells is None or (buys + sells) == 0) and (
        buys_h1 is not None and sells_h1 is not None
    ):
        buys, sells, basis = buys_h1, sells_h1, "h1"
    if buys is not None and sells is not None and (buys + sells) > 0:
        bs_ratio = buys / (buys + sells)
        bs_score = 30.0 * clamp((bs_ratio - 0.30) / 0.40, 0.0, 1.0)
    else:
        bs_ratio = None
        bs_score = 0.0

    # 3) Price momentum: 5m (15) + 1h (12) + 24h (8)
    def _momentum_component(val: float | None, lo: float, span: float, weight: float) -> float:
        if val is None:
            return 0.0
        return weight * clamp((val - lo) / span, 0.0, 1.0)

    mom_m5 = _momentum_component(price_change_m5, -2.0, 10.0, 15.0)
    mom_h1 = _momentum_component(price_change_h1, -5.0, 25.0, 12.0)
    mom_h24 = _momentum_component(price_change_h24, -15.0, 50.0, 8.0)
    mom_score = mom_m5 + mom_h1 + mom_h24

    total = round(clamp(vol_score + bs_score + mom_score, 0.0, 100.0), 2)
    breakdown = {
        "volume_surge_pts": round(vol_score, 2),
        "buy_sell_pressure_pts": round(bs_score, 2),
        "price_momentum_pts": round(mom_score, 2),
        "volume_detail": {
            "volume_m5": r2(volume_m5),
            "volume_h1": r2(volume_h1),
            "surge_ratio_5m_runrate_vs_1h": r2(surge_ratio, 3),
        },
        "buy_sell_detail": {
            "basis": basis,
            "buys": buys,
            "sells": sells,
            "buy_ratio": r2(bs_ratio, 3),
        },
        "momentum_detail": {
            "m5_pct": r2(price_change_m5),
            "h1_pct": r2(price_change_h1),
            "h24_pct": r2(price_change_h24),
            "m5_pts": round(mom_m5, 2),
            "h1_pts": round(mom_h1, 2),
            "h24_pts": round(mom_h24, 2),
        },
    }
    return SignalResult(score=total, breakdown=breakdown)


# ---------------------------------------------------------------------------
# Holder concentration (pure calculation)
# ---------------------------------------------------------------------------
def compute_concentration(
    *,
    largest_accounts: list[dict[str, Any]],
    supply_ui: float,
    owners_by_account: dict[str, str] | None = None,
    pool_accounts: set[str] | None = None,
    pool_owners: set[str] | None = None,
    extra_protocol_owners: set[str] | None = None,
) -> dict[str, Any]:
    """Top-10 holder % of supply, raw and excluding LP/pool/protocol accounts.

    ``largest_accounts`` items need ``address`` and ``uiAmount`` (or ``amount``
    already in UI units) sorted or unsorted.  Denominator is total supply.
    """
    owners_by_account = owners_by_account or {}
    pool_accounts = pool_accounts or set()
    pool_owners = pool_owners or set()
    extra_protocol_owners = extra_protocol_owners or set()

    items = []
    for raw in largest_accounts or []:
        addr = raw.get("address")
        if not addr:
            continue
        amt = opt_float(raw.get("uiAmount"))
        if amt is None:
            amt = opt_float(raw.get("ui_amount"))
        if amt is None:
            amt = opt_float(raw.get("amount"))
        if amt is None:
            continue
        owner = raw.get("owner") or owners_by_account.get(addr)
        items.append({"address": addr, "uiAmount": amt, "owner": owner})
    items.sort(key=lambda x: x["uiAmount"], reverse=True)

    def _share(subset: list[dict[str, Any]]) -> float:
        if not supply_ui or supply_ui <= 0:
            return 0.0
        return sum(x["uiAmount"] for x in subset[:10]) / supply_ui * 100.0

    raw_top10 = _share(items)

    detailed = []
    non_pool = []
    for it in items:
        addr = it["address"]
        owner = it["owner"]
        reason = None
        if addr in pool_accounts:
            reason = "pool_or_known_account"
        elif owner and owner in pool_owners:
            reason = "owner_is_pool_or_known_protocol"
        elif owner and owner in BURN_ADDRESSES:
            reason = "burn_address"
        elif owner and owner in extra_protocol_owners:
            reason = "owner_is_protocol_program_account"
        excluded = reason is not None
        pct = (it["uiAmount"] / supply_ui * 100.0) if supply_ui and supply_ui > 0 else None
        detailed.append(
            {
                "address": addr,
                "owner": owner,
                "uiAmount": it["uiAmount"],
                "pct_of_supply": r2(pct, 4),
                "excluded": excluded,
                "exclusion_reason": reason,
            }
        )
        if not excluded:
            non_pool.append(it)

    ex_lp_top10 = _share(non_pool)
    return {
        "top10_pct_raw": round(raw_top10, 4),
        "top10_pct_ex_lp": round(ex_lp_top10, 4),
        "holder_count_returned": len(items),
        "non_pool_holder_count": len(non_pool),
        "holders": detailed[:20],
    }


def extract_pool_exclusions(
    candidate: dict[str, Any], rug: dict[str, Any] | None
) -> tuple[set[str], set[str], dict[str, Any]]:
    """Build (pool_accounts, pool_owners, known_accounts) from pool hints + RugCheck."""
    pool_accounts: set[str] = set()
    pool_owners: set[str] = set()
    for addr in candidate.get("pool_addresses") or []:
        if isinstance(addr, str) and addr:
            pool_accounts.add(addr)
            pool_owners.add(addr)
    known: dict[str, Any] = {}
    if isinstance(rug, dict):
        known = rug.get("knownAccounts") or {}
        if isinstance(known, dict):
            for addr, info in known.items():
                typ = str((info or {}).get("type") or "").upper()
                if typ in PROTOCOL_KNOWN_TYPES:
                    pool_accounts.add(addr)
                    pool_owners.add(addr)
        for market in rug.get("markets") or []:
            if not isinstance(market, dict):
                continue
            for key in ("pubkey", "liquidityA", "liquidityB", "lp", "mintLP"):
                val = market.get(key)
                if isinstance(val, str) and 32 <= len(val) <= 44:
                    pool_accounts.add(val)
                    pool_owners.add(val)
            for key in ("liquidityAAccount", "liquidityBAccount"):
                acct = market.get(key)
                if isinstance(acct, dict) and acct.get("owner"):
                    pool_owners.add(str(acct["owner"]))
    pool_owners |= BURN_ADDRESSES
    return pool_accounts, pool_owners, known


# ---------------------------------------------------------------------------
# Live RPC reads
# ---------------------------------------------------------------------------
def fetch_mint_account(mint: str) -> dict[str, Any]:
    try:
        result, ep = rpc_call("getAccountInfo", [mint, {"encoding": "jsonParsed"}])
    except RpcUnavailable as exc:
        return {"ok": False, "error": str(exc), "endpoint": None}
    value = (result or {}).get("value") if isinstance(result, dict) else None
    if not value:
        return {"ok": False, "error": "mint account not found", "endpoint": short_host(ep)}
    data = value.get("data") or {}
    parsed = data.get("parsed") if isinstance(data, dict) else None
    info = (parsed or {}).get("info") if isinstance(parsed, dict) else None
    if not isinstance(info, dict) or info.get("decimals") is None:
        return {"ok": False, "error": "not a token mint account", "endpoint": short_host(ep)}
    return {
        "ok": True,
        "mint_authority": info.get("mintAuthority"),
        "freeze_authority": info.get("freezeAuthority"),
        "decimals": opt_int(info.get("decimals")),
        "supply_raw": info.get("supply"),
        "extensions": info.get("extensions") or [],
        "program": data.get("program"),
        "endpoint": short_host(ep),
    }


def fetch_token_supply(mint: str) -> tuple[float | None, str | None, str | None]:
    try:
        result, ep = rpc_call("getTokenSupply", [mint])
    except RpcUnavailable as exc:
        return None, None, str(exc)
    val = (result or {}).get("value") if isinstance(result, dict) else None
    if not isinstance(val, dict):
        return None, None, "empty getTokenSupply result"
    ui = opt_float(val.get("uiAmount"))
    if ui is None:
        ui = opt_float(val.get("uiAmountString"))
    return ui, short_host(ep), None


def fetch_rugcheck(mint: str) -> dict[str, Any] | None:
    try:
        data = http_json(RUGCHECK_URL.format(mint=urllib.parse.quote(mint)), timeout=20)
        return data if isinstance(data, dict) else None
    except Exception:  # noqa: BLE001 - optional enrichment / fallback
        return None


def _parse_multiple_accounts(result: Any) -> list[dict[str, Any] | None]:
    values = (result or {}).get("value") if isinstance(result, dict) else result
    return values if isinstance(values, list) else []


def _owner_program_ids(owners: list[str]) -> dict[str, str]:
    """Return owner wallet -> owning program id for protocol-account detection."""
    owners = [o for o in owners if o and o not in BURN_ADDRESSES]
    if not owners:
        return {}
    try:
        result, _ = rpc_call("getMultipleAccounts", [owners, {"encoding": "jsonParsed"}])
    except RpcUnavailable:
        return {}
    out: dict[str, str] = {}
    for owner, val in zip(owners, _parse_multiple_accounts(result)):
        if isinstance(val, dict) and val.get("owner"):
            out[owner] = str(val["owner"])
    return out


def fetch_top_holders(
    mint: str,
    candidate: dict[str, Any],
    supply_ui: float | None,
    *,
    rug: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Top-10 concentration using RPC getTokenLargestAccounts + getTokenSupply.

    Falls back to the RugCheck holder report when RPC is rate-limited.  Pool /
    bonding-curve / protocol accounts are excluded from the WHALE gate share.
    """
    if supply_ui is None or supply_ui <= 0:
        return {"ok": False, "error": "total supply unavailable", "source": None}
    if rug is None:
        rug = fetch_rugcheck(mint)
    pool_accounts, pool_owners, known = extract_pool_exclusions(candidate, rug)

    rpc_error = None
    # Primary: Solana RPC getTokenLargestAccounts -> getMultipleAccounts owners
    try:
        result, ep = rpc_call(
            "getTokenLargestAccounts", [mint], endpoints=LARGEST_ACCOUNTS_ENDPOINTS
        )
        value = (result or {}).get("value") if isinstance(result, dict) else result
        if not value:
            raise RpcUnavailable("getTokenLargestAccounts returned no accounts")
        accounts = []
        for it in value[:20]:
            if isinstance(it, dict) and it.get("address"):
                amt = opt_float(it.get("uiAmount"))
                if amt is None:
                    amt = opt_float(it.get("uiAmountString"))
                accounts.append({"address": it["address"], "uiAmount": amt or 0.0})
        addrs = [a["address"] for a in accounts]
        owners_by_account: dict[str, str] = {}
        try:
            mres, _ = rpc_call("getMultipleAccounts", [addrs, {"encoding": "jsonParsed"}])
            for addr, val in zip(addrs, _parse_multiple_accounts(mres)):
                if not isinstance(val, dict):
                    continue
                parsed = ((val.get("data") or {}).get("parsed") or {}).get("info") or {}
                if parsed.get("owner"):
                    owners_by_account[addr] = str(parsed["owner"])
        except RpcUnavailable:
            pass  # fall through with rug owner map below
        # RugCheck topHolders includes owner for the same token accounts; use as owner map.
        if isinstance(rug, dict):
            for h in rug.get("topHolders") or []:
                if isinstance(h, dict) and h.get("address") and h.get("owner"):
                    owners_by_account.setdefault(str(h["address"]), str(h["owner"]))

        # Detect protocol-owned vaults among large unresolved owners.
        extra_protocol: set[str] = set()
        prelim = compute_concentration(
            largest_accounts=accounts,
            supply_ui=supply_ui,
            owners_by_account=owners_by_account,
            pool_accounts=pool_accounts,
            pool_owners=pool_owners,
        )
        big_owners = sorted(
            {
                h["owner"]
                for h in prelim["holders"]
                if not h["excluded"] and h["owner"] and (h["pct_of_supply"] or 0) >= 3.0
            }
        )
        if big_owners:
            prog = _owner_program_ids(big_owners)
            for owner, program_id in prog.items():
                if program_id in KNOWN_POOL_PROGRAMS:
                    extra_protocol.add(owner)

        conc = compute_concentration(
            largest_accounts=accounts,
            supply_ui=supply_ui,
            owners_by_account=owners_by_account,
            pool_accounts=pool_accounts,
            pool_owners=pool_owners,
            extra_protocol_owners=extra_protocol,
        )
        conc.update(
            {
                "ok": True,
                "source": "solana_rpc_getTokenLargestAccounts+getMultipleAccounts",
                "rpc_endpoint": short_host(ep),
                "sampled": True,
                "notes": "ex-LP excludes pool/bonding-curve/protocol program accounts; raw includes them",
            }
        )
        return conc
    except Exception as exc:  # noqa: BLE001 - RPC rate limit -> indexed fallback
        rpc_error = f"{type(exc).__name__}: {exc}"

    # Fallback: RugCheck topHolders (still real on-chain indexed data, clearly labeled)
    if isinstance(rug, dict) and rug.get("topHolders"):
        holders_raw = rug.get("topHolders") or []
        accounts = []
        owners_by_account = {}
        for h in holders_raw:
            if not isinstance(h, dict) or not h.get("address"):
                continue
            ui = opt_float(h.get("uiAmount"))
            if ui is None and h.get("amount") is not None:
                dec = opt_int(h.get("decimals"))
                if dec is None:
                    dec = opt_int((rug.get("token") or {}).get("decimals")) or 0
                ui = float(h["amount"]) / (10**dec)
            if ui is None:
                ui = 0.0
            accounts.append({"address": h["address"], "uiAmount": ui})
            if h.get("owner"):
                owners_by_account[str(h["address"])] = str(h["owner"])
        # RugCheck's own pct can be used when our supply read differs slightly.
        conc = compute_concentration(
            largest_accounts=accounts,
            supply_ui=supply_ui,
            owners_by_account=owners_by_account,
            pool_accounts=pool_accounts,
            pool_owners=pool_owners,
        )
        conc.update(
            {
                "ok": True,
                "source": "rugcheck_topHolders_fallback",
                "rpc_error": rpc_error,
                "sampled": True,
                "notes": "RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled",
            }
        )
        return conc

    return {
        "ok": False,
        "error": rpc_error or "no holder data available",
        "source": None,
    }


# ---------------------------------------------------------------------------
# Live price for entries / open-position marks / exits
# ---------------------------------------------------------------------------
def fetch_live_price(mint: str) -> dict[str, Any] | None:
    # 1) Jupiter price v3 (aggregated USD price)
    try:
        data = http_json(JUPITER_PRICE_URL.format(mints=urllib.parse.quote(mint)), timeout=15)
        item = data.get(mint) if isinstance(data, dict) else None
        if isinstance(item, dict) and (opt_float(item.get("usdPrice")) or 0) > 0:
            return {
                "price_usd": float(item["usdPrice"]),
                "liquidity_usd": opt_float(item.get("liquidity")),
                "source": "jupiter_price_v3",
            }
    except Exception:  # noqa: BLE001 - try next source
        pass
    # 2) DexScreener token pairs (best liquidity pair; dust pools rejected)
    try:
        pairs = http_json(DEX_TOKENS_URL.format(mints=urllib.parse.quote(mint)), timeout=15)
        pairs = [
            p
            for p in (pairs or [])
            if isinstance(p, dict) and (opt_float(p.get("priceUsd")) or 0) > 0
        ]
        pairs = [
            p
            for p in pairs
            if (opt_float((p.get("liquidity") or {}).get("usd")) or 0.0)
            >= MIN_FALLBACK_PRICE_LIQUIDITY_USD
        ]
        if pairs:
            pair = max(
                pairs,
                key=lambda x: opt_float((x.get("liquidity") or {}).get("usd")) or 0.0,
            )
            return {
                "price_usd": float(pair["priceUsd"]),
                "liquidity_usd": opt_float((pair.get("liquidity") or {}).get("usd")),
                "source": "dexscreener",
            }
    except Exception:  # noqa: BLE001
        pass
    # 3) GeckoTerminal token price (dust pools rejected)
    try:
        data = http_json(GECKO_TOKEN_URL.format(mint=urllib.parse.quote(mint)), timeout=15)
        attrs = ((data or {}).get("data") or {}).get("attributes") or {}
        price = opt_float(attrs.get("price_usd"))
        gecko_liquidity = opt_float(attrs.get("total_reserve_in_usd"))
        if (
            price
            and price > 0
            and (gecko_liquidity or 0.0) >= MIN_FALLBACK_PRICE_LIQUIDITY_USD
        ):
            return {
                "price_usd": price,
                "liquidity_usd": gecko_liquidity,
                "source": "geckoterminal",
            }
    except Exception:  # noqa: BLE001
        pass
    return None


# ---------------------------------------------------------------------------
# EXIT rules (pure)
# ---------------------------------------------------------------------------
@dataclass
class ExitAction:
    action: str
    sell_fraction_of_original: float
    reason: str


def evaluate_exit(
    *,
    entry_price: float,
    peak_price: float,
    took_profit: bool,
    remaining_fraction: float,
    price: float,
) -> tuple[list[ExitAction], float, bool, float]:
    """Apply the brief's exit ladder to one live price tick.

    Returns (actions, new_peak_price, new_took_profit, remaining_fraction_after).
    * Hard stop-loss: price <= entry * (1 - 15%) -> sell 100% of what remains.
    * Take-profit: price >= entry * (1 + 80%) and not yet taken -> sell 50% of
      the original position (half of it if starting from 100%).
    * Trailing stop: after take-profit, price <= peak * (1 - 15%) -> sell the
      rest of the position.
    """
    actions: list[ExitAction] = []
    if remaining_fraction <= 1e-9:
        return actions, peak_price, took_profit, 0.0
    peak = max(peak_price, price)
    remaining = remaining_fraction
    tp = took_profit

    stop_price = entry_price * (1.0 - STOP_LOSS_PCT / 100.0)
    if price <= stop_price * (1.0 + 1e-12):
        actions.append(
            ExitAction(
                "stop_loss",
                remaining,
                f"stop_loss -{STOP_LOSS_PCT:.0f}%: price ${price:.10g} <= entry ${entry_price:.10g} "
                f"x {1.0 - STOP_LOSS_PCT / 100.0:.2f} (${stop_price:.10g}); sell {remaining * 100:.0f}% of original",
            )
        )
        return actions, peak, tp, 0.0

    tp_price = entry_price * (1.0 + TAKE_PROFIT_PCT / 100.0)
    if not tp and price >= tp_price * (1.0 - 1e-12):
        sell = min(TAKE_PROFIT_SELL_FRACTION, remaining)
        actions.append(
            ExitAction(
                "take_profit_50",
                sell,
                f"take_profit +{TAKE_PROFIT_PCT:.0f}%: price ${price:.10g} >= entry ${entry_price:.10g} "
                f"x {1.0 + TAKE_PROFIT_PCT / 100.0:.2f} (${tp_price:.10g}); sell 50% of original",
            )
        )
        remaining = max(0.0, remaining - sell)
        tp = True

    trail_price = peak * (1.0 - TRAILING_STOP_PCT / 100.0)
    if tp and remaining > 1e-9 and price <= trail_price * (1.0 + 1e-12):
        actions.append(
            ExitAction(
                "trailing_stop",
                remaining,
                f"trailing_stop -{TRAILING_STOP_PCT:.0f}% from peak ${peak:.10g}: price ${price:.10g} "
                f"<= ${trail_price:.10g}; sell remaining {remaining * 100:.0f}% of original",
            )
        )
        remaining = 0.0

    return actions, peak, tp, remaining


# ---------------------------------------------------------------------------
# SQLite paper ledger
# ---------------------------------------------------------------------------
SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (
  key TEXT PRIMARY KEY,
  value TEXT
);
CREATE TABLE IF NOT EXISTS scans (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts_utc TEXT NOT NULL,
  sources TEXT,
  discovered INTEGER,
  scanned INTEGER,
  passed_gates INTEGER,
  entries INTEGER,
  exits INTEGER,
  cash_usd REAL,
  equity_usd REAL,
  notes TEXT
);
CREATE TABLE IF NOT EXISTS scanned_tokens (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  scan_id INTEGER NOT NULL,
  ts_utc TEXT NOT NULL,
  mint TEXT NOT NULL,
  symbol TEXT,
  name TEXT,
  sources TEXT,
  price_usd REAL,
  liquidity_usd REAL,
  liquidity_multiple REAL,
  volume_m5 REAL,
  volume_h1 REAL,
  volume_h24 REAL,
  buys_m5 INTEGER,
  sells_m5 INTEGER,
  price_change_m5 REAL,
  price_change_h1 REAL,
  price_change_h24 REAL,
  mint_authority TEXT,
  freeze_authority TEXT,
  authorities_ok INTEGER,
  supply_ui REAL,
  top10_pct_ex_lp REAL,
  top10_pct_raw REAL,
  holder_source TEXT,
  signal_score REAL,
  signal_breakdown TEXT,
  gates_passed INTEGER NOT NULL,
  verdict TEXT NOT NULL,
  veto_reasons TEXT,
  journal TEXT
);
CREATE TABLE IF NOT EXISTS positions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  mint TEXT NOT NULL,
  symbol TEXT,
  opened_ts_utc TEXT NOT NULL,
  closed_ts_utc TEXT,
  entry_price_usd REAL NOT NULL,
  size_usd REAL NOT NULL,
  original_qty REAL NOT NULL,
  remaining_qty REAL NOT NULL,
  remaining_fraction REAL NOT NULL,
  peak_price_usd REAL NOT NULL,
  took_profit INTEGER NOT NULL DEFAULT 0,
  stop_loss_price_usd REAL NOT NULL,
  take_profit_price_usd REAL NOT NULL,
  status TEXT NOT NULL DEFAULT 'OPEN',
  realized_pnl_usd REAL NOT NULL DEFAULT 0,
  last_price_usd REAL,
  last_marked_ts_utc TEXT,
  last_price_source TEXT,
  entry_scan_id INTEGER,
  notes TEXT
);
CREATE TABLE IF NOT EXISTS trades (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts_utc TEXT NOT NULL,
  position_id INTEGER,
  mint TEXT,
  symbol TEXT,
  side TEXT NOT NULL,
  action TEXT,
  qty REAL NOT NULL,
  price_usd REAL NOT NULL,
  usd_value REAL NOT NULL,
  realized_pnl_usd REAL,
  reason TEXT,
  price_source TEXT,
  cash_after_usd REAL
);
CREATE TABLE IF NOT EXISTS journal (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts_utc TEXT NOT NULL,
  scan_id INTEGER,
  position_id INTEGER,
  event TEXT NOT NULL,
  mint TEXT,
  symbol TEXT,
  message TEXT NOT NULL,
  data_json TEXT
);
"""


def connect_db(db_path: Path = DB_PATH, capital: float = STARTING_CAPITAL_USD) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    if get_meta(conn, "starting_capital_usd") is None:
        set_meta(conn, "starting_capital_usd", json.dumps(float(capital)))
    if get_meta(conn, "cash_usd") is None:
        set_meta(conn, "cash_usd", json.dumps(float(capital)))
    conn.commit()
    return conn


def get_meta(conn: sqlite3.Connection, key: str) -> Any:
    row = conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    if row is None:
        return None
    try:
        return json.loads(row["value"])
    except (TypeError, json.JSONDecodeError):
        return row["value"]


def set_meta(conn: sqlite3.Connection, key: str, value: Any) -> None:
    conn.execute(
        "INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, value if isinstance(value, str) else json.dumps(value)),
    )


def get_cash(conn: sqlite3.Connection) -> float:
    return float(get_meta(conn, "cash_usd") or 0.0)


def set_cash(conn: sqlite3.Connection, cash: float) -> None:
    set_meta(conn, "cash_usd", round(float(cash), 8))


def add_journal(
    conn: sqlite3.Connection,
    *,
    ts: str,
    event: str,
    message: str,
    scan_id: int | None = None,
    position_id: int | None = None,
    mint: str | None = None,
    symbol: str | None = None,
    data: dict[str, Any] | None = None,
) -> None:
    conn.execute(
        "INSERT INTO journal(ts_utc,scan_id,position_id,event,mint,symbol,message,data_json) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (
            ts,
            scan_id,
            position_id,
            event,
            mint,
            symbol,
            message,
            json.dumps(data, ensure_ascii=False) if data is not None else None,
        ),
    )


def open_positions(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM positions WHERE status='OPEN' ORDER BY id"
    ).fetchall()


def open_position_record(
    conn: sqlite3.Connection,
    *,
    ts: str,
    scan_id: int | None,
    mint: str,
    symbol: str | None,
    entry_price: float,
    size_usd: float,
    price_source: str | None,
) -> int:
    qty = size_usd / entry_price
    cur = conn.execute(
        "INSERT INTO positions(mint,symbol,opened_ts_utc,entry_price_usd,size_usd,original_qty,"
        "remaining_qty,remaining_fraction,peak_price_usd,took_profit,stop_loss_price_usd,"
        "take_profit_price_usd,status,realized_pnl_usd,last_price_usd,last_marked_ts_utc,"
        "last_price_source,entry_scan_id,notes) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            mint,
            symbol,
            ts,
            entry_price,
            size_usd,
            qty,
            qty,
            1.0,
            entry_price,
            0,
            entry_price * (1.0 - STOP_LOSS_PCT / 100.0),
            entry_price * (1.0 + TAKE_PROFIT_PCT / 100.0),
            "OPEN",
            0.0,
            entry_price,
            ts,
            price_source,
            scan_id,
            "paper entry: SNIPER fill after RISK/RUG/WHALE gates + SIGNAL threshold",
        ),
    )
    pos_id = int(cur.lastrowid)
    cash = get_cash(conn) - size_usd
    set_cash(conn, cash)
    conn.execute(
        "INSERT INTO trades(ts_utc,position_id,mint,symbol,side,action,qty,price_usd,usd_value,"
        "realized_pnl_usd,reason,price_source,cash_after_usd) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            ts,
            pos_id,
            mint,
            symbol,
            "BUY",
            "entry",
            qty,
            entry_price,
            size_usd,
            0.0,
            f"paper entry ${size_usd:.2f} at ${entry_price:.10g}",
            price_source,
            cash,
        ),
    )
    add_journal(
        conn,
        ts=ts,
        scan_id=scan_id,
        position_id=pos_id,
        event="ENTRY",
        mint=mint,
        symbol=symbol,
        message=(
            f"PAPER BUY {symbol or mint}: ${size_usd:.2f} @ ${entry_price:.10g} "
            f"(qty {qty:.6g}); stop ${entry_price * (1 - STOP_LOSS_PCT / 100):.10g}, "
            f"TP ${entry_price * (1 + TAKE_PROFIT_PCT / 100):.10g}"
        ),
        data={
            "size_usd": size_usd,
            "price_usd": entry_price,
            "qty": qty,
            "price_source": price_source,
        },
    )
    return pos_id


def apply_exit_actions(
    conn: sqlite3.Connection,
    position: sqlite3.Row,
    *,
    ts: str,
    price: float,
    price_source: str | None,
    actions: list[ExitAction],
    new_peak: float,
    new_took_profit: bool,
    new_remaining_fraction: float,
) -> list[dict[str, Any]]:
    """Apply exit actions to the ledger; returns trade records applied."""
    pos_id = int(position["id"])
    entry_price = float(position["entry_price_usd"])
    original_qty = float(position["original_qty"])
    remaining_qty = float(position["remaining_qty"])
    cash = get_cash(conn)
    realized = float(position["realized_pnl_usd"])
    applied: list[dict[str, Any]] = []
    for action in actions:
        sell_qty = original_qty * action.sell_fraction_of_original
        sell_qty = min(sell_qty, remaining_qty)
        if sell_qty <= 0:
            continue
        proceeds = sell_qty * price
        pnl = proceeds - sell_qty * entry_price
        cash += proceeds
        realized += pnl
        remaining_qty -= sell_qty
        conn.execute(
            "INSERT INTO trades(ts_utc,position_id,mint,symbol,side,action,qty,price_usd,"
            "usd_value,realized_pnl_usd,reason,price_source,cash_after_usd) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                ts,
                pos_id,
                position["mint"],
                position["symbol"],
                "SELL",
                action.action,
                sell_qty,
                price,
                proceeds,
                pnl,
                action.reason,
                price_source,
                cash,
            ),
        )
        add_journal(
            conn,
            ts=ts,
            position_id=pos_id,
            event="EXIT",
            mint=position["mint"],
            symbol=position["symbol"],
            message=(
                f"PAPER SELL {position['symbol'] or position['mint']} [{action.action}]: "
                f"{sell_qty:.6g} tokens @ ${price:.10g} = ${proceeds:.4f} (PnL ${pnl:+.4f}). {action.reason}"
            ),
            data={
                "action": action.action,
                "qty": sell_qty,
                "price_usd": price,
                "usd_value": proceeds,
                "realized_pnl_usd": pnl,
                "price_source": price_source,
            },
        )
        applied.append(
            {
                "action": action.action,
                "qty": sell_qty,
                "price_usd": price,
                "usd_value": proceeds,
                "realized_pnl_usd": pnl,
                "reason": action.reason,
            }
        )
    remaining_fraction = remaining_qty / original_qty if original_qty > 0 else 0.0
    status = "CLOSED" if remaining_qty <= original_qty * 1e-9 else "OPEN"
    set_cash(conn, cash)
    conn.execute(
        "UPDATE positions SET remaining_qty=?, remaining_fraction=?, peak_price_usd=?, "
        "took_profit=?, status=?, closed_ts_utc=?, realized_pnl_usd=?, last_price_usd=?, "
        "last_marked_ts_utc=?, last_price_source=? WHERE id=?",
        (
            max(0.0, remaining_qty),
            max(0.0, remaining_fraction),
            new_peak,
            int(bool(new_took_profit)),
            status,
            ts if status == "CLOSED" else None,
            realized,
            price,
            ts,
            price_source,
            pos_id,
        ),
    )
    return applied


def refresh_open_positions(conn: sqlite3.Connection, ts: str) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for pos in open_positions(conn):
        mint = str(pos["mint"])
        quote = fetch_live_price(mint)
        if not quote or not quote.get("price_usd"):
            add_journal(
                conn,
                ts=ts,
                position_id=int(pos["id"]),
                event="MARK_BLIND",
                mint=mint,
                symbol=pos["symbol"],
                message=f"MARK BLIND: live price unavailable for {pos['symbol'] or mint}; no exit action taken",
            )
            events.append(
                {
                    "position_id": int(pos["id"]),
                    "mint": mint,
                    "symbol": pos["symbol"],
                    "price_usd": None,
                    "note": "live price unavailable",
                    "actions": [],
                }
            )
            continue
        price = float(quote["price_usd"])
        actions, new_peak, new_tp, new_rem = evaluate_exit(
            entry_price=float(pos["entry_price_usd"]),
            peak_price=float(pos["peak_price_usd"]),
            took_profit=bool(pos["took_profit"]),
            remaining_fraction=float(pos["remaining_fraction"]),
            price=price,
        )
        applied = apply_exit_actions(
            conn,
            pos,
            ts=ts,
            price=price,
            price_source=quote.get("source"),
            actions=actions,
            new_peak=new_peak,
            new_took_profit=new_tp,
            new_remaining_fraction=new_rem,
        )
        if not applied:
            conn.execute(
                "UPDATE positions SET peak_price_usd=?, last_price_usd=?, last_marked_ts_utc=?, "
                "last_price_source=? WHERE id=?",
                (new_peak, price, ts, quote.get("source"), int(pos["id"])),
            )
            add_journal(
                conn,
                ts=ts,
                position_id=int(pos["id"]),
                event="MARK",
                mint=mint,
                symbol=pos["symbol"],
                message=(
                    f"MARK {pos['symbol'] or mint}: ${price:.10g} (entry ${pos['entry_price_usd']:.10g}, "
                    f"peak ${new_peak:.10g}); no exit triggered"
                ),
                data={
                    "price_usd": price,
                    "peak_price_usd": new_peak,
                    "price_source": quote.get("source"),
                },
            )
        events.append(
            {
                "position_id": int(pos["id"]),
                "mint": mint,
                "symbol": pos["symbol"],
                "price_usd": price,
                "price_source": quote.get("source"),
                "actions": applied,
            }
        )
        _pause(0.15)
    conn.commit()
    return events


# ---------------------------------------------------------------------------
# Account / PnL calculations
# ---------------------------------------------------------------------------
def account_snapshot(conn: sqlite3.Connection) -> dict[str, Any]:
    starting = float(get_meta(conn, "starting_capital_usd") or STARTING_CAPITAL_USD)
    cash = get_cash(conn)
    positions = conn.execute("SELECT * FROM positions ORDER BY id").fetchall()
    open_rows = [p for p in positions if p["status"] == "OPEN"]
    realized = sum(float(p["realized_pnl_usd"] or 0.0) for p in positions)
    open_cost = sum(
        float(p["remaining_qty"]) * float(p["entry_price_usd"]) for p in open_rows
    )
    open_value = sum(
        float(p["remaining_qty"]) * float(p["last_price_usd"] or p["entry_price_usd"])
        for p in open_rows
    )
    unrealized = open_value - open_cost
    equity = cash + open_value
    return {
        "starting_capital_usd": round(starting, 4),
        "cash_usd": round(cash, 4),
        "open_positions_count": len(open_rows),
        "open_cost_basis_usd": round(open_cost, 4),
        "open_market_value_usd": round(open_value, 4),
        "unrealized_pnl_usd": round(unrealized, 4),
        "realized_pnl_usd": round(realized, 4),
        "equity_usd": round(equity, 4),
        "total_pnl_usd": round(equity - starting, 4),
        "total_pnl_pct": round((equity - starting) / starting * 100.0, 3) if starting else None,
    }


def daily_loss_check(conn: sqlite3.Connection, today: str) -> dict[str, Any]:
    """PumpGrok rule: daily loss >= 5% of equity halts new entries."""
    snap = account_snapshot(conn)
    state = get_meta(conn, "day_start") or {}
    if not isinstance(state, dict) or state.get("date") != today:
        state = {"date": today, "equity_usd": snap["equity_usd"]}
        set_meta(conn, "day_start", state)
    start_equity = float(state.get("equity_usd") or snap["equity_usd"]) or 1.0
    loss_pct = (start_equity - snap["equity_usd"]) / start_equity * 100.0
    halted = loss_pct >= DAILY_LOSS_HALT_PCT
    return {
        "date_utc": today,
        "day_start_equity_usd": round(start_equity, 4),
        "current_equity_usd": snap["equity_usd"],
        "daily_loss_pct": round(loss_pct, 3),
        "halt_pct": DAILY_LOSS_HALT_PCT,
        "halted": halted,
    }


# ---------------------------------------------------------------------------
# The desk cycle
# ---------------------------------------------------------------------------
def run_cycle(
    *,
    capital: float = STARTING_CAPITAL_USD,
    position_size: float = DEFAULT_POSITION_SIZE_USD,
    limit: int = 20,
    extra_low: int = 0,
    min_signal_score: float = DEFAULT_MIN_SIGNAL_SCORE,
    max_open_positions: int = DEFAULT_MAX_OPEN_POSITIONS,
    sources: list[str] | None = None,
    db_path: Path = DB_PATH,
    verbose: bool = True,
) -> dict[str, Any]:
    sources = sources or ["jupiter", "geckoterminal", "dexscreener"]
    VAR_DIR.mkdir(parents=True, exist_ok=True)
    dt_now = now_utc()
    ts = iso_utc(dt_now)
    today = dt_now.strftime("%Y-%m-%d")

    conn = connect_db(db_path, capital=capital)
    if get_meta(conn, "starting_capital_usd") is None:
        set_meta(conn, "starting_capital_usd", capital)

    account_before = account_snapshot(conn)

    # 1) Manage open positions first (live marks / exits)
    refreshed = refresh_open_positions(conn, ts)
    exits_count = sum(len(e.get("actions") or []) for e in refreshed)

    # 2) Daily loss halt check
    halt = daily_loss_check(conn, today)
    if halt["halted"]:
        add_journal(
            conn,
            ts=ts,
            event="HALT",
            message=(
                f"FLOOR HALTED – DAILY LOSS LIMIT: daily loss {halt['daily_loss_pct']:.2f}% "
                f">= {DAILY_LOSS_HALT_PCT:.0f}%; new entries blocked this cycle"
            ),
            data=halt,
        )

    # 3) SCOUT: fresh live discovery
    candidates, per_source, discovery_errors = discover_all(sources)
    scan_candidates = candidates[: max(1, limit)]
    if extra_low > 0:
        chosen_mints = {c["mint"] for c in scan_candidates}
        lows = [
            c
            for c in reversed(candidates)
            if c["mint"] not in chosen_mints
            and (c.get("liquidity_usd") or 0) > 0
        ]
        scan_candidates.extend(lows[:extra_low])
    if verbose:
        print(
            f"[SCOUT] discovered {len(candidates)} unique mints "
            f"({', '.join(f'{k}={v}' for k, v in per_source.items())}); scanning {len(scan_candidates)}",
            file=sys.stderr,
        )

    # 4) Gates + SIGNAL per candidate
    analysed: list[dict[str, Any]] = []
    rpc_calls_started = time.time()
    for idx, cand in enumerate(scan_candidates):
        mint = cand["mint"]
        symbol = cand.get("symbol")
        _pause(0.25)

        # RPC: mint account + supply (always collected so every scan has real numbers)
        mint_acct = fetch_mint_account(mint)
        _pause(0.25)
        supply_ui, supply_endpoint, supply_error = fetch_token_supply(mint)
        if supply_ui is None and mint_acct.get("ok"):
            raw_supply = opt_float(mint_acct.get("supply_raw"))
            dec = mint_acct.get("decimals") or 0
            if raw_supply is not None:
                supply_ui = raw_supply / (10**int(dec))
                supply_endpoint = f"derived from getAccountInfo ({mint_acct.get('endpoint')})"

        authorities_ok = bool(mint_acct.get("ok"))
        mint_authority = mint_acct.get("mint_authority") if authorities_ok else None
        freeze_authority = mint_acct.get("freeze_authority") if authorities_ok else None
        extensions = mint_acct.get("extensions") if authorities_ok else None

        liquidity = cand.get("liquidity_usd")
        multiple = (
            liquidity / position_size
            if liquidity is not None and position_size > 0
            else None
        )

        # Decide whether earlier gates already fail (skip expensive holder check)
        liq_check = check_liquidity(liquidity, position_size)
        auth_check = check_authorities(
            authorities_ok=authorities_ok,
            mint_authority=mint_authority,
            freeze_authority=freeze_authority,
            extensions=extensions,
        )
        earlier_pass = liq_check.passed and auth_check.passed

        top10_ex = None
        top10_raw = None
        holder_source = None
        holder_detail = None
        rug = None
        if earlier_pass:
            rug = fetch_rugcheck(mint)
            _pause(0.2)
            conc = fetch_top_holders(
                mint, cand, supply_ui, rug=rug
            )
            if conc.get("ok"):
                top10_ex = conc.get("top10_pct_ex_lp")
                top10_raw = conc.get("top10_pct_raw")
                holder_source = conc.get("source")
                holder_detail = conc
            else:
                holder_detail = conc
        else:
            conc = {
                "ok": False,
                "error": "WHALE check skipped: earlier RISK/RUG veto",
                "source": None,
            }

        gate_result = evaluate_gates(
            buy_size_usd=position_size,
            liquidity_usd=liquidity,
            authorities_ok=authorities_ok,
            mint_authority=mint_authority,
            freeze_authority=freeze_authority,
            token_extensions=extensions,
            holders_checked=earlier_pass,
            top10_ex_lp_pct=top10_ex,
            top10_raw_pct=top10_raw,
            holder_source=holder_source,
        )

        signal = compute_signal_score(
            volume_m5=cand.get("volume_m5"),
            volume_h1=cand.get("volume_h1"),
            buys_m5=cand.get("buys_m5"),
            sells_m5=cand.get("sells_m5"),
            price_change_m5=cand.get("price_change_m5"),
            price_change_h1=cand.get("price_change_h1"),
            price_change_h24=cand.get("price_change_h24"),
            buys_h1=cand.get("buys_h1"),
            sells_h1=cand.get("sells_h1"),
        )

        analysed.append(
            {
                "candidate": cand,
                "mint": mint,
                "symbol": symbol,
                "mint_acct": mint_acct,
                "supply_ui": supply_ui,
                "supply_endpoint": supply_endpoint,
                "supply_error": supply_error,
                "authorities_ok": authorities_ok,
                "mint_authority": mint_authority,
                "freeze_authority": freeze_authority,
                "extensions": extensions,
                "token2022_risks": token2022_risks(extensions) if extensions is not None else [],
                "liquidity_usd": liquidity,
                "liquidity_multiple": multiple,
                "liq_check": liq_check,
                "auth_check": auth_check,
                "gate_result": gate_result,
                "holders_checked": earlier_pass,
                "holder_detail": holder_detail,
                "top10_pct_ex_lp": top10_ex,
                "top10_pct_raw": top10_raw,
                "holder_source": holder_source,
                "signal": signal,
                "verdict": None,
                "verdict_reasons": [],
                "entry": None,
            }
        )
        if verbose:
            print(
                f"[{idx + 1}/{len(scan_candidates)}] {symbol or '?'} {mint[:8]}… "
                f"liq=${liquidity if liquidity is not None else '?'} "
                f"score={signal.score} gates={'PASS' if gate_result.passed else 'VETO'}",
                file=sys.stderr,
            )

    # 5) Allocate paper entries among gate-passed + signal-passed, best score first
    conn.execute(
        "INSERT INTO scans(ts_utc,sources,discovered,scanned,passed_gates,entries,exits,cash_usd,equity_usd,notes) "
        "VALUES(?,?,?,?,?,?,?,?,?,?)",
        (ts, ",".join(sources), len(candidates), len(analysed), 0, 0, exits_count, get_cash(conn), 0.0, None),
    )
    scan_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])

    open_count = len(open_positions(conn))
    cash_now = get_cash(conn)
    open_mints = {str(p["mint"]) for p in open_positions(conn)}
    taken_set = set()

    eligible = []
    for item in analysed:
        if not item["gate_result"].passed:
            item["verdict"] = "VETOED"
            item["verdict_reasons"] = item["gate_result"].veto_reasons
            continue
        if item["signal"].score < min_signal_score:
            item["verdict"] = "PASSED_NO_ENTRY"
            item["verdict_reasons"] = [
                f"SIGNAL score {item['signal'].score:.1f} < threshold {min_signal_score:.1f}"
            ]
            continue
        eligible.append(item)
    eligible.sort(key=lambda x: x["signal"].score, reverse=True)

    entries_added = 0
    for item in eligible:
        reasons = []
        cand = item["candidate"]
        mint = item["mint"]
        if halt["halted"]:
            reasons.append("daily loss halt active (>= 5% daily loss)")
        if open_count >= max_open_positions:
            reasons.append(f"max open positions {max_open_positions} reached")
        if mint in open_mints or mint in taken_set:
            reasons.append("position already open for this mint")
        if cash_now < position_size:
            reasons.append(f"insufficient cash ${cash_now:.2f} < position size ${position_size:.2f}")
        if reasons:
            item["verdict"] = "PASSED_NO_ENTRY"
            item["verdict_reasons"] = reasons
            continue

        # Live entry price: same source used for subsequent marks/exits.
        entry_quote = fetch_live_price(mint)
        entry_price = (entry_quote or {}).get("price_usd") or cand.get("price_usd")
        price_source = (
            (entry_quote or {}).get("source") if entry_quote else "discovery_price"
        )
        if not entry_price or entry_price <= 0:
            item["verdict"] = "PASSED_NO_ENTRY"
            item["verdict_reasons"] = ["no live price available for paper fill"]
            continue

        pos_id = open_position_record(
            conn,
            ts=ts,
            scan_id=scan_id,
            mint=mint,
            symbol=item["symbol"],
            entry_price=float(entry_price),
            size_usd=position_size,
            price_source=price_source,
        )
        cash_now = get_cash(conn)
        open_count += 1
        taken_set.add(mint)
        entries_added += 1
        item["verdict"] = "ENTERED"
        item["verdict_reasons"] = [
            f"gates passed and SIGNAL {item['signal'].score:.1f} >= {min_signal_score:.1f}; paper entry #{pos_id}"
        ]
        item["entry"] = {
            "position_id": pos_id,
            "entry_price_usd": float(entry_price),
            "price_source": price_source,
            "size_usd": position_size,
            "qty": position_size / float(entry_price),
        }

    # 6) Journal every scanned token with verdict + actual numbers
    scans_rows = []
    for item in analysed:
        cand = item["candidate"]
        mint = item["mint"]
        symbol = item["symbol"]
        gates_passed = bool(item["gate_result"].passed)
        veto_text = " | ".join(item["verdict_reasons"]) if item["verdict_reasons"] else ""
        if item["liquidity_usd"] is not None and item["liquidity_multiple"] is not None:
            journal_msg = (
                f"SCAN {symbol or '?'} {mint}: verdict={item['verdict']}; "
                f"liq=${item['liquidity_usd']:,.2f} ({item['liquidity_multiple']:.2f}x)"
            )
        else:
            journal_msg = f"SCAN {symbol or '?'} {mint}: verdict={item['verdict']}; liq=n/a"
        journal_msg += (
            f"; mint_auth={item['mint_authority']}; freeze_auth={item['freeze_authority']}"
            f"; top10_ex_lp={item['top10_pct_ex_lp'] if item['top10_pct_ex_lp'] is not None else 'skipped/n/a'}"
            f" (raw {item['top10_pct_raw'] if item['top10_pct_raw'] is not None else 'n/a'})"
            f" [{item['holder_source'] or 'n/a'}]"
            f"; signal={item['signal'].score:.1f}"
        )
        if veto_text:
            journal_msg += f"; reasons: {veto_text}"

        journal_event = {
            "VETOED": "VETO",
            "ENTERED": "ENTRY",
            "PASSED_NO_ENTRY": "SIGNAL",
        }.get(item["verdict"], "SCAN")
        add_journal(
            conn,
            ts=ts,
            scan_id=scan_id,
            position_id=(item["entry"] or {}).get("position_id"),
            event=journal_event,
            mint=mint,
            symbol=symbol,
            message=journal_msg,
            data={
                "verdict": item["verdict"],
                "veto_reasons": item["verdict_reasons"],
                "liquidity_usd": item["liquidity_usd"],
                "liquidity_multiple": r2(item["liquidity_multiple"]),
                "mint_authority": item["mint_authority"],
                "freeze_authority": item["freeze_authority"],
                "authorities_ok": item["authorities_ok"],
                "top10_pct_ex_lp": r2(item["top10_pct_ex_lp"]),
                "top10_pct_raw": r2(item["top10_pct_raw"]),
                "holder_source": item["holder_source"],
                "signal_score": item["signal"].score,
                "signal_breakdown": item["signal"].breakdown,
                "entry": item["entry"],
            },
        )

        conn.execute(
            "INSERT INTO scanned_tokens(scan_id,ts_utc,mint,symbol,name,sources,price_usd,"
            "liquidity_usd,liquidity_multiple,volume_m5,volume_h1,volume_h24,buys_m5,sells_m5,"
            "price_change_m5,price_change_h1,price_change_h24,mint_authority,freeze_authority,"
            "authorities_ok,supply_ui,top10_pct_ex_lp,top10_pct_raw,holder_source,signal_score,"
            "signal_breakdown,gates_passed,verdict,veto_reasons,journal) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                scan_id,
                ts,
                mint,
                symbol,
                cand.get("name"),
                ",".join(cand.get("sources") or []),
                cand.get("price_usd"),
                item["liquidity_usd"],
                r2(item["liquidity_multiple"], 4),
                cand.get("volume_m5"),
                cand.get("volume_h1"),
                cand.get("volume_h24"),
                cand.get("buys_m5"),
                cand.get("sells_m5"),
                cand.get("price_change_m5"),
                cand.get("price_change_h1"),
                cand.get("price_change_h24"),
                item["mint_authority"],
                item["freeze_authority"],
                1 if item["authorities_ok"] else 0,
                r2(item["supply_ui"], 4),
                r2(item["top10_pct_ex_lp"], 4),
                r2(item["top10_pct_raw"], 4),
                item["holder_source"],
                item["signal"].score,
                json.dumps(item["signal"].breakdown, ensure_ascii=False),
                1 if gates_passed else 0,
                item["verdict"],
                json.dumps(item["verdict_reasons"], ensure_ascii=False),
                journal_msg,
            ),
        )

    # 7) Finalize scan row + report
    account_after = account_snapshot(conn)
    passed_gates = sum(1 for x in analysed if x["gate_result"].passed)
    conn.execute(
        "UPDATE scans SET passed_gates=?, entries=?, cash_usd=?, equity_usd=? WHERE id=?",
        (passed_gates, entries_added, account_after["cash_usd"], account_after["equity_usd"], scan_id),
    )
    conn.commit()

    veto_by_gate: dict[str, int] = {}
    for item in analysed:
        if item["verdict"] == "VETOED":
            for check in item["gate_result"].checks:
                if not check.passed:
                    veto_by_gate[check.gate] = veto_by_gate.get(check.gate, 0) + 1
    holder_sources: dict[str, int] = {}
    for item in analysed:
        src = item["holder_source"] or "not_checked"
        holder_sources[src] = holder_sources.get(src, 0) + 1

    positions_all = conn.execute("SELECT * FROM positions ORDER BY id").fetchall()
    trades_all = conn.execute("SELECT * FROM trades ORDER BY id").fetchall()

    scanned_out = []
    for item in analysed:
        cand = item["candidate"]
        conc = item["holder_detail"] or {}
        scanned_out.append(
            {
                "mint": item["mint"],
                "symbol": item["symbol"],
                "name": cand.get("name"),
                "sources": cand.get("sources"),
                "created_at": cand.get("created_at"),
                "pool_addresses": cand.get("pool_addresses"),
                "price_usd": cand.get("price_usd"),
                "liquidity_usd": item["liquidity_usd"],
                "liquidity_by_source": cand.get("liquidity_by_source"),
                "liquidity_multiple_x_buy_size": r2(item["liquidity_multiple"], 3),
                "buy_size_usd": position_size,
                "volume_m5": cand.get("volume_m5"),
                "volume_h1": cand.get("volume_h1"),
                "volume_h24": cand.get("volume_h24"),
                "buys_m5": cand.get("buys_m5"),
                "sells_m5": cand.get("sells_m5"),
                "price_change_m5": cand.get("price_change_m5"),
                "price_change_h1": cand.get("price_change_h1"),
                "price_change_h24": cand.get("price_change_h24"),
                "authorities_ok": item["authorities_ok"],
                "authorities_endpoint": item["mint_acct"].get("endpoint"),
                "mint_authority": item["mint_authority"],
                "freeze_authority": item["freeze_authority"],
                "token_program": cand.get("token_program") or item["mint_acct"].get("program"),
                "token2022_risks": item["token2022_risks"],
                "supply_ui": r2(item["supply_ui"], 4),
                "supply_source": item["supply_endpoint"],
                "holders_checked": item["holders_checked"],
                "top10_pct_ex_lp": r2(item["top10_pct_ex_lp"], 4),
                "top10_pct_raw": r2(item["top10_pct_raw"], 4),
                "holder_source": item["holder_source"],
                "holder_notes": conc.get("notes"),
                "holders_sample": (conc.get("holders") or [])[:10],
                "signal_score": item["signal"].score,
                "signal_breakdown": item["signal"].breakdown,
                "checks": [asdict(c) for c in item["gate_result"].checks],
                "gates_passed": bool(item["gate_result"].passed),
                "verdict": item["verdict"],
                "verdict_reasons": item["verdict_reasons"],
                "veto_reasons": item["gate_result"].veto_reasons if item["verdict"] == "VETOED" else [],
                "entry": item["entry"],
            }
        )

    result: dict[str, Any] = {
        "run_at_utc": ts,
        "run_at_kst": iso_kst(dt_now),
        "mode": "PAPER (live Solana market data; simulated fills; no wallet/key/signing/real trades)",
        "engine": "projects/PumpGrok/paper_desk.py (our runner) — NOT upstream pumpgrok paper buy",
        "config": {
            "capital_usd": capital,
            "position_size_usd": position_size,
            "max_open_positions": max_open_positions,
            "min_signal_score": min_signal_score,
            "liquidity_min_multiple": MIN_LIQUIDITY_MULTIPLE,
            "max_top10_pct": MAX_TOP10_PCT,
            "stop_loss_pct": STOP_LOSS_PCT,
            "take_profit_pct": TAKE_PROFIT_PCT,
            "take_profit_sell_fraction": TAKE_PROFIT_SELL_FRACTION,
            "trailing_stop_pct": TRAILING_STOP_PCT,
            "sources": sources,
            "scan_limit": limit,
            "extra_low_liquidity_sample": extra_low,
        },
        "discovery": {
            "unique_candidates": len(candidates),
            "per_source_raw_counts": per_source,
            "source_errors": discovery_errors,
            "scanned": len(analysed),
        },
        "summary": {
            "scanned": len(analysed),
            "vetoed": sum(1 for x in analysed if x["verdict"] == "VETOED"),
            "passed_gates": passed_gates,
            "passed_signal": sum(1 for x in analysed if x["verdict"] in ("ENTERED", "PASSED_NO_ENTRY")),
            "entered": entries_added,
            "passed_no_entry": sum(1 for x in analysed if x["verdict"] == "PASSED_NO_ENTRY"),
            "veto_by_gate": veto_by_gate,
            "holder_sources": holder_sources,
            "exits_this_cycle": exits_count,
        },
        "daily_loss_halt": halt,
        "account_before": account_before,
        "account": account_after,
        "scan_id": scan_id,
        "positions_refreshed": refreshed,
        "positions": [dict(p) for p in positions_all],
        "trades": [dict(t) for t in trades_all],
        "scanned": scanned_out,
    }
    LATEST_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    LATEST_MD.write_text(render_markdown(result), encoding="utf-8")
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    safe_ts = ts.replace(":", "").replace("-", "")
    (RUNS_DIR / f"run_{scan_id:04d}_{safe_ts}.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    conn.close()
    return result


# ---------------------------------------------------------------------------
# Report rendering
# ---------------------------------------------------------------------------
def _fmt_money(value: Any, digits: int = 2) -> str:
    v = opt_float(value)
    return "n/a" if v is None else f"${v:,.{digits}f}"


def _fmt_pct(value: Any, digits: int = 2) -> str:
    v = opt_float(value)
    return "n/a" if v is None else f"{v:.{digits}f}%"


def render_markdown(result: dict[str, Any]) -> str:
    cfg = result["config"]
    acc = result["account"]
    summ = result["summary"]
    lines: list[str] = []
    lines.append("# PumpGrok paper desk — live-data paper run")
    lines.append("")
    lines.append(f"- **Run time**: {result['run_at_utc']} ({result['run_at_kst']})")
    lines.append(f"- **Mode**: {result['mode']}")
    lines.append(f"- **Runner**: `{result['engine']}`")
    lines.append(
        f"- **Capital**: started {_fmt_money(acc['starting_capital_usd'])}, cash {_fmt_money(acc['cash_usd'])}, "
        f"equity {_fmt_money(acc['equity_usd'])} ({acc['total_pnl_pct']:+.3f}%), "
        f"realized PnL {_fmt_money(acc['realized_pnl_usd'])}, unrealized {_fmt_money(acc['unrealized_pnl_usd'])}"
    )
    lines.append(
        f"- **Config**: position size {_fmt_money(cfg['position_size_usd'])}, max open {cfg['max_open_positions']}, "
        f"liquidity >= {cfg['liquidity_min_multiple']:.0f}x buy, top-10 ex-LP <= {cfg['max_top10_pct']:.0f}%, "
        f"SIGNAL >= {cfg['min_signal_score']:.0f}, SL -{cfg['stop_loss_pct']:.0f}%, TP +{cfg['take_profit_pct']:.0f}% (sell 50%), "
        f"trailing -{cfg['trailing_stop_pct']:.0f}% from peak"
    )
    lines.append("")
    lines.append("## Scan summary")
    lines.append("")
    lines.append(
        f"- Discovered **{result['discovery']['unique_candidates']}** unique mints "
        f"(raw per source: {result['discovery']['per_source_raw_counts']}); "
        f"scanned **{summ['scanned']}**"
    )
    lines.append(
        f"- Vetoed **{summ['vetoed']}**, passed all gates **{summ['passed_gates']}**, "
        f"entered paper **{summ['entered']}**, passed gates but no entry **{summ['passed_no_entry']}**"
    )
    lines.append(f"- Veto by gate: {summ['veto_by_gate']}")
    lines.append(f"- Holder data source: {summ['holder_sources']}")
    lines.append(f"- Daily loss halt: {result['daily_loss_halt']}")
    lines.append("")
    lines.append("## Veto examples by gate")
    lines.append("")
    any_veto = False
    for gate in ("RISK_LIQUIDITY", "RUG_AUTHORITY", "WHALE_TOP10"):
        examples = [
            t
            for t in result["scanned"]
            if t["verdict"] == "VETOED" and any(c["gate"] == gate and not c["passed"] for c in t["checks"])
        ][:4]
        if not examples:
            continue
        any_veto = True
        lines.append(f"### {gate}")
        for t in examples:
            reason = next(
                c["reason"] for c in t["checks"] if c["gate"] == gate and not c["passed"]
            )
            lines.append(f"- **{t['symbol'] or '?'}** (`{t['mint']}`): {reason}")
        lines.append("")
    if not any_veto:
        lines.append("- No gate vetoed a token in this cycle.")
        lines.append("")
    lines.append("## Scanned tokens")
    lines.append("")
    lines.append(
        "| # | Symbol | Mint | Liquidity | Liq x buy | Mint auth | Freeze auth | Top10 ex-LP | Top10 raw | Holder src | SIGNAL | Verdict |"
    )
    lines.append("|---|--------|------|-----------|-----------|-----------|-------------|-------------|-----------|------------|--------|---------|")
    for i, t in enumerate(result["scanned"], 1):
        ma = "null" if t["mint_authority"] is None else f"`{t['mint_authority']}`"
        fa = "null" if t["freeze_authority"] is None else f"`{t['freeze_authority']}`"
        if not t["authorities_ok"]:
            ma = fa = "BLIND"
        lines.append(
            f"| {i} | {t['symbol'] or '?'} | `{t['mint']}` | {_fmt_money(t['liquidity_usd'])} | "
            f"{t['liquidity_multiple_x_buy_size'] if t['liquidity_multiple_x_buy_size'] is not None else 'n/a'}x | "
            f"{ma} | {fa} | {_fmt_pct(t['top10_pct_ex_lp'])} | {_fmt_pct(t['top10_pct_raw'])} | "
            f"{t['holder_source'] or 'n/a'} | {t['signal_score']:.1f} | **{t['verdict']}** |"
        )
    lines.append("")
    lines.append("### Verdict details / veto reasons (actual numbers)")
    lines.append("")
    for t in result["scanned"]:
        status = t["verdict"]
        if t["verdict_reasons"]:
            lines.append(f"- **{t['symbol'] or '?'}** (`{t['mint']}`) — {status}: " + " | ".join(t["verdict_reasons"]))
        else:
            lines.append(f"- **{t['symbol'] or '?'}** (`{t['mint']}`) — {status}: passed RISK/RUG/WHALE and SIGNAL")
        sb = t["signal_breakdown"]
        lines.append(
            f"  - SIGNAL {t['signal_score']:.1f} = volume {sb['volume_surge_pts']} + buy/sell {sb['buy_sell_pressure_pts']} "
            f"+ momentum {sb['price_momentum_pts']} (5m vol {sb['volume_detail']['volume_m5']}, 1h vol {sb['volume_detail']['volume_h1']}, "
            f"buys/sells {sb['buy_sell_detail']['buys']}/{sb['buy_sell_detail']['sells']}, "
            f"Δ5m {sb['momentum_detail']['m5_pct']}%, Δ1h {sb['momentum_detail']['h1_pct']}%, Δ24h {sb['momentum_detail']['h24_pct']}%)"
        )
        lines.append(
            f"  - supply {t['supply_ui']} ({t['supply_source']}); liquidity by source {t['liquidity_by_source']}; "
            f"token2022 risks: {t['token2022_risks'] or 'none'}; holder notes: {t['holder_notes'] or 'n/a'}"
        )
    lines.append("")
    lines.append("## Paper positions")
    lines.append("")
    if not result["positions"]:
        lines.append("- No positions have been opened yet.")
    else:
        lines.append("| ID | Symbol | Mint | Opened | Status | Entry $ | Last $ | Peak $ | Stop $ | TP $ | Remaining | Realized PnL |")
        lines.append("|----|--------|------|--------|--------|---------|--------|--------|--------|------|-----------|--------------|")
        for p in result["positions"]:
            lines.append(
                f"| {p['id']} | {p['symbol'] or '?'} | `{p['mint']}` | {p['opened_ts_utc']} | {p['status']} | "
                f"{p['entry_price_usd']:.10g} | {p['last_price_usd']:.10g} | {p['peak_price_usd']:.10g} | "
                f"{p['stop_loss_price_usd']:.10g} | {p['take_profit_price_usd']:.10g} | "
                f"{p['remaining_fraction'] * 100:.0f}% | ${p['realized_pnl_usd']:+.4f} |"
            )
    lines.append("")
    lines.append("## Paper trades")
    lines.append("")
    if not result["trades"]:
        lines.append("- No paper trades yet.")
    else:
        lines.append("| ID | Time (UTC) | Symbol | Side | Action | Qty | Price $ | Value $ | Realized PnL $ | Cash after $ | Reason |")
        lines.append("|----|-----------|--------|------|--------|-----|---------|---------|----------------|--------------|--------|")
        for tr in result["trades"]:
            lines.append(
                f"| {tr['id']} | {tr['ts_utc']} | {tr['symbol'] or '?'} | {tr['side']} | {tr['action']} | "
                f"{tr['qty']:.6g} | {tr['price_usd']:.10g} | ${tr['usd_value']:.4f} | "
                f"${tr['realized_pnl_usd'] or 0:+.4f} | ${tr['cash_after_usd']:.4f} | {tr['reason']} |"
            )
    lines.append("")
    lines.append("## Notes")
    lines.append("")
    lines.append("- This is a paper/simulation ledger. No wallet, private key, signing, or broadcast is involved.")
    lines.append("- Upstream PumpGrok CLI (`pumpgrok paper buy`) is stubbed/permission-gated, so the paper fills here are executed by `paper_desk.py` following PumpGrok's seat rules and this task's parameters.")
    lines.append(f"- SQLite ledger: `var/paper_desk/{DB_PATH.name}`; machine-readable run: `var/paper_desk/{LATEST_JSON.name}`")
    lines.append("")
    return "\n".join(lines)


def print_status(db_path: Path = DB_PATH) -> int:
    if not Path(db_path).exists():
        print(json.dumps({"ok": False, "error": "ledger not found", "path": str(db_path)}))
        return 1
    conn = connect_db(Path(db_path))
    acc = account_snapshot(conn)
    positions = [dict(p) for p in conn.execute("SELECT * FROM positions ORDER BY id").fetchall()]
    trades = [dict(t) for t in conn.execute("SELECT * FROM trades ORDER BY id").fetchall()]
    scans = [dict(s) for s in conn.execute("SELECT * FROM scans ORDER BY id DESC LIMIT 5").fetchall()]
    journal_count = conn.execute("SELECT COUNT(*) AS c FROM journal").fetchone()["c"]
    conn.close()
    print(
        json.dumps(
            {
                "ok": True,
                "ledger": str(db_path),
                "account": acc,
                "scans_recent": scans,
                "positions": positions,
                "trades": trades,
                "journal_rows": journal_count,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="PumpGrok-style live-data Solana memecoin PAPER desk (no signing, no real trades)"
    )
    sub = p.add_subparsers(dest="cmd")

    run = sub.add_parser("run", help="run one live-data scan + paper-desk cycle")
    run.add_argument("--capital", type=float, default=STARTING_CAPITAL_USD, help="starting paper capital USD (default 145)")
    run.add_argument("--position-size", type=float, default=DEFAULT_POSITION_SIZE_USD, help="paper size per position USD (default 20)")
    run.add_argument("--limit", type=int, default=20, help="max candidates to scan (default 20)")
    run.add_argument(
        "--extra-low",
        type=int,
        default=0,
        help="also scan N lowest-liquidity (non-zero) candidates to exercise the RISK liquidity veto",
    )
    run.add_argument("--min-signal", type=float, default=DEFAULT_MIN_SIGNAL_SCORE, help="SIGNAL score threshold to enter (default 55)")
    run.add_argument("--max-open", type=int, default=DEFAULT_MAX_OPEN_POSITIONS, help="max concurrent paper positions (default 3)")
    run.add_argument(
        "--sources",
        default="jupiter,geckoterminal,dexscreener",
        help="comma-separated discovery sources (default all three)",
    )
    run.add_argument("--reset", action="store_true", help="archive existing ledger and start a fresh $capital ledger")
    run.add_argument("--json", action="store_true", help="print full JSON result to stdout")

    sub.add_parser("status", help="print ledger status JSON")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.cmd in (None, "run"):
        if getattr(args, "reset", False) and DB_PATH.exists():
            stamp = now_utc().strftime("%Y%m%dT%H%M%SZ")
            archived = VAR_DIR / f"paper_ledger_archive_{stamp}.sqlite"
            DB_PATH.rename(archived)
            print(f"[reset] archived previous ledger to {archived}", file=sys.stderr)
        sources = [s.strip().lower() for s in args.sources.split(",") if s.strip()]
        try:
            result = run_cycle(
                capital=args.capital,
                position_size=args.position_size,
                limit=args.limit,
                extra_low=args.extra_low,
                min_signal_score=args.min_signal,
                max_open_positions=args.max_open,
                sources=sources,
            )
        except Exception as exc:  # noqa: BLE001
            print(f"paper_desk run failed: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1
        if getattr(args, "json", False):
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            summary = {
                "run_at_utc": result["run_at_utc"],
                "mode": result["mode"],
                "discovery": result["discovery"],
                "summary": result["summary"],
                "account": result["account"],
                "entered": [
                    {"symbol": t["symbol"], "mint": t["mint"], "entry": t["entry"], "signal": t["signal_score"]}
                    for t in result["scanned"]
                    if t["verdict"] == "ENTERED"
                ],
                "report_md": str(LATEST_MD),
                "latest_json": str(LATEST_JSON),
                "ledger": str(DB_PATH),
            }
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "status":
        return print_status()
    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
