# Integration Backlog

## P0: Productize Current Analyzer

- Rename CLI/user-facing copy from MRA to Melee Replay Coach where appropriate.
- Keep `mra` as the Python package until imports are deliberately migrated.
- Document the fastest smoke path that does not require private replay files.
- Confirm calculator unit tests pass without launching a browser, and mark browser tests as integration-only.

## P1: Bring In Useful Legacy Material

- Review `RJW34/melee-analysis-tool/analysis_game1_battlefield.md` and `analysis_game2_yoshis.md` for example report fixtures.
- Review legacy `PRD.md` and `TASK.md` for product requirements worth preserving.
- Do not copy generated `release/` artifacts back into this seed.

## P2: Calculator Bridge Hardening

- Compare standalone `ikneedatacalculator/tests/test_known_values.py` against current `tests/calculator/`.
- Add selector-drift diagnostics for iKneeData page changes.
- Add a cache inspection command for `.mra/calc_cache.db`.

## P3: Public Release

- Run secret scans and tests.
- Create the fresh GitHub repo only after final naming approval.
- Push this seed, not the contaminated predecessor history.
