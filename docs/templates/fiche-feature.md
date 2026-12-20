# Feature specification — <feature name>

> Copy this template to `docs/features/<nom-feature>/fiche.md`. Sections 1–5 explain the need and its rationale.
> Sections 6–8 record costs and decisions. Put implementation details in the implementation plan.

**Status** Draft / Confirmed

**Author**

**Date**

## 1. Problem

- What difficulty does the user face?
- What evidence shows that this problem exists?

## 2. Hypothesis and metrics

> *If we make [change], then [users] will [expected behavior].*

- **Metrics** What data will tell us whether the hypothesis holds?

## 3. Users affected

- Role 1 (e.g. borrower) and their goal
- Role 2 and their goal

## 4. User stories and acceptance criteria

Write each story as *As a [role], I want to [action] so that [benefit]*.
Describe observable outcomes using *Given / When / Then*. **Include rejection cases**
such as missing authentication, insufficient permissions, missing resources, duplicate submissions or invalid data.

### US-01 — <title>

As a ..., I want to ... so that ...

```text
AC-01.1  Given ...
         When  ...
         Then  ...

AC-01.2  Given ...
         When  ...
         Then  ...
```

### US-02 — <title>

...

## 5. Out of scope

- List what this release deliberately excludes.

## 6. Technical assessment

### 6.1. Impact by layer

| Layer | Impact |
|---|---|
| Database (tables, constraints, migrations) | |
| Business model (rules and where validation belongs) | |
| API (routes and status codes) | |
| Authorization (roles and permissions) | |
| Frontend (pages and forms) | |
| Prerequisites missing from the current system | |

### 6.2. Risks

- Security
- Existing data
- Performance

### 6.3. Effort estimate

Choose S / M / L and explain why.

## 7. Options and trade-offs

Use one row per major choice. Leave the final column for the user.

| Question | Option A | Option B | Decision and rationale |
|---|---|---|---|
| | | | |

## 8. MVP and future iterations

- **MVP** is the smallest release that can test the hypothesis. List its user stories.
- **V2**
- **Later / backlog**

## 9. Open questions

- ...
