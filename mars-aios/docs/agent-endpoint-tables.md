<!-- Avtomatik: node scripts/generate-agent-docs.js -->

### Atlas (`atlas`) — Analitika va BI agenti

MARS roli: `mcpAnalytics` · DID: `did:mars:agent:atlas` · ruxsatlar: `analytics.branch_health`, `analytics.finance_health`, `analytics.debtor_health`, `analytics.student_performance`, `analytics.platform_status`

| # | Capability | Endpoint | Ruxsat | Maqsad |
|---:|---|---|---|---|
| 1 | `analytics.branch_health` | `GET /api/ai/analytics/branch-overview` | `analytics.branch_health` | filial umumiy holati |
| 2 | `analytics.branch_health` | `GET /api/ai/analytics/attendance-summary` | `analytics.branch_health` | davomat kesimi |
| 3 | `analytics.finance_health` | `GET /api/ai/analytics/finance-summary` | `analytics.finance_health` | moliyaviy xulosa |
| 4 | `analytics.debtor_health` | `GET /api/ai/analytics/debtors-summary` | `analytics.debtor_health` | qarzdorlik monitoringi |
| 5 | `analytics.student_performance` | `GET /api/ai/analytics/student-performance` | `analytics.student_performance` | o'zlashtirish tahlili |
| 6 | `analytics.platform_status` | `GET /api/health` | `analytics.platform_status` | manba tirikligi |

A2A chiqishlari: —

### Campus (`campus`) — Filial operatsion agenti

MARS roli: `bm` · DID: `did:mars:agent:campus` · ruxsatlar: `branch.overview`, `branch.capacity`, `branch.schedule_risks`, `branch.attendance_risks`, `branch.retention`, `branch.growth_funnel`, `branch.staff`, `branch.audit`

| # | Capability | Endpoint | Ruxsat | Maqsad |
|---:|---|---|---|---|
| 1 | `branch.overview` | `GET /api/branch/me` | `branch.overview` | filial profili |
| 2 | `branch.overview` | `GET /api/branch/overview` | `branch.overview` | filial oy xulosasi |
| 3 | `branch.capacity` | `GET /api/branch/groups` | `branch.capacity` | guruhlar to'lishi |
| 4 | `branch.capacity` | `GET /api/branch/rooms/availability` | `branch.capacity` | xona bandligi |
| 5 | `branch.capacity` | `GET /api/branch/mentors/workload` | `branch.capacity` | mentor yuklamasi |
| 6 | `branch.capacity` | `GET /api/branch/workload-planning` | `branch.capacity` | yuklama rejasi |
| 7 | `branch.schedule_risks` | `GET /api/branch/schedule/conflicts` | `branch.schedule_risks` | jadval to'qnashuvi |
| 8 | `branch.schedule_risks` | `GET /api/branch/substitutions` | `branch.schedule_risks` | o'rinbosarlik nazorati |
| 9 | `branch.attendance_risks` | `GET /api/branch/attendance-risks` | `branch.attendance_risks` | davomat xavfi |
| 10 | `branch.attendance_risks` | `GET /api/branch/attendance` | `branch.attendance_risks` | davomat tekshiruvi |
| 11 | `branch.retention` | `GET /api/branch/inactive-students` | `branch.retention` | churn signali |
| 12 | `branch.retention` | `GET /api/branch/students` | `branch.retention` | o'quvchi holati |
| 13 | `branch.growth_funnel` | `GET /api/branch/waitlist` | `branch.growth_funnel` | lidlar navbati |
| 14 | `branch.growth_funnel` | `GET /api/branch/demand-stats` | `branch.growth_funnel` | yo'nalish talabi |
| 15 | `branch.growth_funnel` | `GET /api/branch/directions` | `branch.growth_funnel` | yo'nalishlar ro'yxati |
| 16 | `branch.staff` | `GET /api/branch/staff-accounts` | `branch.staff` | xodim akkauntlari |
| 17 | `branch.staff` | `GET /api/branch/mentors` | `branch.staff` | mentorlar ro'yxati |
| 18 | `branch.audit` | `GET /api/branch/audit-logs` | `branch.audit` | audit izi |
| 19 | `branch.audit` | `GET /api/branch/payments` | `branch.audit` | to'lovlar oqimi |
| 20 | `branch.audit` | `GET /api/branch/expenses` | `branch.audit` | xarajatlar oqimi |

A2A chiqishlari: `analytics.branch_health`, `growth.churn`

### CMO (`cmo`) — Marketing va lid oqimi agenti

MARS roli: `bm` · DID: `did:mars:agent:cmo` · ruxsatlar: `growth.lead_funnel`, `growth.demand`, `growth.conversion_context`, `growth.churn`, `branch.attendance_risks`

| # | Capability | Endpoint | Ruxsat | Maqsad |
|---:|---|---|---|---|
| 1 | `cmo.lead_intake` | `GET /api/branch/waitlist` | `growth.lead_funnel` | lidlar navbati holati kesimida |
| 2 | `cmo.lead_intake` | `GET /api/branch/students` | `growth.lead_funnel` | ro'yxatga olingan o'quvchi bazasi |
| 3 | `cmo.demand_fit` | `GET /api/branch/demand-stats` | `growth.demand` | yo'nalish bo'yicha talab statistikasi |
| 4 | `cmo.demand_fit` | `GET /api/branch/groups` | `growth.demand` | guruhlar to'lishi va bo'sh o'rinlar |
| 5 | `cmo.demand_fit` | `GET /api/branch/directions` | `growth.demand` | mavjud yo'nalishlar ro'yxati |
| 6 | `cmo.funnel_revenue` | `GET /api/branch/overview` | `growth.conversion_context` | oylik tushum va faollik konteksti |
| 7 | `cmo.funnel_revenue` | `GET /api/branch/payments` | `growth.conversion_context` | to'langan to'lovlar oqimi |
| 8 | `cmo.audience_risk` | `GET /api/branch/inactive-students` | `growth.churn` | nofaollik chegarasidan oshgan o'quvchilar |
| 9 | `cmo.audience_risk` | `GET /api/branch/attendance-risks` | `branch.attendance_risks` | davomat xavfi ro'yxati |

A2A chiqishlari: `analytics.branch_health`, `branch.capacity`

### Guardian (`guardian`) — Ota-ona va o'quvchi muvaffaqiyati agenti

MARS roli: `parent` · DID: `did:mars:agent:guardian` · ruxsatlar: `parent.child_summary`, `parent.child_progress`, `parent.child_schedule`, `parent.child_payments`

| # | Capability | Endpoint | Ruxsat | Maqsad |
|---:|---|---|---|---|
| 1 | `parent.child_summary` | `GET /api/parent/me` | `parent.child_summary` | ota-ona profili |
| 2 | `parent.child_summary` | `GET /api/parent/children/:childId/summary` | `parent.child_summary` | farzand xulosasi |
| 3 | `parent.child_progress` | `GET /api/parent/children/:childId/grades` | `parent.child_progress` | baholar |
| 4 | `parent.child_progress` | `GET /api/parent/children/:childId/attendance` | `parent.child_progress` | davomat |
| 5 | `parent.child_progress` | `GET /api/parent/children/:childId/homework` | `parent.child_progress` | uy vazifalari |
| 6 | `parent.child_schedule` | `GET /api/parent/children/:childId/schedule` | `parent.child_schedule` | jadval |
| 7 | `parent.child_schedule` | `GET /api/parent/children/:childId/space` | `parent.child_schedule` | o'quv maydoni |
| 8 | `parent.child_payments` | `GET /api/parent/children/:childId/payments` | `parent.child_payments` | to'lov holati |
| 9 | `parent.child_payments` | `GET /api/parent/children/:childId/notifications` | `parent.child_payments` | bildirishnomalar |

A2A chiqishlari: —

### Intern Coach (`intern-coach`) — Amaliyotchi (intern) kuzatuv agenti

MARS roli: `intern` · DID: `did:mars:agent:intern-coach` · ruxsatlar: `intern.progress`, `intern.attendance`, `intern.balance`

| # | Capability | Endpoint | Ruxsat | Maqsad |
|---:|---|---|---|---|
| 1 | `intern.progress` | `GET /api/intern/profile` | `intern.progress` | profil |
| 2 | `intern.progress` | `GET /api/intern/tasks` | `intern.progress` | vazifalar |
| 3 | `intern.progress` | `GET /api/intern/grades` | `intern.progress` | baholar |
| 4 | `intern.progress` | `GET /api/intern/leaderboard` | `intern.progress` | reyting |
| 5 | `intern.attendance` | `GET /api/intern/attendance` | `intern.attendance` | davomat |
| 6 | `intern.attendance` | `GET /api/intern/group` | `intern.attendance` | guruh |
| 7 | `intern.balance` | `GET /api/intern/balance` | `intern.balance` | balans |
| 8 | `intern.balance` | `GET /api/intern/payments/history` | `intern.balance` | to'lov tarixi |

A2A chiqishlari: —

### Ledger (`ledger`) — Moliya va daromad agenti

MARS roli: `financeManager` · DID: `did:mars:agent:ledger` · ruxsatlar: `finance.overview`, `finance.debtors`, `finance.expenses`, `finance.payroll`, `finance.branch_comparison`

| # | Capability | Endpoint | Ruxsat | Maqsad |
|---:|---|---|---|---|
| 1 | `finance.overview` | `GET /api/finance/overview` | `finance.overview` | moliyaviy umumiy ko'rinish |
| 2 | `finance.overview` | `GET /api/finance/owner/summary` | `finance.overview` | egasi uchun yakuniy xulosa |
| 3 | `finance.debtors` | `GET /api/finance/debtors` | `finance.debtors` | qarzdorlik reconciliation |
| 4 | `finance.expenses` | `GET /api/finance/expenses` | `finance.expenses` | xarajat nazorati |
| 5 | `finance.payroll` | `GET /api/finance/salaries` | `finance.payroll` | oylik xarajati |
| 6 | `finance.payroll` | `GET /api/finance/owner/mentor-earnings` | `finance.payroll` | mentor daromad taqsimoti |
| 7 | `finance.branch_comparison` | `GET /api/finance/reports/branches` | `finance.branch_comparison` | filiallar reytingi |
| 8 | `finance.branch_comparison` | `GET /api/finance/branches` | `finance.branch_comparison` | filial ro'yxati |

A2A chiqishlari: `analytics.finance_health`, `analytics.branch_health`

### Navigator (`navigator`) — Tutor va qo'shimcha dars agenti

MARS roli: `tutor` · DID: `did:mars:agent:navigator` · ruxsatlar: `tutor.directory`, `tutor.my_sessions`, `tutor.workspace`

| # | Capability | Endpoint | Ruxsat | Maqsad |
|---:|---|---|---|---|
| 1 | `tutor.directory` | `GET /api/tutor-bookings/tutors` | `tutor.directory` | tutor reyestri |
| 2 | `tutor.my_sessions` | `GET /api/tutor-bookings/my` | `tutor.my_sessions` | bronlar |
| 3 | `tutor.workspace` | `GET /api/workspace/me` | `tutor.workspace` | profil |
| 4 | `tutor.workspace` | `GET /api/workspace/overview` | `tutor.workspace` | asosiy hisoblar |
| 5 | `tutor.workspace` | `GET /api/workspace/sections/:name` | `tutor.workspace` | bo'lim ro'yxati |

A2A chiqishlari: —

### Oracle (`oracle`) — Mentor yordam agenti

MARS roli: `mentor` · DID: `did:mars:agent:oracle` · ruxsatlar: `mentor.dashboard`, `mentor.attendance_review`, `mentor.homework_review`, `mentor.student_profile`, `mentor.earnings`, `mentor.lesson_plan`

| # | Capability | Endpoint | Ruxsat | Maqsad |
|---:|---|---|---|---|
| 1 | `mentor.dashboard` | `GET /api/mentor/me` | `mentor.dashboard` | mentor profili |
| 2 | `mentor.dashboard` | `GET /api/mentor/groups` | `mentor.dashboard` | guruhlar ro'yxati |
| 3 | `mentor.dashboard` | `GET /api/mentor/notifications` | `mentor.dashboard` | bildirishnomalar |
| 4 | `mentor.attendance_review` | `GET /api/mentor/attendance` | `mentor.attendance_review` | davomat tekshiruvi |
| 5 | `mentor.attendance_review` | `GET /api/mentor/attendance-risks` | `mentor.attendance_review` | davomat xavfi |
| 6 | `mentor.homework_review` | `GET /api/mentor/homework` | `mentor.homework_review` | uy vazifalari |
| 7 | `mentor.student_profile` | `GET /api/mentor/students/:studentId` | `mentor.student_profile` | o'quvchi diagnostikasi |
| 8 | `mentor.earnings` | `GET /api/mentor/earnings` | `mentor.earnings` | daromad ko'rinishi |
| 9 | `mentor.lesson_plan` | `GET /api/mentor/lessons` | `mentor.lesson_plan` | dars rejasi |
| 10 | `mentor.lesson_plan` | `GET /api/mentor/projects` | `mentor.lesson_plan` | loyihalar |
| 11 | `mentor.lesson_plan` | `GET /api/mentor/discussions` | `mentor.lesson_plan` | muhokamalar |

A2A chiqishlari: `analytics.student_performance`

### Signal (`signal`) — O'sish va lid oqimi agenti

MARS roli: `admin` · DID: `did:mars:agent:signal` · ruxsatlar: `growth.lead_funnel`, `growth.demand`, `growth.churn`, `growth.conversion_context`

| # | Capability | Endpoint | Ruxsat | Maqsad |
|---:|---|---|---|---|
| 1 | `growth.lead_funnel` | `GET /api/branch/waitlist` | `growth.lead_funnel` | lidlar navbati |
| 2 | `growth.lead_funnel` | `GET /api/branch/students` | `growth.lead_funnel` | o'quvchi bazasi |
| 3 | `growth.demand` | `GET /api/branch/demand-stats` | `growth.demand` | talab statistikasi |
| 4 | `growth.demand` | `GET /api/branch/groups` | `growth.demand` | bo'sh o'rinlar |
| 5 | `growth.churn` | `GET /api/branch/inactive-students` | `growth.churn` | churn ro'yxati |
| 6 | `growth.conversion_context` | `GET /api/branch/overview` | `growth.conversion_context` | konversiya konteksti |
| 7 | `growth.conversion_context` | `GET /api/branch/payments` | `growth.conversion_context` | to'langan o'quvchilar |

A2A chiqishlari: `analytics.branch_health`, `branch.retention`
