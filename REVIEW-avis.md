# GearShare review and corrections (`feature/avis`)

**Branch reviewed** `feature/avis` compared with `main...HEAD`

**References** `AGENTS.md`, `docs/features/avis/fiche.md`, `docs/features/avis/plan.md`, `.codex/agents/relecteur.toml`, `PRESENTATION.md`

**Last updated** 2026-12-19

## 1. Background and review rounds

This record covers independent review, follow-up review and acceptance of lender reviews for completed loans (`avis`).

1. **Initial review (TP6 step 6, commit `b6c9a18`).** Checked API validation, frontend error mapping and the strength of backend and frontend assertions against the specification, plan and review checklist.
2. **Follow-up review, acceptance and repository move (TP6 step 7).** Checked scope with `git diff main...HEAD` and verified the mapping for 16 `test_ac_*` tests. Rehearsed Alembic upgrades and downgrades in an isolated database, completed five end-to-end checks in Chrome and moved the project to `fullstack-projet` with root-level startup and PostgreSQL 17.

## 2. Findings and fixes

### R-01 — API validation and database reliability

**File** `backend/app/schemas/avis.py`

`AvisCreate.commentaire` accepted a null byte (`\x00`, `U+0000`). PostgreSQL `TEXT` cannot store that character, so the comment passed schema validation and triggered an unexpected database error.

**Fixed in `b6c9a18`.** Added `Field(default=None, pattern=r"^[^\x00]*$")` to `AvisCreate.commentaire` so Pydantic returns `422`. The new `test_invalid_comment_rejected_before_insert` checks that `\x00` is rejected without a database write and that multiline Unicode text (`"Très bien\n\u8c22\u8c22"`, shown with escapes) still returns `201`.

### R-02 — Frontend feedback and test assertions

**Files** `frontend/app/api_client.py`, `frontend/app/routers/reservations.py`, `frontend/tests/test_avis.py` and `backend/tests/test_avis.py`.

**Fixed in `b6c9a18`.**

1. The frontend conflated `422` errors for `note` and `commentaire`. `ApiError.messages()` now maps rating errors to “Select a whole number from 1 to 5.” and comment errors of type `string_pattern_mismatch` to “Remove the null character from your comment.”
2. Frontend tests hardcoded POST paths and parameters, leaving rendered forms unchecked. `LoanForms` now uses `HTMLParser` to inspect actual `<form>`, `<select>`, `<textarea>` and `<option>` elements. Added `test_bad_comment_does_not_report_a_rating_error`.
3. Each completed reservation needs its own `has_review` flag. Added `test_review_flag_is_specific_to_each_loan` to verify independence across loans.

### R-03 — Scope

**Files** `.vscode/settings.json` and `.gitignore`.

Review in the original course fork found local VS Code settings in the commit outside the scope of `plan.md`. The original repository stopped tracking the file. The new repository has ignored `.env`, `.vscode/` and `.idea/` since its first commit. The `main...HEAD` diff contained no unrelated IDE settings.

### R-04 — Required technology stack

**File** `docker-compose.yml`

The course requires PostgreSQL 17. The `db` service still used `image: postgres:16`. Commit `4d4943a` switched it to `image: postgres:17`. The running version was `PostgreSQL 17.12`. Migration checks and both full test suites passed in a fresh clone of the new repository.

## 3. Related changes retained after review

The individual file lists in `docs/features/avis/plan.md` omitted some related changes. Review confirmed the following were necessary for the specification or `AGENTS.md`. They were retained and explained in the PR description.

- `backend/tests/test_auth.py` updated authorization matrix assertions for `has_review` in `GET /reservations`, as required by step 4's list response checks.
- `frontend/app/routers/auth.py` and the shared templates (`connexion.html`, `inscription.html`, `erreur.html`, `form.html`, `list.html`) switched visible authentication, listing, form and error messages to English as required by `AGENTS.md`.

## 4. Final checklist

| Area | Result | Evidence |
|---|---|---|
| API and validation | OK | `AvisCreate` uses `extra="forbid"`, `Field(strict=True, ge=1, le=5)` and `pattern=r"^[^\x00]*$"`. Routes avoid manual parameter checks. Status codes `200`, `201`, `401`, `403`, `404`, `409` and `422` match the plan. |
| Database constraints | OK | `avis` uses `fk_avis_reservation` with `ON DELETE CASCADE`, `uq_avis_reservation` for uniqueness and `ck_avis_note` for the rating range. `test_avis_constraints.py` checks the name of each violated constraint. |
| Layers and migrations | OK | `ReservationService`, `AvisService` and `ItemService` own the business rules. Concurrent requests use `FOR UPDATE` and `ON CONFLICT ON CONSTRAINT uq_avis_reservation DO NOTHING`. Migration `08f63883bba8` is unchanged. `41ec7fbba9d2_create_avis.py` is reversible and preserves existing data. |
| Security and permissions | OK | `CurrentUser` uses verified JWTs for protected writes. Request bodies cannot set identity. Non-owners completing loans and non-borrowers reviewing them receive `403`. No secrets were committed and `.env` remained untracked. |
| Test coverage and strength | OK | All 16 criteria from `AC-01.1` to `AC-03.3` map to `test_ac_*` tests checking responses and persistence. `test_avis_service.py` also tests duplicate reviews with two threads. |
| Interface language | OK | Navigation, details, statuses, buttons and feedback use English. “1 review”, “N reviews” and “No reviews yet” match the specification. |
| Stack and runtime | OK | `docker compose up -d --build` started all three services successfully with PostgreSQL 17.12, a FastAPI backend and a separate FastAPI/Jinja2 frontend. |

## 5. Recorded acceptance and test evidence

1. **Traceability.** Running `grep -rn "test_ac_" backend/tests` from the root found 16 acceptance tests covering `AC-01.1`–`AC-01.5`, `AC-02.1`–`AC-02.8` and `AC-03.1`–`AC-03.3`. Each matched section 4 of `docs/features/avis/plan.md`.
2. **Database and migration checks.**
   - `docker compose exec -T db postgres --version` returned `postgres (PostgreSQL) 17.12 (Debian 17.12-1.pgdg13+1)`.
   - `docker compose run --rm backend alembic check` returned `No new upgrade operations detected.`
   - In an isolated database, the team ran `upgrade 08f63883bba8`, inserted historical `active`, `annulee` and `terminee` reservations, then ran `upgrade head`, `downgrade 08f63883bba8`, `upgrade head` and `alembic check`. All checks passed. Named constraints were present and historical IDs and statuses were intact.
3. **Full regression on PostgreSQL 17.**
   - `docker compose run --rm backend pytest` recorded **226 passed**, zero failures.
   - `docker compose run --rm frontend python -m unittest discover -s tests -v` recorded **17 passed**, zero failures.
4. **Manual Chrome acceptance at `http://localhost:8080/items`.** All five steps in section 6 of the plan passed. The interface was in English. Borrowers could not see “Complete loan” and owners could not see “Leave a review”. A duplicate submission from a second tab returned `409` and “You have already reviewed this loan.” A blank comment was accepted. Anonymous visitors saw “Lender rating: 4.5/5 · 2 reviews” across the owner's items and “No reviews yet” for another owner. A third review immediately changed the summary to “Lender rating: 4.0/5 · 3 reviews”.

## 6. Lessons from working with the agent

- The initial implementation missed PostgreSQL's null byte restriction on `TEXT` and field-specific validation feedback. An independent review agent working without earlier context, together with targeted regressions, exposed both problems.
- Checking `git diff main...HEAD --stat` caught the accidental inclusion of `.vscode/settings.json`. Comparing the stack against `PRESENTATION.md` exposed `postgres:16` in Compose. Independent review, a real database migration rehearsal and browser checks before merging helped verify both the specification and reliable first startup.
