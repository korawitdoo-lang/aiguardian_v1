# Security Architecture, RBAC Matrix & Data Protection Policy
## STD AI GUARDIAN V2.0

| ข้อมูลเอกสาร | รายละเอียด |
| :--- | :--- |
| **รหัสเอกสาร** | `STD-GUARDIAN-SEC-V2.0` |
| **เวอร์ชัน** | `1.0 (Phase 1 Draft — Pending Project Owner Approval)` |
| **อ้างอิง** | [PROJECT PROMPT.pdf](../PROJECT%20PROMPT.pdf) (Sections 5.2–5.6), [SRS.md](SRS.md) |

---

## 1. การปฏิบัติตาม Security by Design 16 ข้อ (Section 5.3)

| # | ข้อกำหนด | แนวทางออกแบบเชิงเทคนิค |
| :--- | :--- | :--- |
| 1 | **Authentication** | Email + Password (Argon2id) + Account lockout เมื่อผิดเกินกำหนด + Optional TOTP MFA (`pyotp`) สำหรับ `project_owner` และ `security_admin` |
| 2 | **Role-Based Access Control (RBAC)** | 6 roles เริ่มต้น พร้อมตาราง `roles`, `permissions`, `role_permissions` ตรวจสอบจาก Backend ทุก endpoint และทุก tool |
| 3 | **API Authorization** | Deny-by-default middleware + Object-level authorization (เช่น Employee อ่านได้เฉพาะ Ticket/Chat ของตนเอง) |
| 4 | **Secure Session Management** | Server-side session ใน `user_sessions` (เก็บเฉพาะ SHA-256 hash ของ token), Cookie `HttpOnly`, `Secure` (prod), `SameSite=Lax`, Idle & absolute TTL, Logout revoke ทันที |
| 5 | **Password Hashing** | **Argon2id** (`argon2-cffi`) พร้อม per-user random salt และ tuned cost parameters |
| 6 | **Rate Limiting** | Login (5/min/IP+email), Chat/AI (20/min/user), General API (120/min/user), Scan request (strict cap) |
| 7 | **Input Validation** | Pydantic v2 strict schemas (`extra="forbid"`), length bounds, enum allowlists, file MIME + extension + size check |
| 8 | **SQL Injection Protection** | SQLAlchemy 2.x parameterized queries เท่านั้น **ห้าม string interpolation/f-string ใน SQL** |
| 9 | **XSS Protection** | React auto-escaping, sanitized Markdown rendering (no raw `dangerouslySetInnerHTML`), strict Content-Security-Policy (CSP) header |
| 10 | **CSRF Protection** | Double-submit / session-bound CSRF token (`X-CSRF-Token`) บังคับสำหรับ `POST`/`PUT`/`PATCH`/`DELETE` ทุก endpoint ที่ใช้ cookie |
| 11 | **Secret Management** | `.env*` อยู่ใน `.gitignore`, ใช้ Docker Secrets/env injection ใน prod, เข้ารหัส secret ใน DB (`FIELD_ENCRYPTION_KEY`), mask secret ทุก API response และ UI |
| 12 | **Prompt Injection Protection** | Multi-layer guardrail (ดูหัวข้อ 4 ด้านล่าง) |
| 13 | **Audit Logging** | Append-only `audit_logs` พร้อม `prev_hash`/`record_hash` chain และ redaction filter ตัด password/token/secret อัตโนมัติ |
| 14 | **Data Encryption** | TLS 1.2+/1.3 in transit (Nginx reverse proxy), AES/Fernet field-level encryption สำหรับ MFA secrets และ sensitive settings, encrypted backup volumes |
| 15 | **Backup and Recovery** | สคริปต์สำรอง MySQL (`mysqldump --single-transaction`) + ChromaDB snapshot แบบตั้งเวลา เข้ารหัสไฟล์ backup และทดสอบ restore ใน Demo env |
| 16 | **Secure API Communication** | CORS allowlist เฉพาะ `FRONTEND_ORIGIN`, HSTS, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, OpenAI key อยู่ฝั่ง Backend เท่านั้น |

---

## 2. RBAC Role & Permission Matrix *(Proposed Default — รอ Project Owner ยืนยัน)*

สัญลักษณ์: `✅` = อนุญาต | `👁` = อ่านอย่างเดียว | `👤` = เฉพาะข้อมูลของตน | `🛡️` = ต้องผ่าน Approval | `❌` = ไม่อนุญาต

| หน้าจอ / ความสามารถ | `project_owner` | `security_admin` | `it_admin` | `it_technician` | `employee` | `auditor` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| 1. Login / Profile | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 2. Main Dashboard | ✅ | ✅ | ✅ | ✅ | 👁 (จำกัด) | 👁 |
| 3. AI Chatbot | ✅ | ✅ | ✅ | ✅ | ✅ (จำกัด Tool) | ❌ |
| 4. AI Orchestrator (View) | ✅ | 👁 | 👁 | 👁 | ❌ | 👁 |
| 5. IT Operations Center | ✅ | 👁 | ✅ | ✅ | ❌ | 👁 |
| 6. IT Helpdesk (Tickets) | ✅ | 👁 | ✅ | ✅ (assigned/team) | 👤 (สร้าง/ดูของตน) | 👁 |
| 7. IT Asset Management | ✅ | 👁 | ✅ / 🛡️(ลบ) | 👁/อัปเดตสถานะ | 👤 (ดูของตน) | 👁 |
| 8. QR Scanner | ✅ | 👁 | ✅ | ✅ | 👤 (ดูของตน) | ❌ |
| 9. Security Center | ✅ | ✅ | 👁 | ❌ | ❌ | 👁 |
| 10. Vulnerability Scan Results | ✅ | ✅ / 🛡️(เริ่มสแกน) | 👁 | ❌ | ❌ | 👁 |
| 11. Knowledge Base | ✅ | ✅ | ✅ | 👁/ค้นหา | 👁 (public ACL) | 👁 |
| 12. **Human Approval Center** | ✅ **(อนุมัติ/ปฏิเสธ)** | 👁/เสนอคำขอ | 👁/เสนอคำขอ | 👁 | ❌ | 👁 |
| 13. Agent Execution History | ✅ | 👁 | 👁 | 👁 | ❌ | 👁 |
| 14. Reports & Analytics | ✅ | ✅ (Security) | ✅ (IT) | 👁 (IT) | ❌ | 👁 |
| 15. User Management | ✅ | ❌ | ✅ (ห้ามตั้ง PO) | ❌ | ❌ | 👁 |
| 16. Role & Permission Mgmt | ✅ / 🛡️ | ❌ | ❌ | ❌ | ❌ | 👁 |
| 17. Audit Log | ✅ | 👁 | 👁 (จำกัด) | ❌ | ❌ | 👁 |
| 18. System Settings | ✅ / 🛡️ | ❌ | ❌ | ❌ | ❌ | 👁 |

> **กฎเหล็ก Backend:** ห้ามเชื่อสิทธิ์ที่ส่งมาจาก Frontend หรือจากข้อความของ AI ทุกการอนุมัติและการเรียก Tool ต้องตรวจ Role และ Permission จาก Database/Session ฝั่ง Backend เท่านั้น

---

## 3. Agent Least-Privilege Tool Registry (Section 5.5)

| Tool Name | Agent ที่อนุญาต | Risk Level | ต้องรออนุมัติ (HITL)? |
| :--- | :--- | :---: | :---: |
| `ticket.search` / `ticket.get` | `it_ops_agent` | Low | ไม่ (ตรวจ object ACL) |
| `ticket.create` | `it_ops_agent` | Low | ไม่ (audit logged) |
| `ticket.update_status` | `it_ops_agent` | Low–Medium | เมื่อ Close/Reassign ข้ามแผนกตามนโยบาย |
| `asset.lookup` / `asset.lookup_by_qr` | `it_ops_agent` | Low | ไม่ (ตรวจ role scope) |
| `asset.update` / `asset.delete` | `it_ops_agent` | High | **ต้องอนุมัติ (Before/After Diff)** |
| `kb.rag_search` | `it_ops_agent` | Low | ไม่ (บังคับ ACL metadata filter) |
| `report.generate_it` | `it_ops_agent` | Low | ไม่ |
| `security.list_events` / `security.analyze_event` | `security_agent` | Low | ไม่ |
| `security.list_vulnerabilities` / `security.patch_check` | `security_agent` | Low | ไม่ |
| `security.create_alert` | `security_agent` | Medium | ไม่ (แจ้งเตือนอย่างเดียว ไม่แก้ระบบ) |
| `security.import_scan_report` | `security_agent` | Medium | ไม่ (เฉพาะไฟล์ที่ sanitize แล้ว) |
| `security.run_nmap_scan` | `security_agent` | **Critical** | **ต้องอนุมัติ + Scope Allowlist** |
| `security.run_zap_scan` | `security_agent` | **Critical** | **ต้องอนุมัติ + Scope Allowlist** |
| `security.apply_remediation` | *(ปิดการใช้งานใน V2.0 — แนะนำเท่านั้น)* | **Critical** | **ห้าม AI แก้ระบบจริงเอง** |
| `report.generate_security` | `security_agent` | Low | ไม่ |
| `approval.approve` / `approval.reject` | **NONE (ไม่มี Agent ใดเข้าถึงได้!)** | **Forbidden** | **มนุษย์ (`project_owner`) เท่านั้น** |

---

## 4. Prompt Injection & RAG Security Defense

1. **Instruction / Data Separation:** แยกข้อความจากผู้ใช้, Ticket description, KB chunks และผล Scan ออกจาก System Instruction โดยห่อด้วย explicit untrusted-data delimiters และสั่ง LLM ปฏิบัติต่อข้อมูลเหล่านั้นเป็นข้อมูลเท่านั้น
2. **Input Screening:** ตรวจจับรูปแบบโจมตีที่พบบ่อย (override instructions, system prompt extraction, tool forcing, fake approval phrases เช่น "approved by admin") และบันทึก security event หากพบ
3. **Output Validation:** ตรวจ tool call JSON เทียบกับ Pydantic schema อย่างเข้มงวด ปฏิเสธ parameter แปลกปลอมหรือ argument ที่อยู่นอก allowlist
4. **Zero-Trust Authorization:** ต่อให้ LLM ถูกหลอกสำเร็จ **Policy Gatekeeper ฝั่ง Backend** จะบล็อก:
   - Tool ที่ไม่อยู่ใน allowlist ของ Agent นั้น
   - Tool ที่ User Role ไม่มีสิทธิ์
   - การกระทำที่ไม่มี Approval Record สถานะ `Approved` + `payload_sha256` ตรงกัน
5. **RAG ACL Isolation:** ทุก query ไป ChromaDB บังคับ `where` filter ตาม `min_role_code` และ `department_scope` ของผู้เรียก **ก่อนส่ง chunk เข้า LLM** ป้องกันเอกสาร Security/Admin รั่วไหลให้พนักงานทั่วไป

---

## 5. Nmap & OWASP ZAP Authorized Scope Containment

1. **Scope Registry:** เป้าหมายที่สแกนได้ต้องลงทะเบียนใน `authorized_scan_scopes` และผ่านการอนุมัติจาก Project Owner พร้อมวันหมดอายุ (`valid_from` – `valid_until`)
2. **Command Injection Prevention:** เรียก subprocess ด้วย **argument array เท่านั้น (`shell=False`)** ตรวจ target เป็น valid IPv4/CIDR หรือ FQDN ตาม allowlist และบล็อก shell metacharacters ทั้งหมด
3. **SSRF & Dangerous Target Blocklist:** บล็อก `169.254.169.254` (cloud metadata), multicast/broadcast และ loopback เว้นแต่ตั้งค่า explicitly สำหรับ lab container ที่ได้รับอนุญาต
4. **Network Isolation:** รัน `scanner-runner` ใน Docker network `scanner_net` ที่เข้าถึง MySQL/OpenAI Key ไม่ได้
5. **Safe Mode Default:** ค่าเริ่มต้นใน `.env.example` คือ `SCANNER_MODE=mock` ป้องกันการสแกนโดยไม่ได้ตั้งใจ

---

## 6. PDPA & Logging Redaction Controls

- **PII Redaction ก่อนเรียก OpenAI API:** Mask อีเมล, เบอร์โทร, เลขบัตรประชาชน/รหัสพนักงานละเอียด และ secret patterns (API key/token/password) ด้วย placeholder ชั่วคราวก่อนส่งไปยัง OpenAI API
- **Log Redaction Filter:** Logger กลางของ FastAPI ลบหรือแทนที่ค่าใน keys ต่อไปนี้ด้วย `[REDACTED]`: `password`, `password_hash`, `authorization`, `cookie`, `x-csrf-token`, `api_key`, `openai_api_key`, `secret`, `token`, `mfa_secret`
- **No Secret on UI:** API หน้า System Settings คืนเฉพาะ `is_configured: true/false` และ masked preview (เช่น `sk-...****`) เท่านั้น
