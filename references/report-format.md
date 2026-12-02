# Report format

The executive briefing is a single Markdown file, `briefing.md`, stored
next to its `snapshot.json` and `analysis.json` so every claim can be
traced to the raw data that produced it. A generated example lives at
[examples/briefing-example.md](../examples/briefing-example.md).

## Header block

Title (`Daily`/`Weekly`), topic, window, snapshot stamp, generation
time, item count, sources OK/failed, and the engine's honesty line:
deterministic heuristics, every claim linked, flags are prompts for
human review.

## The ten sections

| # | Section | Contents |
|---|---|---|
| 1 | Executive Summary | counts, leading topic, fastest riser, question clusters, flag summary, baseline notice |
| 2 | Top 10 Emerging Discussion Topics | table (topic, mentions, sources, sentiment split, confidence) + evidence links for the top 5 |
| 3 | Momentum - Gaining or Losing Attention | risers/fallers tables (change %, prev -> cur, sources) + new-this-window list; baseline note on first run |
| 4 | Frequently Discussed Public Issues | community-source topics (Reddit/HN/SE) with one evidence item each |
| 5 | Important News and Events | press items (Google News), newest first, dated and linked |
| 6 | Source-Backed Insights | deterministic insight sentences, each with links and a confidence label |
| 7 | Content Performance Analysis | per-source stats table (items, median/total engagement, median age), top item per source, cross-source narratives |
| 8 | Areas Requiring Human Fact-Checking | the verdict-free disclaimer, then heuristic claim flags with labelled reasons, then recurring questions |
| 9 | Suggested Communication Themes | themes derived from risers/open questions/negative-sentiment watch areas + the ethics note |
| 10 | Methodology, Sources and Limitations | the formulas, the heuristics, and everything the engine cannot know |

An appendix counts the distinct source links embedded in the body.

## Empty sections

A section with no qualifying data is never silently omitted; it shows:
"No data met the criteria for this section in this window." with
remedies (widen topic, add sources, wait for next snapshot).

## Presentation rules for agents

When an agent presents the briefing, SKILL.md requires:

- keep the source links (they are the product);
- keep the confidence labels and heuristic disclaimers;
- never upgrade a heuristic into a fact;
- never state that a flagged item is false - flags are research leads;
- section 10's limitations travel with any excerpt worth keeping.

## Machine-readable form

`analysis.json` (same directory) carries every section as structured
data with the same schema version (`signal-desk/analysis@1`) for
downstream tooling.
