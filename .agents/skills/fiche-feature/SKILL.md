---
name: fiche-feature
description: >-
  Define the scope of a new GearShare feature and write its specification before planning implementation.
  Use this skill for requirements discovery, feature specifications and product requirements documents (PRDs).
  An example request is "We want to add reviews. Can you write a specification?"
---

# Writing a feature specification

1. Before drafting, ask short questions in batches and wait for the user's answers before continuing.
   Cover the problem, supporting evidence, users affected, rejection cases and exclusions. Reuse answers already given.
2. Follow the paths in `AGENTS.md` to read the relevant models, services and routes. Base the technical
   assessment on those files and explicitly identify prerequisites missing from the current code.
3. Use `docs/templates/fiche-feature.md` and save the specification as a draft in
   `docs/features/<nom>/fiche.md`.
4. In "Options and trade-offs", describe the alternatives and their effects. Leave "Decision and rationale" for the user to fill in.
5. Include at least one rejection criterion for each user story. Give every criterion a stable identifier
   such as `AC-01.1` for traceability in the implementation plan.
6. Use Given / When / Then to describe observable outcomes. Put routes and HTTP status codes in the
   technical assessment and implementation plan.
7. Define measurable indicators for the hypothesis, list the stories in the MVP and record outstanding issues under "Open questions".
