# Security Policy

Do not commit credentials, local `.env` files, API keys, private keys, session cookies, tokens, generated runtime state, or personal/client data.

If a secret is committed:

1. Revoke or rotate it at the provider first.
2. Remove it from the current tree.
3. If the repository may become public, rewrite history or publish from a fresh cleaned repository.
4. Re-run `gitleaks detect --source . --redact=100 --no-banner` before changing visibility.

Use `.env.example` for required environment configuration names when the project introduces environment variables; keep values as placeholders only.
