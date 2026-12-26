# Phase 0 & Phase 1 — Gate Review Checklist
## STD AI GUARDIAN V2.0

ตามหลัก **Project Governance** ใน [PROJECT PROMPT.pdf](../PROJECT%20PROMPT.pdf) เอกสารนี้ใช้สำหรับให้ **Project Owner (STD PRODUCTION IT DEPARTMENT)** ตรวจรับงาน **Phase 0 & Phase 1** และยืนยันการตัดสินใจตั้งต้นก่อนเริ่ม **Phase 2: Security Foundation**

---

## 1. รายการส่งมอบ (Deliverables Status)

- [x] **Phase 0 — Git Repository:** `git init -b main`
- [x] **Phase 0 — Secret Protection:** [.gitignore](../.gitignore) และ [.env.example](../.env.example) (ไม่มี secret จริง)
- [x] **Phase 0 — Project Overview:** [README.md](../README.md)
- [x] **Phase 1 — Software Requirements Specification:** [SRS.md](SRS.md) (ครบ 18 หน้าจอ, 10 KPIs, 19 Acceptance Criteria)
- [x] **Phase 1 — System Architecture:** [ARCHITECTURE.md](ARCHITECTURE.md) (Docker network isolation, LangGraph workflow, API contract, Design System)
- [x] **Phase 1 — Database ERD:** [DATABASE_ERD.md](DATABASE_ERD.md) (MySQL 8.x ครอบคลุม 5 กลุ่มหลัก + ตารางเสริม)
- [x] **Phase 1 — Security Policy & RBAC Matrix:** [SECURITY_POLICY.md](SECURITY_POLICY.md) (ครบ Security by Design 16 ข้อ)
- [x] **Phase 1 — Human Approval Workflow:** [APPROVAL_WORKFLOW.md](APPROVAL_WORKFLOW.md) (ครบ 8 สถานะ + SHA-256 Payload Binding)

---

## 2. การตัดสินใจตั้งต้นที่รอ Project Owner ยืนยัน / ปรับแก้ก่อนเริ่ม Phase 2

| # | หัวข้อ | Proposed Default ที่ใช้ในเอกสาร Phase 1 | สถานะ |
| :--- | :--- | :--- | :---: |
| 1 | **Authentication** | Local Account (`Argon2id` + HttpOnly/SameSite Cookie + CSRF token) + Optional TOTP MFA สำหรับผู้อนุมัติ *(ออกแบบให้ต่อยอด SSO ในอนาคตได้)* | ✅ อนุมัติแล้ว (2026-12-21) |
| 2 | **RBAC Roles** | 6 ระดับ: `project_owner`, `security_admin`, `it_admin`, `it_technician`, `employee`, `auditor` | ✅ อนุมัติแล้ว (2026-12-21) |
| 3 | **Approval TTL & Low-Risk Policy** | TTL `24 ชั่วโมง` (`Pending` → `Expired`); งานอ่านข้อมูล/สร้าง Ticket ของตนเอง (Low Risk) ทำงานได้เมื่อผ่าน RBAC; งานแก้ไข Asset/Role/Settings/Live Scan บังคับ HITL | ✅ อนุมัติแล้ว (2026-12-21) |
| 4 | **OpenAI Model & PDPA** | Configurable ผ่าน env (`gpt-4.1-mini` + `text-embedding-3-small`), เปิด `ENABLE_PII_REDACTION=true` เป็นค่าเริ่มต้น | ✅ อนุมัติแล้ว (2026-12-21) |
| 5 | **Nmap / OWASP ZAP Mode เริ่มต้น** | เริ่มด้วย `SCANNER_MODE=mock` & import XML/JSON report แล้วค่อยเปิด Container runner ในขอบเขตที่ลงทะเบียนและอนุมัติใน Phase 6 | ✅ อนุมัติแล้ว (2026-12-21) |
| 6 | **ภาษาของระบบ** | UI ภาษาไทยเป็นหลัก (โครงสร้าง i18n พร้อมสลับ TH/EN) และ AI Chatbot สนทนาได้ทั้งไทยและอังกฤษ | ✅ อนุมัติแล้ว (2026-12-21) |

---

## 3. ขอบเขตที่จะทำใน Phase 2: Security Foundation (หลังได้รับการอนุมัติ)

1. สร้างโครงสร้าง `backend/` (Python 3.12 Docker image, FastAPI, SQLAlchemy 2.x, Alembic) และ `infra/docker-compose.yml` (+ `demo` profile)
2. สร้าง Core Models & Migration แรกสำหรับ `roles`, `permissions`, `role_permissions`, `users`, `user_sessions`, `audit_logs`, `approval_requests`, `approval_history`
3. พัฒนา Security Middleware: Request ID, Security Headers, Rate Limiting, CSRF Protection, Log Redaction Filter
4. พัฒนา Auth API (`login`, `logout`, `me`, `csrf`, optional MFA), RBAC Policy Gatekeeper และ Approval State Machine (พร้อม SHA-256 payload binding)
5. เขียนและรันชุดทดสอบ Automated Security Tests (`pytest`): unauthorized access, RBAC denial, CSRF check, login rate limit, **AI self-approval blocked**, และ **payload-tampering blocked**

> **บันทึก:** เมื่อ Project Owner อนุมัติ Checklist นี้ (หรือแจ้งปรับค่า Default ข้อ 1–6) จะเริ่มดำเนินการ **Phase 2** ได้ทันที
