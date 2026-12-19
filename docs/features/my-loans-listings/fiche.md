# Feature specification — My Loans & My Listings

**Status** First release scope confirmed. The user approved the choices in section 2 of the [implementation plan](plan.md).

**Author** GearShare project team, with drafting assistance from Codex

**Date** 2026-12-19

## 1. Problem

Students must find individual item pages to check bookings, cancel reservations or confirm returns. Owners cannot edit published items on the website. The evidence comes from user feedback, navigation and item detail templates. The API supports basic reads and writes, but the reservation list combines both roles, the item list lacks an owner-specific view and deleting an item can also erase reviews.

## 2. Hypothesis and metrics

Direct access to loan history and listing management after sign-in should help students find records faster. Ask five participants to find a completed borrowing, confirm a return as the lender and unlist an item. For each task, at least four should finish unaided within 60 seconds. Technical acceptance requires zero unauthorized accesses and zero accidental losses of history. No trial data is available yet.

## 3. Users affected

A student can be both a borrower and an owner. Visitors can browse listed items. Personal management requires sign-in.

## 4. User stories and acceptance criteria

### US-01 — My borrowing history

As a borrower, I want one place to see what I borrowed and who lent it to me.

- **AC-01.1** **Given** I have borrowed and lent items, **When** I select “As Borrower” in My Loans, **Then** I see only my borrowings, with item links, owner names, dates and statuses. Completed loans show the review status or a link to leave a review on the detail page.
- **AC-01.2** **Given** I am signed out or my session has expired, **When** I open either dashboard, **Then** I am directed to sign in without seeing personal data.

### US-02 — Manage loans and returns

As an owner, I want to see my lending history and confirm returns so both parties see the same status.

- **AC-02.1** **Given** several owners have bookings, **When** I switch to “As Owner”, **Then** I see only bookings for my items and the borrowers' display names.
- **AC-02.2** **Given** someone else owns the item, **When** I try to confirm a return, **Then** the action is refused and the status stays unchanged.
- **AC-02.3** **Given** I own the item and the loan is active, **When** I confirm its return, **Then** both parties see “Completed” and a second confirmation is blocked.
- **AC-02.4** **Given** I am either party to an active reservation, **When** I cancel it, **Then** both parties see “Cancelled” and repeated requests leave the record unchanged.

### US-03 — Filters and pagination

As a student, I want to filter history within my current role to find records by status.

- **AC-03.1** **Given** multiple pages of mixed records, **When** I select All, Active, Completed or Cancelled and change pages, **Then** matching records appear in descending reservation ID order. The filter persists and an empty state appears if nothing matches.
- **AC-03.2** **Given** an invalid role, status or pagination parameter, **When** I request history, **Then** the request is explicitly rejected without returning an unfiltered list.

### US-04 — My listings

As an owner, I want to find all my items in My Listings so I can also manage unlisted ones.

- **AC-04.1** **Given** several pages of listed and unlisted items, **When** I browse the pages, **Then** I can find both types and the total and available counts stay constant.
- **AC-04.2** **Given** other owners exist, **When** I open my listings or try to specify someone else's identity, **Then** I cannot retrieve another owner's management data.

### US-05 — Edit items and change availability

As an owner, I want to edit item details and availability to control new bookings.

- **AC-05.1** **Given** I have published an item, **When** I edit the prefilled title, description and daily rate and save, **Then** the new values appear and availability stays unchanged.
- **AC-05.2** **Given** someone else owns the item, **When** I open the edit form or try to edit, unlist or relist it, **Then** access is denied and the item stays unchanged.
- **AC-05.3** **Given** an item has an active reservation, **When** I unlist it, **Then** it disappears from the website catalog. Its detail page remains accessible, new bookings are refused and existing reservations remain manageable.
- **AC-05.4** **Given** one of my items is unlisted, **When** I relist it, **Then** it appears again and accepts eligible bookings.
- **AC-05.5** **Given** an invalid title or price, **When** I save, **Then** the page shows an English error, retains the form input and leaves stored data unchanged.

### US-06 — Safe deletion

As an owner, I want to remove unwanted items while preserving both parties' history.

- **AC-06.1** **Given** my item has never been booked, **When** I cancel or confirm deletion on the confirmation page, **Then** cancelling leaves it intact and confirming removes it.
- **AC-06.2** **Given** an item has a reservation in any state, **When** I try to delete it, **Then** I am advised to unlist it instead. The item, reservations and reviews are preserved.
- **AC-06.3** **Given** someone else owns the item, **When** I try to delete it, **Then** the request is refused and the item remains.

### US-07 — All-time totals

As a student, I want cumulative counts by role to understand my borrowing and lending activity.

- **AC-07.1** **Given** several pages of records across all three statuses, **When** I view role statistics and the lending total in My Listings, **Then** totals cover all my records for each role. Only completed loans count toward the lending total. Empty counts are zero.
- **AC-07.2** **Given** I am signed out or try to specify another user, **When** I request statistics, **Then** I cannot read another user's figures.

## 5. Out of scope

Keep the existing return confirmation process. Exclude payments, automatic expiry, relocating review forms, bulk deletion and archiving. History shows current item titles and display names.

## 6. Technical assessment

### 6.1. Impact by layer

| Layer | Impact |
|---|---|
| Database | Reuse existing indexes, statuses and availability fields without migration. Deletes cascade from items to reservations and from reservations to reviews. |
| Business model | Services authorize the current user. Deletion and booking creation lock the same item. Check for history while holding the lock. |
| API | Add protected GET endpoints `/reservations/history`, `/reservations/stats` and `/items/mine`. Return 200 for reads and updates, 204 for deletion, 401 for failed authentication, 403 for forbidden actions, 404 for missing resources, 409 for conflicts and 422 for invalid input. |
| Authorization | Derive identity from `CurrentUser`. Role selects how the current user participated. Clients cannot query an arbitrary account. |
| Frontend | Add `/my-loans`, `/my-listings`, edit and confirmation pages. Use the API client and retain existing detail actions. |
| Missing prerequisites | Reservations store no historical rate. Without payment data or market reference prices, earnings and savings cannot be calculated reliably. |

### 6.2. Risks

Enforce permissions on the backend even when buttons are hidden. Filter before pagination and join display names to avoid per-row queries. Service protection covers application deletes. Direct database deletes still carry a cascade risk.

### 6.3. Effort estimate

L. Work spans both applications, queries, concurrent deletion safeguards, management forms, permission checks and regression tests.

## 7. Options and trade-offs

| Question | Option A | Option B | Decision and rationale |
|---|---|---|---|
| Reservation actions | Handle directly on the dashboard to reduce navigation | Send all actions to the detail page for fewer entry points | |
| Earnings | Count loans only, with no migration | Store price snapshots, leaving older records without rates | |
| Deletion | Block deletion of items with history for a simple rule | Archive records to preserve history, requiring a new state | |
| Unlisting | Hide items in the catalog but keep direct links | Continue displaying unavailable items in the catalog | |

## 8. MVP and future iterations

- **MVP** US-01 through US-07.
- **V2** US-08. Capture rates when reservations are created. Identify historical records with missing prices and label estimates separately.
- **Later** US-09. Evaluate savings once a reliable reference price is available.

## 9. Open questions

How should V2 handle older records, choose reference prices and distinguish payments from estimates? See the [implementation plan](plan.md) for first-release decisions.
