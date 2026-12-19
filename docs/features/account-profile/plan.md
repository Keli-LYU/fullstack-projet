# Implementation plan — Account & Profile

**Feature specification** [fiche.md](fiche.md)

**Status** Implemented and verified locally, awaiting independent review

**Branch** `feature/account-profile`

## 1. Scope

Cover stable identity and historical migration (US-01), profiles and unique display names (US-02), and password changes that sign the user out everywhere (US-03). Keep email login and existing resource URLs. See section 5 of the specification for exclusions.

## 2. Decisions

- The user confirmed an immutable UUIDv7 primary key generated at registration. Items, loans and reviews always follow the user ID. Pages display the current name.
- Display names can change at any time and must be globally unique. Trim surrounding whitespace, compare case-insensitively and preserve display case. The earliest registrant keeps a duplicate name. Record unique suffix assignments for the others.
- A password change requires the account holder to sign in again on every device.

**Implementation details** Keep `users.id` and JSON `id`, using PostgreSQL UUIDs and JSON UUID strings. Retain `display_name` and validate 1–80 characters after trimming. Generate `display_name_key` separately using Python `casefold()`. A non-null text column and named unique constraint enforce uniqueness under concurrency. Release old names on commit. Start automatic suffixes at `-2`. Require the correct current password, a different new password of 12–128 characters and confirmation on the frontend.

## 3. Implementation steps

Commit each step on the feature branch. See the [account review](../../../REVIEW-account-profile.md) for recorded results. Verify each step in isolation. Review migration scripts before starting the backend entrypoint that upgrades automatically.

### Step 1 — Generate identities and resolve duplicate names

**Files** `backend/requirements.txt`, `backend/app/core/identity.py`, `backend/tests/test_identity.py`, `backend/tests/test_migrations.py`.

- Verify and pin the dependency providing [uuid6.uuid7()](https://pypi.org/project/uuid6/) in a Python 3.12 container. Generate a separate UUIDv7 for each registration. Standardize display values and comparison keys.
- Freeze the allocation logic for the migration. Order by `created_at ASC NULLS LAST, id ASC`. The first account in each group keeps its name. Reserve every group's original key before trying `-2`, `-3` and subsequent suffixes. Reserve space for each suffix before truncating the name and check each normalized candidate again to skip occupied names.
- Test synthetic `Alice`, ` alice `, `ALICE`, an existing `Alice-2`, equal and null timestamps, Unicode casing and the 80-character boundary. Report blank historical names separately during preflight. Never silently discard accounts.

**Verification** Supports AC-01.1, AC-01.3, AC-01.5 and AC-02.5.

```bash
docker compose build backend
docker compose run --rm --entrypoint pytest backend tests/test_identity.py
```

### Step 2 — Enforce unique names while integer keys remain available

**Files** `backend/alembic/versions/7d48cb62a3fe_unique_display_name.py`, `backend/app/models/user.py`, `schemas/user.py`, `repositories/user.py`, `services/auth.py`, `core/exceptions.py`, `frontend/app/routers/auth.py`, plus registration and migration tests. The migration is new.

- Create a migration from `41ec7fbba9d2`. Lock writes, populate comparison keys and apply the frozen rules from step 1. Record legacy user IDs, original names, assigned names and reasons in an internal log. Add UUIDs in step 3. Include a flag set in the same transaction as the first manual rename in step 4, even if the user later returns to the assigned name. Verify before enabling non-null and unique constraints. Keep migration logic independent of future changes to application validators.
- Generate keys during registration, in test factories and on ORM inserts. Distinguish email and display name conflicts by constraint name. Return 409 with separate English frontend messages. Avoid reporting unrelated database errors as name conflicts.
- Verify legacy upgrade and rollback. Only one concurrent registration for the same normalized name may succeed.

**Verification** Covers AC-01.3 and AC-01.5. Run the isolated migration tests in section 5 first, then use a clean test database.

```bash
docker compose run --rm backend pytest tests/test_auth.py tests/test_identity.py
docker compose run --rm frontend python -m unittest discover -s tests -p test_auth.py -v
```

### Step 3 — Switch UUID keys, authorization and API contracts together

**Files** `backend/alembic/versions/d3acdf6f792a_uuid_users.py`, `backend/app/models/{user,item,reservation}.py`, `core/security.py`, `api/deps.py`, `routers/auth.py`, `backend/tests/`, `frontend/tests/test_avis.py`, corresponding schemas, review services and repositories. The migration is new.

- Generate a UUIDv7 for each legacy user on first upgrade. Keep a one-to-one integer-to-UUID mapping in a private schema for rollback and rename checks. On redeployment after rollback, verify legacy IDs and emails before reusing UUIDs. Populate both foreign keys in temporary columns using the mapping. Verify every row before switching the primary key and references. Restore non-null constraints, indexes and deletion policies (CASCADE for owners, NO ACTION for borrowers). Item, reservation and review IDs remain integers.
- Add non-null `token_version` to users, defaulting to 0. Issue JWTs with UUID string `sub`, the version and a distinct `jti` for each login, including simultaneous logins. Check signature, expiry, UUIDv7 format, account existence and version. Return 401 for integer subjects or missing versions. Everyone signs in again on first deployment.
- Update `UserRead.id`, `OwnerRead.id`, `owner_id` and `borrower_id` together. Reject identity fields at registration and on account writes. Continue checking ownership through `CurrentUser` for creation, queries, reservations, cancellation, completion and reviews. Check string comparisons between `viewer.id` and both foreign keys in templates.
- Replace numeric user fixtures and assertions. Distinguish ORM UUIDs from JSON strings. Keep unauthorized access and invalid token tests and update JWT claim assertions. Ship the migration and its callers in one commit to avoid mixing ID types.

**Verification** Covers AC-01.1 through AC-01.4 and supports AC-02.2, AC-02.6 and AC-03.1. Run the section 5 round trip and these regressions.

```bash
docker compose run --rm backend pytest
docker compose run --rm backend alembic check
docker compose run --rm frontend python -m unittest discover -s tests -v
```

### Step 4 — Let users change their own display names

**Files** `backend/app/{schemas/user,repositories/user,services/auth,routers/auth}.py`, `backend/tests/test_account.py`, `backend/tests/test_auth.py`, `backend/tests/test_items.py`.

- Reuse `GET /auth/me`. Add `PATCH /auth/me` accepting only `display_name`. Pydantic rejects extra fields. Update only the current user's display name and comparison key. Return 200 and `UserRead`. Accept unchanged names and case-only changes.
- Return 401 for missing authentication, 409 for a taken name and 422 for invalid input. Race a rename against a registration in separate transactions. Preserve the losing party's original profile. Read back item details, reservations and reviews to verify ownership.

**Verification** Covers AC-01.4 and AC-02.1 through AC-02.6.

```bash
docker compose run --rm backend pytest tests/test_account.py tests/test_items.py tests/test_auth.py
```

### Step 5 — Change passwords and sign out on all devices

**Files** `backend/app/{schemas/user,repositories/user,services/auth,routers/auth,core/exceptions}.py`, `backend/tests/test_account.py`, `backend/tests/test_auth.py`, `backend/tests/test_security.py`.

- Add `POST /auth/me/password` accepting only the secret fields `current_password` and `new_password`. Lock and reload the current user inside a transaction. Check the session version and reuse existing password verification and hashing. Store the new hash and increment the version together. Roll back any failure. Return only 200 and a confirmation.
- Return 401 for expired sessions, 403 for an authenticated user with an incorrect current password, 409 for password reuse and 422 for invalid input. Update protected route assertions in OpenAPI. Verify revocation using a registered account with two logins and another account. Test that only one concurrent password change succeeds and error responses never echo credentials.

**Verification** Covers AC-01.4, AC-03.1 through AC-03.3, AC-03.5 and AC-03.6.

```bash
docker compose run --rm backend pytest tests/test_account.py tests/test_security.py tests/test_auth.py
```

### Step 6 — Connect the English account page and run regressions

**Files** `frontend/app/api_client.py`, `routers/account.py`, `main.py`, `templates/base.html`, `templates/account/profile.html`, `templates/auth/connexion.html`, `static/style.css`, `frontend/tests/test_account.py`.

- Show “Account” after login. `GET /account` fetches the user's name and read-only email through the API. “Save changes” and “Change password” submit to separate frontend POST routes. Keep UUIDs hidden.
- Reject mismatched confirmation locally. Redirect to Account with 303 after a rename. After a password change, clear the cookie, redirect to login with 303 and show “Password changed. Please sign in again.” For expired sessions, preserve Account as the return path. Use English errors and never repopulate password fields.
- With TestClient and a mocked API, check cookies, token forwarding, identity isolation, redirects and errors. Run the browser checks in section 6. Record actual tests, prompt iterations and findings. Follow the README for the PR and independent review.

**Verification** Covers page behavior for AC-02.1 through AC-02.6 and AC-03.1 through AC-03.6.

```bash
docker compose up -d --build
docker compose run --rm frontend python -m unittest discover -s tests -v
docker compose run --rm backend pytest
docker compose run --rm backend alembic check
git diff --check
```

## 4. Acceptance criteria and tests

All 17 criteria map to passing tests. Additional frontend tests check the feedback displayed for backend outcomes.

| Acceptance criterion | Test | Step |
|---|---|---|
| AC-01.1 | `test_ac_01_1_registration_assigns_stable_uuid7` | 1, 3 |
| AC-01.2 | `test_ac_01_2_migration_preserves_ownership_and_reviews` | 3 |
| AC-01.3 | `test_ac_01_3_migration_resolves_and_records_collisions` | 1–3 |
| AC-01.4 | `test_ac_01_4_reject_supplied_identity` | 3–5 |
| AC-01.5 | `test_ac_01_5_registration_rejects_taken_name` | 2 |
| AC-02.1 | `test_ac_02_1_view_own_account` | 4, 6 |
| AC-02.2 | `test_ac_02_2_rename_preserves_ownership` | 4, 6 |
| AC-02.3 | `test_ac_02_3_save_own_name_or_case_change` | 4, 6 |
| AC-02.4 | `test_ac_02_4_only_one_user_claims_name` | 4, 6 |
| AC-02.5 | `test_ac_02_5_reject_invalid_profile` | 4, 6 |
| AC-02.6 | `test_ac_02_6_profile_requires_login` | 4, 6 |
| AC-03.1 | `test_ac_03_1_change_revokes_only_own_sessions` | 3, 5, 6 |
| AC-03.2 | `test_ac_03_2_wrong_password_preserves_sessions` | 5, 6 |
| AC-03.3 | `test_ac_03_3_reject_reused_or_invalid_password` | 5, 6 |
| AC-03.4 | `test_ac_03_4_mismatch_stops_submission` | 6 |
| AC-03.5 | `test_ac_03_5_password_change_requires_login` | 5, 6 |
| AC-03.6 | `test_ac_03_6_never_echo_passwords_or_hashes` | 5, 6 |

## 5. Migration and rollback

1. Append revisions only. Review upgrade and downgrade scripts first. The backend entrypoint automatically upgrades and ordinary pytest uses `create_all`. A legacy database rehearsal is still required. Use a temporary PostgreSQL database. Fixtures must verify that its name ends in `_test` and differs from the application database. Use a fresh database after changing models to avoid reusing integer tables.
2. Run `docker compose run --rm --entrypoint pytest backend tests/test_migrations.py -v`. Tests use Alembic to upgrade to `41ec7fbba9d2`, seed synthetic accounts, duplicate names, items, reservations and reviews, then upgrade to head. Check UUID versions, uniqueness, foreign keys, deletion policies, historical relationships, rename logs and counts. Add accounts and loans, simulate manual renaming, downgrade and upgrade again with the saved mapping. Verify original UUIDs, manual edits and ownership of old and new records. Also test startup from an empty database.
3. Stop writes before rollback. Save the identity mapping, rename log and a consistent backup. Restore original integer IDs using the mapping. Allocate unused integers to new users and repair the sequence. Rebuild both foreign keys and indexes. After removing name uniqueness, restore old names only for accounts still using their automatic assignment without any manual edits. Preserve manual changes and updated password hashes.
4. Rotate the environment's JWT secret when reverting authentication to prevent unexpired legacy integer tokens from becoming valid again. A full downgrade removes UUID account keys and session versions. Reuse the saved mapping on redeployment. If verification fails, stop the switch and restore a verified backup. Never commit real logs or backups.

## 6. Manual acceptance

1. Sign in as A in two browsers and as B in a separate session. Have A list an item, B reserve it, A complete the loan and B leave a review.
2. Rename A. Refresh the old item page and check the updated name and preserved rating. Verify B cannot claim a variant of A's name or manage A's items. Check A can change only the case.
3. Try registering the same name and check the English feedback. Test blank names, incorrect current passwords, reused passwords and mismatched confirmation. Check the original profile and sessions still work.
4. After A changes the password successfully, both old sessions must sign in again to access protected pages. Verify the old password fails, the new one works and B remains signed in. Anonymous access to Account must redirect to sign-in.
