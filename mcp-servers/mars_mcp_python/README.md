# MARS LMS — Model Context Protocol (MCP) Server (Python)

MARS LMS backend tizimi (`https://mars-backend-six.vercel.app`) uchun Python va stdio asosida ishlab chiqilgan rasmiy Model Context Protocol (MCP) serveri.

---

## 📌 Xususiyatlari
1. **Python + MCP (stdio):** Har qanday AI agenti (Claude Desktop, Hermes Agent, Cursor, VS Code) bilan stdio JSON-RPC 2.0 protokoli orqali ulanadi.
2. **In-Memory JWT Token:** `login(phone, password, role)` chaqirilgandan keyin token xotirada saqlanadi va keyingi toollarda avtomatik `Authorization: Bearer <token>` sifatida yuboriladi.
3. **Aniq Xatolik Nazorati:** Tarmoq yoki HTTP xatoliklari (401, 403, 404, 500) yashirilmaydi, aniq HTTP status kodi va server xabari qaytariladi.
4. **8 ta Asosiy Tool:** Filial, guruhlar, talabalar, mentorlar, to'lovlar va moliya hisobotlari.

---

## 🛠 Tool'lar Ro'yxati

| Tool Nomi | HTTP Endpoint | Tavsif |
| :--- | :--- | :--- |
| `login` | `POST /api/auth/login` | Tizimga kirish (`phone`, `password`, `role`). Tokenni xotiraga yozadi. |
| `branch_me` | `GET /api/branch/me` | Joriy filial admini va filial ma'lumotlari. |
| `groups` | `GET /api/branch/groups` | Filialdagi barcha o'quv guruhlari ro'yxati. |
| `students` | `GET /api/branch/students` | O'quvchilar ro'yxati va ularning oylik billing holati. |
| `mentors` | `GET /api/branch/mentors` | Filialdagi faol mentorlar ro'yxati. |
| `payments` | `GET /api/branch/payments` | Filial to'lovlar jurnali. |
| `finance_overview` | `GET /api/finance/overview` | Moliya boshqaruv paneli (daromad, xarajat, sof foyda). |
| `finance_salaries` | `GET /api/finance/salaries` | Xodimlar oylik maoshlari va bonuslari. |

---

## 💰 Payroll toollari (finance-payroll agenti)

| Tool Nomi | HTTP Endpoint | Tavsif |
| :--- | :--- | :--- |
| `payroll_month_summary` | `GET /api/finance/salaries` (agregatsiya) | Oy bo'yicha maosh fondi: tur, holat va lavozim kesimida jami. |
| `payroll_check` | `GET /api/finance/salaries` (agregatsiya) | Yozuvlarni tekshiradi: noto'g'ri tur, amount, filial, oy, takror yozuv, `pending` holat. |
| `salary_create` | `POST /api/finance/salaries` | Maosh, bonus, jarima yoki avans yozuvi. Tasdiq kaliti kerak. |
| `payroll_set_status` | `PATCH /api/finance/salaries/{id}/status` | Yozuv holati: `paid`, `pending`, `rejected`. Tasdiq kaliti kerak. |

Qiymatlar: `type` = `salary` \| `bonus` \| `penalty` \| `advance`; `status` = `paid` \| `pending` \| `rejected`; `month` = `YYYY-MM`.

---

## 🚀 Ishga Tushirish va O'rnatish

### 1. Talablar
- Python 3.10+
- `requests` (allaqachon mavjud yoki `pip install requests`)
- Ixtiyoriy: `pip install mcp` (FastMCP ishlatish uchun)

### 2. Muhit o'zgaruvchilari (Ixtiyoriy)
- `MARS_BACKEND_URL`: Standart holatda `https://mars-backend-six.vercel.app` (lokal uchun `http://localhost:7000`)
- `MARS_API_TOKEN`: Agar avvaldan olingan token bo'lsa, to'g'ridan-to'g'ri berish mumkin.

---

## ⚙️ AI Clientlariga Ulash Konfiguratsiyasi

### A) Claude Desktop uchun (`%APPDATA%\Claude\claude_desktop_config.json`)
```json
{
  "mcpServers": {
    "mars-lms": {
      "command": "python",
      "args": [
        "C:\\Users\\user\\Desktop\\Mars\\mars-mcp-python\\server.py"
      ],
      "env": {
        "MARS_BACKEND_URL": "https://mars-backend-six.vercel.app"
      }
    }
  }
}
```

### B) Hermes Agent uchun (`Rustam-hermesi/config.yaml` yoki `~/.hermes/config.yaml`)
```yaml
mcp_servers:
  mars-lms:
    command: "python"
    args:
      - "C:/Users/user/Desktop/Mars/mars-mcp-python/server.py"
    env:
      MARS_BACKEND_URL: "https://mars-backend-six.vercel.app"
    enabled: true
    trust: "full"
```

### C) Cursor / VS Code uchun (`.cursor/mcp.json`)
```json
{
  "mcpServers": {
    "mars-lms": {
      "command": "python",
      "args": ["${workspaceFolder}/mars-mcp-python/server.py"],
      "env": {
        "MARS_BACKEND_URL": "https://mars-backend-six.vercel.app"
      }
    }
  }
}
```

---

## 🧪 Mahalliy Sinov (Test)

Serverning ishlashini va toollarni tekshirish uchun:
```bash
python mars-mcp-python/test_client.py
```

Ushbu skript serverni ishga tushiradi, `initialize` qiladi, mavjud 8 ta toolni sanaydi va `groups` tooliga so'rov yuborib natijani JSON ko'rinishida chiqaradi.
