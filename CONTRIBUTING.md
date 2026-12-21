# Contributing

Use a [GitHub issue](https://github.com/BuiltBySaurabh/Support-Ticketing-Platform/issues) to report a bug or describe a feature. For a bug, include the role you were using, the steps to reproduce it with synthetic data, and the expected and actual results. Follow the [Code of Conduct](CODE_OF_CONDUCT.md) when participating.

## Set up a local copy

Follow the [Windows setup in the README](README.md#windows-setup). Use Python 3.12, PostgreSQL with pgvector, and a local `.env` for the database password. The [architecture notes](docs/architecture.md) explain the portal, role checks, SLA scanner, and local draft flow.

If you are working from a fork, sync it with the upstream `main` first. From your checkout, create a branch for the change.

```powershell
git switch main
git pull --ff-only origin main
git switch -c feat/short-description
```

## Check and submit a change

Run these checks in the activated virtual environment.

```powershell
python manage.py check
python manage.py test --keepdb
git diff --check
```

For a portal change, verify the affected workflow in the browser with the relevant role. When a change touches permissions or organization filtering, also check an account from another organization. The unit tests mock Ollama. Use the README's local AI walkthrough for changes that need a real draft.

Open a pull request into `main`. Describe what changed, how you tested it, and any migration or setup step reviewers should know about. Use synthetic tickets and redact credentials and invitation links from examples.

Use the [security policy](SECURITY.md) for vulnerability reports.
