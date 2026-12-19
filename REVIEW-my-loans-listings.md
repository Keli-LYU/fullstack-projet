# My Loans & My Listings — Implementation and verification notes

**Date** 2026-12-19

**Comparison** From `b8a8531` on `feature/account-profile` to `feature/my-loans-listings`. The implementer's self-review, automated regression tests and browser acceptance checks were complete. Independent review and merge were pending.

## 1. Requirements and iterations

The user first requested a plan for loan history and personal listings based on PRESENTATION.md and repository conventions. They then approved the proposed approach with “Go ahead with the plan as you proposed.” The [feature specification](docs/features/my-loans-listings/fiche.md) and [implementation plan](docs/features/my-loans-listings/plan.md) record scope and acceptance mappings. The first release requires no migration. Financial totals are deferred until reliable sources for historical and reference prices are available.

## 2. Findings and corrections

| Check | Finding | Changes and verification |
|---|---|---|
| Deletion and history | Existing foreign keys cascade deletion to reservations and reviews | The service locks the item row before checking ownership and reservation history. Booking creation and deletion share the lock. Tests covered all three statuses, rating preservation and concurrent booking and deletion over two connections. |
| API compatibility | Item details rely on the original order, fields and item filter | Kept the original endpoint. The new query scopes records to the JWT user and role before filtering and pagination. The join exposes only the other party's display name. Separate totals span all pages. |
| Stale pages | Someone can book an item after its owner opens the list | A deletion attempt from the old page returned 409. The site suggested unlisting. The reservation could still be completed and reviewed. |
| Relisting | The catalog fetched only the first 20 items by default | Request available items and fetch one extra row to detect the next page. On page 2, the item disappeared after unlisting and returned after relisting. |
| Layout | The initial desktop screenshot showed “Cancelled” split across lines. “Sign out” occupied a separate row on mobile. | Prevent wrapping within labels and buttons. Split small-screen navigation into two rows. Recheck status height and table width. |
| Traceability | An early progress report incorrectly counted 21 criteria | Cross-checking specification IDs, plan mappings and test functions confirmed matches for all 20 criteria. |

## 3. Recorded results

| Check | Result |
|---|---|
| `docker compose up -d --build` | All three services started. Backend and PostgreSQL health checks passed. |
| `docker compose run --rm backend pytest -q` | 314 passed with four warnings. Two concerned dependency deprecations and two came from the existing short-key negative test. |
| `docker compose run --rm frontend python -m unittest discover -s tests` | 47 passed |
| `docker compose run --rm backend alembic check` | No new migration operations |
| Ruff and Git | Ruff passed for changed Python files. `git diff --check b8a8531` passed. Pre-existing import ordering issues in untouched files were left in place. |
| Browser | Separate Compose project, temporary PostgreSQL 17 database, synthetic accounts and Chrome at widths of 320, 390, 768 and 1280 pixels |

Pytest used the project's temporary database fixtures. Browser scenarios used a disposable database. The isolated test services were removed afterwards. Browser scripts and screenshots were temporary verification artifacts. The repository retains repeatable unit tests, API tests and [manual acceptance steps](docs/features/my-loans-listings/plan.md#6-manual-acceptance).

Checks covered guest redirects and returning to the dashboard after login, creation, editing, unlisting and relisting by the owner, and denial of access to edit and delete pages for a third party. A borrower cancelled one booking, the owner confirmed another return, and filtering by status led to the correct review form. Both cancelling and confirming deletion of an unused item were tested. With several pages of records, cancelling the only active loan on the last page returned the user to a valid page.

## 4. Limitations and follow-up review

- The API still supports queries by availability. Unlisting blocks new reservations and hides the item from the website catalog. Known detail links remain accessible.
- History displays current titles and display names. Direct database operations remain subject to cascading foreign keys. Future deletion paths must reuse the service checks.
- The page fetches totals and records separately. A refresh resynchronizes them if another user changes a status between requests.
- The five-person usability trial was not conducted. Independent review should focus on user isolation, concurrent deletion, stale pages and counting rules. Follow section 5 of the plan for rollback.
