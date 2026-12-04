# Phase 2 — Historical public corpus and provenance

## Scope and collection window

Human authorization to merge Phase 1 and proceed with Phase 2 was received on 4 December 2026. Phase 1 PR #1 merged as `da5cc47a5296ebf3818863b9eaaf421f9b8a2fca`. Phase 2 work is isolated on `codex/phase-02-corpus`.

The requested rolling three-calendar-month publication window is 4 September through 4 December 2026 in Asia/Jakarta: `[2026-09-04T00:00:00+07:00, 2026-12-05T00:00:00+07:00)`. The final calendar day is incomplete at collection time. Collection is a deliberately selected pilot, not exhaustive coverage or a strategy dataset. No on-chain ingestion, signals or trading is introduced.

## Source selection

Primary public governance sources were preferred over secondary summaries and social accounts requiring login. Both forums were readable without authentication; their robots.txt files were checked before sampling. No access restrictions were bypassed. A direct Mac HTTPS request to Aave failed certificate hostname verification; retrieval used Firecrawl with normal TLS validation rather than disabling verification.

| Source | Pilot document | Publication (UTC) |
| --- | --- | --- |
| Aave Governance | [September development update](https://governance.aave.com/t/al-development-update-september-2026/25744) | 2026-10-01 13:33:00 |
| Aave Governance | [October development update](https://governance.aave.com/t/al-development-update-october-2026/25979) | 2026-11-02 12:14:09 |
| Aave Governance | [November development update](https://governance.aave.com/t/al-development-update-november-2026/26595) | 2026-12-01 12:25:43 |
| Uniswap Governance | [Protocol Fee Expansion: Arc](https://gov.uniswap.org/t/temp-check-protocol-fee-expansion-arc/26287) | 2026-09-18 14:39:50 |

Publication timestamps came from the retrieved page metadata, not the month in a title or a search snippet. They remain publisher assertions. Governance posts are statements/proposals by their authors, not independent confirmation of execution or market effects. The sample favors two established DeFi communities and is unsuitable for market-wide inference.

## Artifacts and offline replay

`data/corpus/2026-09-04_2026-12-04/index.jsonl` records stable IDs, canonical retrieved URLs, provider, title, publication time, observation/availability time, local snapshot path, SHA-256, capture format, access basis and explicit token-resolution status. Raw HTML snapshots are local-only and ignored by Git. They are UTF-8 encodings of Firecrawl's returned `rawHtml`, saved with a final newline; hashes verify those exact saved bytes, not original HTTP wire bytes. They may include navigation and replies, so the document is a topic-page snapshot, not a normalized single post.

```sh
.venv/bin/python -m alphatrace.corpus \
  data/corpus/2026-09-04_2026-12-04/index.jsonl \
  data/corpus/2026-09-04_2026-12-04 \
  --start 2026-09-04T00:00:00+07:00 \
  --end 2026-12-05T00:00:00+07:00 \
  > data/corpus/2026-09-04_2026-12-04/manifest.json
```

The validator is offline: it bounds index/source sizes, rejects duplicate IDs, path traversal, escaping symlinks, hash mismatches, invalid timelines and out-of-window publication dates. Missing snapshots and publication dates are reported explicitly. The command emits one deterministic manifest containing a `missing_data` report. On a fresh checkout without the local snapshots, it reports `source_missing`; it does not silently fetch or substitute a new page. Re-fetching mutable URLs is not exact replay. Preserve the local snapshots with the manifest when using this pilot privately; redistribution permission has not been established.

## Time and token uncertainty

`observed_at` and `available_at` conservatively use this collection's timestamp. No historical availability of the captured revision is asserted. Every real record reports `historical_revision_unverified`, even if the publisher supplies an old publication time. Backtests must not treat these snapshots as available at publication. Archived historical revisions and edit histories are not yet collected.

Token resolution is manual: a resolved EVM identity requires chain ID, canonical contract address, a supporting HTTPS evidence URL, local evidence snapshot path, SHA-256 and timezone-aware `resolution_available_at`. A ticker or URL alone never resolves an asset. Unknown and ambiguous records cannot carry an assigned token or resolution evidence fields. All four pilot records remain `unknown`; they discuss multiple assets and lack reviewed mention-level identity evidence. Native non-contract assets and non-EVM identities are not represented by this initial schema.

Manifest schema version 2 verifies resolution snapshots using the same path confinement, size and hash checks as source snapshots. Missing identity snapshots produce `resolution_evidence_missing`, set `resolution_evidence_verified=false` and count toward `unresolved_token_count`; changed bytes reject the build. A matching hash verifies artifact integrity, not the truth of a contract assignment, which still needs human review. `effective_available_at` is the later of source availability and resolution evidence availability, so a newly resolved identity cannot be used as if known at the source publication time. Consumers must also check verification flags and historical revision uncertainty; this timestamp alone does not establish point-in-time suitability. Existing unknown-token index records remain accepted without new fields.

## Acceptance and remaining work

This increment delivers the offline manifest contract, validator, tests, a four-document public pilot and its missing-data report. It does not complete coverage validation for the three-month window. Remaining work: define the research question/universe, expand date/category coverage, retain authorized historical revisions, extract individual timestamped posts, capture mention-level token identity evidence and review source permissions before sharing full content.

OPERATIONAL_READY=false
DATA_VALIDATED=false
STRATEGY_VALIDATED=false
LIVE_TRADING_READY=false

No Phase 3 work is authorized by this increment.
