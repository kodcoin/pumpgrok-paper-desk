# pumpgrok-paper-desk

PAPER / SIMULATION ONLY. A Solana memecoin paper-trading desk (`paper_desk.py`) run by GitHub Actions
every ~5 minutes on live public market data. No wallet, private key, signing or real trades.

- Code lives on `main`. The SQLite paper ledger lives on the `state` branch (`var/paper_desk/`),
  kept as one force-pushed commit so the repo does not grow.
- `var/paper_desk/STATUS.md` (state branch): equity, open positions, last trades.
- `var/paper_desk/latest_report.md`: full report from the latest cycle.
- `var/paper_desk/archive/YYYY-MM-DD/`: per-scan logs moved out of SQLite (kept 7 days).
- `var/paper_desk/backups/`: one gzip ledger backup per UTC day (7 days) + the permanent `seed_*` copy.

Quick status:

```bash
gh api -H "Accept: application/vnd.github.raw" "repos/kodcoin/pumpgrok-paper-desk/contents/var/paper_desk/STATUS.md?ref=state"
```
