# Data sources

Signal Desk only talks to public, read-only, authentication-free
HTTPS endpoints. One GET per source per run. No cookies, no accounts,
no API keys, no user identification, no POSTs.

| Source | Kind | Endpoints | Notes |
|---|---|---|---|
| Hacker News (Algolia) | community links/discussion | `hn.algolia.com/api/v1/search` (front page) or `/search_by_date?query=...&tags=story&numericFilters=created_at_i>...` | generous public API; no key needed at this volume |
| Google News | press | `news.google.com/rss` (top stories) or `/rss/search?q=...&when=1d\|7d` | public RSS; publisher from the `<source>` element or the title suffix |
| Reddit | community discussion | `www.reddit.com/r/<subs>/top.json` or `/search.json?q=...` | public JSON; **often rejects datacenter IPs with 403** - failures are isolated and reported |
| Stack Exchange | Q&A | `api.stackexchange.com/2.3/search/advanced?...` or `/2.3/questions?sort=hot` | programming-centric by default (`--se-site` selects others, e.g. `mechanics`); ~300 requests/day per IP without a key - quota exhaustion degrades gracefully |

## Request budget

- 1 request per enabled source per run, max 4 requests total.
- `--limit` (1-50) sets the request page size per source; Google News
  is additionally truncated client-side to the same bound.
- 15 s timeout, 2 retries with exponential backoff for 429/5xx/network
  errors; 4xx fails fast.
- Polite `User-Agent` identifying the tool and repo.

Run a daily briefing once a day per topic and you issue ~4 GETs/day -
far below any of these endpoints' informal public-use expectations.

## Windows

- `daily`: HN/SE lookback 36 h, Google News `when=1d`, Reddit `t=day`.
  The 36 h window absorbs sparse overnight coverage.
- `weekly`: 8 d / `when=7d` / `t=week`.

## Terms and attribution

- All four endpoints are public read-only interfaces operated by their
  respective platforms; use respects their published terms and rate
  limits at the volumes above. Content remains the property of its
  authors and publishers.
- The engine stores titles, links, scores and timestamps - **no author
  names, no user profiles, no personal data** - for the user's local
  research use only.
- Google News items link back to the original publisher via Google News
  article URLs; the publisher name is preserved when present.
- If you republish a briefing, keep the source links (the appendix
  counts them for you).

## Choosing sources

- Non-technical topics: `--sources gnews,hackernews,reddit`.
- Developer-tool topics: all four (Stack Overflow questions are a great
  pain-signal source).
- Reddit blocked on your network? Drop it with `--sources` - the
  briefing notes the failure and continues.

## Adding a source

See [../CONTRIBUTING.md](../CONTRIBUTING.md): public HTTPS, no auth,
pure-function parser, isolated failure, tests, docs - all in one PR.
