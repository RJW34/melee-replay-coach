# AGENTS.md

## Project Snapshot

- Repository: `RJW34/melee-replay-analyzer`
- Purpose: Melee Replay Analyzer (MRA)
- Primary stack signal: Python
- Publication gate: `PUBLIC_CANDIDATE`
- Tests detected: yes
- CI detected: not detected

## Operating Rules For Agents

- Read `README.md`, this file, and any `docs/` material before changing behavior.
- Keep changes scoped to the requested project behavior; avoid unrelated refactors.
- Do not commit local secrets, `.env` files, credentials, runtime captures, generated artifacts, or personal/client data.
- Prefer adding small verification commands or tests with every behavioral change.
- If a command needs credentials, document the required variable name in `.env.example` and leave the value as a placeholder.
- Before any public release or visibility change, run a secret scan and resolve `SECURITY.md` plus `docs/PUBLICATION_CHECKLIST.md`.


## Completion Notes

A project is not complete until setup, run, verification, security assumptions, and remaining roadmap items are documented for a fresh agent.
