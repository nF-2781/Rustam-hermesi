# HR API Contracts

| Tool | Operation | Output |
|---|---|---|
| `validate_staff_onboarding` | Local validation | Missing and invalid field names |
| `list_staff_accounts` | `GET /api/branch/staff-accounts` | Counts by role for returned rows |
| `create_staff_account` | `POST /api/branch/staff-accounts` | Confirmation on HTTP 201 |

Staff read and write perform a dedicated LMS login and verify the LMS branch
through `GET /api/branch/me`. The actor must have the admin or bm role. New
accounts can have mentor, tutor or intern roles. The initial version leaves group
assignment to a separate human workflow.

## Operator Approval

From the repository root, run the following with the same OS account that runs
Hermes.

```powershell
.\mcp-servers\mars_lms\.venv\Scripts\python.exe .\mcp-servers\mars_lms\hr_onboarding.py
```

Enter the branch and staff details, set the initial password at the hidden prompt,
and type APPROVE after reviewing the entries. Pass only the approval ID to mars-hr.
The local approval is bound to this checkout and lasts 15 minutes. It is stored
temporarily under the operator's private home directory and removed when claimed.
Expired approval files are also removed when the operator prepares another approval.
If you abandon a request, you can remove its local file immediately. Only run this on a
trusted OS account with a private home directory. The same account can access its
own files and environment. The approval authorizes one POST attempt. Reconcile
uncertain outcomes in the LMS before creating a new approval.
