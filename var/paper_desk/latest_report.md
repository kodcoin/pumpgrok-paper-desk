# PumpGrok paper desk — live-data paper run

- **Run time**: 2027-01-02T17:08:51Z (2027-01-03 02:08:51 KST)
- **Mode**: PAPER (live Solana market data; simulated fills; no wallet/key/signing/real trades)
- **Runner**: `projects/PumpGrok/paper_desk.py (our runner) — NOT upstream pumpgrok paper buy`
- **Capital**: started $145.00, cash $85.00, equity $142.97 (-1.399%), realized PnL $0.00, unrealized $-2.03
- **Config**: position size $20.00, max open 3, liquidity >= 10x buy, top-10 ex-LP <= 22%, SIGNAL >= 55, SL -15%, TP +80% (sell 50%), trailing -15% from peak

## Scan summary

- Discovered **97** unique mints (raw per source: {'jupiter': 30, 'geckoterminal': 40, 'dexscreener': 27}); scanned **26**
- Vetoed **14**, passed all gates **12**, entered paper **0**, passed gates but no entry **12**
- Veto by gate: {'WHALE_TOP10': 10, 'RISK_LIQUIDITY': 4}
- Holder data source: {'solana_rpc_getTokenLargestAccounts+getMultipleAccounts': 5, 'rugcheck_topHolders_fallback': 17, 'not_checked': 4}
- Daily loss halt: {'date_utc': '2027-01-02', 'day_start_equity_usd': 142.9709, 'current_equity_usd': 142.9709, 'daily_loss_pct': 0.0, 'halt_pct': 5.0, 'halted': False}

## Veto examples by gate

### RISK_LIQUIDITY
- **HOODNEKO** (`DzTHupMCrRvgbKup4groYV9Lfj8DJmpjenrQg45mGjhm`): RISK: liquidity $0.00 < 10x buy size $200.00 (only 0.00x; buy $20.00)
- **MESH** (`MeshXq1btDJwxAGUbve5SNNsP9a91dUiYzzsBAZfvpe`): RISK: liquidity $0.00 < 10x buy size $200.00 (only 0.00x; buy $20.00)
- **$BWIZ** (`Ar7AGti3s9m2QrL4u7ot5PNmmgcFmhRzfSbXA3Gzpump`): RISK: liquidity $18.30 < 10x buy size $200.00 (only 0.92x; buy $20.00)
- **uinhim** (`A76mTiupcnv12mK8JGYYJaZE2GxGx1u34ZJvmYAEpump`): RISK: liquidity $102.65 < 10x buy size $200.00 (only 5.13x; buy $20.00)

### WHALE_TOP10
- **Deerbank** (`bBcHjHrWb7V7qDREwinEAxHA9JsHm9FXFaJW4v4BAGS`): WHALE: top-10 holders ex-LP 100.00% > 22% (raw incl. LP/pool 100.00%) [source: solana_rpc_getTokenLargestAccounts+getMultipleAccounts]
- **MyCity** (`A1ho3aGj9xn8EJiMxzmAWfsE54dU27jVndjHNcQqpump`): WHALE: top-10 holders ex-LP 25.22% > 22% (raw incl. LP/pool 40.52%) [source: solana_rpc_getTokenLargestAccounts+getMultipleAccounts]
- **豆豆** (`FqZemnneyofYmD2Zj9oRfNTYRVDeYAqqVvt4P1Swpump`): WHALE: top-10 holders ex-LP 28.26% > 22% (raw incl. LP/pool 40.69%) [source: rugcheck_topHolders_fallback]
- **ORB** (`JAGPVbbtBqUgwi5whCX8Ag6ZRg2hrqN38q5ichncpump`): WHALE: top-10 holders ex-LP 23.80% > 22% (raw incl. LP/pool 51.50%) [source: rugcheck_topHolders_fallback]

## Scanned tokens

| # | Symbol | Mint | Liquidity | Liq x buy | Mint auth | Freeze auth | Top10 ex-LP | Top10 raw | Holder src | SIGNAL | Verdict |
|---|--------|------|-----------|-----------|-----------|-------------|-------------|-----------|------------|--------|---------|
| 1 | Deerbank | `bBcHjHrWb7V7qDREwinEAxHA9JsHm9FXFaJW4v4BAGS` | $41,304.00 | 2065.2x | null | null | 100.00% | 100.00% | solana_rpc_getTokenLargestAccounts+getMultipleAccounts | 66.6 | **VETOED** |
| 2 | MyCity | `ChngJ1wDHyoL3SZFCo9NGsg2VfpRHosFubTejkrs55SE` | $36,466.96 | 1823.348x | null | null | 8.27% | 99.76% | solana_rpc_getTokenLargestAccounts+getMultipleAccounts | 95.6 | **PASSED_NO_ENTRY** |
| 3 | League | `G38J8gR3v4Ar7iuR6AmWyNoz4uX2Rkouzea5HDSzpump` | $21,700.67 | 1085.034x | null | null | 5.40% | 14.24% | solana_rpc_getTokenLargestAccounts+getMultipleAccounts | 68.2 | **PASSED_NO_ENTRY** |
| 4 | MOAB | `4v7bGHbDi5o4gCVgxGKRTq3WLKJVNy8WkF2adfs1pump` | $17,752.05 | 887.602x | null | null | 12.64% | 22.48% | solana_rpc_getTokenLargestAccounts+getMultipleAccounts | 75.4 | **PASSED_NO_ENTRY** |
| 5 | MyCity | `A1ho3aGj9xn8EJiMxzmAWfsE54dU27jVndjHNcQqpump` | $14,202.93 | 710.147x | null | null | 25.22% | 40.52% | solana_rpc_getTokenLargestAccounts+getMultipleAccounts | 79.3 | **VETOED** |
| 6 | 豆豆 | `FqZemnneyofYmD2Zj9oRfNTYRVDeYAqqVvt4P1Swpump` | $13,280.22 | 664.011x | null | null | 28.26% | 40.69% | rugcheck_topHolders_fallback | 43.4 | **VETOED** |
| 7 | HOODCAT | `216rTy1qaVeiszi6KZPRfUfruxVGrfX6Vfi8BF3bfuWj` | $11,397.23 | 569.861x | null | null | 13.53% | 95.38% | rugcheck_topHolders_fallback | 87.9 | **PASSED_NO_ENTRY** |
| 8 | XArcade | `5PbGgDZcv9ym5haEc84XL94t2UwqsXtaqzfJXFtvpump` | $10,254.04 | 512.702x | null | null | 21.70% | 38.54% | rugcheck_topHolders_fallback | 65.1 | **PASSED_NO_ENTRY** |
| 9 | ORB | `JAGPVbbtBqUgwi5whCX8Ag6ZRg2hrqN38q5ichncpump` | $5,875.10 | 293.755x | null | null | 23.80% | 51.50% | rugcheck_topHolders_fallback | 28.4 | **VETOED** |
| 10 | hood | `2F9TPhJ7vE1rbRQWLk1QnrJimjpe86cdbzQKaExMRxwb` | $5,372.12 | 268.606x | null | null | 7.21% | 100.00% | rugcheck_topHolders_fallback | 63.4 | **PASSED_NO_ENTRY** |
| 11 | GROK5FUN | `R38cmB19Cu8dTdWSZNWG5Accd8YhG2HQ3pm1YQ7pump` | $4,806.68 | 240.334x | null | null | 20.48% | 52.90% | rugcheck_topHolders_fallback | 18.8 | **PASSED_NO_ENTRY** |
| 12 | ROGUE | `3kBrg4yEHcyq82Y3EAZUM4KUJ5KP2E2SGfUYNbWJv9dM` | $3,482.04 | 174.102x | null | null | 29.77% | 49.46% | rugcheck_topHolders_fallback | 55.8 | **VETOED** |
| 13 | MEERKAT | `TpW4bYgcMpeAfUnZqJFdctXpsumBfp1LETgYHzcbMvp` | $3,383.72 | 169.186x | null | null | 50.14% | 100.00% | rugcheck_topHolders_fallback | 100.0 | **VETOED** |
| 14 | HOODCAT | `7wj3FTUwb8A36EEYfVsedvVX4twZgjfNyQ9wbYFKAJmk` | $3,348.82 | 167.441x | null | null | 11.12% | 100.00% | rugcheck_topHolders_fallback | 76.2 | **PASSED_NO_ENTRY** |
| 15 | IVF | `E5LTGu1ywdnacDeKJbxrZ1P8FaU7sDE1Mqn3DJdHpump` | $2,890.98 | 144.549x | null | null | 49.58% | 100.00% | rugcheck_topHolders_fallback | 100.0 | **VETOED** |
| 16 | RUSHCAT | `7QUxKpnjxv3QGjmhbzYyNpgJdd1dxPDnTsNf9ARYpump` | $2,848.37 | 142.419x | null | null | 0.00% | 100.00% | rugcheck_topHolders_fallback | 52.4 | **PASSED_NO_ENTRY** |
| 17 | GOLD | `Ezt84cj6Q34Mny7MrasVYtF5wxMqYFcCJjjvXLnHpump` | $2,834.07 | 141.703x | null | null | 51.16% | 100.00% | rugcheck_topHolders_fallback | 88.6 | **VETOED** |
| 18 | WAR | `12MxmLuAkmQuGtHudR8MnzXQvvjHzg92L3fmWu2Npump` | $2,219.29 | 110.964x | null | null | 20.54% | 89.14% | rugcheck_topHolders_fallback | 55.7 | **PASSED_NO_ENTRY** |
| 19 | SIB | `7X27cU7aQRNGN5o2MZugYenqzvAJrDbt7enJLLbqpump` | $2,109.63 | 105.482x | null | null | 9.11% | 90.14% | rugcheck_topHolders_fallback | 0.8 | **PASSED_NO_ENTRY** |
| 20 | SRC | `Fk97XCNKCuGwEKuSF21JRxvBBjUBugqXbvysYjTqpump` | $2,105.84 | 105.292x | null | null | 13.60% | 97.64% | rugcheck_topHolders_fallback | 4.0 | **PASSED_NO_ENTRY** |
| 21 | HOODNEKO | `DzTHupMCrRvgbKup4groYV9Lfj8DJmpjenrQg45mGjhm` | $0.00 | 0.0x | null | null | n/a | n/a | n/a | 50.9 | **VETOED** |
| 22 | MESH | `MeshXq1btDJwxAGUbve5SNNsP9a91dUiYzzsBAZfvpe` | $0.00 | 0.0x | null | null | n/a | n/a | n/a | 53.8 | **VETOED** |
| 23 | $BWIZ | `Ar7AGti3s9m2QrL4u7ot5PNmmgcFmhRzfSbXA3Gzpump` | $18.30 | 0.915x | null | null | n/a | n/a | n/a | 53.3 | **VETOED** |
| 24 | uinhim | `A76mTiupcnv12mK8JGYYJaZE2GxGx1u34ZJvmYAEpump` | $102.65 | 5.132x | null | null | n/a | n/a | n/a | 50.0 | **VETOED** |
| 25 | uinhim | `w4seG2LyHq6bWuKESzdCtHZt6C5nNBXaax7fo97pump` | $295.49 | 14.774x | null | null | 49.34% | 100.00% | rugcheck_topHolders_fallback | 39.3 | **VETOED** |
| 26 | DOG | `7H9fsc9FmsFVBtrYNcvH7n5mvQMXuHY2vXHTkM7Jpump` | $391.98 | 19.599x | null | null | 60.16% | 100.00% | rugcheck_topHolders_fallback | 64.7 | **VETOED** |

### Verdict details / veto reasons (actual numbers)

- **Deerbank** (`bBcHjHrWb7V7qDREwinEAxHA9JsHm9FXFaJW4v4BAGS`) — VETOED: WHALE: top-10 holders ex-LP 100.00% > 22% (raw incl. LP/pool 100.00%) [source: solana_rpc_getTokenLargestAccounts+getMultipleAccounts]
  - SIGNAL 66.6 = volume 35.0 + buy/sell 20.36 + momentum 11.25 (5m vol 959.65, 1h vol 959.65, buys/sells 12/9, Δ5m 1.61%, Δ1h 1.61%, Δ24h 1.61%)
  - supply 1000000.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 41304.0035}; token2022 risks: none; holder notes: ex-LP excludes pool/bonding-curve/protocol program accounts; raw includes them
- **MyCity** (`ChngJ1wDHyoL3SZFCo9NGsg2VfpRHosFubTejkrs55SE`) — PASSED_NO_ENTRY: max open positions 3 reached
  - SIGNAL 95.6 = volume 35.0 + buy/sell 25.58 + momentum 35.0 (5m vol 868.2, 1h vol 868.2, buys/sells 25/14, Δ5m 546.83%, Δ1h 546.83%, Δ24h 546.83%)
  - supply 1000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 36466.9593}; token2022 risks: none; holder notes: ex-LP excludes pool/bonding-curve/protocol program accounts; raw includes them
- **League** (`G38J8gR3v4Ar7iuR6AmWyNoz4uX2Rkouzea5HDSzpump`) — PASSED_NO_ENTRY: max open positions 3 reached
  - SIGNAL 68.2 = volume 6.24 + buy/sell 26.94 + momentum 35.0 (5m vol 8080.66, 1h vol 181314.5, buys/sells 878/454, Δ5m 30.73%, Δ1h 223.0%, Δ24h 412.0%)
  - supply 963189792.4404 (api.mainnet-beta.solana.com); liquidity by source {'dexscreener': 21700.67}; token2022 risks: none; holder notes: ex-LP excludes pool/bonding-curve/protocol program accounts; raw includes them
- **MOAB** (`4v7bGHbDi5o4gCVgxGKRTq3WLKJVNy8WkF2adfs1pump`) — PASSED_NO_ENTRY: max open positions 3 reached
  - SIGNAL 75.4 = volume 14.57 + buy/sell 25.8 + momentum 35.0 (5m vol 11426.28, 1h vol 109758.38, buys/sells 816/451, Δ5m 32.92%, Δ1h 233.0%, Δ24h 254.0%)
  - supply 959883239.4397 (api.mainnet-beta.solana.com); liquidity by source {'dexscreener': 17752.05}; token2022 risks: none; holder notes: ex-LP excludes pool/bonding-curve/protocol program accounts; raw includes them
- **MyCity** (`A1ho3aGj9xn8EJiMxzmAWfsE54dU27jVndjHNcQqpump`) — VETOED: WHALE: top-10 holders ex-LP 25.22% > 22% (raw incl. LP/pool 40.52%) [source: solana_rpc_getTokenLargestAccounts+getMultipleAccounts]
  - SIGNAL 79.3 = volume 35.0 + buy/sell 9.29 + momentum 35.0 (5m vol 86741.49, 1h vol 131217.55, buys/sells 1465/1991, Δ5m 43.03%, Δ1h 106.0%, Δ24h 106.0%)
  - supply 976878490.6571 (api.mainnet-beta.solana.com); liquidity by source {'dexscreener': 14202.93}; token2022 risks: none; holder notes: ex-LP excludes pool/bonding-curve/protocol program accounts; raw includes them
- **豆豆** (`FqZemnneyofYmD2Zj9oRfNTYRVDeYAqqVvt4P1Swpump`) — VETOED: WHALE: top-10 holders ex-LP 28.26% > 22% (raw incl. LP/pool 40.69%) [source: rugcheck_topHolders_fallback]
  - SIGNAL 43.4 = volume 7.13 + buy/sell 17.21 + momentum 19.11 (5m vol 584.52, 1h vol 11479.48, buys/sells 9/8, Δ5m 3.03%, Δ1h 2.42%, Δ24h 114.0%)
  - supply 962630573.7473 (api.mainnet-beta.solana.com); liquidity by source {'dexscreener': 13280.22}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **HOODCAT** (`216rTy1qaVeiszi6KZPRfUfruxVGrfX6Vfi8BF3bfuWj`) — PASSED_NO_ENTRY: max open positions 3 reached
  - SIGNAL 87.9 = volume 35.0 + buy/sell 30.0 + momentum 22.91 (5m vol 1113.05, 1h vol 1113.05, buys/sells 8/1, Δ5m 7.06%, Δ1h 7.06%, Δ24h 7.06%)
  - supply 1000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 11397.2274829044}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **XArcade** (`5PbGgDZcv9ym5haEc84XL94t2UwqsXtaqzfJXFtvpump`) — PASSED_NO_ENTRY: max open positions 3 reached
  - SIGNAL 65.1 = volume 24.96 + buy/sell 6.09 + momentum 34.04 (5m vol 8735.04, 1h vol 49001.33, buys/sells 138/224, Δ5m 13.91%, Δ1h 28.97%, Δ24h 28.97%)
  - supply 955258156.6141 (api.mainnet-beta.solana.com); liquidity by source {'dexscreener': 10254.04}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **ORB** (`JAGPVbbtBqUgwi5whCX8Ag6ZRg2hrqN38q5ichncpump`) — VETOED: WHALE: top-10 holders ex-LP 23.80% > 22% (raw incl. LP/pool 51.50%) [source: rugcheck_topHolders_fallback]
  - SIGNAL 28.4 = volume 11.82 + buy/sell 16.6 + momentum 0.0 (5m vol 16107.66, 1h vol 190850.59, buys/sells 367/337, Δ5m -69.25%, Δ1h -52.59%, Δ24h -52.59%)
  - supply 973552825.5209 (api.mainnet-beta.solana.com); liquidity by source {'dexscreener': 5875.1}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **hood** (`2F9TPhJ7vE1rbRQWLk1QnrJimjpe86cdbzQKaExMRxwb`) — PASSED_NO_ENTRY: max open positions 3 reached
  - SIGNAL 63.4 = volume 35.0 + buy/sell 28.42 + momentum 0.0 (5m vol 9019.01, 1h vol 9019.01, buys/sells 129/61, Δ5m -32.0%, Δ1h -32.0%, Δ24h -32.0%)
  - supply 1000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 5372.1216}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **GROK5FUN** (`R38cmB19Cu8dTdWSZNWG5Accd8YhG2HQ3pm1YQ7pump`) — PASSED_NO_ENTRY: SIGNAL score 18.8 < threshold 55.0
  - SIGNAL 18.8 = volume 3.8 + buy/sell 15.0 + momentum 0.0 (5m vol 430.31, 1h vol 15850.3, buys/sells 8/8, Δ5m -2.36%, Δ1h -61.85%, Δ24h -66.02%)
  - supply 975253980.1337 (api.mainnet-beta.solana.com); liquidity by source {'dexscreener': 4806.68}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **ROGUE** (`3kBrg4yEHcyq82Y3EAZUM4KUJ5KP2E2SGfUYNbWJv9dM`) — VETOED: WHALE: top-10 holders ex-LP 29.77% > 22% (raw incl. LP/pool 49.46%) [source: rugcheck_topHolders_fallback]
  - SIGNAL 55.8 = volume 11.97 + buy/sell 26.17 + momentum 17.64 (5m vol 1978.71, 1h vol 23140.4, buys/sells 61/33, Δ5m -15.25%, Δ1h 20.26%, Δ24h 20.26%)
  - supply 900730764.7699 (api.mainnet-beta.solana.com); liquidity by source {'dexscreener': 3482.04}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **MEERKAT** (`TpW4bYgcMpeAfUnZqJFdctXpsumBfp1LETgYHzcbMvp`) — VETOED: WHALE: top-10 holders ex-LP 50.14% > 22% (raw incl. LP/pool 100.00%) [source: rugcheck_topHolders_fallback]
  - SIGNAL 100.0 = volume 35.0 + buy/sell 30.0 + momentum 35.0 (5m vol 12.07, 1h vol 12.07, buys/sells 11/4, Δ5m 88.03%, Δ1h 88.03%, Δ24h 88.03%)
  - supply 2000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'jupiter': 3383.7191427072203}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **HOODCAT** (`7wj3FTUwb8A36EEYfVsedvVX4twZgjfNyQ9wbYFKAJmk`) — PASSED_NO_ENTRY: max open positions 3 reached
  - SIGNAL 76.2 = volume 35.0 + buy/sell 6.18 + momentum 35.0 (5m vol 2417.99, 1h vol 2417.99, buys/sells 13/21, Δ5m 62.17%, Δ1h 62.17%, Δ24h 62.17%)
  - supply 1000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 3348.8233}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **IVF** (`E5LTGu1ywdnacDeKJbxrZ1P8FaU7sDE1Mqn3DJdHpump`) — VETOED: WHALE: top-10 holders ex-LP 49.58% > 22% (raw incl. LP/pool 100.00%) [source: rugcheck_topHolders_fallback]
  - SIGNAL 100.0 = volume 35.0 + buy/sell 30.0 + momentum 35.0 (5m vol 81.81, 1h vol 81.81, buys/sells 15/6, Δ5m 169.92%, Δ1h 169.92%, Δ24h 169.92%)
  - supply 2000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'jupiter': 2890.9843642822016}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **RUSHCAT** (`7QUxKpnjxv3QGjmhbzYyNpgJdd1dxPDnTsNf9ARYpump`) — PASSED_NO_ENTRY: SIGNAL score 52.4 < threshold 55.0
  - SIGNAL 52.4 = volume 35.0 + buy/sell 15.0 + momentum 2.42 (5m vol 815.21, 1h vol 815.21, buys/sells 4/4, Δ5m -3.71%, Δ1h -3.71%, Δ24h -3.71%)
  - supply 1000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 2848.3746}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **GOLD** (`Ezt84cj6Q34Mny7MrasVYtF5wxMqYFcCJjjvXLnHpump`) — VETOED: WHALE: top-10 holders ex-LP 51.16% > 22% (raw incl. LP/pool 100.00%) [source: rugcheck_topHolders_fallback]
  - SIGNAL 88.6 = volume 35.0 + buy/sell 18.57 + momentum 35.0 (5m vol 192.43, 1h vol 192.43, buys/sells 23/19, Δ5m 55.32%, Δ1h 55.32%, Δ24h 55.32%)
  - supply 2000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 2834.069}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **WAR** (`12MxmLuAkmQuGtHudR8MnzXQvvjHzg92L3fmWu2Npump`) — PASSED_NO_ENTRY: max open positions 3 reached
  - SIGNAL 55.7 = volume 35.0 + buy/sell 20.74 + momentum 0.0 (5m vol 3934.04, 1h vol 3934.04, buys/sells 49/36, Δ5m -22.95%, Δ1h -22.95%, Δ24h -22.95%)
  - supply 1000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 2219.288}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **SIB** (`7X27cU7aQRNGN5o2MZugYenqzvAJrDbt7enJLLbqpump`) — PASSED_NO_ENTRY: SIGNAL score 0.8 < threshold 55.0
  - SIGNAL 0.8 = volume 0.77 + buy/sell 0.0 + momentum 0.0 (5m vol 61.29, 1h vol 11107.78, buys/sells 0/8, Δ5m -14.56%, Δ1h -85.66%, Δ24h -88.46%)
  - supply 911992114.86 (api.mainnet-beta.solana.com); liquidity by source {'dexscreener': 2109.63}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **SRC** (`Fk97XCNKCuGwEKuSF21JRxvBBjUBugqXbvysYjTqpump`) — PASSED_NO_ENTRY: SIGNAL score 4.0 < threshold 55.0
  - SIGNAL 4.0 = volume 0.03 + buy/sell 0.0 + momentum 3.99 (5m vol 2.83, 1h vol 13088.42, buys/sells 1/3, Δ5m 0.66%, Δ1h -81.61%, Δ24h -87.78%)
  - supply 880043297.3011 (api.mainnet-beta.solana.com); liquidity by source {'dexscreener': 2105.84}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **HOODNEKO** (`DzTHupMCrRvgbKup4groYV9Lfj8DJmpjenrQg45mGjhm`) — VETOED: RISK: liquidity $0.00 < 10x buy size $200.00 (only 0.00x; buy $20.00)
  - SIGNAL 50.9 = volume 35.0 + buy/sell 15.0 + momentum 0.89 (5m vol 252.86, 1h vol 252.86, buys/sells 2/2, Δ5m -9.46%, Δ1h -9.46%, Δ24h -9.46%)
  - supply 1000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'jupiter': 1.3852875279557986e-07}; token2022 risks: none; holder notes: n/a
- **MESH** (`MeshXq1btDJwxAGUbve5SNNsP9a91dUiYzzsBAZfvpe`) — VETOED: RISK: liquidity $0.00 < 10x buy size $200.00 (only 0.00x; buy $20.00)
  - SIGNAL 53.8 = volume 35.0 + buy/sell 18.75 + momentum 0.0 (5m vol 630.5, 1h vol 630.5, buys/sells 11/9, Δ5m -68.67%, Δ1h -68.67%, Δ24h -68.67%)
  - supply 1000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'jupiter': 3.399364690992692e-07}; token2022 risks: none; holder notes: n/a
- **$BWIZ** (`Ar7AGti3s9m2QrL4u7ot5PNmmgcFmhRzfSbXA3Gzpump`) — VETOED: RISK: liquidity $18.30 < 10x buy size $200.00 (only 0.92x; buy $20.00)
  - SIGNAL 53.3 = volume 35.0 + buy/sell 18.26 + momentum 0.0 (5m vol 173.4, 1h vol 173.4, buys/sells 50/42, Δ5m -98.84%, Δ1h -98.84%, Δ24h -98.84%)
  - supply 2000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 18.3012}; token2022 risks: none; holder notes: n/a
- **uinhim** (`A76mTiupcnv12mK8JGYYJaZE2GxGx1u34ZJvmYAEpump`) — VETOED: RISK: liquidity $102.65 < 10x buy size $200.00 (only 5.13x; buy $20.00)
  - SIGNAL 50.0 = volume 35.0 + buy/sell 15.0 + momentum 0.0 (5m vol 170.79, 1h vol 170.79, buys/sells 28/28, Δ5m -87.63%, Δ1h -87.63%, Δ24h -87.63%)
  - supply 2000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 102.6498}; token2022 risks: none; holder notes: n/a
- **uinhim** (`w4seG2LyHq6bWuKESzdCtHZt6C5nNBXaax7fo97pump`) — VETOED: WHALE: top-10 holders ex-LP 49.34% > 22% (raw incl. LP/pool 100.00%) [source: rugcheck_topHolders_fallback]
  - SIGNAL 39.3 = volume 35.0 + buy/sell 4.29 + momentum 0.0 (5m vol 56.47, 1h vol 56.47, buys/sells 5/9, Δ5m -77.12%, Δ1h -77.12%, Δ24h -77.12%)
  - supply 2000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 295.4879}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **DOG** (`7H9fsc9FmsFVBtrYNcvH7n5mvQMXuHY2vXHTkM7Jpump`) — VETOED: WHALE: top-10 holders ex-LP 60.16% > 22% (raw incl. LP/pool 100.00%) [source: rugcheck_topHolders_fallback]
  - SIGNAL 64.7 = volume 35.0 + buy/sell 29.42 + momentum 0.31 (5m vol 56.66, 1h vol 56.66, buys/sells 9/4, Δ5m -13.09%, Δ1h -13.09%, Δ24h -13.09%)
  - supply 2000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 391.978264662297}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled

## Paper positions

| ID | Symbol | Mint | Opened | Status | Entry $ | Last $ | Peak $ | Stop $ | TP $ | Remaining | Realized PnL |
|----|--------|------|--------|--------|---------|--------|--------|--------|------|-----------|--------------|
| 1 | Tinybots | `CH1idGd8M8U2YwiZnzDk7tNCcZB1qJSHo6365MTcpump` | 2026-12-19T21:20:25Z | OPEN | 3.41842413e-06 | 3.074276851e-06 | 3.41842413e-06 | 2.905660511e-06 | 6.153163434e-06 | 100% | $+0.0000 |
| 2 | STAR | `2hoTdPqnzEgTLjUPLKiUotbuPoPffSPAU9dwQuAmpump` | 2026-12-19T21:20:25Z | OPEN | 1.730515292e-06 | 1.688687421e-06 | 1.75287696e-06 | 1.470937998e-06 | 3.114927525e-06 | 100% | $+0.0000 |
| 3 | LOCKED | `GFwAC4FVVZA6X7YPqtSTdSD8LEuikeS6B1eEvXEwqa4B` | 2026-12-19T21:20:25Z | OPEN | 1.099419177e-05 | 1.12513376e-05 | 1.12513376e-05 | 9.345063008e-06 | 1.978954519e-05 | 100% | $+0.0000 |

## Paper trades

| ID | Time (UTC) | Symbol | Side | Action | Qty | Price $ | Value $ | Realized PnL $ | Cash after $ | Reason |
|----|-----------|--------|------|--------|-----|---------|---------|----------------|--------------|--------|
| 1 | 2026-12-19T21:20:25Z | Tinybots | BUY | entry | 5.85065e+06 | 3.41842413e-06 | $20.0000 | $+0.0000 | $125.0000 | paper entry $20.00 at $3.41842413e-06 |
| 2 | 2026-12-19T21:20:25Z | STAR | BUY | entry | 1.15573e+07 | 1.730515292e-06 | $20.0000 | $+0.0000 | $105.0000 | paper entry $20.00 at $1.730515292e-06 |
| 3 | 2026-12-19T21:20:25Z | LOCKED | BUY | entry | 1.81914e+06 | 1.099419177e-05 | $20.0000 | $+0.0000 | $85.0000 | paper entry $20.00 at $1.099419177e-05 |

## Notes

- This is a paper/simulation ledger. No wallet, private key, signing, or broadcast is involved.
- Upstream PumpGrok CLI (`pumpgrok paper buy`) is stubbed/permission-gated, so the paper fills here are executed by `paper_desk.py` following PumpGrok's seat rules and this task's parameters.
- SQLite ledger: `var/paper_desk/paper_ledger.sqlite`; machine-readable run: `var/paper_desk/latest_run.json`
