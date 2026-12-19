# Implementation plan — My Loans & My Listings

**Feature specification** [fiche.md](fiche.md)

**Status** Implemented and verified locally, awaiting independent review

**Branch** `feature/my-loans-listings`, starting at account feature commit `b8a8531`.

## 1. Scope

US-01 through US-07. Defer historical rate snapshots and savings calculations for the reasons in section 6 of the specification.

## 2. Decisions

The user approved the recommended approach. The dashboard supports cancellation and return confirmation directly. Reviews stay on item detail pages. The website catalog requests available items only. Unlisted items retain detail pages, existing reservations and existing API query support. Only items with no reservation history may be deleted. Count stored statuses without inferring them from dates. Never use current prices to calculate historical amounts.

Add separate read-only endpoints and preserve the response and order of `GET /reservations`. Pydantic validates role, status and pagination. JWT authentication identifies the user. Register static routes before dynamic ID routes. Return 200 for reads or updates, 204 for deletion, 401 for missing authentication, 403 for insufficient permission, 404 for missing resources, 409 for business conflicts and 422 for invalid input. Redirect successful form submissions to local pages with 303.

## 3. Implementation steps

Commit each step separately and verify it against section 4. Run all commands from the repository root.

### Step 1 — Protect history

In `backend/app/services/item.py` and `repositories/item.py`, reuse the item row lock acquired during reservation creation. Verify ownership before checking for reservations. Any reservation blocks deletion regardless of status. Cover AC-06.1 through AC-06.3, including concurrency and review preservation.

```bash
docker compose run --rm backend pytest tests/test_items.py -v
```

### Step 2 — History by role

Implement `GET /reservations/history` in `backend/app/{schemas,services,repositories}/reservation.py` and `routers/reservations.py`. Filter by role and optional `statut` before paginating by descending ID. Retrieve the item title, the other party's display name and the review flag in one query. Cover US-01 through US-03.

```bash
docker compose run --rm backend pytest tests/test_loan_history.py tests/test_reservations.py tests/test_avis.py -v
```

### Step 3 — Personal listings and statistics

Add `GET /items/mine` and `GET /reservations/stats` across the four backend layers for items and reservations. Return total and available counts across all personal listings alongside the requested page. Aggregate status counts by role. Check authentication declarations in OpenAPI. Cover US-04, US-05, US-07 and AC-01.2.

```bash
docker compose run --rm backend pytest tests/test_dashboard.py tests/test_auth.py -v
```

### Step 4 — My Loans

Update `frontend/app/api_client.py`, `main.py`, `routers/loans.py`, `templates/base.html`, `templates/loans/history.html`, shared templates and `static/style.css`. Support role switching, filters, counts, pagination, cancellation, return confirmation by owners, links to reviews and error messages. Cover US-01 through US-03 and US-07.

```bash
docker compose run --rm frontend python -m unittest discover -s tests -p test_loans.py -v
```

### Step 5 — My Listings

Update the frontend API client, `routers/items.py`, navigation, `templates/items/` and styles. Prefill the creation form for edits, change availability separately and require a confirmation page for deletion. Verify login redirects, permission denials, conflict messages and retained input after validation errors. Cover US-04 through US-07 and AC-01.2.

```bash
docker compose run --rm frontend python -m unittest discover -s tests -p test_listings.py -v
```

### Step 6 — Regression testing and review

Check the diff against the acceptance table. Update the README and [review notes](../../../REVIEW-my-loans-listings.md) with actual verification and limitations. Submit a PR for review and leave the merge decision to the user.

Acceptance testing revealed that the public catalog displayed only the first 20 items. To meet AC-05.4, add pagination in `frontend/app/api_client.py`, `routers/items.py` and `templates/items/list.html`. Cover a relisted item on page 2 in `frontend/tests/test_listings.py`.

```bash
docker compose up -d --build
docker compose run --rm backend pytest
docker compose run --rm frontend python -m unittest discover -s tests -v
docker compose run --rm backend alembic check
git diff --check b8a8531
```

## 4. Acceptance criteria and tests

The table lists the primary automated tests for all 20 criteria. See the review notes for recorded results.

| Acceptance criterion | Test | Step |
|---|---|---|
| AC-01.1 | `test_ac_01_1_borrower_history` | 2, 4 |
| AC-01.2 | `test_ac_01_2_anonymous_401` | 2–5 |
| AC-02.1 | `test_ac_02_1_owner_history` | 2, 4 |
| AC-02.2 | `test_ac_02_2_complete_forbidden` | 2, 4 |
| AC-02.3 | `test_ac_02_3_owner_complete` | 2, 4 |
| AC-02.4 | `test_ac_02_4_cancel_once` | 2, 4 |
| AC-03.1 | `test_ac_03_1_status_pagination` | 2, 4 |
| AC-03.2 | `test_ac_03_2_invalid_filter_422` | 2, 4 |
| AC-04.1 | `test_ac_04_1_my_listings` | 3, 5 |
| AC-04.2 | `test_ac_04_2_exclude_other_items` | 3, 5 |
| AC-05.1 | `test_ac_05_1_edit_listing` | 3, 5 |
| AC-05.2 | `test_ac_05_2_edit_forbidden` | 3, 5 |
| AC-05.3 | `test_ac_05_3_unlist_blocks_booking` | 3, 5 |
| AC-05.4 | `test_ac_05_4_relist_item` | 3, 5 |
| AC-05.5 | `test_ac_05_5_invalid_edit` | 3, 5 |
| AC-06.1 | `test_ac_06_1_delete_unused_item` | 1, 5 |
| AC-06.2 | `test_ac_06_2_preserve_history_409` | 1, 5 |
| AC-06.3 | `test_ac_06_3_delete_forbidden` | 1, 5 |
| AC-07.1 | `test_ac_07_1_completed_count` | 3–5 |
| AC-07.2 | `test_ac_07_2_private_stats` | 3 |

## 5. Migration and rollback

No schema changes or downgrade are needed. Revert the frontend first, then remove the new read-only endpoints. Keep the deletion protection from step 1. Relisting reverses unlisting. Restoring a permanently deleted item requires a backup.

## 6. Manual acceptance

1. Visit both dashboards while signed out and verify the login redirect. As A, create two items and edit the price.
2. As B, reserve the first item. Check the other party, dates, filters and status from both perspectives.
3. As A, unlist the item. Verify it disappears from the public catalog while details and the existing reservation remain accessible. Relist it, then cancel one booking and complete another.
4. As B, review the completed loan. As A, check the total and the deletion restriction. Cancel deletion once, then confirm deletion of the second item, which has never been booked.
5. Check isolation with an unrelated account. Verify empty states, narrow layouts and pagination. Record which steps were actually performed.
