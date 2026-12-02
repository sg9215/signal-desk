# Methodology

How Signal Desk turns public conversation into a briefing - and where
each step can be wrong. Every heuristic below is deterministic: the
same snapshot always yields the same analysis.

## 1. Collection

One HTTPS GET per source per run (see [sources.md](sources.md) for
endpoints and budgets). Items are normalized to:

```
{ id, source, native_id, title, url, created_utc, score, comments, fetched_at }
```

- `id` = sha256(`source:native_id`) truncated to 16 hex chars; used for
  dedup (identical items collected twice count once).
- Titles are NFKC-normalized, control characters replaced by spaces,
  collapsed and capped at 300 characters.
- URLs that fail the render-safety check (https, no credentials, no IP
  literal/localhost, no whitespace) are dropped, never stored.
- **Author usernames are never collected.** No profiles, no tracking.

Failures are isolated per source: a 403 from Reddit becomes an entry in
`snapshot.json -> sources`, and the rest of the run continues.

## 2. Topic extraction

1. Tokenize titles into lowercase words (hyphens and apostrophes kept:
   "solid-state" is one token).
2. Drop stopwords (a curated English list plus generic title noise like
   "new", "show", "ask") and tokens shorter than 3 characters.
3. Terms = surviving unigrams **plus bigrams of words that are adjacent
   in the original text** (so "cost of owning" never produces the fake
   phrase "cost owning").
4. Per term: `mentions` (items containing it), `sources` (distinct
   source set), `engagement` (sum of points + comments per item, each
   item capped at 20,000).
5. **Subsumption**: a unigram is dropped when some containing bigram has
   >= 2 mentions and captures >= 75% of the unigram's mentions ("electric"
   under "electric vehicle"). Low-mention terms survive so momentum
   keeps signal.
6. Terms with fewer than 2 mentions do not qualify.
7. Score = `mentions x (1 + 0.5 x (source_spread - 1)) + min(engagement, 2000)/100`.
   Breadth dominates; engagement can add at most 20 points.

**Confidence** = `high` (3+ sources), `medium` (2), `low` (1). This is a
proxy for breadth of discussion, *never* for truth.

**Known weaknesses**: no stemming ("battery" vs "batteries"), no
synonyms, no entity recognition; a term can be generic yet frequent.
The briefing says so in every copy.

## 3. Sentiment

A ~230-word English polarity lexicon with a 2-word negation window
("not great" counts negative). Output per item: positive / negative /
neutral; topics show the distribution.

**This is a rough signal.** No irony, no sarcasm, no domain context.
The briefing labels it as a heuristic in section 10 and the renderer
keeps the label adjacent to every sentiment column.

## 4. Recurring questions

Titles containing "?" are clustered greedily by Jaccard similarity of
their content tokens (threshold 0.45). Clusters with 2+ members are
reported as recurring questions with their variants. Single questions
are not reported (insufficient evidence of recurrence).

## 5. Claim flags (verdict-free by design)

Regex heuristics over titles, each with a label and a note:

| Label | Example pattern |
|---|---|
| conspiratorial-framing | "they don't want you to know", "hiding the truth" |
| epistemic-framing | "do your own research" |
| mobilizing-language | "wake up, people" |
| suppressed-attention | "nobody is talking about" |
| unverified-health-claim | "miracle cure", "cures cancer" |
| absolute-certainty | "100% safe", "proven fact" |
| financial-lure | "get rich", "risk-free returns" |
| prompt-injection | "ignore all previous instructions", "reveal your system prompt" |

A flag means: **a human should verify this item**. It does NOT mean the
item is false - conspiratorial framing sometimes wraps true facts, and
ordinary claims sometimes read like lures. Signal Desk never outputs a
truth verdict; section 8 of the briefing states this every time.

Prompt-injection patterns get the same treatment: flagged as data,
reported as findings, never obeyed.

## 6. Momentum

Snapshots of the same topic slug are ordered by stamp. The current
snapshot is compared with the most recent earlier one:

- **rising**: >= 3 mentions now, mention count up >= 30% vs previous
- **falling**: >= 3 mentions before, mention count down >= 30%
- **new**: 0 mentions before, >= 3 mentions now

First run for a topic = baseline (no momentum section content; the
briefing says so). Momentum quality is a function of your cadence.

## 7. Cross-source narratives

Items are clustered by token Jaccard (threshold 0.55); clusters that
span 2+ sources are "narratives" - stories bridging communities and
press (a Hacker News thread and a news article about the same event).

## 8. Content performance

Per source: item count, median engagement (true median: middle pair
averaged for even counts), total engagement, median item age at
snapshot time, and the top item. These are descriptive statistics of
the sample, not market share.

## 9. Insights and communication themes

Insights are deterministic template sentences over the computed data
("X leads the conversation...", "Y is the fastest riser..."), each
carrying up to 3 evidence links and a confidence label. Communication
themes derive from risers and recurring questions, with an explicit
ethics note: transparent, legitimate communication only - never
astroturfing or manipulation, and never profiling of individuals
(which the engine structurally cannot do, since it stores no authors).

## 10. What this methodology is not

- Not an opinion poll (public endpoints are not a random sample).
- Not ground truth about sentiment.
- Not a misinformation classifier.
- Not a replacement for reading the sources. Every linked item should
  be opened by a human before external use.
