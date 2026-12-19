#!/usr/bin/env python3
"""Ledger maintenance for the GitHub Actions paper desk (stdlib only).

Subcommands
-----------
check    integrity_check + required tables/meta present. Exit 1 if not OK.
         Used before every run so a missing/corrupt ledger never silently
         turns into a fresh $145 ledger.
prune    Keeps the core ledger forever (meta, scans, positions, trades and the
         ENTRY/EXIT/HALT journal events) and moves per-scan log rows
         (scanned_tokens + SCAN/VETO/SIGNAL/MARK/MARK_BLIND journal rows) older
         than the newest N scans into gzip JSONL archive files, then VACUUMs.
         Also writes one gzip backup of the ledger per UTC day.
summary  Prints a short Markdown status (account, open positions, recent
         trades, last scan) and writes it to <ledger dir>/STATUS.md.

Nothing here touches a wallet, key or network.
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "var" / "paper_desk" / "paper_ledger.sqlite"

CORE_TABLES = ("meta", "scans", "positions", "trades")
REQUIRED_TABLES = {"meta", "scans", "scanned_tokens", "positions", "trades", "journal"}
LOG_EVENTS = ("SCAN", "VETO", "SIGNAL", "MARK", "MARK_BLIND")


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def fail(msg: str) -> None:
    print(f"::error::{msg}")
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def connect(db: Path) -> sqlite3.Connection:
    if not db.exists():
        fail(f"ledger not found: {db} (refusing to continue; a run would create a fresh ledger)")
    conn = sqlite3.connect(str(db))
    conn.row_factory = sqlite3.Row
    return conn


def integrity_ok(conn: sqlite3.Connection) -> str:
    return str(conn.execute("PRAGMA integrity_check").fetchone()[0])


def core_counts(conn: sqlite3.Connection) -> dict[str, int]:
    out = {t: int(conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]) for t in CORE_TABLES}
    marks = ",".join("?" * len(LOG_EVENTS))
    out["journal_kept_events"] = int(
        conn.execute(
            f"SELECT COUNT(*) FROM journal WHERE event NOT IN ({marks})", LOG_EVENTS
        ).fetchone()[0]
    )
    return out


def get_meta(conn: sqlite3.Connection, key: str):
    row = conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    if row is None:
        return None
    try:
        return json.loads(row[0])
    except (TypeError, json.JSONDecodeError):
        return row[0]


# ---------------------------------------------------------------------------
def cmd_check(args: argparse.Namespace) -> int:
    db = Path(args.db)
    conn = connect(db)
    res = integrity_ok(conn)
    if res != "ok":
        fail(f"integrity_check failed: {res}")
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    missing = REQUIRED_TABLES - tables
    if missing:
        fail(f"ledger missing tables: {sorted(missing)}")
    start = get_meta(conn, "starting_capital_usd")
    cash = get_meta(conn, "cash_usd")
    if start is None or cash is None:
        fail("ledger meta missing starting_capital_usd / cash_usd")
    counts = core_counts(conn)
    open_n = int(conn.execute("SELECT COUNT(*) FROM positions WHERE status='OPEN'").fetchone()[0])
    if args.expect_min_scans is not None and counts["scans"] < args.expect_min_scans:
        fail(f"ledger has {counts['scans']} scans < expected {args.expect_min_scans} (wrong/reset ledger?)")
    print(
        json.dumps(
            {
                "ok": True,
                "db": str(db),
                "size_bytes": db.stat().st_size,
                "starting_capital_usd": start,
                "cash_usd": cash,
                "open_positions": open_n,
                **counts,
            },
            ensure_ascii=False,
        )
    )
    conn.close()
    return 0


# ---------------------------------------------------------------------------
def _rows(conn: sqlite3.Connection, sql: str, params: tuple) -> list[dict]:
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def daily_backup(db: Path, backup_dir: Path, keep_days: int) -> str | None:
    backup_dir.mkdir(parents=True, exist_ok=True)
    today = now_utc().strftime("%Y-%m-%d")
    target = backup_dir / f"paper_ledger_{today}.sqlite.gz"
    made = None
    if not target.exists():
        with tempfile.TemporaryDirectory() as td:
            tmp_db = Path(td) / "snap.sqlite"
            src = sqlite3.connect(str(db))
            dst = sqlite3.connect(str(tmp_db))
            src.backup(dst)
            dst.close()
            src.close()
            tmp_gz = backup_dir / (target.name + ".tmp")
            with open(tmp_db, "rb") as fi, gzip.open(tmp_gz, "wb", compresslevel=9) as fo:
                shutil.copyfileobj(fi, fo)
            os.replace(tmp_gz, target)
            made = target.name
    cutoff = (now_utc() - timedelta(days=keep_days)).strftime("%Y-%m-%d")
    for f in backup_dir.glob("paper_ledger_*.sqlite.gz"):
        day = f.name[len("paper_ledger_") : len("paper_ledger_") + 10]
        if day < cutoff:  # seed_* files never match this glob, so they are kept forever
            f.unlink()
    return made


def prune_archive_dirs(archive_dir: Path, keep_days: int) -> list[str]:
    removed = []
    if not archive_dir.exists():
        return removed
    cutoff = (now_utc() - timedelta(days=keep_days)).strftime("%Y-%m-%d")
    for d in archive_dir.iterdir():
        if d.is_dir() and len(d.name) == 10 and d.name < cutoff:
            shutil.rmtree(d)
            removed.append(d.name)
    return removed


def cmd_prune(args: argparse.Namespace) -> int:
    db = Path(args.db)
    ledger_dir = db.parent
    archive_dir = Path(args.archive_dir) if args.archive_dir else ledger_dir / "archive"
    backup_dir = Path(args.backup_dir) if args.backup_dir else ledger_dir / "backups"
    conn = connect(db)
    if integrity_ok(conn) != "ok":
        fail("integrity_check failed before prune; not touching the ledger")
    before = core_counts(conn)
    size_before = db.stat().st_size

    cut = conn.execute(
        "SELECT id, ts_utc FROM scans ORDER BY id DESC LIMIT 1 OFFSET ?",
        (max(1, args.keep_scans) - 1,),
    ).fetchone()
    exported = {"scanned_tokens": 0, "journal": 0}
    archive_file = None
    if cut is not None:
        cutoff_id, cutoff_ts = int(cut["id"]), str(cut["ts_utc"])
        marks = ",".join("?" * len(LOG_EVENTS))
        st_rows = _rows(conn, "SELECT * FROM scanned_tokens WHERE scan_id < ? ORDER BY id", (cutoff_id,))
        # SCAN/VETO/SIGNAL rows carry scan_id; MARK/MARK_BLIND rows are written
        # before the scan row exists (scan_id NULL), so those go by timestamp.
        jr_where = (
            f"event IN ({marks}) AND ((scan_id IS NOT NULL AND scan_id < ?) "
            f"OR (scan_id IS NULL AND ts_utc < ?))"
        )
        jr_params = (*LOG_EVENTS, cutoff_id, cutoff_ts)
        jr_rows = _rows(conn, f"SELECT * FROM journal WHERE {jr_where} ORDER BY id", jr_params)
        if st_rows or jr_rows:
            stamp = now_utc().strftime("%Y%m%dT%H%M%SZ")
            day_dir = archive_dir / now_utc().strftime("%Y-%m-%d")
            day_dir.mkdir(parents=True, exist_ok=True)
            archive_file = day_dir / f"scanlog_{stamp}.jsonl.gz"
            tmp = day_dir / (archive_file.name + ".tmp")
            with gzip.open(tmp, "wt", encoding="utf-8", compresslevel=9) as fo:
                for r in st_rows:
                    fo.write(json.dumps({"_table": "scanned_tokens", **r}, ensure_ascii=False) + "\n")
                for r in jr_rows:
                    fo.write(json.dumps({"_table": "journal", **r}, ensure_ascii=False) + "\n")
            os.replace(tmp, archive_file)  # archive is on disk before anything is deleted
            with conn:
                conn.execute("DELETE FROM scanned_tokens WHERE scan_id < ?", (cutoff_id,))
                conn.execute(f"DELETE FROM journal WHERE {jr_where}", jr_params)
            exported = {"scanned_tokens": len(st_rows), "journal": len(jr_rows)}

    after = core_counts(conn)
    if after != before:
        fail(f"core ledger counts changed during prune: {before} -> {after}")
    conn.execute("VACUUM")
    if integrity_ok(conn) != "ok":
        fail("integrity_check failed after prune")
    conn.close()

    backup = daily_backup(db, backup_dir, args.keep_backup_days)
    removed_dirs = prune_archive_dirs(archive_dir, args.keep_archive_days)
    print(
        json.dumps(
            {
                "ok": True,
                "keep_scans": args.keep_scans,
                "exported_rows": exported,
                "archive_file": str(archive_file.relative_to(ledger_dir)) if archive_file else None,
                "size_before": size_before,
                "size_after": db.stat().st_size,
                "core_counts": after,
                "daily_backup_created": backup,
                "archive_days_removed": removed_dirs,
            },
            ensure_ascii=False,
        )
    )
    return 0


# ---------------------------------------------------------------------------
def _money(v) -> str:
    try:
        return f"${float(v):,.2f}"
    except (TypeError, ValueError):
        return "n/a"


def cmd_summary(args: argparse.Namespace) -> int:
    db = Path(args.db)
    conn = connect(db)
    sys.path.insert(0, str(ROOT))
    import paper_desk  # noqa: E402  (reuse the exact PnL logic)

    acc = paper_desk.account_snapshot(conn)
    open_rows = conn.execute("SELECT * FROM positions WHERE status='OPEN' ORDER BY id").fetchall()
    closed_n = conn.execute("SELECT COUNT(*) FROM positions WHERE status='CLOSED'").fetchone()[0]
    trades = conn.execute("SELECT * FROM trades ORDER BY id DESC LIMIT 10").fetchall()
    last_scan = conn.execute("SELECT * FROM scans ORDER BY id DESC LIMIT 1").fetchone()
    conn.close()

    latest = {}
    lj = db.parent / "latest_run.json"
    if lj.exists():
        try:
            latest = json.loads(lj.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            latest = {}

    L: list[str] = []
    L.append("# PumpGrok paper desk — status")
    L.append("")
    L.append(f"_Generated {now_utc().strftime('%Y-%m-%dT%H:%M:%SZ')} — PAPER ONLY (no wallet / no real trades)_")
    L.append("")
    L.append(
        f"**Equity {_money(acc['equity_usd'])}** ({acc['total_pnl_pct']:+.2f}% vs start {_money(acc['starting_capital_usd'])}) · "
        f"cash {_money(acc['cash_usd'])} · realized {_money(acc['realized_pnl_usd'])} · "
        f"unrealized {_money(acc['unrealized_pnl_usd'])} · open {acc['open_positions_count']} · closed {closed_n}"
    )
    L.append("")
    if last_scan is not None:
        L.append(
            f"Last scan #{last_scan['id']} at {last_scan['ts_utc']}: discovered {last_scan['discovered']}, "
            f"scanned {last_scan['scanned']}, passed gates {last_scan['passed_gates']}, "
            f"entries {last_scan['entries']}, exits {last_scan['exits']}"
        )
    errs = (latest.get("discovery") or {}).get("source_errors") or {}
    if errs:
        L.append(f"Source errors last run: `{json.dumps(errs, ensure_ascii=False)[:400]}`")
    halt = latest.get("daily_loss_halt") or {}
    if halt:
        L.append(f"Daily loss: {halt.get('daily_loss_pct')}% (halt at {halt.get('halt_pct')}%, halted={halt.get('halted')})")
    L.append("")
    L.append("## Open positions")
    L.append("")
    if not open_rows:
        L.append("- none")
    else:
        L.append("| ID | Symbol | Entry $ | Last $ | PnL % | Peak $ | TP taken | Remaining | Last mark (UTC) | Src |")
        L.append("|----|--------|---------|--------|-------|--------|----------|-----------|-----------------|-----|")
        for p in open_rows:
            entry = float(p["entry_price_usd"])
            last = float(p["last_price_usd"] or entry)
            pnl = (last / entry - 1.0) * 100.0 if entry else 0.0
            L.append(
                f"| {p['id']} | {p['symbol'] or '?'} | {entry:.6g} | {last:.6g} | {pnl:+.2f}% | "
                f"{float(p['peak_price_usd']):.6g} | {'yes' if p['took_profit'] else 'no'} | "
                f"{float(p['remaining_fraction']) * 100:.0f}% | {p['last_marked_ts_utc']} | {p['last_price_source'] or ''} |"
            )
    L.append("")
    L.append("## Last 10 trades")
    L.append("")
    if not trades:
        L.append("- none")
    else:
        L.append("| ID | Time (UTC) | Symbol | Side | Action | Value $ | PnL $ | Cash after $ |")
        L.append("|----|------------|--------|------|--------|---------|-------|--------------|")
        for t in trades:
            L.append(
                f"| {t['id']} | {t['ts_utc']} | {t['symbol'] or '?'} | {t['side']} | {t['action']} | "
                f"{float(t['usd_value']):.2f} | {float(t['realized_pnl_usd'] or 0):+.2f} | {float(t['cash_after_usd'] or 0):.2f} |"
            )
    L.append("")
    text = "\n".join(L)
    (db.parent / "STATUS.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="paper desk ledger maintenance")
    p.add_argument("--db", default=str(DEFAULT_DB))
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--expect-min-scans", type=int, default=None)
    pr = sub.add_parser("prune")
    pr.add_argument("--keep-scans", type=int, default=12, help="newest N scans kept in sqlite (default 12 = ~1h)")
    pr.add_argument("--keep-archive-days", type=int, default=7)
    pr.add_argument("--keep-backup-days", type=int, default=7)
    pr.add_argument("--archive-dir", default=None)
    pr.add_argument("--backup-dir", default=None)
    sub.add_parser("summary")
    args = p.parse_args(argv)
    return {"check": cmd_check, "prune": cmd_prune, "summary": cmd_summary}[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
