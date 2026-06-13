# Public Extraction Provenance

This seed was generated locally from the cleaned audit checkout of `RJW34/melee-replay-analyzer`.

## Included Sources

- Core analyzer package: `mra/` from `RJW34/melee-replay-analyzer`
- Knowledge base: `knowledge/` from `RJW34/melee-replay-analyzer`
- Tests: `tests/` from `RJW34/melee-replay-analyzer`
- iKneeData calculator integration: already present under `mra/calculator/`
- Experimental native calculator backend: selected source and tests from `RJW34/melee-analysis-tool`, kept non-default until parity is validated.

## Reference Sources Not Copied Wholesale

- `RJW34/melee-analysis-tool`: treated as a predecessor. Generated release artifacts were removed in the cleanup branch. Mine it only for unique docs, example reports, fixtures, or PRD details after review.
- `RJW34/ikneedatacalculator`: treated as the original standalone calculator bridge. Its core concepts are already represented in `mra/calculator/`; use it as a reference for tests and selector drift.

## Public Safety Rules

- Do not add replay files, private coaching notes, generated browser caches, local `.mra/` cache DBs, or packaged release bundles.
- Browser calculator integration depends on iKneeData page automation; keep that integration optional, cached, and clearly documented.
- Keep this seed independent from the `RJW34/melee` upstream fork.
