---
name: hr-staff-onboarding
description: Collect missing MARS LMS staff intake fields and route an approved hire for one-time account creation.
---
# HR Staff Onboarding

Use for an account for an already approved hire. Call validate_staff_onboarding
with available intake fields. Ask focused follow-up questions using the returned
missing and invalid field names. Supported roles are mentor, tutor and intern.
Email is optional. An elevated role, group assignment, or personnel decision
requires a separate human workflow.

The operator runs the local approval CLI documented in the HR API contract from
the same OS account and checkout as the MCP process. The CLI handles the initial
password without printing it. Only the parent HR profile accepts the resulting
short-lived approval reference. Exclude credentials, private data and approval
references from reports, child contexts and memory. For an uncertain write outcome,
check the LMS with the responsible operator before a new approval.
