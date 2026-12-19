# Feature specification — Lender reviews after completed loans

**Status** Confirmed

**Author** GearShare project team, with drafting assistance from Codex

**Date** 2026-12-11

## 1. Problem

In the course survey, 6 out of 10 users said they would hesitate to borrow from a stranger. Prospective borrowers find it hard to judge a lender's reliability. Several owners also said that successful loans do little to build trust for the next one.

## 2. Hypothesis and metrics

Seeing feedback from a lender's previous loans on the item page should make people less hesitant to borrow from unfamiliar owners. After release, repeat the survey with users who have seen the page. Record the sample size and compare the proportion who would hesitate with the course baseline of 6/10. A lower proportion supports the hypothesis.

## 3. Users affected

- Owners confirm returns and build a reputation through actual loans.
- Borrowers share feedback when a loan ends.
- Prospective borrowers check the lender's reputation before booking.

## 4. User stories and acceptance criteria

Each row follows Given / When / Then. All website copy is in English.

### US-01 — Owners complete loans

As an owner, I want to confirm a return so that the borrower can review the experience.

| ID | Given | When | Then |
|---|---|---|---|
| AC-01.1 | I own the item and the reservation is active | I select “Complete loan” | The reservation shows “Completed” |
| AC-01.2 | I am signed out | I try to complete a loan | I am asked to sign in and the status stays unchanged |
| AC-01.3 | I am signed in as someone other than the owner | I try to complete the loan | The action is refused and the status stays unchanged |
| AC-01.4 | I own the item and the reservation is cancelled or completed | I try to complete it | Both states prevent completion and the original status remains |
| AC-01.5 | I am signed in and the reservation does not exist | I try to complete it | I see a message that the reservation could not be found |

### US-02 — Borrowers leave reviews

As a borrower, I want to rate a completed loan and choose whether to add a comment.

| ID | Given | When | Then |
|---|---|---|---|
| AC-02.1 | I borrowed the item and have yet to review the completed loan | I submit an integer rating from 1 to 5 | The review is saved and confirmed, with or without a comment |
| AC-02.2 | I am signed out | I submit a review | I am asked to sign in and no review is created |
| AC-02.3 | I am signed in as someone other than the borrower | I submit a review | The submission is rejected and no review is created |
| AC-02.4 | I am the borrower and the reservation is active or cancelled | I submit a review | Both states prevent submission |
| AC-02.5 | The reservation already has a review | I submit again | The original review remains the only one |
| AC-02.6 | The loan is eligible for review | I submit 0, 6 or a non-integer | I am asked for an integer from 1 to 5 and no review is created |
| AC-02.7 | I am signed in and the reservation does not exist | I submit a review | I see a missing reservation message and no review is created |
| AC-02.8 | I have submitted a review | I try to edit its rating or text | Both remain unchanged |

### US-03 — Visitors see a lender's reputation

As a visitor, I want to see the owner's track record across all items on an item page so that I can decide whether to borrow.

| ID | Given | When | Then |
|---|---|---|---|
| AC-03.1 | The owner's camera has ratings of 4 and 5 and their tent has no reviews | A visitor opens the tent page | “Lender rating: 4.5/5 · 2 reviews” appears without signing in |
| AC-03.2 | Only other owners have reviews | A visitor opens this owner's item page | “No reviews yet” appears without an average |
| AC-03.3 | A borrower has just submitted a review | A visitor reopens another item by the same owner | The average and count include the new review |

## 5. Out of scope

Editing reviews, rating borrowers, content moderation and comment lists are excluded.

## 6. Technical assessment

All paths are relative to the repository root.

| Layer | Current state and impact |
|---|---|
| Database | `backend/app/models/reservation.py` already allows `terminee`. Add a review table and migration with a named foreign key to reservations, a unique constraint for one review per reservation and an integer rating with a range check of 1–5. |
| Services and authorization | The access check in `backend/app/services/reservation.py` allows both parties. Completion requires the owner and an active loan. Reviews require the borrower and a completed loan. Use the verified identity. |
| API and missing prerequisites | Updates in `backend/app/routers/reservations.py` currently only cancel loans. Add completion and review endpoints. Return 200 on completion, 201 on review creation, 401 for missing authentication, 403 for insufficient permissions, 404 for a missing reservation, 409 for a state conflict and 422 for an invalid rating. |
| Reads and frontend | Extend the item response in `backend/app/schemas/item.py`, which already includes the owner, with a review count and average. Show the English summary and eligible actions in `frontend/app/templates/items/detail.html`. |

**Risks** Concurrent submissions could inflate counts. Enforce uniqueness in the database. Preserve historical reservation states during migration. Aggregate by owner without loading each item and review individually.

**Effort** M. The work spans reservation transitions, review storage and permissions, reputation statistics and the full item detail flow.

## 7. Options and trade-offs

| Question | Options and effects | Decision and rationale |
|---|---|---|
| Whose reputation? | Aggregating by owner shows experience across items. Item-level ratings describe individual items. | Aggregate by owner to help visitors judge reliability. |
| When does a loan end? | Manual confirmation reflects actual returns. Automatic expiry saves a step but may precede return. | Only the owner confirms the return because the item may still be out when the booking expires. |
| Who can review and edit? | Locking one review per completed loan prevents double counting. Editing would allow corrections. | Only the borrower may review once. Lock submissions so each loan affects reputation once. |
| How is feedback collected? | Integer ratings from 1 to 5 are comparable. Optional text adds context. Requiring text adds effort. | Use an integer rating from 1 to 5 with optional text for context. |
| When is the summary calculated? | Computing on read keeps results consistent. Storing aggregates makes reads cheaper but requires synchronization. | Calculate the average and count on each detail request so every item reflects new feedback immediately. |

## 8. MVP and future iterations

The MVP includes US-01 through US-03. Owners complete loans, borrowers leave reviews and visitors see the owner's reputation on item pages. Revisit public visibility and moderation if a comment list is introduced.

## 9. Open questions

The project owner has confirmed these decisions and their rationale. The MVP scope is settled.
