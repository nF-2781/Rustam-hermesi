"""mars-cfo smoke test: real MCP tool chaqiruvlari.

Ishlatish:
    MARS_BACKEND_URL=http://127.0.0.1:7000 \
    MARS_PHONE=998990000777 MARS_PASSWORD=SmokeCfo123! \
    MARS_APPROVAL_TOKEN=smoke-approval-token \
    python smoke_cfo.py

Chiqish: login -> auth_me -> salary_create x2 -> payroll_month_summary -> payroll_check
"""
import os
import sys

os.environ.setdefault("MARS_BACKEND_URL", "http://127.0.0.1:7000")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import server_fastmcp as s  # noqa: E402

PHONE = os.environ.get("MARS_PHONE", "998990000777")
PASSWORD = os.environ.get("MARS_PASSWORD", "SmokeCfo123!")
APPROVAL = os.environ.get("MARS_APPROVAL_TOKEN", "smoke-approval-token")
MONTH = os.environ.get("MARS_MONTH", "2026-12")

print("backend:", s.BACKEND_BASE_URL)
print("\n[1] login(role=financeManager)")
print(s.login(PHONE, PASSWORD, "financeManager"))

print("\n[2] auth_me() -> GET /api/auth/me")
print(s.auth_me())

print("\n[3] salary_create(salary, 6 000 000, paid) -> POST /api/finance/salaries")
print(s.salary_create(
    salary_type="salary",
    amount=6000000,
    employee_name="Smoke Mentor",
    role="mentor",
    month=MONTH,
    status="paid",
    approval_token=APPROVAL,
))

print("\n[4] salary_create(penalty, 200 000, pending) -> POST /api/finance/salaries")
print(s.salary_create(
    salary_type="penalty",
    amount=200000,
    employee_name="Smoke Mentor",
    role="mentor",
    month=MONTH,
    status="pending",
    description="Kechikish",
    approval_token=APPROVAL,
))

print(f"\n[5] payroll_month_summary('{MONTH}') -> GET /api/finance/salaries")
print(s.payroll_month_summary(MONTH))

print(f"\n[6] payroll_check('{MONTH}') -> GET /api/finance/salaries")
print(s.payroll_check(MONTH))
