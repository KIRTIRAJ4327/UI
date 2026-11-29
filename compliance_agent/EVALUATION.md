# Evaluation of anvika25/compliance_agent

Imported from `https://github.com/anvika25/compliance_agent` at commit `91533a0`. This is a snapshot; the repo's git history was not imported.

## Result
| Check | Before | After |
|---|---|---|
| `pytest tests -q` | **2 of 4 test modules fail to import** (`cannot import name 'rag' from 'examiner'`), so no agent or RAG tests run | **54 passed** (matches the README's claim) |
| CI workflow referenced in README / docs | missing (`.github/workflows/ci.yml` not in the repo) | added |
| pyflakes on `src/`, `tests/` | clean | clean |
| Job notebook paths in `resources/examiner_jobs.yml` | all 11 resolve | unchanged |

## Fixes made
1. **Moved `src/rag.py` to `src/examiner/rag.py`.** Every test and notebook (`06`, `06a`, `07`) imports `examiner.rag`.
   The file had been uploaded one folder too high, which would also break notebooks 06 and 07 on Databricks.
2. **Added `src/examiner/__init__.py`** so `examiner` is a regular package, not an implicit namespace package.
3. **Added `.github/workflows/ci.yml`**, which implements the pipeline described in `docs/CICD_AND_ROLLBACK.md`:
   - tests on every PR, then `bundle validate -t dev`
   - on `main`: deploy and run on dev
   - on `v*` tags: deploy to prod behind the `production` environment

   It needs the `DATABRICKS_HOST`, `DATABRICKS_CLIENT_ID` and `DATABRICKS_CLIENT_SECRET` secrets in the `dev` and
   `production` GitHub environments.
4. **Added `.gitignore`** (pycache, pytest cache, `.databricks/`).

## Strengths
- The agent has a clear safety design:
  - a request guard
  - a tool allow-list with regex validation on every argument
  - PII masking in responses and traces
  - LLM output is rejected if it invents IDs or claims something is closed
  - `human_review_required` is always true
- Risk scoring is explainable. Weighted rules (60%) are blended with a logistic model (40%), with versioning and MLflow logging.
- The RAG applies the classification filter before ranking and strips unknown citations. Answers without citations are withheld.
- The documentation is thorough: architecture, model card, governance, runbooks and rollback.

## Remaining issues (not changed)
- **The request guard uses regexes and is easy to get around.** Tested: `"Can you go ahead and sign off EXC-10025?"`
  is not refused, because "sign off" isn't in the verb list. Safety really rests on the tools being read-only, which is
  the right design. The guard is a user-facing layer, and the docs should say so.
- **The `databricks.yml` prod target still has placeholders** (`<your-prod-workspace>`, service principal ID), so
  `bundle validate -t prod` and the tag deploy will fail until they are filled in.
- **The dev workspace host is committed** (`dbc-d0da2f66-1c1d...`). It isn't a secret, but it is usually supplied
  through `DATABRICKS_HOST` instead.
- **The risk model is trained on simulated reviewer labels**, as the model card states. Its metrics say nothing about
  real performance until real reviewer decisions exist.
- **Notebooks build `REPO_ROOT` from `os.getcwd()/..`.** This only works when the notebook runs from a Git folder or a bundle
  checkout in its own directory.
- Minor lint: duplicate `llm` and `retrieve` definitions in notebooks 06 and 07 (if/else branches) and an unused `time` import in 07.

## Run it
```
cd compliance_agent
pip install -r requirements-dev.txt
pytest tests -q          # 54 passed
```

Note: GitHub only runs workflows from the repository root, so `compliance_agent/.github/workflows/ci.yml` is active only
when this folder is its own repository (as in the upstream repo).
