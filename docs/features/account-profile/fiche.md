# Feature specification — Account & Profile

**Status** Confirmed

**Author** GearShare project team, with drafting assistance from Codex

**Date** 2026-12-19

## 1. Problem

Students cannot update their public display name or change their password after registration. Multiple accounts can register the same name. Since item pages show only that name, borrowers cannot distinguish owners with identical names. Users want to change names at any time while retaining ownership of their items, reservations and reviews.

The registration form, user table constraints, authentication routes and item detail template provide evidence. No production duplicate counts or user survey results are available yet.

## 2. Hypothesis and metrics

A single account page with two separate forms should let students manage names and passwords independently. Invite five participants. Count how many can change their name and verify it on an item page without help, then how many can change their password and sign back in unaided. Target at least four successes per task. Migration acceptance also requires zero duplicate groups, ownership mismatches or unrecorded automatic renames.

## 3. Users affected

- Registered owners and borrowers manage their own profiles and passwords. One account can play both roles.
- New users choose a unique display name at registration and receive a permanent identity.
- Visitors recognize owners by name. Maintainers can inspect the migration's rename log.

## 4. User stories and acceptance criteria

### US-01 — Preserve identity and historical ownership

As a student, I want a stable account identity so that I can still manage my items and loan records after changing my name.

| ID | Given | When | Then |
|---|---|---|---|
| AC-01.1 | My email and display name are available | I register and sign in again | The system assigns a unique UUIDv7 that stays the same across logins |
| AC-01.2 | Existing accounts have items, reservations and reviews | The upgrade completes | Each account has one UUIDv7 and historical ownership, ratings and permissions are preserved |
| AC-01.3 | Legacy names collide after trimming and case folding | The upgrade completes | The earliest registrant keeps the name. Others get unique suffixes. The log records each affected identity and both names |
| AC-01.4 | Someone tries to supply or replace an account identity | They add identity fields during registration or an account update | The request is rejected and no account is created or changed |
| AC-01.5 | Someone else uses a display name | I register a case or surrounding whitespace variant | I see a name conflict and no account is created |

### US-02 — View an account and change its display name

As a signed-in user, I want to change my public display name whenever I like so that others see my current name.

| ID | Given | When | Then |
|---|---|---|---|
| AC-02.1 | I am signed in | I open “Account” | I see my read-only email and editable display name. The page identifies me by name |
| AC-02.2 | I have items and reservations | I save an available name and reopen my account and item pages | The new name is trimmed with casing preserved. Identity, permissions and reviews stay unchanged |
| AC-02.3 | I already use this name | I save it again or change only the case | The save succeeds and displays my chosen casing |
| AC-02.4 | A name is taken or several users request it concurrently | I submit a rename | At most one person gets the name. Others see a conflict and keep their original profiles |
| AC-02.5 | I am signed in | I submit a blank name, a name over 80 characters or an extra email field | I see a validation error and my profile stays unchanged |
| AC-02.6 | I am signed out or my session has expired | I view or update my account | Sign-in is required. No profile is disclosed or changed |

### US-03 — Change a password and sign out everywhere

As an account holder, I want to confirm my current password before changing it and invalidate all previous sessions.

| ID | Given | When | Then |
|---|---|---|---|
| AC-03.1 | I am signed in on two devices and another user is also signed in | I enter my correct current password and a valid new password twice | Both old sessions expire. Only my new password works. The other user is unaffected |
| AC-03.2 | I am signed in | I enter the wrong current password | I see the reason. My original password and sessions still work |
| AC-03.3 | My current password is correct | I reuse it or submit a new password outside 12–128 characters | I see why the change failed. My password and sessions stay unchanged |
| AC-03.4 | The password form is open | The two new passwords differ | The page reports a mismatch without sending a change request |
| AC-03.5 | I am signed out or my session has expired | I try to change my password | Sign-in is required and the original password remains valid |
| AC-03.6 | I submit a form containing passwords | The operation succeeds or fails | Neither responses nor pages contain passwords or hashes. Password fields remain empty |

## 5. Out of scope

Email changes, sign-in by display name, password recovery, avatars, account deletion, public profiles and changes to item, reservation or review primary keys.

## 6. Technical assessment

### 6.1. Impact by layer

| Layer | Impact |
|---|---|
| Database | Change `users.id` to a UUIDv7 primary key and migrate `items.owner_id` and `reservations.borrower_id`. Reviews link through reservations. Add a unique normalized name key, session version and migration records. |
| Business model | Share validation between registration and renaming. Services check current passwords, handle uniqueness conflicts and manage password change transactions. |
| API | Keep `GET /auth/me` and add `PATCH /auth/me` and `POST /auth/me/password`. All three return 200 on success. Registration returns 201. Use 401 for authentication failure, 403 for an incorrect current password, 409 for a taken name or reused password and 422 for invalid input. |
| Authorization | Use UUIDs for JWT subjects and resource ownership. Check the session version on every authentication and reject legacy tokens. Clients cannot specify the actor. |
| Frontend | Provide two separate English forms via the API client. Compare UUIDs on item pages and display names to identify users. Distinguish registration conflicts for email and name. |
| Missing prerequisites | JWT decoding currently accepts only numeric subjects. User contracts and some tests assume integers. The system lacks a UUIDv7 generator, rename log, display name uniqueness constraint and session revocation. |

### 6.2. Risks

- The key change affects API user ID types. Everyone must sign back in after the first upgrade. Verify backups before migration and pause writes during the switch.
- Unicode casing, truncation and suffix collisions can produce duplicates. Reserve all original names before allocating replacements. Restrict the log to maintainers and never commit real account data.
- The database unique constraint settles concurrent name claims. Prevent two simultaneous password changes from both succeeding with the same old password.

### 6.3. Effort estimate

**L**. Changes to primary keys, foreign keys, authentication contracts and historical data require cross-layer regression tests and rollback rehearsals.

## 7. Options and trade-offs

Section 4 captures the user's explicit requirements. The following choices reflect the approved plan.

| Question | Option A | Option B | Decision and rationale |
|---|---|---|---|
| User ID field | Keep `id` and change only its type to minimize client changes | Rename to `user_id` and update all callers | A. Keep the field name stable |
| Automatic suffix | Start at `-2` for predictable and auditable assignments | Use a short UUID fragment, which is less readable and still requires collision checks | A. Skip occupied names in sequence |
| Release old names | Allow immediate reuse for a simple rule | Require a holding period, history and expiry rules | A. Compare current names only |

## 8. MVP and future iterations

The MVP covers US-01, US-02 and US-03. Revisit name holding periods and device management based on feedback.

## 9. Open questions

During migration rehearsals, verify the actual number of duplicates, table lock duration and how long the rename log should be retained.
