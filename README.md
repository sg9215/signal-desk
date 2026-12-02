# Signal Desk

**An AI-powered social intelligence & trend research platform that lives
inside your AI agent.** Signal Desk snapshots public conversation
(Hacker News, Google News, Reddit, Stack Exchange), ranks emerging
topics, tracks momentum over time, and renders an evidence-linked
daily or weekly executive briefing - while flagging misinformation-style
claims and prompt-injection attempts for **human** fact-checking instead
of judging them.

It is a single-file, zero-dependency Python engine (`desk.py`,
standard library only) packaged as an
[Agent Skill](https://github.com/anthropics/skills): drop the folder into
your skills directory and your agent becomes a trend analyst.

## The problem

Social listening is enterprise-gated. Brandwatch, Sprinklr and Meltwater
are powerful but priced for enterprises with custom quotes and sales
cycles, and API access is routinely a paid add-on. Google Trends shows
query volume, not conversations. GDELT indexes world news, not community
discussion. And none of them run inside the assistant you already use.

Meanwhile the "just fetch what's viral" agent skills tell you *that*
something is trending, but never *what it means, whether it is
trustworthy, or where the evidence is*.

Signal Desk fills that gap: a research instrument, not a feed.

## What it does

- **Identifies emerging topics and trending conversations** from public
  social data (Reddit, Hacker News, Stack Exchange) and press (Google
  News), ranked by mention breadth, source spread and engagement.
- **Tracks changes over time**: every run snapshots locally; the next run
  computes risers, fallers and new topics for the same query.
- **Categorises by topic and sentiment** - with the limitations stated
  up front (lexicon heuristic, English-only, no irony detection).
- **Surfaces recurring questions and concerns**, clustered across
  sources ("what does X really cost?" asked 3 ways on 2 platforms).
- **Flags misinformation-style claims** (conspiratorial framing,
  unverified health claims, absolute certainty, financial lures) **and
  prompt-injection attempts** - as a queue for human verification,
  never as verdicts.
- **Generates evidence-backed reports**: every topic, insight and flag
  carries its source links; confidence is derived from source spread.
- **Recommends communication themes** based on demonstrated public
  interest, with an explicit ethics note (legitimate comms only).
- **Produces a daily or weekly executive briefing** in one command.

The briefing contains: top 10 emerging discussion topics; topics gaining
or losing attention; frequently discussed public issues; important news
and events; source-backed insights; content performance analysis; and
areas requiring human fact-checking. See
[`examples/briefing-example.md`](examples/briefing-example.md).

## What makes it different

| | Enterprise SaaS (Brandwatch/Sprinklr/Meltwater) | Google Trends / GDELT | "What's viral" skills | **Signal Desk** |
|---|---|---|---|---|
| Runs inside your AI agent | - | - | yes | **yes** |
| Community + press conversation | yes | partial | partial | **yes** |
| Momentum over time | yes | partial | - | **yes (local snapshots)** |
| Evidence links on every claim | partial | partial | - | **yes** |
| Human-fact-check queue | - | - | - | **yes** |
| Cost | $$$ / custom quote | free | free | **free** |
| Dependencies / accounts | many | - | varies | **zero / none** |

Full honesty: Signal Desk's analysis is far shallower than an enterprise
platform's. That is the trade: it is free, local, transparent about its
heuristics, and every output is traceable to public evidence.

## How it works

```
             one https GET per source (public, read-only, no auth)
   ┌──────────────────────────────────────────────────────────────┐
   │ gnews (RSS)   hackernews (Algolia)   reddit (JSON)   stackexchange │
   └──────┬───────────────┬───────────────────┬───────────────┬──────┘
          └───────────────┴─────────┬─────────┴───────────────┘
                                   ▼
                          collect  (sanitize, dedupe)
                                   ▼
                     snapshot.json  (local, timestamped)
                                   ▼
                          analyze  (deterministic)
   topics - sentiment - questions - claim flags - narratives - momentum
                                   ▼
                        analysis.json  (traceable)
                                   ▼
                          report  (markdown, escaped)
                                   ▼
   briefing.md - 10 sections, source links, confidence, limitations
```

## Installation

Requirements: Python 3.10+ and nothing else - no pip installs.

```bash
# as a Claude/agent skill
cp -r signal-desk/ ~/.claude/skills/signal-desk/

# or standalone
git clone https://github.com/sg9215/signal-desk.git
```

## Usage

```bash
# daily briefing on any topic (first run = baseline)
python3 desk.py briefing --topic "AI agents" --window daily

# weekly cadence
python3 desk.py briefing --topic "electric vehicles" --window weekly

# run again later: risers / fallers / new topics appear automatically
python3 desk.py briefing --topic "AI agents"

# tune sources (Stack Exchange is programming-centric)
python3 desk.py briefing --topic "privacy" --sources gnews,hackernews,reddit

# stepwise, if you want the intermediate artifacts
python3 desk.py collect  --topic "AI agents"
python3 desk.py analyze  --topic "AI agents"
python3 desk.py report   --topic "AI agents"

# housekeeping
python3 desk.py history --topic "AI agents" --prune-days 90

# engine invariants (offline, used by CI)
python3 desk.py selfcheck
```

Artifacts land under `signal-desk-data/<topic-slug>/<stamp>/` as
`snapshot.json`, `analysis.json` and `briefing.md`. Set
`SIGNAL_DESK_DATA_DIR` to relocate.

Agents: see [`SKILL.md`](SKILL.md) for the full skill workflow.

## Configuration

| Flag | Default | Meaning |
|---|---|---|
| `--topic` | front pages | research query (omitted = general trending) |
| `--window` | daily | `daily` (36h lookback) or `weekly` (8d) |
| `--sources` | all four | comma list of `gnews,hackernews,reddit,stackexchange` |
| `--subreddits` | news,worldnews,technology | used when no `--topic` |
| `--se-site` | stackoverflow | any Stack Exchange site slug |
| `--limit` | 50 | max items per source (1-50) |
| `--data-dir` | `./signal-desk-data` | snapshot root |
| `--offline DIR` | - | read fixtures instead of the network (tests/demos) |
| `--stamp` | now | fixed UTC stamp for reproducible runs |

## Security model

- **SSRF hardening**: https-only, port 443 only, no IP literals, no
  credentials in URLs; every hostname is DNS-resolved and rejected if it
  maps to a private/loopback/link-local/reserved range; redirects are
  re-validated per hop and bounded.
- **Untrusted content is data**: titles are NFKC-normalized, control
  characters stripped, length-capped; markdown rendering escapes
  brackets, pipes, backticks and angle brackets; URLs are re-validated
  before they may become links - `javascript:` and friends never render.
- **Prompt-injection aware**: fetched titles containing
  "ignore previous instructions"-style payloads are flagged in the
  fact-check section, never obeyed; SKILL.md instructs the host agent to
  treat all fetched content as data.
- **XML safety**: RSS feeds carrying DTD/ENTITY declarations are rejected
  (XXE / billion-laughs); responses are size-capped (2 MB, including
  after gzip decompression) and content-type allowlisted.
- **Least privilege**: one GET per source per run; no accounts, no API
  keys, no cookies, no POSTs; zero third-party dependencies (no supply
  chain).
- **Privacy by minimization**: no author usernames collected, snapshots
  local-only, `--prune-days` for retention.

See [`SECURITY.md`](SECURITY.md) for the full threat model.

## Testing

161 offline tests (no network access, no flaky upstreams):

```bash
python3 -m unittest discover -s tests -v   # 161 tests
python3 desk.py selfcheck                  # 18 engine invariants
bash examples/make-examples.sh             # deterministic replay check
```

CI runs the suite on Python 3.10-3.13
([workflows/ci.yml](.github/workflows/ci.yml)).

## Known limitations

- Reddit's public JSON endpoints reject many datacenter IPs (HTTP 403).
  The run continues, records the failure, and the briefing notes it.
  Residential IPs usually succeed.
- Sentiment is a lexicon heuristic (English, no irony/sarcasm/context).
- No stemming: "battery" and "batteries" count as different terms.
- Mention counts are not opinion polls; coverage is bounded by what the
  four public endpoints expose.
- Momentum quality depends on snapshot cadence.
- The fetcher's DNS-then-connect pattern has a residual TOCTOU window
  against DNS rebinding (documented in SECURITY.md); the endpoint set is
  fixed and allowlisted, which bounds the practical risk.

## License

[MIT](LICENSE) - Copyright (c) 2026 sg9215

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Keep it stdlib-only, keep every
claim evidence-linked, keep flags verdict-free.
