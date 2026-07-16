# Process workflows

## Change lifecycle state machine

```mermaid
stateDiagram-v2
  [*] --> new: detected or entered
  new --> relevant: Compliance Lead triage
  new --> not_applicable: not applicable
  relevant --> assessing: run assessment
  relevant --> not_applicable
  assessing --> reviewing: assessment reviewed
  assessing --> not_applicable
  reviewing --> in_progress: all recommendations reviewed and tasks created
  reviewing --> not_applicable
  in_progress --> closed: all tasks done or waived
  not_applicable --> new: reopen
  closed --> [*]
```

Gates enforced by the app:

- `reviewing -> in_progress` is blocked while any recommendation is still `proposed`.
- `in_progress -> closed` is blocked while any task is not `done` or `waived`.

## Triage, assessment and alignment swimlane

```mermaid
flowchart TB
  subgraph sys [System]
    S1[Poll FCA sources] --> S2[Dedupe and store change]
    S2 --> S3[Tier 1 semantic scoring]
    S3 --> S4{Score above threshold?}
    S4 -->|yes| S5[Tier 2 LLM assessment draft]
    S4 -->|no| S6[Mark low priority]
    S5 --> S7[Draft department routing, gaps, recommendations]
  end
  subgraph lead [Compliance Lead]
    C1[Review inbox] --> C2[Triage change]
    C2 --> C3[Confirm or reject control links]
    C3 --> C4[Confirm or override department routing]
    C4 --> C5[Review gaps - accept, edit or reject recommendations]
  end
  subgraph dept [Department compliance team]
    D1[Receive notification] --> D2[Review what landed on the department]
  end
  subgraph owner [Control Owner]
    O1[Receive pre-assigned task]
  end
  S2 --> C1
  S7 --> C3
  C4 -->|confirmed| D1
  C5 -->|accepted| O1
```

## Gap to recommendation to task flow

```mermaid
flowchart LR
  G[Gap identified - process, workflow, tooling or control] --> R[Recommendation proposed with effort estimate]
  R --> DEC{Compliance Lead review}
  DEC -->|accept| T[Task auto-created, pre-assigned to department head]
  DEC -->|edit| R
  DEC -->|reject with reason| X[Recommendation rejected - gap closed if no other open recommendation]
  T --> P[Owner progresses task]
  P --> DONE[Task done with evidence]
  DONE --> GC[Gap closed]
```

## Remediation task flow

```mermaid
stateDiagram-v2
  [*] --> open: created from accepted recommendation or ad hoc
  open --> in_progress: owner starts work
  in_progress --> blocked: dependency or issue
  blocked --> in_progress: unblocked
  in_progress --> done: evidence recorded
  open --> waived: waived with reason by Compliance Lead
  done --> [*]
  waived --> [*]
```

Every transition in these flows writes an `audit_events` row (actor, action, timestamp,
detail), giving the full trail shown on the change's Audit tab.
