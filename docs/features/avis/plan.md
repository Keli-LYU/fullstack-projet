# Implementation plan — Lender reviews after completed loans

**Feature specification** [Confirmed lender review specification](fiche.md)

**Status** Confirmed

## 1. Scope

The MVP covers owner confirmation of returns (US-01), borrower reviews (US-02) and public lender reputation (US-03). Editing reviews, rating borrowers, moderation and comment lists are out of scope.

Use paths and commands relative to the repository root. Prepare the local environment as described in `AGENTS.md` and run `docker compose up -d --build`. After each step, run its checks and the full backend suite with `docker compose run --rm backend pytest`.

## 2. Decisions

- Only the owner can change an `active` reservation to `terminee` after confirming the actual return. A separate endpoint keeps PATCH exclusive to cancellation.
- Only the borrower may review each completed reservation once. Require an integer from 1 to 5, allow optional text and lock the review on submission. Use `CurrentUser` for identity, services for authorization and state checks, and database constraints for uniqueness.
- On each detail request, compute the owner's rating across all items, weighting each review equally. Publish only the average and count. Use English throughout the website.

## 3. Implementation steps

### Step 1 — Owner confirms a return

**Files** `backend/app/services/reservation.py`, `backend/app/routers/reservations.py`, `backend/tests/test_reservations.py`.

Add `POST /reservations/{reservation_id}/complete`. Lock the reservation with `ReservationRepository.get(lock=True)` and verify ownership through its item. Only the owner may complete an active loan. Flush the update and return 200 with the existing `ReservationRead`. Share the row lock with cancellation so only one operation can succeed.

Cover AC-01.1 through AC-01.5. Use Alice as owner, Bob as borrower and Charlie as a third party. Check 401 when signed out, 403 for non-owners, 404 for missing reservations and 409 for cancelled or completed loans. Read back the status and keep the regression test expecting 422 for PATCH with `terminee`.

```bash
docker compose run --rm backend pytest tests/test_reservations.py tests/test_auth.py
```

### Step 2 — Create the review table and constraints

**Files** Add `backend/app/models/avis.py`, `backend/alembic/versions/<revision>_create_avis.py` and `backend/tests/test_avis_constraints.py`. Register the model in `backend/app/models/__init__.py`.

Add a migration after `08f63883bba8`. Create `avis` with primary key `id`, required integers `reservation_id` and `note`, and nullable text `commentaire`. Name the foreign key to `reservations.id`, retain cascading deletion and add named `UNIQUE (reservation_id)` and `CHECK (note BETWEEN 1 AND 5)` constraints. Implement the rollback in section 5.

Support AC-02.1, AC-02.5, AC-02.6 and AC-02.7. Use direct inserts to check 1 and 5, null comments, duplicate reservations, orphan references and out-of-range ratings. Isolate each expected failure in a transaction or savepoint and check the violated constraint. Also run the migration round trip in section 5.

```bash
docker compose run --rm backend pytest tests/test_avis_constraints.py
```

### Step 3 — Implement review rules

**Files** Add `backend/app/repositories/avis.py`, `backend/app/services/avis.py` and `backend/tests/test_avis_service.py`.

Lock the reservation in the service and check existence, borrower identity, completion and duplicate submissions. Insert and flush in the repository. Identify reservation uniqueness violations, roll back at the existing transaction boundary and return a business conflict. Expose creation only.

Support AC-02.1, AC-02.3 through AC-02.5, AC-02.7 and AC-02.8. Check that rejections preserve existing data. In an isolated test database, submit against one committed reservation from two independent sessions concurrently. Expect one success, one conflict and one stored review. Clean up afterwards.

```bash
docker compose run --rm backend pytest tests/test_avis_service.py
```

### Step 4 — Expose reviews and indicate prior submissions

**Files** Add `backend/app/schemas/avis.py` and `backend/tests/test_avis.py`. Extend `backend/app/schemas/reservation.py`, `backend/app/repositories/reservation.py`, `backend/app/routers/reservations.py` and `backend/tests/test_reservations.py`.

Add `POST /reservations/{reservation_id}/avis`. Use Pydantic for strict integer ratings, optional text and rejection of extra fields. Call the service from step 3 and return 201. Add a dedicated response model for the protected reservation list. Use SQL EXISTS to retrieve `has_review` for every reservation in one query, preserving access filters and pagination. Update response assertions and check the flag before and after submission.

Cover AC-02.1 through AC-02.8. Use step 1 to complete loans. Check 401 for anonymous requests, 403 for other users, 404 for missing reservations, 409 for invalid states or duplicates and 422 for invalid input. Reject 0, 6, fractions, booleans and forged identity fields. Verify that a second submission leaves only the first review and that PUT or PATCH preserves the original text and rating.

```bash
docker compose run --rm backend pytest tests/test_avis.py tests/test_reservations.py
```

### Step 5 — Read lender reputation on item detail pages

**Files** `backend/app/repositories/avis.py`, `backend/app/services/item.py`, `backend/app/schemas/item.py`, `backend/app/routers/items.py`, `backend/tests/test_items.py`.

Extend the public `GET /items/{item_id}` detail response with `rating_average` and `review_count`. Obtain the owner ID from the existing item lookup. Join reviews, reservations and items to compute AVG and COUNT in one query. Return null and 0 when there are no reviews. Preserve creation, list and update contracts. Adjust the full equality assertion after creation to check existing fields and new defaults individually.

Cover AC-03.1 through AC-03.3 with two items from one owner, another owner and anonymous requests. Use unequal group sizes to check equal weighting per review. Read a different item after posting a new review to confirm immediate updates.

```bash
docker compose run --rm backend pytest tests/test_items.py tests/test_avis.py
```

### Step 6 — Connect the English detail page

**Files** `frontend/app/api_client.py`, `frontend/app/routers/items.py`, `frontend/app/routers/reservations.py`, `frontend/app/templates/items/detail.html`, `frontend/app/templates/base.html`, `frontend/app/main.py`, `frontend/tests/test_auth.py` and new `frontend/tests/test_avis.py`.

- Show the public average to one decimal place and the count with “review” or “reviews”. Show “No reviews yet” for zero reviews. Use `me` and visible reservations to show “Complete loan” for owners of active loans and “Leave a review” for borrowers of completed, unreviewed loans. Keep cancellation available.
- Submit frontend POST forms to the backend with the current request's token. Offer only 1–5 and forward a JSON integer. Redirect to the detail page with 303 on success. For duplicates, show “You have already reviewed this loan.” and preserve the first review. Keep the login redirect on 401 and provide English feedback for permission, resource, state and validation errors.
- Translate affected detail pages, shared navigation, statuses and messages into English. Update navigation tests. Use TestClient and a mocked API to check role visibility, token forwarding, redirects, duplicates and anonymous access. Add UI assertions against all criteria in section 4.

```bash
docker compose run --rm frontend python -m unittest discover -s tests -v
docker compose run --rm backend pytest
```

## 4. Acceptance criteria and tests

The table maps planned backend tests to steps. Step 6 separately verifies page behavior.

| Acceptance criterion | Test | Step |
|---|---|---|
| AC-01.1 | `test_ac_01_1_owner_completes_active_loan` | 1 |
| AC-01.2 | `test_ac_01_2_anonymous_completion_401` | 1 |
| AC-01.3 | `test_ac_01_3_non_owner_completion_403` | 1 |
| AC-01.4 | `test_ac_01_4_inactive_completion_409` | 1 |
| AC-01.5 | `test_ac_01_5_missing_reservation_404` | 1 |
| AC-02.1 | `test_ac_02_1_create_review_201` | 4 |
| AC-02.2 | `test_ac_02_2_anonymous_review_401` | 4 |
| AC-02.3 | `test_ac_02_3_non_borrower_review_403` | 4 |
| AC-02.4 | `test_ac_02_4_unfinished_review_409` | 4 |
| AC-02.5 | `test_ac_02_5_duplicate_review_409` | 4 |
| AC-02.6 | `test_ac_02_6_invalid_rating_422` | 4 |
| AC-02.7 | `test_ac_02_7_missing_reservation_404` | 4 |
| AC-02.8 | `test_ac_02_8_review_is_immutable` | 4 |
| AC-03.1 | `test_ac_03_1_public_lender_rating` | 5 |
| AC-03.2 | `test_ac_03_2_lender_without_reviews` | 5 |
| AC-03.3 | `test_ac_03_3_new_review_refreshes_rating` | 5 |

## 5. Migration and rollback

`upgrade()` creates only the review table and constraints. `downgrade()` runs `op.drop_table("avis")`. Preserve existing users, items and reservations. Since pytest creates tables through the ORM, rehearse the actual migration separately.

Prepare historical reservations in an isolated local database. Set `AVIS_DRILL_URL` in the current shell to a URL reachable from the backend container. These commands override the connection and automatic upgrade entrypoint. Confirm the starting revision before checking upgrade, downgrade and re-upgrade.

```bash
avis_migrate() {
  docker compose run --rm --entrypoint alembic -e DATABASE_URL="${AVIS_DRILL_URL:?Set the URL of an isolated rehearsal database}" backend "$@"
}
avis_migrate current
avis_migrate upgrade head
avis_migrate downgrade 08f63883bba8
avis_migrate upgrade head
avis_migrate check
```

Compare reservation IDs and statuses after each migration. Verify constraints after upgrade and removal of only the review table after downgrade. To withdraw the feature, stop review writes and back up reviews first. Prefer reverting the application while retaining the new table. If a downgrade is necessary, run it from a version containing the new migration. Dropping the table loses reviews. Upgrade again and import the backup to restore them.

## 6. Manual acceptance

1. Open `http://localhost:8080/items`. Prepare a camera and tent owned by one lender, an item from a second lender with no reviews, and a borrower account.
2. Reserve the camera as the borrower. Check that the completion button is hidden and reviews are unavailable. As the owner, select “Complete loan”. Verify “Completed” and that the button disappears.
3. Open the same review form in two borrower tabs. Submit a 4 with text, then submit again in the second tab. Verify the English duplicate message, that the form disappears after refresh and that only the first review remains.
4. Complete another camera loan and submit a 5 with no comment. Sign out and open the tent page. Check “Lender rating: 4.5/5 · 2 reviews”. The second owner's page should show “No reviews yet”.
5. Rate a third completed loan 3 and reopen the tent page. Check “Lender rating: 4.0/5 · 3 reviews”.
