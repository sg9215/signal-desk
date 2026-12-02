# Contributing

Signal Desk is deliberately small: one engine file, standard library
only. Keep it that way.

## Ground rules

1. **Stdlib only.** Python 3.10+ compatible. If a feature needs a
   dependency, the feature is wrong for this project.
2. **Every claim is evidence-linked.** New analysis outputs must carry
   source links and a confidence label, or they do not ship.
3. **Flags are never verdicts.** Anything that smells like
   misinformation detection must land in the human-fact-check queue
   with a labelled reason - never as a truth judgement.
4. **Untrusted content stays data.** Any new code path that renders
   fetched text must go through `md_text()` / `md_link()`; any new
   network path must go through `fetch()`.
5. **Determinism.** Same inputs, byte-identical outputs. No wall-clock
   values inside analysis artifacts (stamps are injected, not sampled).

## Workflow

- Branch from `main`, prefix with `feat/`, `fix/`, `docs/`, `test/`.
- Before opening a PR, all of these must pass:

  ```bash
  python3 -m py_compile desk.py
  python3 -m unittest discover -s tests
  python3 desk.py selfcheck
  bash examples/make-examples.sh && git diff --exit-code -- examples/
  ```

- Add or update tests for every behaviour change; add a regression test
  for every bug fix (name it after the issue).
- Update `CHANGELOG.md` under an "Unreleased" heading.
- Keep commits focused; explain *why* in the body when non-obvious.

## Adding a data source

Read `references/sources.md` first. A new source must: use a public
read-only HTTPS endpoint with no auth; parse through a pure function
with its own adversarial tests; fail isolated (never take down the
run); document rate limits and terms; and land in `SOURCES`,
`references/sources.md` and the README table in the same PR.

## Reporting security issues

See [SECURITY.md](SECURITY.md) - do not open public issues with
exploit payloads.
