# Engine design

`desk.py` is the entire engine: ~2,400 lines of stdlib-only Python
(3.10+), organized as four layers with one-way dependencies.

```
 common   validate_public_https_url / fetch / sanitize_text / md_text /
          md_link / slugify / atomic storage, snapshot index, pruning
   |
 data     make_item / parse_{hn,reddit,gnews,stackexchange} /
          collect_* / run_collection
   |
 analysis _term_stats / extract_topics / sentiment_of / extract_questions /
          flag_claims / momentum / cross_source_narratives /
          performance_by_source / build_insights / analyze_snapshot
   |
 report   render_briefing (10 sections, escaped markdown)
   +
 cli      briefing / collect / analyze / report / history / selfcheck
```

## Data flow

1. `run_collection` builds one request per enabled source (or reads
   fixtures in `--offline` mode), parses through the pure `parse_*`
   functions, dedupes by item id, and writes
   `<data-dir>/<topic-slug>/<stamp>/snapshot.json`.
2. `analyze_snapshot(snapshot, prev_snapshot)` produces
   `analysis.json` - deterministic, no wall-clock sampling (the stamp
   is injected, never `now()`), so identical inputs give byte-identical
   outputs. CI enforces this on the example fixtures.
3. `render_briefing(analysis)` produces `briefing.md`.

`briefing` = 1+2+3 with automatic prev-snapshot discovery (the newest
earlier stamp for the same topic slug; `--compare none` disables).

## Schemas

- `signal-desk/snapshot@1`: `{schema, version, topic, window,
  generated_at, stamp, sources{ok,items,error}, item_count, items[]}`
- `signal-desk/analysis@1`: `{...same header..., sources_ok,
  sources_failed, topics[], momentum{}, questions[], claim_flags[],
  narratives[], performance[], insights[], press_items[],
  community_topics[]}`

## Failure taxonomy

All operational failures are `DeskError` with a safe message; network
failures are `FetchError(reason, retryable)` with reasons:
`scheme, host, port, credentials, invalid, dns, private, redirects,
http, content-type, size, network`. Exit codes: `0` success, `2` all sources failed, `3` runtime error
(clean message on stderr), `64` usage error (argparse), `1` unexpected
crash. Snapshots are re-validated on load (schema, stamp, item shape);
malformed files raise clean errors instead of executing anything.

Per-source failures never abort a run: the snapshot records
`{ok: false, error: "..."}` and the briefing shows the failure in the
header and methodology section.

## Security-critical invariants

(enforced by `selfcheck` and the test suite)

1. `fetch()` only speaks HTTPS to port 443 public hosts (DNS-checked,
   redirects re-validated, IP literals and credentials rejected).
2. Fetched text reaches markdown only through `md_text()` /
   `md_link()`; URLs become links only after re-validation.
3. RSS parsing rejects DTD/ENTITY declarations before any XML parse.
4. Filesystem paths derived from user input pass `slugify()`;
   pruneable directories must match the stamp regex.
5. No credentials exist anywhere in the codebase; no secrets in logs,
   reports, fixtures or errors.
6. Analysis never executes fetched content; injection patterns are
   flagged as data.

## Concurrency note

`make_stamp` has second resolution: two runs in the same second share a
snapshot directory and the second overwrites the first (idempotent by
design; use `--stamp` for fully controlled reproducible runs).

## The offline mode

`--offline DIR` substitutes fixture files (`hackernews.json`,
`reddit.json`, `gnews.xml`, `stackexchange.json`, optional
`prev-snapshot.json`) for the network, exercising the exact same parse
and analysis paths. This is what makes the test suite network-free and
the example briefing reproducible in CI.

## Why single-file?

The skill runs from an agent's skills directory where multi-file
packaging is friction and dependency installation is hostile. One
stdlib-only file is auditable end-to-end (the entire attack surface is
in one place), trivially vendorable, and testable with plain
`unittest`. The cost - a long file - is paid back by zero import graph
and zero supply chain.
