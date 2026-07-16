# Functional architecture

## Actors

| Actor | Responsibility |
| --- | --- |
| Compliance Lead | Triages changes, confirms control links and department routing, reviews gaps, accepts/rejects recommendations, drives the lifecycle to compliant |
| Control Owner | Works remediation tasks assigned to them, records evidence, updates task status |
| Compliance Team Manager | Supervises a compliance team: reviews team roster and per-person workload, runs a random quality-assurance sample of completed work, and clears overdue/blocked tasks and pending decisions (read-only oversight) |
| Internal Auditor | Independent third-line assurance: exception testing, random sample-based vouching of changes and review of the audit trail (strictly read-only) |
| Department compliance teams | Clearing Compliance, Markets Compliance, Central Compliance - notified when a change or task lands on their department |
| System (automated) | Polls FCA sources, dedupes, scores changes (Tier 1), drafts assessments and gap analyses (Tier 2), routes departments |

## Capability map

```mermaid
flowchart TB
  subgraph monitor [Monitor]
    M1[Poll FCA RSS and pages]
    M2[Dedupe by content hash]
    M3[Manual change entry]
  end
  subgraph assess [Assess]
    A1[Tier 1 semantic scoring vs control library]
    A2[Tier 2 LLM impact assessment]
    A3[Human confirm or reject control links]
  end
  subgraph align [Align]
    L1[Route to departments and compliance teams]
    L2[Confirm or override routing]
  end
  subgraph gap [Identify gaps and recommend]
    G1[Gap items - process, workflow, tooling, control]
    G2[Recommendations with effort estimates]
    G3[Accept, edit or reject recommendations]
  end
  subgraph remediate [Remediate]
    R1[Auto-create pre-assigned tasks from accepted recommendations]
    R2[Task board - open to done or waived]
    R3[Compliant gating - all tasks closed]
  end
  subgraph audit [Audit and report]
    D1[Append-only audit trail]
    D2[Gap register with filters]
    D3[Notifications per department]
    D4[LLM token and cost log]
  end
  monitor --> assess --> align --> gap --> remediate
  assess -.-> audit
  align -.-> audit
  gap -.-> audit
  remediate -.-> audit
```

## Capability to module mapping

| Capability | App module | UI surface |
| --- | --- | --- |
| Monitor | `src/ingestion.py` | Sources page, Inbox |
| Assess (Tier 1) | `src/matching.py` | Change detail - Assessment tab |
| Assess (Tier 2) | `src/assessment.py` | Change detail - Assessment tab |
| Align | `src/alignment.py` | Change detail - Departments tab |
| Gaps and recommendations | `src/alignment.py`, `src/assessment.py` | Change detail - Gaps tab, Gap register |
| Remediate | `src/workflow.py` | Change detail - Tasks tab, Remediation board |
| Audit | `src/db.py` (`audit_events`, `notifications`, `ai_usage`) | Change detail - Audit tab, sidebar |
| Oversight & assurance | reads across all `src` modules (no writes) | Compliance dashboard, Team manager, Internal audit |

## Departments modelled (commodities broker/clearer organisation)

Business segments: Clearing; Agency & Execution - Energy; Agency & Execution -
Securities & Prime Services; Market Making; Hedging & Investment Solutions.

Support/control functions: Operations & Settlements; Treasury & Client Assets; Risk;
Compliance & Financial Crime; Regulatory Reporting; Technology.

Each department carries a responsible compliance team, keyword tags and a routing
embedding. Controls in the library are owned by a department, which is how accepted
recommendations arrive pre-assigned.
