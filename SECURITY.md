# Security Policy

## Supported versions

| Version | Supported |
|---------|-----------|
| 1.0.x   | yes       |

## Reporting a vulnerability

Open a private security advisory (GitHub: Security tab -> Report a
vulnerability). If that is unavailable, open an issue titled "Security"
with reproduction steps but no exploit payloads against systems you do
not own. Reports are answered within 7 days.

## Threat model

Signal Desk is a local engine driven by an AI agent on the user's
behalf. It talks to four fixed, public, read-only HTTPS endpoints and
writes reports under a local data directory. The untrusted inputs are:

1. **Network content** - every byte returned by the upstream APIs:
   adversarial titles, crafted JSON/XML, oversized or maliciously
   encoded payloads, prompt-injection text aimed at the host agent.
2. **Item URLs** - link fields inside fetched payloads (never fetched by
   the engine, but rendered into reports a human will click).
3. **CLI arguments and the data directory** - including older snapshot
   files that may have been tampered with on disk.
4. **The host agent's own behaviour** - an agent that hand-builds
   markdown from raw JSON instead of using the renderer.

## Mitigations

| Threat | Mitigation |
|---|---|
| SSRF / internal network probing | https-only, port 443 only, no IP literals, no userinfo; DNS resolution required to be public (private/loopback/link-local/reserved/multicast all rejected); redirect targets re-validated per hop, max 3 hops |
| Prompt injection via fetched titles | content is treated as data throughout; titles are sanitized, then markdown-escaped on render; injection patterns are *flagged* as findings; SKILL.md forbids the agent from obeying content-borne instructions |
| Markdown / link injection in reports | `md_text()` escapes brackets, pipes, backticks, backslashes and angle brackets; `md_link()` renders a link only after re-validating the URL (scheme https, no credentials, no IP/localhost, no whitespace); parentheses percent-encoded |
| XXE / entity-expansion bombs | RSS payloads containing `<!DOCTYPE` or `<!ENTITY` are rejected before parsing |
| Oversized responses | hard 2 MB cap on the raw body and again after gzip decompression; gzip is stream-read in bounded chunks |
| Slowloris / hangs | 15 s timeout per request; 2 bounded retries with exponential backoff; no unbounded loops |
| Unexpected content types | strict content-type allowlist (JSON/XML/RSS/Atom/plain text) |
| Non-ASCII / out-of-range-port URLs | rejected before any request is built (also covers redirect targets), preventing http.client crashes |
| Deeply nested or hostile JSON | `RecursionError` and decode failures are converted to isolated per-source `DeskError`s |
| Tampered local snapshots | re-validated on load (schema, stamp, item shape); malformed files raise clean errors (exit 3) instead of executing anything |
| Path traversal via topic names | every filesystem path passes through `slugify()` (ascii, `[a-z0-9-]`, no dots or slashes); snapshot dirs must match `^\d{8}T\d{6}Z$` before pruning may touch them |
| Credential leakage | no credentials exist to leak: no API keys, no accounts, no env secrets are read; URLs with embedded userinfo are rejected |
| Exfiltration | the engine only issues GETs to the four hardcoded endpoints; item URLs are never fetched; no telemetry, no outbound POST |
| Tampered local snapshots | snapshots are re-validated on load (schema, stamp, item shape); malformed files raise clean errors instead of executing anything |

## Non-goals / residual risks

- **DNS rebinding (TOCTOU)**: the hostname is validated, then connected
  to. A attacker-controlled authoritative DNS could answer the
  validation query with a public IP and the connection query with a
  private one. Because the engine only ever connects to four
  hard-coded, reputable hostnames, exploitation requires compromising
  those domains or their DNS - at which point the source data itself
  would already be untrustworthy. Fixing this properly would require
  pinning resolved IPs per connection (e.g. via a custom transport);
  documented rather than implemented.
- **Proxy environments**: urllib honors standard `https_proxy`
  environment variables, as any HTTPS client would; request URLs are
  visible to any proxy the host has configured.
- **Redirect-path DNS lookups** during per-hop re-validation have no
  independent timeout (bounded in practice by the socket defaults).
- **Sentiment and claim heuristics can be gamed** by adversarial
  wording. The heuristics are explicitly labelled as heuristics
  everywhere they appear, and flags require human verification, so a
  gamed flag fails safe (extra human attention), not unsafe.
- **Upstream availability and bias**: public endpoints rate-limit
  (notably Reddit against datacenter IPs) and are not a random sample
  of humanity. The briefing states this in every copy.

## Verification

- `python3 desk.py selfcheck` - 18 offline engine invariants
- `python3 -m unittest discover -s tests` - 161 adversarial tests
  (SSRF probes, injection payloads (including in suggested-themes
  rendering), entity bombs incl. UTF-16, gzip bombs, traversal
  attempts, hostile titles, malformed payloads and snapshots, deep
  nesting, failure isolation)
- CI replays both on every push and PR for Python 3.10-3.13.
