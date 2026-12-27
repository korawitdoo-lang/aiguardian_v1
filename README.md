# STD AI GUARDIAN V2.0

**Human-Controlled Agentic AI & Cybersecurity Platform**  
Owner: **STD PRODUCTION IT DEPARTMENT** (บริษัท STD PRODUCTION จำกัด)

> **Core Principle:** *AI shall analyze, recommend, and execute authorized tasks. Project Owner shall retain final decision and approval authority.*

---

## สถานะโครงการปัจจุบัน

| Phase | รายละเอียด | สถานะ |
| :--- | :--- | :--- |
| **Phase 0** | Governance & Repository Setup | ✅ อนุมัติแล้ว (2026-12-21) |
| **Phase 1** | System Analysis & Architecture (`docs/`) | ✅ อนุมัติแล้ว (2026-12-21) |
| **Phase 2** | Security Foundation | ✅ อนุมัติแล้ว (2026-12-21, 9/9 pytest ผ่าน) |
| **Phase 3** | UX/UI & Dashboard (18 Pages) | ✅ อนุมัติแล้ว (2026-12-21, typecheck & Vite build ผ่าน) |
| **Phase 4** | Core Backend & Database | ✅ อนุมัติแล้ว (2026-12-21, 15/15 pytest & Alembic 0001–0002 ผ่าน) |
| **Phase 5** | Agentic AI (Orchestrator, IT Ops, Security) | ✅ อนุมัติแล้ว (2026-12-21, 19/19 pytest & Alembic 0001–0003 ผ่าน) |
| **Phase 6** | Scanner & Security (Authorized Scope, Nmap/ZAP) | ✅ อนุมัติแล้ว (2026-12-21, 22/22 pytest & build ผ่าน) |
| **Phase 7** | Knowledge Base, RAG & Reports | 🟡 เสร็จสิ้น รอตรวจรับรวม Phase 7–9 (24/24 pytest & Alembic 0001–0004) |
| **Phase 8** | Testing & Quality Assurance | 🟡 เสร็จสิ้น รอ Project Owner ตรวจรับ ([QA_TEST_REPORT.md](docs/QA_TEST_REPORT.md)) |
| **Phase 9** | Deployment & Delivery | 🟡 เสร็จสิ้น รอ Project Owner อนุมัติ Deploy Production |

## เอกสารสถาปัตยกรรมและข้อกำหนด (Phase 1)

- เอกสารต้นฉบับ `PROJECT PROMPT.pdf` เก็บไว้เฉพาะภายในองค์กร (ถูกยกเว้นจาก GitHub ใน `.gitignore`)
- [docs/SRS.md](docs/SRS.md) — ข้อกำหนดซอฟต์แวร์ (Software Requirements Specification) และ Traceability Matrix
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — สถาปัตยกรรมระบบ, Multi-Agent Workflow, API Overview และ Design System
- [docs/DATABASE_ERD.md](docs/DATABASE_ERD.md) — ออกแบบฐานข้อมูล PostgreSQL 16 (ERD + Data Dictionary)
- [docs/SECURITY_POLICY.md](docs/SECURITY_POLICY.md) — นโยบายความปลอดภัย (Security by Design 16 ข้อ), RBAC, Prompt Injection, PDPA และ Scanner Containment
- [docs/APPROVAL_WORKFLOW.md](docs/APPROVAL_WORKFLOW.md) — ข้อกำหนด Human-in-the-Loop, Approval State Machine และ Payload Binding
- [docs/PHASE_GATE_CHECKLIST.md](docs/PHASE_GATE_CHECKLIST.md) — แบบฟอร์มตรวจรับ Phase 0–1 และการตัดสินใจที่รอ Project Owner ยืนยันก่อนเริ่ม Phase 2
- [docs/QA_TEST_REPORT.md](docs/QA_TEST_REPORT.md) — รายงานผลการทดสอบจริงและ Acceptance Criteria Matrix ครบ 19 ข้อ
- [docs/INSTALLATION_MANUAL.md](docs/INSTALLATION_MANUAL.md) — คู่มือการติดตั้ง (Demo + pgAdmin และ Production Hardened)
- [docs/USER_MANUAL.md](docs/USER_MANUAL.md) — คู่มือการใช้งานระบบครบ 6 Roles และ 18 หน้าจอ
- [docs/BACKUP_RECOVERY_RUNBOOK.md](docs/BACKUP_RECOVERY_RUNBOOK.md) — คู่มือสำรองและกู้คืน PostgreSQL 16 + ChromaDB

## กฎสำคัญด้านความปลอดภัยและการแยกสภาพแวดล้อม

1. **AI Development Separation:** Development AI (Antigravity IDE) ใช้พัฒนาและจัดทำเอกสารใน workspace นี้เท่านั้น ห้ามเชื่อมต่อ Production Database หรือนำ Secret/ข้อมูลจริงเข้ามาใช้โดยไม่ได้รับอนุญาต
2. **No Secrets in Git:** ใช้ `.env.example` เป็นแม่แบบเท่านั้น ห้าม commit ไฟล์ `.env*` หรือ credentials จริง
3. **Human-in-the-Loop:** AI ไม่สามารถอนุมัติคำขอ (`Pending` → `Approved`), ไม่สามารถข้าม Permission และไม่สามารถสแกนระบบจริงนอก Scope ที่ได้รับอนุมัติ
4. **Demo vs Production Isolation:** แยกฐานข้อมูล, ChromaDB collection, secret และ docker compose profile ออกจากกันอย่างเด็ดขาด

## Tech Stack (Baseline)

- **Frontend:** React + TypeScript + Vite + Tailwind CSS
- **Backend:** Python 3.12 (Docker) + FastAPI (Structured Multi-Agent Orchestrator)
- **Database & RAG:** PostgreSQL 16 *(เปลี่ยนจาก MySQL ตามอนุมัติ Project Owner วันที่ 2026-12-21, รองรับ pgAdmin)* + Alembic, ACL-enforced KB retrieval *(ChromaDB vector store & LangGraph อยู่ในแผนขยายระยะถัดไป)*
- **AI Integration:** OpenAI API (Backend-only + PII redaction, opt-in สำหรับคำถามทั่วไปภายนอก)
- **Security Tools:** Nmap & OWASP ZAP (isolated runner, authorized scope allowlist only)
- **Deployment:** Docker Compose (`demo` & `prod` profiles) และ GitHub + Railway + Vercel
