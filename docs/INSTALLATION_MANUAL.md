# Installation Manual — STD AI GUARDIAN V2.0

| ข้อมูลเอกสาร | รายละเอียด |
| :--- | :--- |
| **รหัสเอกสาร** | `STD-GUARDIAN-INSTALL-V2.0` |
| **ฐานข้อมูลหลัก** | PostgreSQL 16 (`psycopg` v3) + Alembic |
| **สภาพแวดล้อม** | แยก `demo` และ `production` ออกจากกันอย่างเด็ดขาด |

---

## 1. ข้อกำหนดขั้นต่ำ (Prerequisites)

- **Docker Desktop / Docker Engine** + **Docker Compose v2+** (สำหรับรัน PostgreSQL 16, ChromaDB, Backend Python 3.12 และ Nginx Frontend)
- **Node.js 22 LTS** *(หรือ 24)* + **npm** (สำหรับรันหรือ build Frontend แบบ local)
- **Python 3.12** *(แนะนำผ่าน Docker image)* — สำหรับเครื่องพัฒนา local ใช้ `backend/.venv` ได้
- **pgAdmin 4** *(ทางเลือก)* สำหรับเชื่อมต่อดูข้อมูลและตรวจสอบ `audit_logs`

> **คำเตือนด้านความปลอดภัย:** ห้าม commit ไฟล์ `.env.demo`, `.env.prod`, รหัสผ่าน หรือคีย์เข้ารหัสลงใน Git repository เด็ดขาด

---

## 2. การติดตั้งโหมด Demo / Local Simulation (Docker + pgAdmin)

### 2.1 เตรียมไฟล์ `.env.demo`
คัดลอก [.env.example](../.env.example) เป็น `.env.demo` *(หากมีไฟล์ที่สร้างไว้แล้วให้เปิดตรวจสอบ/แก้ไขรหัสผ่านเอง)* และตรวจสอบค่าต่อไปนี้:
- `APP_ENV=demo`
- `SESSION_COOKIE_SECURE=false` *(ใช้ได้เฉพาะ `localhost`)*
- `SCANNER_MODE=mock`
- `POSTGRES_DB=std_guardian_demo`
- `DEMO_ADMIN_EMAIL=owner@stdproduction.co.th`
- `DEMO_SEED_PASSWORD=<ตั้งรหัสผ่านสำหรับทดสอบ>`
- `OPENAI_API_KEY=<ใส่หากต้องการให้ LLM ตอบจริง หรือเว้นไว้เพื่อใช้ fallback>`

### 2.2 เปิดระบบและรัน Migration + Demo Seed
```powershell
docker-compose --env-file .env.demo -f infra/docker-compose.yml -f infra/docker-compose.demo.yml up -d --build
docker-compose --env-file .env.demo -f infra/docker-compose.yml -f infra/docker-compose.demo.yml exec backend alembic upgrade head
docker-compose --env-file .env.demo -f infra/docker-compose.yml -f infra/docker-compose.demo.yml exec backend python -m app.scripts.seed_demo
```

### 2.3 เปิด Frontend
```powershell
cd frontend
npm install
npm run dev
```
เปิดเบราว์เซอร์ที่ `http://localhost:5173` และเข้าสู่ระบบด้วย `DEMO_ADMIN_EMAIL` / `DEMO_SEED_PASSWORD` จากไฟล์ `.env.demo`

### 2.4 เชื่อมต่อด้วย pgAdmin (Demo เท่านั้น)
- **Host:** `127.0.0.1`
- **Port:** `15432` *(ปรับหลบช่วงพอร์ตที่ Windows Hyper-V/WinNAT กันไว้ `5432–5435` และ `5173`)*
- **Database:** `std_guardian_demo`
- **Username / Password:** ใช้ค่า `POSTGRES_USER` และ `POSTGRES_PASSWORD` จาก `.env`

*(หมายเหตุ: Docker Frontend โหมด Demo เปิดที่ `http://localhost:15173` และ Backend API ที่ `http://localhost:8000`)*

---

## 3. การติดตั้งโหมด Production *(ต้องได้รับอนุมัติจาก Project Owner ก่อน)*

1. คัดลอก `.env.example` เป็น `.env.prod` บนเซิร์ฟเวอร์ Production และ**สุ่มรหัสผ่าน/คีย์ใหม่ทั้งหมด**:
   - `APP_ENV=production`
   - `DEBUG=false`
   - `SESSION_COOKIE_SECURE=true`
   - `DATABASE_URL=postgresql+psycopg://guardian_app:<STRONG_PW>@postgres:5432/std_guardian_prod`
   - `SESSION_SECRET_KEY`, `CSRF_SECRET_KEY` (64 hex chars), `FIELD_ENCRYPTION_KEY` (Fernet key)
   - `SCANNER_MODE=import_only` *(ห้ามเปิด active scan จนกว่าจะกำหนด Scope + อนุมัติ)*
2. เปิดใช้งาน TLS/HTTPS ผ่าน Reverse Proxy ด้านหน้าก่อนเปิดให้บริการจริง
3. รันด้วยไฟล์ Production Overlay:
   ```powershell
   docker-compose --env-file .env.prod -f infra/docker-compose.yml -f infra/docker-compose.prod.yml up -d --build
   docker-compose --env-file .env.prod -f infra/docker-compose.yml -f infra/docker-compose.prod.yml exec backend alembic upgrade head
   ```
4. **ห้ามรัน `seed_demo` บน Production** (สคริปต์มี guard ปฏิเสธการทำงานทันทีหาก `APP_ENV=production`)
5. สร้างบัญชี `project_owner` เริ่มต้นผ่านสคริปต์/คำสั่งผู้ดูแลระบบที่ปลอดภัย และ**เปิดใช้งาน TOTP MFA** ทันที
6. ตั้งสิทธิ์ PostgreSQL แบบ Least Privilege (`guardian_audit` ให้มีสิทธิ์เฉพาะ `INSERT`, `SELECT` บน `audit_logs` และ `approval_history`)

---

## 4. การตรวจสอบสุขภาพระบบ (Health Verification)

- `GET /api/v1/health/live` → `{ "status": "ok" }`
- `GET /api/v1/health/ready` → ตรวจสอบสถานะการเชื่อมต่อ PostgreSQL (`checks.database == "up"`)
- `GET /api/v1/admin/audit-logs/verify-chain` → ตรวจสอบความสมบูรณ์ SHA-256 Hash Chain (ต้องล็อกอินด้วยสิทธิ์ `audit:read`)
