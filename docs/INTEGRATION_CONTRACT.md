# Integration Contract

This document defines how `melee-replay-coach` should absorb useful Melee work without inheriting private runtime assumptions, contaminated history, or generated release artifacts.

## Product Boundary

`melee-replay-coach` is the public, user-facing replay analysis and coaching product. Its durable public surfaces are:

- `mrc analyze` for local replay analysis.
- `mrc calc` for calculator backend status and diagnostics.
- JSON, Markdown, and timestamp exports suitable for downstream tools.
- `combo-highlight-window/v1` JSON sidecars from `mrc analyze --combo-windows-out` for non-live combo-video planning.
- The `mra` Python package namespace and `mra` CLI alias as compatibility surfaces only.

The project must not become a HERMES autostart lane, a Dolphin foreground controller, an OBS controller, or a private Melee decomp worker.

## Allowed Inputs

Future agents may use these inputs after reviewing provenance and tests:

- Current clean `melee-replay-coach` source and docs.
- Reviewed analyzer logic from `RJW34/melee-replay-analyzer`.
- Selected non-generated docs, tests, calculator, scouting, frame utility, or practice-mode design notes from `RJW34/melee-analysis-tool`.
- Known-value tests and attribution notes from `RJW34/ikneedatacalculator`, which remains reference/provenance unless a separate standalone bridge is explicitly approved.
- `MeleeComboVideoMaker` as a downstream consumer of exported reports, queues, timestamps, or sanitized JSON contracts. Its current safe proof path is a non-live `HighlightWindow` JSON fixture consumed by `mcvm plan-fixture`; do not treat that as Dolphin, OBS, ffmpeg, or HERMES runtime approval.

## Disallowed Inputs

Do not copy or merge these into public history:

- `RJW34/melee` decomp/fork history or private decomp attempt artifacts.
- Generated `release/` trees, packaged binaries, installers, caches, logs, screenshots, or local browser discovery dumps from predecessor repos.
- Private `.slp` replays, player identifiers, capture directories, personal training logs, cookies, tokens, credentials, or local machine paths.
- Live Dolphin control, OBS control, ffmpeg publishing, practice-mode foreground automation, or HERMES watcher/closer runtime behavior.

## Integration Shape

The stable contract for sibling projects is file-based until a public API is deliberately versioned:

- Analyzer output: JSON report, Markdown report, timestamp text, and public smoke fixtures.
- Combo-video tooling: consume `combo-highlight-window/v1` sidecars or other analyzer exports in a dry-run plan first; do not import private decomp state. Private MCVM tooling may transform the sidecar into MCVM's `HighlightWindow` fixture shape only after adding private replay paths and runtime leases outside this public seed. The public sidecar must not include private replay files, player identifiers, local paths, or capture artifacts.
- HERMES integration: keep this repo out of persistent rotation. A future private adapter may watch a replay folder, run `mrc analyze`, and publish sanitized proof summaries, but that adapter belongs outside the public seed and remains owner-gated.
- Calculator bridge: `browser` stays the default for enhanced analysis. `native`
  has no-browser broad known-value range coverage, but stays opt-in until exact
  browser/native parity is proven against trusted known values.

## Completion Criteria

Before this seed can be called public-ready:

- Public smoke tests pass without private replay files or a browser.
- Browser-backed calculator tests are isolated as integration tests.
- Native calculator parity is either proven or explicitly documented as
  experimental/non-default with no-browser range tests and remaining exact
  parity gaps.
- Public docs describe the product, setup, CLI, security assumptions, and remaining limitations.
- Current-tree and history scans are clean for the seed history that will be pushed.
- A fresh prepublish transcript is generated after the final owner-approved name and repo destination are chosen.
