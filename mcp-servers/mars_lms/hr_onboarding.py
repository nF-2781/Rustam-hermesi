"""Branch-scoped staff onboarding with a one-use local operator approval."""

import getpass
import hashlib
import json
import os
import re
import secrets
import time
from pathlib import Path

from scoped_client import DEFAULT_API_URL, LMSClient

STAFF_PATH = "/api/branch/staff-accounts"
ROLES = {"mentor", "tutor", "intern"}
ACTOR_ROLES = {"admin", "bm"}
APPROVAL_TTL = 900
ROOT = Path(__file__).resolve().parents[2]
APPROVAL_DIR = Path.home() / ".mars-hr-approvals" / hashlib.sha256(
    os.fsencode(os.path.normcase(ROOT))
).hexdigest()[:16]


def validate(fields):
    missing = [name for name in ("branch_id", "role", "firstname", "lastname", "phone")
               if not fields.get(name, "").strip()]
    invalid = []
    if fields.get("branch_id") and not re.fullmatch(r"[a-fA-F0-9]{24}", fields["branch_id"]):
        invalid.append("branch_id")
    if fields.get("role") and fields["role"] not in ROLES:
        invalid.append("role")
    phone = fields.get("phone", "")
    if phone and not re.fullmatch(r"\+?[0-9]{9,15}", phone):
        invalid.append("phone")
    email = fields.get("email", "")
    if email and (len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email)):
        invalid.append("email")
    for name in ("firstname", "lastname"):
        value = fields.get(name, "")
        if len(value) > 100 or any(ord(char) < 32 for char in value):
            invalid.append(name)
    return {"missing": missing, "invalid": invalid}


def approve(directory, fields, password):
    checks = validate(fields)
    if checks["missing"] or checks["invalid"]:
        raise ValueError("Incomplete or invalid onboarding fields")
    if len(password) < 8 or len(password) > 72 or not password.strip():
        raise ValueError("Enter a password between 8 and 72 characters")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    cutoff = time.time() - APPROVAL_TTL
    for previous in directory.iterdir():
        if re.fullmatch(r"\.?[a-f0-9]{32}(?:\.[a-f0-9]{16})?", previous.name):
            try:
                if previous.stat().st_mtime < cutoff:
                    previous.unlink()
            except FileNotFoundError:
                pass
    reference = secrets.token_hex(16)
    with _approval_file(directory / reference) as stream:
        json.dump({"fields": fields, "password": password, "expires": time.time() + APPROVAL_TTL}, stream)
    return reference


def _approval_file(path):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    return os.fdopen(descriptor, "w", encoding="utf-8")


def _take(path):
    claimed = path.with_name(f".{path.name}.{secrets.token_hex(8)}")
    path.rename(claimed)
    try:
        return json.loads(claimed.read_text(encoding="utf-8"))
    finally:
        claimed.unlink()


class StaffOnboarding:
    def __init__(self, settings, directory=APPROVAL_DIR, transport=None):
        self.settings = settings
        self.directory = directory
        self.transport = transport

    async def _verified_branch(self):
        # Isolate this identity from the general login tool and pin the write destination.
        api = LMSClient(DEFAULT_API_URL, transport=self.transport)
        role = self.settings.get("MARS_ROLE") or "admin"
        if role not in ACTOR_ROLES:
            return None, None, LMSClient.error(403, "Operator LMS role is not allowed for HR onboarding")
        login = await api.login(self.settings.get("MARS_PHONE") or self.settings.get("MARS_EMAIL") or "",
                                self.settings.get("MARS_PASSWORD", ""), role)
        if not login["success"] or login.get("role") not in ACTOR_ROLES:
            return None, None, LMSClient.error(login["status"], "Authorized LMS login required")
        context = await api.get("/api/branch/me")
        body = context.get("data")
        branch = body.get("branch") if isinstance(body, dict) else None
        branch_id = (branch.get("_id") or branch.get("id")) if isinstance(branch, dict) else None
        if not context["success"] or not isinstance(branch_id, str) or not re.fullmatch(r"[a-fA-F0-9]{24}", branch_id):
            return None, None, LMSClient.error(403, "Authenticated branch could not be verified")
        return api, branch_id.lower(), None

    async def list_accounts(self, branch_id):
        api, actual, error = await self._verified_branch()
        if error:
            return error
        if branch_id.lower() != actual:
            return LMSClient.error(403, "Requested branch differs from authenticated branch")
        response = await api.get(STAFF_PATH)
        if not response["success"]:
            return LMSClient.error(response["status"], "LMS staff roster could not be read")
        body = response.get("data")
        accounts = next((body[key] for key in ("accounts", "staff", "staffAccounts", "data")
                         if isinstance(body, dict) and isinstance(body.get(key), list)), None)
        if accounts is None:
            return LMSClient.error(502, "Staff roster response shape was not recognized")
        counts = {}
        for row in accounts:
            role = row.get("role") if isinstance(row, dict) else None
            role = role if isinstance(role, str) and role in ROLES | {"admin", "owner", "bm", "auditor"} else "unknown"
            counts[role] = counts.get(role, 0) + 1
        return {"success": True, "status": response["status"], "data": {"branch_id": actual, "sample_by_role": counts}}

    async def create(self, approval_id):
        if not re.fullmatch(r"[a-f0-9]{32}", approval_id):
            return LMSClient.error(400, "A local operator approval reference is required")
        path = self.directory / approval_id
        if not path.is_file():
            return LMSClient.error(404, "Approval is missing or has already been used")
        api, branch_id, error = await self._verified_branch()
        if error:
            return error
        try:
            approval = _take(path)
            fields = approval["fields"]
            password = approval["password"]
            checks = validate(fields)
            if (checks["missing"] or checks["invalid"] or not isinstance(password, str)
                    or not 8 <= len(password) <= 72 or not password.strip()):
                return LMSClient.error(400, "Approval payload is invalid")
            if not time.time() < approval["expires"] <= time.time() + APPROVAL_TTL:
                return LMSClient.error(410, "Approval expired")
        except (OSError, TypeError, ValueError, KeyError, AttributeError):
            return LMSClient.error(409, "Approval could not be claimed")
        if fields["branch_id"].lower() != branch_id:
            return LMSClient.error(403, "Approved branch differs from authenticated branch")

        payload = {key: fields[key] for key in ("role", "firstname", "lastname", "phone", "email") if fields.get(key)}
        payload["password"] = password
        response = await api.create_staff_account(payload)
        if response["success"] and response["status"] == 201:
            return {"success": True, "status": 201, "message": "Staff account created", "data": {
                "approval_id": approval_id, "branch_id": branch_id, "role": fields["role"],
            }}
        status = response["status"]
        if status == 409:
            return LMSClient.error(409, "An account conflicts with this request. Verify the existing account.")
        if status is None or status >= 500 or response["success"]:
            return LMSClient.error(status, "Creation outcome uncertain. Check LMS before approving a retry.")
        return LMSClient.error(status, "LMS rejected creation. Verify permissions and fields before a new approval.")


def register_hr_tools(mcp, settings, result, *, allow_account_access):
    @mcp.tool()
    async def validate_staff_onboarding(branch_id: str = "", role: str = "", firstname: str = "",
                                        lastname: str = "", phone: str = "", email: str = ""):
        """Return missing and invalid field names. This does not accept a password or create an account."""
        checks = validate({"branch_id": branch_id.strip(), "role": role.strip(), "firstname": firstname.strip(),
                           "lastname": lastname.strip(), "phone": phone.strip(), "email": email.strip()})
        return result({"success": True, "status": 200, "data": {**checks, "roles": sorted(ROLES)}})

    if not allow_account_access:
        return
    workflow = StaffOnboarding(settings)

    @mcp.tool()
    async def list_staff_accounts(branch_id: str):
        """Read a sample count by role for the authenticated branch. Private fields are omitted."""
        return result(await workflow.list_accounts(branch_id))

    @mcp.tool()
    async def create_staff_account(approval_id: str):
        """Create exactly the account in a one-use local operator approval. Never accept a password in chat."""
        return result(await workflow.create(approval_id))


def main():
    fields = {key: input(f"{label}: ").strip() for key, label in
              (("branch_id", "LMS branch ID"), ("role", "Role (mentor, tutor, intern)"),
               ("firstname", "First name"), ("lastname", "Last name"),
               ("phone", "Phone"), ("email", "Email (optional)"))}
    checks = validate(fields)
    if checks["missing"] or checks["invalid"]:
        raise SystemExit(f"Missing: {checks['missing']}; invalid: {checks['invalid']}")
    password = getpass.getpass("Initial LMS password: ")
    if password != getpass.getpass("Confirm initial password: "):
        raise SystemExit("Passwords do not match")
    if input("Type APPROVE to authorize this single LMS creation: ") != "APPROVE":
        raise SystemExit("Cancelled")
    try:
        reference = approve(APPROVAL_DIR, fields, password)
    except ValueError as error:
        raise SystemExit(str(error)) from None
    print(f"Approval ID: {reference} (expires in 15 minutes)")


if __name__ == "__main__":
    main()
