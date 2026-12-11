# MARS AIOS — API endpoint auditi

- **Sana:** 2026-12-11T15:33:10.978Z
- **Manba:** `https://mars-backend-six.vercel.app`
- **Agentlar:** 9
- **E’lon qilingan unikal endpoint:** 67
- **Statik snapshot:** 413 route, 2026-11-28T10:27:23.866Z

## Tekshiruv natijasi

- A) Statik: ✅ barcha 67 endpoint backend routerlarida mavjud

## Agentlar kesimi

| Agent | MARS roli | Capability | Endpoint |
| --- | --- | ---: | ---: |
| Atlas (`atlas`) | `mcpAnalytics` | 5 | 6 |
| Campus (`campus`) | `bm` | 8 | 20 |
| CMO (`cmo`) | `bm` | 4 | 9 |
| Guardian (`guardian`) | `parent` | 4 | 9 |
| Intern Coach (`intern-coach`) | `intern` | 3 | 8 |
| Ledger (`ledger`) | `financeManager` | 5 | 8 |
| Navigator (`navigator`) | `tutor` | 3 | 5 |
| Oracle (`oracle`) | `mentor` | 6 | 11 |
| Signal (`signal`) | `admin` | 4 | 7 |

## Endpointlar

| # | Endpoint | Agent(lar) | Live natija |
| ---: | --- | --- | --- |
| 1 | `/api/ai/analytics/branch-overview` | atlas | statik |
| 2 | `/api/ai/analytics/attendance-summary` | atlas | statik |
| 3 | `/api/ai/analytics/finance-summary` | atlas | statik |
| 4 | `/api/ai/analytics/debtors-summary` | atlas | statik |
| 5 | `/api/ai/analytics/student-performance` | atlas | statik |
| 6 | `/api/health` | atlas | statik |
| 7 | `/api/branch/me` | campus | statik |
| 8 | `/api/branch/overview` | campus, cmo, signal | statik |
| 9 | `/api/branch/groups` | campus, cmo, signal | statik |
| 10 | `/api/branch/rooms/availability` | campus | statik |
| 11 | `/api/branch/mentors/workload` | campus | statik |
| 12 | `/api/branch/workload-planning` | campus | statik |
| 13 | `/api/branch/schedule/conflicts` | campus | statik |
| 14 | `/api/branch/substitutions` | campus | statik |
| 15 | `/api/branch/attendance-risks` | campus, cmo | statik |
| 16 | `/api/branch/attendance` | campus | statik |
| 17 | `/api/branch/inactive-students` | campus, cmo, signal | statik |
| 18 | `/api/branch/students` | campus, cmo, signal | statik |
| 19 | `/api/branch/waitlist` | campus, cmo, signal | statik |
| 20 | `/api/branch/demand-stats` | campus, cmo, signal | statik |
| 21 | `/api/branch/directions` | campus, cmo | statik |
| 22 | `/api/branch/staff-accounts` | campus | statik |
| 23 | `/api/branch/mentors` | campus | statik |
| 24 | `/api/branch/audit-logs` | campus | statik |
| 25 | `/api/branch/payments` | campus, cmo, signal | statik |
| 26 | `/api/branch/expenses` | campus | statik |
| 27 | `/api/parent/me` | guardian | statik |
| 28 | `/api/parent/children/:childId/summary` | guardian | statik |
| 29 | `/api/parent/children/:childId/grades` | guardian | statik |
| 30 | `/api/parent/children/:childId/attendance` | guardian | statik |
| 31 | `/api/parent/children/:childId/homework` | guardian | statik |
| 32 | `/api/parent/children/:childId/schedule` | guardian | statik |
| 33 | `/api/parent/children/:childId/space` | guardian | statik |
| 34 | `/api/parent/children/:childId/payments` | guardian | statik |
| 35 | `/api/parent/children/:childId/notifications` | guardian | statik |
| 36 | `/api/intern/profile` | intern-coach | statik |
| 37 | `/api/intern/tasks` | intern-coach | statik |
| 38 | `/api/intern/grades` | intern-coach | statik |
| 39 | `/api/intern/leaderboard` | intern-coach | statik |
| 40 | `/api/intern/attendance` | intern-coach | statik |
| 41 | `/api/intern/group` | intern-coach | statik |
| 42 | `/api/intern/balance` | intern-coach | statik |
| 43 | `/api/intern/payments/history` | intern-coach | statik |
| 44 | `/api/finance/overview` | ledger | statik |
| 45 | `/api/finance/owner/summary` | ledger | statik |
| 46 | `/api/finance/debtors` | ledger | statik |
| 47 | `/api/finance/expenses` | ledger | statik |
| 48 | `/api/finance/salaries` | ledger | statik |
| 49 | `/api/finance/owner/mentor-earnings` | ledger | statik |
| 50 | `/api/finance/reports/branches` | ledger | statik |
| 51 | `/api/finance/branches` | ledger | statik |
| 52 | `/api/tutor-bookings/tutors` | navigator | statik |
| 53 | `/api/tutor-bookings/my` | navigator | statik |
| 54 | `/api/workspace/me` | navigator | statik |
| 55 | `/api/workspace/overview` | navigator | statik |
| 56 | `/api/workspace/sections/:name` | navigator | statik |
| 57 | `/api/mentor/me` | oracle | statik |
| 58 | `/api/mentor/groups` | oracle | statik |
| 59 | `/api/mentor/notifications` | oracle | statik |
| 60 | `/api/mentor/attendance` | oracle | statik |
| 61 | `/api/mentor/attendance-risks` | oracle | statik |
| 62 | `/api/mentor/homework` | oracle | statik |
| 63 | `/api/mentor/students/:studentId` | oracle | statik |
| 64 | `/api/mentor/earnings` | oracle | statik |
| 65 | `/api/mentor/lessons` | oracle | statik |
| 66 | `/api/mentor/projects` | oracle | statik |
| 67 | `/api/mentor/discussions` | oracle | statik |
