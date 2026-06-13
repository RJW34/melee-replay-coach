# Public Release Checklist

Use this checklist before creating or pushing a public `melee-replay-coach` repository.

## Required Before Push

- Confirm GitHub repo name and description.
- Run `py -3 -m compileall -q mra tests`.
- Run no-browser unit tests.
- Run seed-local secret scans.
- Confirm no replay files, private notes, browser caches, `.mra/` databases, packaged release bundles, or generated analysis dumps are present.
- Confirm README, CLI help, and package metadata use the public product name consistently.
- Confirm `mra` remains an intentional compatibility namespace.
- Confirm `.github/workflows/ci.yml` still runs a no-browser compile/test/secret-pattern smoke check.

## Required Before Native Calculator Default

- Confirm `get_calculator()` still returns the stub/default behavior until backend selection is explicit.
- Confirm backend switch coverage for `stub|browser|native` remains in CLI/config tests.
- Validate native constants and known values against iKneeData or another trusted source.
- Add tests for backend factory selection and fallback behavior.
- Keep browser integration marked as integration-only.

## Required Before Practice Mode

- Document Dolphin bridge assumptions.
- Keep practice mode disabled or experimental by default.
- Add tests that do not require a local emulator.

## Owner Gate

- Do not push or change visibility until the owner explicitly approves the fresh repo publication.
