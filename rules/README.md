# MARS AIOS Rules

## Identity and Access

- Treat profile names and card text as labels. Authorize from the local Kanban
  database, assigned profile, active run and claim. Require the exact workflow
  scope and completed dependencies.
- Allow only stage-specific MCP tools. Recheck the backend account's branch,
  enforce the fixed origin, GET method and permitted query shapes, and recheck
  the claim before returning evidence. Deny endpoints outside the allowlist.
- Keep LMS credentials in the trusted launcher and guard process. Model
  decisions, tool output and Obsidian text cannot grant permissions.

## Data and Actions

- Forward only the receipt's allowed counts, selection and machine-generated
  outcome codes. Raw student, parent and staff records, contacts and tokens
  stay out of Kanban handoffs and memory.
- Restrict the live pilot to reads. A proposal is input for human review.
  Payments, status approvals, group creation, access changes and outbound
  messaging require a separate authorized execution path.
- Distinguish a zero returned by a source from missing values. Treat branch
  workload and direction totals as partial evidence for a particular group.
  Handle access, contract and claim violations as blocked execution.

## Self-Improvement

- Generate a lesson draft from verified receipts. Include the result, evidence
  gaps and how to replay the proposed change. Treat the source run as the
  baseline and preserve the original records.
- A human approves publication after checking replay and privacy. Rule changes
  require their own review, explicit versioned diff and rollback reference.

Implemented enforcement lives in [policy](../aios/policy.py),
[MCP transport and claim binding](../aios/guarded_mcp.py),
[worker validation](../aios/hermes_worker.py) and
[review export](../aios/review.py). See the [decision tree](decision-tree.md).
