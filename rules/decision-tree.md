# MARS AIOS Decision Tree

## Live Group Feasibility

```mermaid
flowchart TD
    A["Read Kanban task, run and claim"] --> B{"Valid identity, role, scope and dependencies?"}
    B -- "No" --> X["Block execution"]
    B -- "Yes" --> C{"Matching LMS branch and allowlisted GET?"}
    C -- "No" --> X
    C -- "Yes" --> D{"Valid typed evidence?"}
    D -- "No" --> X
    D -- "Yes" --> E{"Demand reaches threshold and room and mentor evidence covers the exact slot?"}
    E -- "No" --> F["Record defer with reasons"]
    E -- "Yes" --> G["Record proposal for human review"]
    F --> H["Generate lesson draft from verified receipts"]
    G --> H
    H --> I["Human reviews replay evidence and decides publication"]
```

The deployed workload endpoint supplies branch totals; the live guard projects
them as insufficient evidence for dated room and mentor availability. This
source can reach the defer branch. Group creation is outside the pilot.

## Improvements

| Condition | Decision |
| --- | --- |
| Receipt missing, expired claim or scope mismatch | Block and inspect the source or identity. |
| Missing, incomplete or below-threshold evidence | Record a scoped defer with stable reason codes. |
| Repeated gap across comparable runs | Draft a proposed check with the source run as baseline. |
| Replay fails or evidence is unclear | Preserve the baseline and return the draft for revision. |
| Reviewer accepts replay and privacy | Publish the approved lesson through the operator; review policy changes separately. |
