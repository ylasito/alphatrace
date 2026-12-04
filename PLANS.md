# AlphaTrace roadmap

Mission: discover, explain and empirically validate crypto alpha from public market and on-chain evidence. Research only until independently validated; no trading execution in this repository's MVP.

| Phase | Deliverable | Gate |
|---|---|---|
| 1 | Foundation, reproducible Docker lab, evidence schema, fixture adapter, read-only API | CI and local smoke tests |
| 2 | Historical public research corpus and provenance; timestamped posts, sources, token resolution | reproducible corpus manifest, missing-data report |
| 3 | EVM ingestion and curated wallet watchlists | verified public transaction replay, checkpoint/reorg and rate-limit tests |
| 4 | Wallet behavior and flow classification | labeled fixtures, precision/recall, unknown handling, entity uncertainty |
| 5 | Catalyst, tokenomics, market and relative-strength signals | evidence-linked rules, no look-ahead |
| 6 | Historical strategy validation | point-in-time walk-forward, cost/slippage, benchmark, out-of-sample results |
| 7 | Forward paper research and dashboard/alerts | timestamped live shadow evaluation, no trade placement |
| 8 | Optional Chaintrace and AI Trader adapters | versioned contracts and independent risk review |

## Gate state

Phase 1 PR #1 was merged with explicit human authorization on 4 December 2026. Phase 2 is authorized and has begun with offline corpus tooling and a selected public-source pilot; see [docs/phase-02.md](docs/phase-02.md). Corpus coverage and historical revisions remain unvalidated. Later phases remain pending human review.

OPERATIONAL_READY=false
DATA_VALIDATED=false
STRATEGY_VALIDATED=false
LIVE_TRADING_READY=false

These defaults are not changed merely because fixtures or unit tests pass. Live trading is out of scope. No subsequent phase until human review. Record decisions, commands, results and open risks in docs/build-log.md.
