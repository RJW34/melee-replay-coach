# AGENTS.md

## Project Snapshot

- Repository: `RJW34/melee-replay-coach`
- Purpose: Melee Replay Coach
- Primary stack signal: Python
- Publication gate: `PUBLIC_CANDIDATE`
- Tests detected: yes
- CI detected: yes

## Operating Rules For Agents

- Read `README.md`, this file, and any `docs/` material before changing behavior.
- Keep changes scoped to the requested project behavior; avoid unrelated refactors.
- Do not commit local secrets, `.env` files, credentials, runtime captures, generated artifacts, or personal/client data.
- Prefer adding small verification commands or tests with every behavioral change.
- If a command needs credentials, document the required variable name in `.env.example` and leave the value as a placeholder.
- Before any public release or visibility change, run a secret scan and resolve `SECURITY.md` plus `docs/PUBLICATION_CHECKLIST.md`.
- Use `mrc` in user-facing docs. The `mra` command and package namespace remain compatibility surfaces.
- Read `docs/INTEGRATION_CONTRACT.md` before importing sibling Melee code, fixtures, docs, or runtime assumptions.
- Keep the private decomp/HERMES watcher lane out of this public seed unless the owner explicitly approves a separate integration adapter.


## Completion Notes

A project is not complete until setup, run, verification, security assumptions, and remaining roadmap items are documented for a fresh agent.
