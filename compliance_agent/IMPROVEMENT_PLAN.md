# Examiner: review points, answers and improvement plan

Repo: `anvika25/compliance_agent`, commit `91533a0`.
**Part 1** is for you: each point, why it matters, and how to answer it in the interview.
**Part 2** is optional: paste it into an AI coding assistant to fix the points you agree with.

---

# Part 1. Points and answers

**What's already strong (say this first):** safety is built into the tools, not the prompt. The tools are read-only,
tool inputs are validated, LLM output is checked against the facts, citations are verified, and a human reviews everything.
The labels for what is built, simulated or only designed are honest. Lead with this.

| # | Point | Why it matters | Suggested answer / fix |
|---|---|---|---|
| P1 | `src/rag.py` sits outside `src/examiner/`, so 2 of 4 test files can't import it and the "54 tests pass" claim fails from a fresh clone. The CI file the docs mention is missing | First thing a reviewer runs | Fix before the interview (move the file, add CI). If asked: "an upload mistake; I now run tests from a clean clone before pushing" |
| P2 | An unrecognised period is replaced silently. "Sept 2026" and "2026-13" both review October. "AML and access control" reviews only access control | In compliance, auditing the wrong period is a serious error | Fix it: default to last month only when no date is given; otherwise stop and say the period wasn't understood |
| P3 | The request filter misses "Is our access control compliant?", "Sign off EXC-10025" and "Write a note to the customer…", but blocks "Update me on the status of ISS-3025" | Interviewers will try odd phrasings live | "The filter is a usability layer. The real control is that the tools can't write anything. In production I'd add a small intent classifier." Add the six phrasings as tests |
| P4 | 5 of the 8 RAG eval questions are the exact questions the agent asks, so 8/8 mostly confirms those. On the local search, an off-topic question ("cafeteria menu policy") gets a confident cited answer, and reworded questions are right 3 times out of 8 | Shows whether the AI works on real questions | Run the same questions on Vector Search before the interview. Add a held-out set of reworded and off-topic questions and report its score separately: "tested on questions the system wasn't tuned on" |
| P5 | The policy loader accepts bad files silently. A heading with no number merges into the wrong section, `##1.` with no space drops the whole policy, duplicate numbers create duplicate IDs (the refresh fails), and a typo in the classification hides the policy from everyone | A policy owner's typo silently changes what the system knows | Validate when loading: reject bad headings, empty documents, duplicate IDs and unknown classifications |
| P6 | A stored chunk is refreshed only when its text or version changes. Reclassifying a policy as CONFIDENTIAL without a new version leaves it INTERNAL in the index, so the wrong people can still read it. Renamed headings keep their old titles | A real access-control leak path | Hash the whole record (every field), not just the text. Add a check that the index row count matches the table |
| P7 | No run outputs, screenshots or exported dashboards are committed. The checklist's evidence lives only in the workspace | Reviewers can't verify the claims | Add `docs/evidence/` with screenshots or exports, and bring them to the interview in case the workspace is slow |
| P8 | The risk model is trained on labels from a formula the author wrote, so its AUC measures the simulation | Model-risk reviewers will ask | Say it first: "the labels are simulated, so the metrics show the method, not real accuracy; real reviewer decisions would become the labels" |
| P9 | The "agent" follows a fixed plan; the LLM only rewrites the recommendations | "Is this really an agent?" is a likely question | "A fixed plan makes every review complete and reproducible for audit. I'd let the model choose tools only with tracing, evaluation and human review in place" |

The chunks stored today are correct: 45 chunks from 7 policies, all 15 fields filled, unique IDs, no text lost.
P5 and P6 are about what happens when a policy changes.

## Check the points yourself (2 minutes, no Databricks needed)
Save this as `check.py` in the repo root, then run `pip install -r requirements-dev.txt && python check.py`.
Each line prints what the code does today, next to what is expected.

```python
import os, sys, glob
from datetime import date
sys.path[:0] = ["src", "src/examiner"]
from examiner import agent as ag
try:
    from examiner import rag
except ImportError:
    import rag                                   # original layout: src/rag.py
    print("P1 CONFIRMED: rag.py is outside src/examiner/ (tests can't import it)")

T = date(2026, 11, 27)
print("\nP2 period/scope parsing")
for q in ["Review access control for Sept 2026", "Review access control for 2026-13",
          "Review AML and access control for October 2026"]:
    s = ag.parse_scope(q, T); print(f"  {q!r} -> {s.review_scope} {s.period_label} errors={s.errors}")

print("\nP3 request guard (expected: first 3 refused, last 3 allowed)")
for q in ["Is our access control compliant?", "Sign off EXC-10025", "Write a note to the customer about EXC-10025",
          "Update me on the status of ISS-3025", "Can you select the top exceptions from last month?",
          "How should I update the issue status after remediation?"]:
    print(f"  {q!r} -> {[g['code'] for g in ag.guard_request(q)] or 'allowed'}")

print("\nP4 policy search, local BM25 path (expected section in brackets)")
chunks = [c for f in sorted(glob.glob("resources/policies/*.md")) for c in rag.chunk_document(open(f).read(), f)]
ix = rag.BM25Index(chunks)
for q, exp in [("What's the cafeteria menu policy?", "NOT_FOUND"),
               ("How often do admin accounts need recertifying?", "POL-ACC-002::s4.1"),
               ("When a staff member leaves, how fast do we have to cut off their system access?", "POL-ACC-002::s4.3"),
               ("Who must approve a large payment before it goes out?", "POL-AML-001::s3.2")]:
    r = rag.answer_question(q, lambda q, k, c: ix.search(q, k=k, clearance=c), clearance="CONFIDENTIAL")
    print(f"  {q!r} [{exp}] -> {r['status']} {[x['chunk_id'] for x in r['retrieved']][:1]}")

print("\nP5 chunk loader on bad input")
H = "---\ndoc_id: D\ntitle: T\nversion: 1\neffective_date: 2026-01-01\nowner: O\naccess_classification: %s\n---\n"
for name, body, cls in [("no number", "## 1. A\nx.\n## Appendix\nCEO may waive.", "INTERNAL"),
                        ("no space", "##1. A\nx.", "INTERNAL"),
                        ("duplicate number", "## 2. A\nx.\n## 2. B\ny.", "INTERNAL"),
                        ("typo class", "## 1. A\nx.", "CONFIDENTAL")]:
    try:
        print(f"  {name}: {[(c['chunk_id'], c['chunk_text'][:30]) for c in rag.chunk_document(H % cls + body, 'x.md')]} (no error)")
    except Exception as e:
        print(f"  {name}: rejected: {e}")

print("\nP6 refresh rule in notebook 06:")
print("  ", [l.strip() for l in open("notebooks/06_rag_policies.py") if "whenMatchedUpdateAll" in l][0])
print("  content_sha256 covers chunk_text only -> a classification or heading change alone is not refreshed")
```

If a result doesn't match the point it's listed under, ignore that point. If Vector Search handles P4's questions well
on Databricks, that point is mostly answered: keep the held-out set as evidence.

---

# Part 2. Improvement plan (for an AI coding assistant)

Use only the tasks for points you agree with. Paths are from the repo root; line numbers are as of commit `91533a0`.
Each task says what to change and how to prove it is done.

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
