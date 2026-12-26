# PumpGrok paper desk — live-data paper run

- **Run time**: 2026-12-26T22:58:53Z (2026-12-27 07:58:53 KST)
- **Mode**: PAPER (live Solana market data; simulated fills; no wallet/key/signing/real trades)
- **Runner**: `projects/PumpGrok/paper_desk.py (our runner) — NOT upstream pumpgrok paper buy`
- **Capital**: started $145.00, cash $85.00, equity $142.97 (-1.399%), realized PnL $0.00, unrealized $-2.03
- **Config**: position size $20.00, max open 3, liquidity >= 10x buy, top-10 ex-LP <= 22%, SIGNAL >= 55, SL -15%, TP +80% (sell 50%), trailing -15% from peak

## Scan summary

- Discovered **75** unique mints (raw per source: {'jupiter': 30, 'geckoterminal': 40, 'dexscreener': 25}); scanned **26**
- Vetoed **16**, passed all gates **10**, entered paper **0**, passed gates but no entry **10**
- Veto by gate: {'WHALE_TOP10': 14, 'RUG_AUTHORITY': 1, 'RISK_LIQUIDITY': 1}
- Holder data source: {'solana_rpc_getTokenLargestAccounts+getMultipleAccounts': 5, 'rugcheck_topHolders_fallback': 19, 'not_checked': 2}
- Daily loss halt: {'date_utc': '2026-12-26', 'day_start_equity_usd': 142.9709, 'current_equity_usd': 142.9709, 'daily_loss_pct': 0.0, 'halt_pct': 5.0, 'halted': False}

## Veto examples by gate

### RISK_LIQUIDITY
- **Fox** (`2TzSeFHeXVWyx7DSWQyvxCvzfMe72VHLnrj8oaHLpump`): RISK: liquidity $189.72 < 10x buy size $200.00 (only 9.49x; buy $20.00)

### RUG_AUTHORITY
- **reBase** (`5tConchMtiR35zP76Vbz1uv8xoG5APhwchX36Cj8base`): RUG: mint_authority active (C4jVR8mWY2Fqvz59V9Qik4kDw8ziZwibW6ruqiN7T9d6)

### WHALE_TOP10
- **1SOL** (`77jmiNVuizhaZeCeUpgqBicmg1U7sWxg5jDpUDqipump`): WHALE: top-10 holders ex-LP 29.04% > 22% (raw incl. LP/pool 29.49%) [source: solana_rpc_getTokenLargestAccounts+getMultipleAccounts]
- **$1T** (`G8as6Ygh1mi3NLPBJ1ioUd3WYqvwSSYrfeDjThHipump`): WHALE: top-10 holders ex-LP 29.95% > 22% (raw incl. LP/pool 30.11%) [source: solana_rpc_getTokenLargestAccounts+getMultipleAccounts]
- **Memecoin** (`B8BPbSkV9suF3aeJR6jonqR3ixmBTqXXuxtzgS4rp91E`): WHALE: top-10 holders ex-LP 86.12% > 22% (raw incl. LP/pool 97.76%) [source: rugcheck_topHolders_fallback]
- **CLAUDE** (`HN9KB5LaVKimhMMHXh3wdZ2fyuCkmLnNnHggXGZBGyna`): WHALE: top-10 holders ex-LP 83.60% > 22% (raw incl. LP/pool 99.49%) [source: rugcheck_topHolders_fallback]

## Scanned tokens

| # | Symbol | Mint | Liquidity | Liq x buy | Mint auth | Freeze auth | Top10 ex-LP | Top10 raw | Holder src | SIGNAL | Verdict |
|---|--------|------|-----------|-----------|-----------|-------------|-------------|-----------|------------|--------|---------|
| 1 | 1SOL | `77jmiNVuizhaZeCeUpgqBicmg1U7sWxg5jDpUDqipump` | $67,842.30 | 3392.115x | null | null | 29.04% | 29.49% | solana_rpc_getTokenLargestAccounts+getMultipleAccounts | 49.9 | **VETOED** |
| 2 | $1T | `G8as6Ygh1mi3NLPBJ1ioUd3WYqvwSSYrfeDjThHipump` | $64,368.37 | 3218.419x | null | null | 29.95% | 30.11% | solana_rpc_getTokenLargestAccounts+getMultipleAccounts | 87.4 | **VETOED** |
| 3 | $1PILLY | `2qTro7ZyghAV1mGFVfboxtjBjSDwd32U6Pf69ThEpump` | $51,809.79 | 2590.49x | null | null | 19.65% | 21.82% | solana_rpc_getTokenLargestAccounts+getMultipleAccounts | 70.3 | **PASSED_NO_ENTRY** |
| 4 | BELIEVE | `HXfBbBtH3UDrAp1wkd23JXwrqW8EaAo8Vgh9aG17pump` | $37,282.26 | 1864.113x | null | null | 9.76% | 14.53% | solana_rpc_getTokenLargestAccounts+getMultipleAccounts | 70.2 | **PASSED_NO_ENTRY** |
| 5 | ZAPP | `BgHCnHmCWa9hsC9s9LaBuVCoLv36wNp2FRp57V3vpump` | $35,439.39 | 1771.969x | null | null | 4.03% | 9.77% | solana_rpc_getTokenLargestAccounts+getMultipleAccounts | 54.9 | **PASSED_NO_ENTRY** |
| 6 | Shrimpy | `7bu3x7hmxW7XHiWEj2zNPM3cNDvcV9Et82X7wBjzbonk` | $29,108.31 | 1455.415x | null | null | 8.04% | 93.75% | rugcheck_topHolders_fallback | 99.4 | **PASSED_NO_ENTRY** |
| 7 | Memecoin | `Hk6QdNTQJhHbzbaYUsLiy3iM4waa4AgdxsJg8mJivZq` | $24,181.89 | 1209.095x | null | null | 6.48% | 98.50% | rugcheck_topHolders_fallback | 84.9 | **PASSED_NO_ENTRY** |
| 8 | Memecoin | `B8BPbSkV9suF3aeJR6jonqR3ixmBTqXXuxtzgS4rp91E` | $19,596.53 | 979.827x | null | null | 86.12% | 97.76% | rugcheck_topHolders_fallback | 59.1 | **VETOED** |
| 9 | FORK | `5aXKxK2JM4cezktAzzwu6oSL1BtivLyJa1byCSeFfork` | $17,153.90 | 857.695x | null | null | 21.57% | 33.75% | rugcheck_topHolders_fallback | 46.6 | **PASSED_NO_ENTRY** |
| 10 | IDYL | `7GwzRcHTVr7EciqNscynNWxxqcdzKEyD87shNpDrpump` | $15,670.62 | 783.531x | null | null | 20.84% | 32.66% | rugcheck_topHolders_fallback | 52.9 | **PASSED_NO_ENTRY** |
| 11 | Hako | `89WGZBvXp3tkGsqcjccQTd4a4ptxgoSqPpLLJM5bpump` | $14,168.96 | 708.448x | null | null | 6.21% | 21.60% | rugcheck_topHolders_fallback | 53.1 | **PASSED_NO_ENTRY** |
| 12 | CLAUDE | `HN9KB5LaVKimhMMHXh3wdZ2fyuCkmLnNnHggXGZBGyna` | $13,050.78 | 652.539x | null | null | 83.60% | 99.49% | rugcheck_topHolders_fallback | 98.8 | **VETOED** |
| 13 | reBase | `5tConchMtiR35zP76Vbz1uv8xoG5APhwchX36Cj8base` | $10,491.76 | 524.588x | `C4jVR8mWY2Fqvz59V9Qik4kDw8ziZwibW6ruqiN7T9d6` | null | n/a | n/a | n/a | 21.5 | **VETOED** |
| 14 | X | `GgvdFjV7mHLn6idmPpYduc4S3R4gDn36rjqZMfBuXXX` | $9,860.84 | 493.042x | null | null | 34.31% | 55.52% | rugcheck_topHolders_fallback | 36.5 | **VETOED** |
| 15 | Nemotron | `Dq6yzGfuSub6K3adMhRB375AzFgyRZo31U95b3uiPtJ3` | $8,609.21 | 430.46x | null | null | 28.18% | 61.13% | rugcheck_topHolders_fallback | 16.8 | **VETOED** |
| 16 | INSTAR | `EAWaoQDhMYGPVqzctMGCbJaHD5J4sVdnGcmkivtt94wa` | $8,537.48 | 426.874x | null | null | 0.00% | 100.00% | rugcheck_topHolders_fallback | 100.0 | **PASSED_NO_ENTRY** |
| 17 | BROK | `CcRjANSDkaQXbnVUdvcPZQBHPFiXNwAtKrhNoizJDaLu` | $5,782.68 | 289.134x | null | null | 0.00% | 100.16% | rugcheck_topHolders_fallback | 100.0 | **PASSED_NO_ENTRY** |
| 18 | CHIMP | `4L6NwGmU8XDpTySGM7e9oZnFgzEbB7zYgKDyhNY1pump` | $4,728.36 | 236.418x | null | null | 50.24% | 100.00% | rugcheck_topHolders_fallback | 83.1 | **VETOED** |
| 19 | Damien | `3ghLLKKhqPvApqprDVCCagXQK1f3YGSrShpEis1xpump` | $4,551.09 | 227.555x | null | null | 23.09% | 54.36% | rugcheck_topHolders_fallback | 100.0 | **VETOED** |
| 20 | PNP | `B3TfNXDYHZPkemQufUbbUA96nr23VZztW7h6P8TV9PNP` | $4,144.15 | 207.207x | null | null | 32.57% | 63.27% | rugcheck_topHolders_fallback | 97.3 | **VETOED** |
| 21 | Fox | `2TzSeFHeXVWyx7DSWQyvxCvzfMe72VHLnrj8oaHLpump` | $189.72 | 9.486x | null | null | n/a | n/a | n/a | 54.1 | **VETOED** |
| 22 | call | `BAEKVvGFCzCAEDSE5Zc6KPCcMtaA2ZJd12kb7KPFpump` | $212.15 | 10.607x | null | null | 48.98% | 100.00% | rugcheck_topHolders_fallback | 42.5 | **VETOED** |
| 23 | deepfried | `GXvY2J1YyUT8zuRWm8wmoocnGMRYpMH3KaFso5jupump` | $348.12 | 17.406x | null | null | 79.88% | 100.00% | rugcheck_topHolders_fallback | 55.4 | **VETOED** |
| 24 | wind | `F2ymQPR1uo7YZo6S4wW9ao2osY6k5DzPSfxDEw1Spump` | $464.48 | 23.224x | null | null | 49.75% | 100.00% | rugcheck_topHolders_fallback | 45.0 | **VETOED** |
| 25 | $SLJK | `77RyGTvbRMKnraW69x4bk8cfkEuwJKccznYvxJxRpump` | $1,058.82 | 52.941x | null | null | 49.94% | 100.00% | rugcheck_topHolders_fallback | 50.0 | **VETOED** |
| 26 | Wlplzrd | `8SjyZ1gdjvUno65FViVmpNkUYdBp9dTUy8sdMeYC4r7v` | $1,068.69 | 53.434x | null | null | 49.24% | 100.00% | rugcheck_topHolders_fallback | 56.4 | **VETOED** |

### Verdict details / veto reasons (actual numbers)

- **1SOL** (`77jmiNVuizhaZeCeUpgqBicmg1U7sWxg5jDpUDqipump`) — VETOED: WHALE: top-10 holders ex-LP 29.04% > 22% (raw incl. LP/pool 29.49%) [source: solana_rpc_getTokenLargestAccounts+getMultipleAccounts]
  - SIGNAL 49.9 = volume 2.77 + buy/sell 18.42 + momentum 28.73 (5m vol 12043.66, 1h vol 608878.88, buys/sells 712/593, Δ5m 3.82%, Δ1h 1443.0%, Δ24h 1443.0%)
  - supply 995657905.0018 (api.mainnet-beta.solana.com); liquidity by source {'dexscreener': 67842.3}; token2022 risks: none; holder notes: ex-LP excludes pool/bonding-curve/protocol program accounts; raw includes them
- **$1T** (`G8as6Ygh1mi3NLPBJ1ioUd3WYqvwSSYrfeDjThHipump`) — VETOED: WHALE: top-10 holders ex-LP 29.95% > 22% (raw incl. LP/pool 30.11%) [source: solana_rpc_getTokenLargestAccounts+getMultipleAccounts]
  - SIGNAL 87.4 = volume 22.39 + buy/sell 30.0 + momentum 35.0 (5m vol 76122.8, 1h vol 476023.83, buys/sells 1506/489, Δ5m 30.23%, Δ1h 1052.0%, Δ24h 1052.0%)
  - supply 997321957.7734 (api.mainnet-beta.solana.com); liquidity by source {'dexscreener': 64368.37}; token2022 risks: none; holder notes: ex-LP excludes pool/bonding-curve/protocol program accounts; raw includes them
- **$1PILLY** (`2qTro7ZyghAV1mGFVfboxtjBjSDwd32U6Pf69ThEpump`) — PASSED_NO_ENTRY: max open positions 3 reached
  - SIGNAL 70.3 = volume 23.23 + buy/sell 27.04 + momentum 20.0 (5m vol 33198.72, 1h vol 200076.83, buys/sells 1076/553, Δ5m -8.46%, Δ1h 79.83%, Δ24h 2187.0%)
  - supply 993728660.0349 (api.mainnet-beta.solana.com); liquidity by source {'dexscreener': 51809.79}; token2022 risks: none; holder notes: ex-LP excludes pool/bonding-curve/protocol program accounts; raw includes them
- **BELIEVE** (`HXfBbBtH3UDrAp1wkd23JXwrqW8EaAo8Vgh9aG17pump`) — PASSED_NO_ENTRY: max open positions 3 reached
  - SIGNAL 70.2 = volume 5.24 + buy/sell 30.0 + momentum 35.0 (5m vol 18800.57, 1h vol 502230.97, buys/sells 437/132, Δ5m 19.66%, Δ1h 346.0%, Δ24h 346.0%)
  - supply 995083456.9502 (api.mainnet-beta.solana.com); liquidity by source {'dexscreener': 37282.26}; token2022 risks: none; holder notes: ex-LP excludes pool/bonding-curve/protocol program accounts; raw includes them
- **ZAPP** (`BgHCnHmCWa9hsC9s9LaBuVCoLv36wNp2FRp57V3vpump`) — PASSED_NO_ENTRY: SIGNAL score 54.9 < threshold 55.0
  - SIGNAL 54.9 = volume 6.78 + buy/sell 28.1 + momentum 20.0 (5m vol 11104.47, 1h vol 229242.62, buys/sells 112/54, Δ5m -34.65%, Δ1h 37.78%, Δ24h 421.0%)
  - supply 990759948.397 (api.mainnet-beta.solana.com); liquidity by source {'dexscreener': 35439.39}; token2022 risks: none; holder notes: ex-LP excludes pool/bonding-curve/protocol program accounts; raw includes them
- **Shrimpy** (`7bu3x7hmxW7XHiWEj2zNPM3cNDvcV9Et82X7wBjzbonk`) — PASSED_NO_ENTRY: max open positions 3 reached
  - SIGNAL 99.4 = volume 35.0 + buy/sell 30.0 + momentum 34.41 (5m vol 14602.3, 1h vol 14602.3, buys/sells 72/27, Δ5m 31.28%, Δ1h 31.28%, Δ24h 31.28%)
  - supply 600000.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 29108.3099}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **Memecoin** (`Hk6QdNTQJhHbzbaYUsLiy3iM4waa4AgdxsJg8mJivZq`) — PASSED_NO_ENTRY: max open positions 3 reached
  - SIGNAL 84.9 = volume 35.0 + buy/sell 30.0 + momentum 19.9 (5m vol 3414.28, 1h vol 3414.28, buys/sells 46/11, Δ5m 5.66%, Δ1h 5.66%, Δ24h 5.66%)
  - supply 1000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 24181.8947, 'jupiter': 12256.857551064671}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **Memecoin** (`B8BPbSkV9suF3aeJR6jonqR3ixmBTqXXuxtzgS4rp91E`) — VETOED: WHALE: top-10 holders ex-LP 86.12% > 22% (raw incl. LP/pool 97.76%) [source: rugcheck_topHolders_fallback]
  - SIGNAL 59.1 = volume 35.0 + buy/sell 21.9 + momentum 2.19 (5m vol 27837.34, 1h vol 27837.34, buys/sells 103/71, Δ5m -4.08%, Δ1h -4.08%, Δ24h -4.08%)
  - supply 1000000001.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 19596.5337}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **FORK** (`5aXKxK2JM4cezktAzzwu6oSL1BtivLyJa1byCSeFfork`) — PASSED_NO_ENTRY: SIGNAL score 46.6 < threshold 55.0
  - SIGNAL 46.6 = volume 2.94 + buy/sell 23.62 + momentum 20.0 (5m vol 4928.79, 1h vol 234782.48, buys/sells 99/62, Δ5m -5.16%, Δ1h 143.0%, Δ24h 143.0%)
  - supply 999999999.9782 (api.mainnet-beta.solana.com); liquidity by source {'dexscreener': 17153.9}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **IDYL** (`7GwzRcHTVr7EciqNscynNWxxqcdzKEyD87shNpDrpump`) — PASSED_NO_ENTRY: SIGNAL score 52.9 < threshold 55.0
  - SIGNAL 52.9 = volume 9.0 + buy/sell 17.21 + momentum 26.68 (5m vol 567.09, 1h vol 8816.64, buys/sells 9/8, Δ5m 2.45%, Δ1h 24.9%, Δ24h 146.0%)
  - supply 983154269.4192 (api.mainnet-beta.solana.com); liquidity by source {'dexscreener': 15670.62}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **Hako** (`89WGZBvXp3tkGsqcjccQTd4a4ptxgoSqPpLLJM5bpump`) — PASSED_NO_ENTRY: SIGNAL score 53.1 < threshold 55.0
  - SIGNAL 53.1 = volume 12.06 + buy/sell 21.09 + momentum 20.0 (5m vol 20427.46, 1h vol 237212.81, buys/sells 408/294, Δ5m -21.9%, Δ1h 86.78%, Δ24h 86.78%)
  - supply 960514044.6155 (api.mainnet-beta.solana.com); liquidity by source {'dexscreener': 14168.96}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **CLAUDE** (`HN9KB5LaVKimhMMHXh3wdZ2fyuCkmLnNnHggXGZBGyna`) — VETOED: WHALE: top-10 holders ex-LP 83.60% > 22% (raw incl. LP/pool 99.49%) [source: rugcheck_topHolders_fallback]
  - SIGNAL 98.8 = volume 35.0 + buy/sell 30.0 + momentum 33.8 (5m vol 15258.16, 1h vol 15258.16, buys/sells 92/27, Δ5m 27.5%, Δ1h 27.5%, Δ24h 27.5%)
  - supply 1000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 13050.7763}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **reBase** (`5tConchMtiR35zP76Vbz1uv8xoG5APhwchX36Cj8base`) — VETOED: RUG: mint_authority active (C4jVR8mWY2Fqvz59V9Qik4kDw8ziZwibW6ruqiN7T9d6)
  - SIGNAL 21.5 = volume 0.45 + buy/sell 0.0 + momentum 21.07 (5m vol 26.74, 1h vol 8273.69, buys/sells 1/3, Δ5m -0.44%, Δ1h 17.36%, Δ24h 379.0%)
  - supply 81101.7653 (api.mainnet-beta.solana.com); liquidity by source {'dexscreener': 10491.76}; token2022 risks: none; holder notes: n/a
- **X** (`GgvdFjV7mHLn6idmPpYduc4S3R4gDn36rjqZMfBuXXX`) — VETOED: WHALE: top-10 holders ex-LP 34.31% > 22% (raw incl. LP/pool 55.52%) [source: rugcheck_topHolders_fallback]
  - SIGNAL 36.5 = volume 2.32 + buy/sell 16.82 + momentum 17.36 (5m vol 3396.31, 1h vol 205084.81, buys/sells 54/49, Δ5m 10.96%, Δ1h -59.92%, Δ24h -0.24%)
  - supply 875674582.0557 (api.mainnet-beta.solana.com); liquidity by source {'dexscreener': 9860.84}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **Nemotron** (`Dq6yzGfuSub6K3adMhRB375AzFgyRZo31U95b3uiPtJ3`) — VETOED: WHALE: top-10 holders ex-LP 28.18% > 22% (raw incl. LP/pool 61.13%) [source: rugcheck_topHolders_fallback]
  - SIGNAL 16.8 = volume 9.27 + buy/sell 7.5 + momentum 0.0 (5m vol 1516.64, 1h vol 22916.37, buys/sells 14/21, Δ5m -19.97%, Δ1h -58.03%, Δ24h -69.27%)
  - supply 964739165.276 (api.mainnet-beta.solana.com); liquidity by source {'dexscreener': 8609.21}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **INSTAR** (`EAWaoQDhMYGPVqzctMGCbJaHD5J4sVdnGcmkivtt94wa`) — PASSED_NO_ENTRY: max open positions 3 reached
  - SIGNAL 100.0 = volume 35.0 + buy/sell 30.0 + momentum 35.0 (5m vol 183.22, 1h vol 183.22, buys/sells 7/0, Δ5m 278.6%, Δ1h 278.6%, Δ24h 278.6%)
  - supply 952753195.9919 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 8537.4812}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **BROK** (`CcRjANSDkaQXbnVUdvcPZQBHPFiXNwAtKrhNoizJDaLu`) — PASSED_NO_ENTRY: max open positions 3 reached
  - SIGNAL 100.0 = volume 35.0 + buy/sell 30.0 + momentum 35.0 (5m vol 106.89, 1h vol 106.89, buys/sells 4/0, Δ5m 129.14%, Δ1h 129.14%, Δ24h 129.14%)
  - supply 957252671.5737 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 5782.6775, 'jupiter': 275.144257304878}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **CHIMP** (`4L6NwGmU8XDpTySGM7e9oZnFgzEbB7zYgKDyhNY1pump`) — VETOED: WHALE: top-10 holders ex-LP 50.24% > 22% (raw incl. LP/pool 100.00%) [source: rugcheck_topHolders_fallback]
  - SIGNAL 83.1 = volume 35.0 + buy/sell 13.12 + momentum 35.0 (5m vol 87.28, 1h vol 87.28, buys/sells 19/21, Δ5m 256.41%, Δ1h 256.41%, Δ24h 256.41%)
  - supply 2000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 4728.3638}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **Damien** (`3ghLLKKhqPvApqprDVCCagXQK1f3YGSrShpEis1xpump`) — VETOED: WHALE: top-10 holders ex-LP 23.09% > 22% (raw incl. LP/pool 54.36%) [source: rugcheck_topHolders_fallback]
  - SIGNAL 100.0 = volume 35.0 + buy/sell 30.0 + momentum 35.0 (5m vol 4214.55, 1h vol 4214.55, buys/sells 72/28, Δ5m 345.6%, Δ1h 345.6%, Δ24h 345.6%)
  - supply 1000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 3126.1635, 'jupiter': 4551.0923989661715}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **PNP** (`B3TfNXDYHZPkemQufUbbUA96nr23VZztW7h6P8TV9PNP`) — VETOED: WHALE: top-10 holders ex-LP 32.57% > 22% (raw incl. LP/pool 63.27%) [source: rugcheck_topHolders_fallback]
  - SIGNAL 97.3 = volume 35.0 + buy/sell 27.35 + momentum 35.0 (5m vol 3564.08, 1h vol 3564.08, buys/sells 109/55, Δ5m 152.36%, Δ1h 152.36%, Δ24h 152.36%)
  - supply 1000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 4144.1472}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **Fox** (`2TzSeFHeXVWyx7DSWQyvxCvzfMe72VHLnrj8oaHLpump`) — VETOED: RISK: liquidity $189.72 < 10x buy size $200.00 (only 9.49x; buy $20.00)
  - SIGNAL 54.1 = volume 35.0 + buy/sell 19.07 + momentum 0.0 (5m vol 483.99, 1h vol 483.99, buys/sells 46/37, Δ5m -85.0%, Δ1h -85.0%, Δ24h -85.0%)
  - supply 2000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 189.7199}; token2022 risks: none; holder notes: n/a
- **call** (`BAEKVvGFCzCAEDSE5Zc6KPCcMtaA2ZJd12kb7KPFpump`) — VETOED: WHALE: top-10 holders ex-LP 48.98% > 22% (raw incl. LP/pool 100.00%) [source: rugcheck_topHolders_fallback]
  - SIGNAL 42.5 = volume 35.0 + buy/sell 7.5 + momentum 0.0 (5m vol 46.14, 1h vol 46.14, buys/sells 8/12, Δ5m -88.42%, Δ1h -88.42%, Δ24h -88.42%)
  - supply 2000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 159.2901, 'jupiter': 212.14546188548474}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **deepfried** (`GXvY2J1YyUT8zuRWm8wmoocnGMRYpMH3KaFso5jupump`) — VETOED: WHALE: top-10 holders ex-LP 79.88% > 22% (raw incl. LP/pool 100.00%) [source: rugcheck_topHolders_fallback]
  - SIGNAL 55.4 = volume 35.0 + buy/sell 20.36 + momentum 0.0 (5m vol 342.4, 1h vol 342.4, buys/sells 32/24, Δ5m -84.32%, Δ1h -84.32%, Δ24h -84.32%)
  - supply 2000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 348.1189, 'jupiter': 286.41576415666196}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **wind** (`F2ymQPR1uo7YZo6S4wW9ao2osY6k5DzPSfxDEw1Spump`) — VETOED: WHALE: top-10 holders ex-LP 49.75% > 22% (raw incl. LP/pool 100.00%) [source: rugcheck_topHolders_fallback]
  - SIGNAL 45.0 = volume 35.0 + buy/sell 10.0 + momentum 0.0 (5m vol 52.96, 1h vol 52.96, buys/sells 13/17, Δ5m -65.42%, Δ1h -65.42%, Δ24h -65.42%)
  - supply 2000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 464.4766}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **$SLJK** (`77RyGTvbRMKnraW69x4bk8cfkEuwJKccznYvxJxRpump`) — VETOED: WHALE: top-10 holders ex-LP 49.94% > 22% (raw incl. LP/pool 100.00%) [source: rugcheck_topHolders_fallback]
  - SIGNAL 50.0 = volume 35.0 + buy/sell 15.0 + momentum 0.0 (5m vol 21.0, 1h vol 21.0, buys/sells 5/5, Δ5m -20.97%, Δ1h -20.97%, Δ24h -20.97%)
  - supply 2000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 1058.8223}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled
- **Wlplzrd** (`8SjyZ1gdjvUno65FViVmpNkUYdBp9dTUy8sdMeYC4r7v`) — VETOED: WHALE: top-10 holders ex-LP 49.24% > 22% (raw incl. LP/pool 100.00%) [source: rugcheck_topHolders_fallback]
  - SIGNAL 56.4 = volume 35.0 + buy/sell 21.4 + momentum 0.0 (5m vol 49.27, 1h vol 49.27, buys/sells 24/17, Δ5m -43.42%, Δ1h -43.42%, Δ24h -43.42%)
  - supply 2000000000.0 (api.mainnet-beta.solana.com); liquidity by source {'geckoterminal': 752.0796, 'jupiter': 1068.6881635731718}; token2022 risks: none; holder notes: RPC getTokenLargestAccounts rate-limited; RugCheck indexed topHolders used and labeled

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
