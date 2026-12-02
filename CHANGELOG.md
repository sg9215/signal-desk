# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project adheres to [Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-12-02

### Added

- **Collectors** for four public, read-only, no-auth sources: Hacker
  News (Algolia API), Google News RSS, Reddit public JSON, Stack
  Exchange API - one HTTPS GET per source per run, with SSRF-hardened
  fetching (https-only, DNS-checked against private ranges, per-hop
  redirect re-validation, non-ASCII/out-of-range-port URL rejection, 2 MB size caps, 15 s timeouts, bounded
  retries, content-type allowlist, DTD/ENTITY rejection).
- **Local snapshots** (`signal-desk-data/<topic>/<stamp>/snapshot.json`)
  with dedup, per-source error isolation, and `history --prune-days`
  retention control.
- **Analysis engine**: topic ranking (mentions x source spread +
  capped engagement bonus, bigram subsumption, adjacency-true bigrams),
  lexicon sentiment with negation windows, recurring-question
  clustering (Jaccard), misinformation-style and prompt-injection claim
  flags (regex heuristics, verdict-free by design), cross-source
  narrative detection, per-source content performance, deterministic
  evidence-linked insights, and momentum (rising/falling/new) across
  snapshots of the same topic.
- **Executive briefing renderer**: 10-section daily/weekly briefing
  (top 10 topics, momentum, public issues, news & events, source-backed
  insights, content performance, human fact-check queue, communication
  themes, methodology & limitations) with full markdown escaping of
  untrusted text and https-only link rendering.
- **CLI**: `briefing` (one-shot), `collect`/`analyze`/`report`
  (stepwise), `history`, `selfcheck` (exit codes: 0 ok / 2 all sources
  failed / 3 runtime error / 64 usage error) (18 offline invariants), with
  documented exit codes and `--offline` fixture mode for
  reproducible runs.
- **Agent skill packaging**: SKILL.md with trigger-rich description and
  untrusted-content rules; references (methodology, sources, report
  format, engine design); synthetic example fixtures and a
  deterministic committed example briefing.
- **Tests**: 161 offline adversarial tests covering SSRF probes,
  prompt-injection payloads, entity bombs (including UTF-16 encodings),
  gzip bombs, path traversal, hostile markdown/HTML in titles (including
  in suggested-communication-themes), deeply nested JSON, out-of-range
  ports, malformed snapshots, retry bounds, failure isolation,
  determinism and CLI end-to-end behaviour.
- CI workflow (Python 3.10-3.13) with selfcheck, test suite, and
  example-replay drift detection.

### Security

- No credentials, accounts, API keys or telemetry; author usernames are
  never collected; snapshots stay local.
- Residual risks (DNS-rebinding TOCTOU window, heuristic gaming,
  upstream bias) documented in SECURITY.md.

### Known limitations

- Reddit public JSON often rejects datacenter IPs (HTTP 403); the run
  degrades gracefully and records the failure.
- Sentiment is an English lexicon heuristic; no irony, sarcasm or
  context detection; no stemming.
- Public-endpoint coverage is not an opinion poll.
