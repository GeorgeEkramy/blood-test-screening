# Contributing

## Workflow
1. Open or pick an issue.
2. Branch from `main`: `feat/…`, `fix/…`, `docs/…`, `chore/…`.
3. Commit using [Conventional Commits](https://www.conventionalcommits.org/): `feat(api): add a FHIR endpoint`.
4. Open a pull request that says `Closes #<issue>` and fill in the template.
5. `main` only accepts pull requests whose checks pass.

## Local setup
```bash
python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[train,dev]"
ruff check . && ruff format --check . && pytest
```

## Standards
- Serving code must not need the training libraries (scikit-learn, matplotlib, pyarrow).
- A label never comes from the test a screen takes as input, and test rounds play no part in any choice.
- A model change states its measured results, how they were measured and where it fails.
- Every bug fix comes with a test that fails without it.
- Never commit datasets, secrets or `.env` files.
