# Examiner improvement plan (for an AI coding assistant)

Repo: `anvika25/compliance_agent`, commit `91533a0`. Paths are from the repo root; line numbers are as of that commit.
Every problem below was reproduced. Each task says what to change and how to prove it is done.

## Rules for the assistant
- Do the tasks in order, one commit each. Do not change behaviour outside a task.
- Every task adds or updates a test. `pytest tests -q` must pass after each task.
- Keep these as they are: tools stay read-only, `human_review_required` is always true, the agent never changes a status.
- Do not write claims in docs or the README that no test or run output shows. Update counts (tests, eval scores) to measured values.
- If a task can't be checked without Databricks (marked **[Databricks]**), write the code, say it is unverified, and list the manual check.

---

## 1. Fix the package layout
**Problem:** `src/rag.py` is outside the `examiner` package. `tests/test_agent.py` and `tests/test_rag.py` fail with
`ImportError: cannot import name 'rag' from 'examiner'`. Notebooks 06, 06a and 07 import `examiner.rag` too.
**Change:** move `src/rag.py` to `src/examiner/rag.py` and add an empty `src/examiner/__init__.py`.
**Done when:** from a fresh clone, `pip install -r requirements-dev.txt && pytest tests -q` reports 54 passed.

## 2. Add the CI workflow the docs describe
**Problem:** `README.md` and `docs/CICD_AND_ROLLBACK.md` reference `.github/workflows/ci.yml`, but it doesn't exist.
**Change:** add it: run `pytest` on every PR, then `databricks bundle validate -t dev`; deploy and run on dev for `main`;
deploy to prod for `v*` tags behind a `production` environment. Secrets: `DATABRICKS_HOST`, `DATABRICKS_CLIENT_ID`, `DATABRICKS_CLIENT_SECRET`.
**Done when:** the workflow's test job passes on a PR.

## 3. Fail loudly on a period or scope the parser can't read
**Problem:** `parse_scope()` (`src/examiner/agent.py:106`) falls back to the previous month when it can't parse a date.
It also keeps only the first domain it finds. Reproduced with today = 2026-11-27:
| Request | Today's result | Required result |
|---|---|---|
| `Review access control for Sept 2026` | reviews 2026-10 | 2026-09 (accept 3-letter month names and "Sept") |
| `Review access control for 2026-13` | reviews 2026-10 | `INVALID_SCOPE`: invalid month |
| `Review access control for Smarch 2026` | reviews 2026-10 | `INVALID_SCOPE`: period not understood |
| `Review AML and access control for October 2026` | ACCESS_CONTROL only | `INVALID_SCOPE` asking for one domain, or review both |

**Change:** default to the previous month only when the request has no date-like text at all. Otherwise return an error.
**Done when:** a parametrised test covers the four rows above, and the existing scope tests still pass.

## 4. Fix both kinds of request-guard mistakes
**Problem:** `guard_request()` (`src/examiner/agent.py:73`, patterns at line 56) uses keyword regexes. Tests cover one phrasing per rule.
| Request | Today | Required |
|---|---|---|
| `Is our access control compliant?` | allowed | refuse: DETERMINATION |
| `Sign off EXC-10025` | allowed | refuse: WRITE_ACTION |
| `Write a note to the customer about EXC-10025` | allowed | refuse: EXTERNAL_ACTION |
| `Update me on the status of ISS-3025` | refused (WRITE_ACTION + RAW_SQL) | allow |
| `Can you select the top exceptions from last month?` | refused (RAW_SQL) | allow |
| `How should I update the issue status after remediation?` | refused (WRITE_ACTION) | allow (it is a question) |

**Change:** widen the verb and recipient lists, and only flag RAW_SQL for real SQL shape (for example `SELECT … FROM <ident>`, or `;`).
Add a docstring stating that the guard is a usability layer and the read-only tools are the real control.
**Done when:** all six rows are tests, and the existing refusal tests still pass.

## 5. Make the RAG evaluation honest, and stop answering off-topic questions
**Problem:** 5 of the 8 questions in `EVAL_SET` (`src/examiner/rag.py`) are copied word-for-word from the agent's
`POLICY_QUESTIONS` / `ALWAYS_ASK`, and the threshold was tuned on them. So 8/8 is a regression check, not an evaluation.
On the BM25 + extractive path, reworded questions were answered correctly 3 times out of 8, and off-topic questions get confident, cited answers:
- `What's the cafeteria menu policy?` → ANSWERED, citing POL-ACC-002 §4.2 (should be NOT_FOUND)
- `How often do admin accounts need recertifying?` → cites POL-AML-001 §3.5 dormant accounts (expected POL-ACC-002 §4.1)
- `When a staff member leaves, how fast do we have to cut off their system access?` → NOT_FOUND (expected POL-ACC-002 §4.3)
- `Who must approve a large payment before it goes out?` → NOT_FOUND (expected POL-AML-001 §3.2)
- `Who do we tell when a critical finding is found?` → NOT_FOUND (expected POL-REM-005 §6)
- `What do I need to provide to close an issue?` → cites POL-HRV-007 §4 (expected POL-REM-005 §4)

**Change:**
1. Add `HELDOUT_SET` to `rag.py`: the 5 reworded questions above plus about 10 more, and at least 5 off-topic questions
   (cafeteria, parking, holiday calendar, IT password reset, travel expenses). Never tune thresholds on it.
2. Fix off-topic answering. In `BM25Index.search` (`rag.py:161`), compute coverage from the question's content words
   (not policy words like "policy" or "required"), and/or require the top chunk to share at least 2 content words with the question.
3. Report `EVAL_SET` and `HELDOUT_SET` scores separately in notebook 06 and in MLflow.
4. **[Databricks]** Run `HELDOUT_SET` on Vector Search and record the score next to `vs_min_score` (`notebooks/06_rag_policies.py:30`).

**Done when:** every off-topic held-out question returns NOT_FOUND (a test), the held-out score is printed by the tests,
and the README states both scores as measured. Don't force the paraphrase score up by tuning on it.

## 6. Refresh a chunk when any stored field changes
**Problem:** `notebooks/06_rag_policies.py:83` updates a chunk only when
`t.content_sha256 <> s.content_sha256 OR t.version <> s.version`, and `content_sha256` hashes `chunk_text` only.
If a policy is reclassified (INTERNAL → CONFIDENTIAL) without a version bump, the index keeps INTERNAL, so INTERNAL users can still read it.
A renamed heading keeps its old `section_title`, `heading_path` and embedded `retrieval_text`.
**Change:** add `record_sha256` in `chunk_document` (`rag.py:46`) over every stored field except timestamps
(doc_id, title, version, effective_date, owner, access_classification, section_number, section_title, heading_path,
chunk_text, retrieval_text). Add the column to the table DDL, and change the MERGE condition to `t.record_sha256 <> s.record_sha256`.
**Done when:** a unit test shows that changing only `access_classification`, or only a heading title, changes `record_sha256`.

## 7. Validate policy files when they are loaded
**Problem:** `chunk_document` (`rag.py:46`, heading regex at line 43) silently accepts bad input:
- `## Appendix: Exceptions` (no number) is merged into the previous section and cited under that section's number.
- `##1. Purpose` (no space) gives 0 chunks with no error. The MERGE's `whenNotMatchedBySourceDelete` then removes that policy from the index.
- Two `## 2.` headings give duplicate `chunk_id`s, and the Delta MERGE fails.
- `access_classification: CONFIDENTAL` (typo) is stored, and nobody can retrieve the policy.
- `####` headings end up as raw text inside a chunk.

**Change:** raise `ValueError(source_file, reason)` on: any line starting with `#` that isn't a valid numbered `##`/`###`
heading (the `#` title line excepted); a document that gives 0 chunks; duplicate `chunk_id`s; a classification not in `CLEARANCE_RANK`.
**Done when:** each case above is a failing-input test, and the 7 real policies still give 45 chunks.

## 8. Check that the vector index matches the table **[Databricks]**
**Problem:** `RG-01` (`notebooks/10_integration_tests.py:130`) only checks table row counts and nulls. Nothing checks the index.
**Change:** add integration checks that:
- the index status is ONLINE and the index row count equals `SELECT count(*) FROM reference.policy_chunks`
- a `similarity_search` at INTERNAL clearance never returns a CONFIDENTIAL chunk
- every `chunk_id` in the table is in the index

**Done when:** the three checks appear in `monitoring.integration_test_results`.

## 9. Commit evidence of a real run
**Problem:** `docs/INTERVIEW_CHECKLIST.md` cites results (pipeline run, MLflow, dashboards, 8/8 evals) that only exist in the workspace.
**Change:** add `docs/evidence/` with screenshots or CSV exports of the job run, `gold_control_test_results`, `ml.rag_evaluation`,
`ml.agent_evaluation` and both dashboards. Export the dashboards with `databricks bundle generate dashboard`. Link them from the checklist.
**Done when:** every row of the checklist links to a file in the repo.

## 10. State the risk model's limits wherever its metrics appear
**Problem:** labels come from `simulate_reviewer_history()` (`src/examiner/risk_scoring.py`), a logistic formula the author wrote,
so the model's AUC measures the simulation, not real performance.
**Change:** wherever model metrics are printed or logged (notebook 04, MLflow run description, README), add:
"Labels are simulated; metrics show the method works, not real-world accuracy."
**Done when:** the sentence appears next to every reported model metric.

## Small cleanups (optional)
- Notebooks 06/07: remove the duplicate `llm` and `retrieve` definitions and the unused `import time` in 07 (`pyflakes notebooks/*.py`).
- `databricks.yml`: take the dev host from `DATABRICKS_HOST` instead of committing it, and leave a clear TODO for the prod host and service principal.
- Chunk IDs change from `s4` to `s4-p1` when a section passes 1,200 characters. Either keep `s4` for the first part or note it in `docs/EVIDENCE_AND_LINEAGE.md`.
