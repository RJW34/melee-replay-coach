# Integration Backlog

## P0: Productize Current Analyzer

- Keep CLI/user-facing copy on `Melee Replay Coach`; use `mrc` in public docs and preserve `mra` as a compatibility alias.
- Keep `mra` as the Python package until imports are deliberately migrated.
- Document the fastest smoke path that does not require private replay files.
- Keep `docs/INTEGRATION_CONTRACT.md` current when the public coach, legacy analyzer, combo-video planner, or private decomp boundary changes.
- Confirm calculator unit tests pass without launching a browser, and mark browser tests as integration-only.
- Keep `.github/workflows/ci.yml` aligned with the no-browser smoke test set.

## P1: Bring In Useful Legacy Material

- Review `RJW34/melee-analysis-tool/analysis_game1_battlefield.md` and `analysis_game2_yoshis.md` for example report fixtures.
- Review legacy `PRD.md` and `TASK.md` for product requirements worth preserving.
- Native calculator source from `RJW34/melee-analysis-tool` has been ported as an experimental, non-default backend:
  - `mra/calculator/native.py`
  - `mra/calculator/simulator/formulas.py`
  - `mra/calculator/simulator/character_data.py`
  - `mra/calculator/simulator/move_data.py`
  - `tests/calculator/test_native.py`
- Backend factory and CLI/config switch now exist for `stub|browser|native` selection.
- Keep native calculator experimental and non-default until known values are validated against iKneeData.
- Do not copy generated `release/` artifacts back into this seed.

## P2: Calculator Bridge Hardening

- Compare standalone `ikneedatacalculator/tests/test_known_values.py` against current `tests/calculator/`.
- Add selector-drift diagnostics for iKneeData page changes.
- Add a cache inspection command for `.mra/calc_cache.db`.

## P3: Public Release

- Run secret scans and tests.
- Create the fresh GitHub repo only after final naming approval.
- Push this seed, not the contaminated predecessor history.

## P4: Experimental Practice Mode

- Review practice-mode modules from `RJW34/melee-analysis-tool` only after the main analyzer/calculator surface is stable.
- Keep Dolphin bridge assumptions documented and disabled by default.
- Add tests for scenario generation/evaluation before exposing a public CLI command.
