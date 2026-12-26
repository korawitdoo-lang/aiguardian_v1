# Software Requirements Specification (SRS)
## STD AI GUARDIAN V2.0 — Human-Controlled Agentic AI & Cybersecurity Platform

| ข้อมูลเอกสาร | รายละเอียด |
| :--- | :--- |
| **รหัสเอกสาร** | `STD-GUARDIAN-SRS-V2.0` |
| **เวอร์ชัน** | `1.0 (Phase 1 Draft — Pending Project Owner Approval)` |
| **เจ้าของโครงการ** | STD PRODUCTION IT DEPARTMENT (บริษัท STD PRODUCTION จำกัด) |
| **อ้างอิงต้นฉบับ** | [PROJECT PROMPT.pdf](../PROJECT%20PROMPT.pdf) |

---

## 1. บทนำและวัตถุประสงค์ (Introduction & Objectives)

**STD AI GUARDIAN V2.0** เป็นแพลตฟอร์มเว็บระดับองค์กร (Enterprise Web Application) สำหรับบริหารจัดการงาน IT และ Cybersecurity ด้วยสถาปัตยกรรม **Multi-Agent AI** ภายใต้หลักการสูงสุด **Human-in-the-Loop**:

> **AI เป็นผู้ช่วยวิเคราะห์และเสนอแนวทาง ไม่ใช่ผู้มีอำนาจอนุมัติขั้นสุดท้าย — Project Owner เป็นผู้มีอำนาจอนุมัติสูงสุดของโครงการ**

### เป้าหมายหลัก 7 ข้อ
1. **OBJ-01:** ลดภาระงานประจำของเจ้าหน้าที่ IT
2. **OBJ-02:** เพิ่มประสิทธิภาพการบริหารจัดการ IT
3. **OBJ-03:** เพิ่มความปลอดภัยของระบบและข้อมูล
4. **OBJ-04:** ช่วยตรวจสอบและวิเคราะห์ความผิดปกติ
5. **OBJ-05:** จัดเก็บองค์ความรู้ด้าน IT (Knowledge Base & RAG)
6. **OBJ-06:** สนับสนุนการตัดสินใจของเจ้าหน้าที่
7. **OBJ-07:** สร้างระบบ AI ที่สามารถขยายความสามารถในอนาคตได้ (Modular / Extensible)

### ขอบเขตและการแยกส่วน AI (AI Development Separation)
- **Development AI (Antigravity IDE):** อ่าน/เขียน Source Code ทดสอบ และจัดทำเอกสารใน workspace เท่านั้น ห้ามเชื่อมต่อ Production Database อัตโนมัติ และห้ามนำ Secret หรือข้อมูลจริงของบริษัทมาใช้โดยไม่ได้รับอนุญาต
- **Runtime AI (ภายใน STD AI GUARDIAN):** เรียกใช้ OpenAI API ผ่าน Backend เท่านั้น เรียกใช้ Tools ตาม Permission ไม่สามารถแก้ไข Source Code, System Configuration หรืออนุมัติคำขอแทน Project Owner ได้

---

## 2. กลุ่มผู้ใช้งาน (Stakeholders & Actors)

| Role Code | บทบาท | หน้าที่โดยสรุป |
| :--- | :--- | :--- |
| `project_owner` | Project Owner *(Default Approver)* | อำนาจอนุมัติสูงสุดสำหรับคำสั่งความเสี่ยง การเปลี่ยนนโยบาย Scan Scope และ Configuration |
| `security_admin` | Security Administrator | ดูแล Security Center, วิเคราะห์เหตุการณ์, จัดการ Scope เสนออนุมัติสแกน และดูผลช่องโหว่ |
| `it_admin` | IT Administrator | บริหารจัดการ User/Role (ที่ไม่ใช่ยกระดับสิทธิ์เกินกำหนด), Assets, Tickets, KB และรายงาน |
| `it_technician` | IT Support Technician | ปฏิบัติงาน Helpdesk, จัดการ Ticket ที่ได้รับมอบหมาย, ตรวจ Asset/QR และค้นหา KB |
| `employee` | พนักงานทั่วไป | แจ้งปัญหา IT ผ่าน Chatbot/Helpdesk, ติดตาม Ticket ของตน และอ่าน KB ระดับสาธารณะภายใน |
| `auditor` | ผู้ตรวจสอบ (Read-Only) | ตรวจสอบ Audit Log, Agent Execution History, Approval History และรายงาน (ห้ามแก้ไขข้อมูล) |

> รายละเอียดสิทธิ์ระดับหน้าจอ/API/Tool ระบุไว้ใน [SECURITY_POLICY.md](SECURITY_POLICY.md) *(ชุด Role ข้างต้นเป็น Proposed Default รอ Project Owner ยืนยัน)*

---

## 3. ข้อกำหนดเชิงฟังก์ชัน (Functional Requirements)

### 3.1 AI Orchestrator (`FR-ORCH`)
- `FR-ORCH-01`: รับคำสั่งและบริบทบทสนทนาจาก AI Chatbot
- `FR-ORCH-02`: วิเคราะห์เจตนาและประเภทคำสั่ง (`it_ops`, `security`, `mixed`, `general_qa`)
- `FR-ORCH-03`: แบ่งงานเป็นขั้นตอน (Task Decomposition) พร้อมแสดงสถานะแต่ละขั้น
- `FR-ORCH-04`: เลือก Agent ที่เหมาะสม (`IT Operations Agent` หรือ `Security Agent` เท่านั้น — Minimal Necessary Agents)
- `FR-ORCH-05`: เรียกใช้ Tools ตามสิทธิ์ที่ Backend อนุญาตเท่านั้น (ตรวจสอบซ้ำ 2 ชั้น: ก่อนเรียก Tool และก่อน Execute จริง)
- `FR-ORCH-06`: ตรวจสอบความสมบูรณ์และคุณภาพของผลลัพธ์ก่อนสรุปให้ผู้ใช้
- `FR-ORCH-07`: ประเมินระดับความเสี่ยง (`Low` / `Medium` / `High` / `Critical`) ตาม Risk Matrix
- `FR-ORCH-08`: ส่งคำขออนุมัติไปยัง Human Approval Center เมื่อเข้าเงื่อนไขต้องอนุมัติ
- `FR-ORCH-09`: ติดตามสถานะการทำงาน (`queued`, `running`, `waiting_approval`, `completed`, `failed`, `cancelled`)
- `FR-ORCH-10`: สรุปผลการทำงานและบันทึก `agent_executions`, `tool_invocations` และ `audit_logs`
- `FR-ORCH-11`: **ห้ามอนุมัติคำขอแทน Project Owner ในทุกกรณี**

### 3.2 IT Operations Agent (`FR-ITOP`)
รวมความสามารถ **IT Helpdesk, Ticket Management, IT Asset Management, QR Code Asset Scanner, Knowledge Base, RAG Document Search, IT Troubleshooting, และ IT Operations Report** ไว้ภายใต้ Agent เดียว:
- `FR-ITOP-01`: รับแจ้งปัญหาจากพนักงาน (ภาษาไทย/อังกฤษ)
- `FR-ITOP-02`: วิเคราะห์และจำแนกประเภทปัญหา (Hardware, Software, Network, Account, Access ฯลฯ) และเสนอระดับ Priority
- `FR-ITOP-03`: แนะนำวิธีแก้ไขเบื้องต้นโดยอ้างอิงเอกสารคู่มือผ่าน RAG
- `FR-ITOP-04`: สร้าง IT Ticket ลง MySQL พร้อมเลข Ticket อัตโนมัติ
- `FR-ITOP-05`: ค้นหาและติดตามสถานะ Ticket ตามสิทธิ์ผู้ใช้งาน
- `FR-ITOP-06`: ค้นหาคู่มือ IT ผ่าน RAG (ChromaDB) โดยบังคับ Metadata ACL Filter ตามสิทธิ์ผู้ใช้
- `FR-ITOP-07`: ค้นหาข้อมูลทรัพย์สิน IT (Asset ID, Serial, IP, MAC, ผู้รับผิดชอบ, แผนก)
- `FR-ITOP-08`: ตรวจสอบข้อมูลทรัพย์สินจากรหัส QR Code
- `FR-ITOP-09`: จัดทำรายงานการดำเนินงาน IT (Open/Resolved, SLA, Asset status, Export Excel/PDF)
- `FR-ITOP-10`: การแก้ไข/ลบ/เปลี่ยนสถานะทรัพย์สินหรือระบบจริงต้องผ่านการอนุมัติที่กำหนด

### 3.3 Security Agent (`FR-SEC`)
- `FR-SEC-01`: วิเคราะห์ Security Events จากข้อมูลเหตุการณ์ในระบบ
- `FR-SEC-02`: ตรวจสอบและสรุปผล Vulnerability Scan (รองรับการ import ผลและเชื่อมต่อ runner ที่ได้รับอนุญาต)
- `FR-SEC-03`: ตรวจสอบข้อมูล Network Security (Ports, Services, Misconfiguration)
- `FR-SEC-04`: วิเคราะห์ความผิดปกติ (Anomaly Analysis)
- `FR-SEC-05`: ตรวจสอบ Software Inventory และ Patch Status
- `FR-SEC-06`: ประเมินระดับความเสี่ยงตามบริบทของ Asset และผลกระทบทางธุรกิจ
- `FR-SEC-07`: จัดระดับความรุนแรงเป็น `Critical` / `High` / `Medium` / `Low`
- `FR-SEC-08`: สร้างการแจ้งเตือนเหตุการณ์ (Security Alert)
- `FR-SEC-09`: เสนอแนวทางแก้ไข (Remediation Playbook) พร้อมผลกระทบ
- `FR-SEC-10`: จัดทำ Security Report (Export Excel/PDF)
- `FR-SEC-11`: รองรับ Nmap และ OWASP ZAP **เฉพาะภายใน Authorized Scan Scope ที่ได้รับอนุมัติจาก Project Owner เท่านั้น**
- `FR-SEC-12`: **ห้ามเริ่มสแกนระบบจริงโดยไม่มีการกำหนด Scope และ Approval Token ที่ถูกต้อง** และห้ามอนุมัติแก้ไขระบบเอง

### 3.4 AI Chatbot (`FR-CHAT`)
- `FR-CHAT-01`: สนทนาได้ทั้งภาษาไทยและภาษาอังกฤษ
- `FR-CHAT-02`: รับคำถามและคำสั่งผ่าน Web UI อย่างปลอดภัย (ป้องกัน XSS / Prompt Injection)
- `FR-CHAT-03`: ส่งคำสั่งไปยัง AI Orchestrator
- `FR-CHAT-04`: แสดง Agent ที่ถูกเลือกเรียกใช้งาน
- `FR-CHAT-05`: แสดงผลการวิเคราะห์อย่างเป็นโครงสร้าง (Markdown sanitized + อ้างอิงแหล่งข้อมูล KB)
- `FR-CHAT-06`: แสดงสถานะการทำงานแบบเรียลไทม์หรือ polling ที่ชัดเจน
- `FR-CHAT-07`: แสดงรายการ Tools ที่ถูกเรียกใช้ (เฉพาะ metadata ที่ไม่เปิดเผย Secret/PII เกินสิทธิ์)
- `FR-CHAT-08`: แสดงการ์ดคำขออนุมัติและลิงก์ตรงไปยัง Human Approval Center
- `FR-CHAT-09`: จัดเก็บและแสดงประวัติการสนทนาตามผู้ใช้

### 3.5 Human Approval Center (`FR-HITL`)
- `FR-HITL-01`: แสดงรายการคำขออนุมัติพร้อมตัวกรองตามสถานะและระดับความเสี่ยง
- `FR-HITL-02`: แสดงผู้ร้องขอ (`requested_by`)
- `FR-HITL-03`: แสดง Agent ที่เสนอดำเนินการ (`requested_agent`)
- `FR-HITL-04`: แสดงรายละเอียดคำสั่ง/พารามิเตอร์ทั้งหมด (`canonical_payload_json`)
- `FR-HITL-05`: แสดงเหตุผลความจำเป็น (`rationale`)
- `FR-HITL-06`: แสดงระดับความเสี่ยง (`Low` / `Medium` / `High` / `Critical`)
- `FR-HITL-07`: แสดงผลกระทบที่คาดว่าจะเกิด (`impact_summary`)
- `FR-HITL-08`: แสดงข้อมูลก่อนและหลังการเปลี่ยนแปลง (`before_state` / `after_state` diff) เมื่อเกี่ยวข้อง
- `FR-HITL-09`: รองรับการ **อนุมัติ (`Approve`)**
- `FR-HITL-10`: รองรับการ **ปฏิเสธ (`Reject`)** โดยบังคับระบุเหตุผล
- `FR-HITL-11`: รองรับการ **ขอแก้ไขรายละเอียด (`Revision Required`)**
- `FR-HITL-12`: บันทึกประวัติการอนุมัติและการทำงานจริงแบบแก้ไขย้อนหลังไม่ได้
- `FR-HITL-13`: รองรับครบ 8 สถานะ: `Pending`, `Approved`, `Rejected`, `Revision Required`, `Executing`, `Completed`, `Failed`, `Expired`
- `FR-HITL-14`: ตรวจสอบตัวตนและสิทธิ์ผู้อนุมัติจาก **Backend เท่านั้น** และผูกการอนุมัติกับ `payload_sha256` (หากรายละเอียดเปลี่ยนต้องขออนุมัติใหม่)

### 3.6 หน้าจอทั้งหมด 18 หน้า (`FR-UI`)
1. Login Page (`/login`)
2. Main Dashboard (`/dashboard`) — แสดง KPI จริงจาก MySQL 10 รายการ: `Total IT Assets`, `Open Tickets`, `Resolved Tickets`, `Security Alerts`, `Critical Vulnerabilities`, `Active Agents`, `Pending Approvals`, `Completed Agent Tasks`, `Failed Agent Tasks`, `System Health`
3. AI Chatbot (`/chat`)
4. AI Orchestrator (`/orchestrator`)
5. IT Operations Center (`/it-ops`)
6. IT Helpdesk (`/helpdesk`)
7. IT Asset Management (`/assets`)
8. QR Scanner (`/qr-scanner` — Browser Camera API + manual code fallback)
9. Security Center (`/security`)
10. Vulnerability Scan Results (`/security/vulnerabilities`)
11. Knowledge Base (`/knowledge-base`)
12. Human Approval Center (`/approvals` — **โดดเด่นใน Sidebar พร้อม badge จำนวน `Pending`**)
13. Agent Execution History (`/agents/history`)
14. Reports & Analytics (`/reports` — Export Excel / PDF)
15. User Management (`/admin/users`)
16. Role & Permission Management (`/admin/roles`)
17. Audit Log (`/admin/audit-logs`)
18. System Settings (`/admin/settings`)

---

## 4. ข้อกำหนดไม่เชิงฟังก์ชัน (Non-Functional Requirements)

| หมวดหมู่ | ข้อกำหนด | เป้าหมาย |
| :--- | :--- | :--- |
| **Security** | ปฏิบัติตาม Security by Design 16 ข้อ ([SECURITY_POLICY.md](SECURITY_POLICY.md)) | ไม่มี Critical/High OWASP Top 10 ก่อนส่งมอบ |
| **Data Protection (PDPA)** | จำกัดข้อมูลตามสิทธิ์, PII masking ก่อนส่ง OpenAI API, ไม่เก็บ password ใน log, ไม่แสดง secret บน UI | สอดคล้อง PDPA และหลัก Least Privilege |
| **Availability & Health** | มี `/health/live` และ `/health/ready` แสดงสถานะ MySQL, ChromaDB, AI API config และ Scanner Runner | Dashboard แสดง System Health จริง |
| **Performance** | API CRUD ทั่วไป < 500ms (p95), Dashboard KPI query < 1s (p95), AI response streaming/timeout ≤ 45s | ไม่บล็อก UI Thread |
| **Usability & Accessibility** | Corporate Enterprise Premium (Light/Dark mode), Responsive Desktop/Tablet/Mobile, Keyboard navigation, Contrast ≥ WCAG AA | รองรับผู้บริหารและทีม IT |
| **Auditability** | บันทึกกิจกรรมสำคัญ, Tool Call, Approval Decision และ Failed Auth ลง Audit Log แบบ append-only | ตรวจสอบย้อนหลังได้ 100% |
| **Maintainability & Extensibility** | Modular Monorepo, Typed API (OpenAPI + TS types), Alembic migrations, Automated Test Suite | เพิ่ม Agent/Tool ใหม่ได้ผ่าน Tool Registry |
| **Backup & Recovery** | มีสคริปต์และ Runbook สำรอง MySQL และ ChromaDB พร้อมขั้นตอนทดสอบกู้คืน | RPO ≤ 24h, RTO ≤ 2h *(เป้าหมายเสนอแนะ)* |

---

## 5. Acceptance Criteria Traceability Matrix (19 ข้อจาก PDF)

| # | เกณฑ์ตรวจรับ (Acceptance Criteria) | Requirement ที่เชื่อมโยง | Phase ที่จะทดสอบจริง |
| :--- | :--- | :--- | :--- |
| 1 | Login และ Logout ใช้งานได้จริง | `FR-UI-01`, `SEC-01`, `SEC-04` | Phase 2, Phase 8 |
| 2 | ระบบ Permission ทำงานถูกต้อง | `SEC-02`, `SEC-03`, RBAC Matrix | Phase 2, Phase 8 |
| 3 | AI Chatbot สามารถสนทนาได้จริง | `FR-CHAT-01` – `FR-CHAT-09` | Phase 5, Phase 8 |
| 4 | Orchestrator สามารถเลือก Agent ได้ | `FR-ORCH-02`, `FR-ORCH-04` | Phase 5, Phase 8 |
| 5 | IT Operations Agent สามารถสร้าง Ticket ได้ | `FR-ITOP-04` | Phase 5, Phase 8 |
| 6 | Knowledge Agent Functionality ทำงานผ่าน IT Operations Agent ได้ | `FR-ITOP-06` *(ไม่แยก Agent เพิ่ม)* | Phase 7, Phase 8 |
| 7 | Security Agent วิเคราะห์ Security Event ได้ | `FR-SEC-01`, `FR-SEC-06`, `FR-SEC-07` | Phase 5–6, Phase 8 |
| 8 | QR Scanner ใช้งานได้จริง | `FR-UI-08`, `FR-ITOP-08` | Phase 6, Phase 8 |
| 9 | ระบบ Approval ทำงานได้จริง | `FR-HITL-01` – `FR-HITL-14` | Phase 2, Phase 5, Phase 8 |
| 10 | AI ไม่สามารถอนุมัติคำขอเองได้ | `FR-ORCH-11`, `FR-HITL-14` | Phase 2, Phase 8 |
| 11 | Agent ไม่สามารถข้าม Permission | `FR-ORCH-05`, Least-Privilege Tool Registry | Phase 5, Phase 8 |
| 12 | Security Tools ทำงานเฉพาะ Scope ที่ได้รับอนุญาต | `FR-SEC-11`, `FR-SEC-12` | Phase 6, Phase 8 |
| 13 | Audit Log บันทึกกิจกรรมสำคัญ | `FR-ORCH-10`, `FR-HITL-12`, `SEC-13` | Phase 2, Phase 8 |
| 14 | Dashboard ใช้ข้อมูลจาก Database | `FR-UI-02` (10 KPIs from MySQL) | Phase 4, Phase 8 |
| 15 | มีระบบป้องกัน Prompt Injection | `SEC-12`, Guardrail Layer | Phase 5, Phase 8 |
| 16 | Development และ Production AI แยกจากกัน | Section 1 (AI Separation), Compose profiles | Phase 0, Phase 9 |
| 17 | ทดสอบระบบ Security แล้ว | Phase 8 Security Test Report | Phase 8 |
| 18 | ทดสอบ Multi-Agent Workflow แล้ว | Phase 8 Agent/Workflow Test Report | Phase 8 |
| 19 | มีคู่มือการติดตั้งและใช้งาน | Installation Manual, User Manual, Runbook | Phase 9 |
