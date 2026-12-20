# Implementation plan — <feature name>

> Copy this template to `docs/features/<nom-feature>/plan.md`. Base the MVP plan on the confirmed specification.
> Each step should be independently implementable, testable and reviewable while keeping the application runnable.

**Feature specification** [fiche.md](fiche.md)

**Status** Draft / Confirmed / In progress / Delivered

## 1. Scope

- User stories covered by this plan (US-01, US-02, etc.)
- Work deferred to later iterations

## 2. Decisions

Summarize the decisions from section 7 of the specification and technical choices made during planning, such as route names, where rules belong and the migration strategy.

- ...

## 3. Implementation steps

Each step corresponds to a complete commit or PR. Address prerequisites first, then the database, business layer, API and frontend in that order.

### Step 1 — <title>

- **Goal** Describe the goal in one sentence.
- **Files**
  - `backend/app/...`
- **Changes**
  - ...
- **Tests to write**
  - `test_ac_01_2_...` and the behavior it verifies.
- **Acceptance criteria covered** AC-01.2
- **Verification** Provide commands or requests to confirm completion.

  ```bash
  docker compose run --rm backend pytest -k ...
  ```

### Step 2 — <title>

...

## 4. Acceptance criteria and tests

List every acceptance criterion from the specification. An empty test cell indicates that the criterion has yet to be delivered.

| Acceptance criterion | Test | Step |
|---|---|---|
| AC-01.1 | `test_ac_01_1_...` | 3 |
| AC-01.2 | | |

## 5. Migration and rollback

- Can `downgrade` reverse the migration? How will it affect existing data?
- How can the feature be withdrawn after deployment?

## 6. Manual acceptance

Verify the following steps in a browser before declaring the feature complete.

1. ...
