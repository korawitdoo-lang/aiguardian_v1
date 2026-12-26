# Human-in-the-Loop & Approval Workflow Specification
## STD AI GUARDIAN V2.0

| ข้อมูลเอกสาร | รายละเอียด |
| :--- | :--- |
| **รหัสเอกสาร** | `STD-GUARDIAN-HITL-V2.0` |
| **เวอร์ชัน** | `1.0 (Phase 1 Draft — Pending Project Owner Approval)` |
| **อ้างอิง** | [PROJECT PROMPT.pdf](../PROJECT%20PROMPT.pdf) (Sections 3.5, 5.4), [SECURITY_POLICY.md](SECURITY_POLICY.md) |

---

## 1. หลักการพื้นฐาน (Non-Negotiable Invariants)

1. **Project Owner เป็นผู้มีอำนาจอนุมัติขั้นสุดท้ายเท่านั้น**
2. **AI ไม่สามารถเปลี่ยนสถานะ `Pending` → `Approved` ได้ในทุกกรณี** และระบบห้าม parse ข้อความแชทของ AI เพื่ออนุมัติอัตโนมัติ
3. **การไม่อนุมัติ / หมดอายุ / ขอแก้ไข ถือว่าไม่มีสิทธิ์ดำเนินการ**
4. **Backend-Only Verification:** ตรวจสอบตัวตน, Role (`project_owner`), และ MFA (สำหรับ High/Critical) จาก Backend เท่านั้น
5. **1:1 Command Payload Binding:** การอนุมัติ 1 รายการผูกกับคำสั่งและรายละเอียดที่ระบุไว้อย่างชัดเจน **หากรายละเอียดเปลี่ยนแปลงแม้ 1 ฟิลด์ต้องสร้างคำขออนุมัติใหม่**

---

## 2. Approval State Machine (ครบ 8 สถานะตาม Section 5.4)

```mermaid
stateDiagram-v2
    [*] --> Pending : สร้างคำขอ + คำนวณ payload_sha256 + TTL
    Pending --> Approved : Project Owner กด Approve (Backend verify Role + Hash + MFA)
    Pending --> Rejected : Project Owner กด Reject (บังคับเหตุผล)
    Pending --> Revision_Required : Project Owner ขอแก้ไขรายละเอียด
    Pending --> Expired : เลยเวลา expires_at (Default 24 ชม.)
    Revision_Required --> Pending : ส่ง Payload ใหม่ (Hash ใหม่ + Reset TTL)
    Approved --> Executing : Atomic lock + Verify Hash & Single-Use Nonce
    Executing --> Completed : Execute สำเร็จ + บันทึก Result + Audit Log
    Executing --> Failed : Execute ล้มเหลว + บันทึก Error + Audit Log
    Completed --> [*]
    Failed --> [*]
    Rejected --> [*]
    Expired --> [*]
```

### ตาราง Transition ที่อนุญาต (Enforced in DB Transaction)

| จากสถานะ | ไปสถานะ | ผู้ที่มีสิทธิ์เปลี่ยน | เงื่อนไขบังคับ |
| :--- | :--- | :--- | :--- |
| *(new)* | `Pending` | Orchestrator / IT Ops / Security Agent / Authorized User | มี `canonical_payload_json`, `payload_sha256`, `rationale`, `risk_level`, `impact_summary`, `expires_at` |
| `Pending` | `Approved` | **`project_owner` เท่านั้น** | Backend verify session + role + optional MFA + ยังไม่หมดอายุ + hash ตรง |
| `Pending` | `Rejected` | **`project_owner` เท่านั้น** | บังคับระบุ `rejection_reason` |
| `Pending` | `Revision Required` | **`project_owner` เท่านั้น** | บังคับระบุ `note` สิ่งที่ต้องแก้ไข |
| `Pending` | `Expired` | System Scheduler / On-read check | `NOW() >= expires_at` |
| `Revision Required` | `Pending` | ผู้ร้องขอ / Agent | ต้องสร้าง payload ใหม่และคำนวณ `payload_sha256` ใหม่ (บันทึกประวัติ) |
| `Approved` | `Executing` | Backend Executor Service | Single-use nonce ยังไม่ถูกใช้ + `payload_sha256` ปัจจุบันตรงกับตอนอนุมัติ + lock row (`SELECT ... FOR UPDATE`) |
| `Executing` | `Completed` | Backend Executor Service | บันทึก `execution_result_json` และ `audit_logs` |
| `Executing` | `Failed` | Backend Executor Service | บันทึก error แบบ sanitized และ `audit_logs` |

> **Forbidden Transitions:** ห้าม AI หรือ User ทั่วไปเรียก `Pending → Approved`, ห้ามแก้ไข `canonical_payload_json` ขณะสถานะเป็น `Approved` หรือ `Executing`, และห้าม execute ซ้ำเมื่อสถานะเป็น `Completed` / `Failed` / `Expired` / `Rejected`

---

## 3. Risk Classification Matrix *(Proposed Default — รอ Project Owner ยืนยัน)*

| ระดับความเสี่ยง | ตัวอย่างการกระทำ | นโยบายการอนุมัติ | MFA สำหรับอนุมัติ |
| :--- | :--- | :--- | :---: |
| **Low** | ค้น Ticket, สร้าง Ticket ให้ตนเอง, ค้น Asset/QR, ค้น KB (RAG), วิเคราะห์ Event แบบอ่านอย่างเดียว, สร้างรายงาน | ดำเนินการได้เมื่อผ่าน RBAC Check + บันทึก Audit Log | — |
| **Medium** | อัปเดตสถานะ Asset สำคัญ, Import Scan Report แหล่งใหม่, สร้าง Change Request ที่กระทบบางส่วน | แนะนำให้ขออนุมัติตามนโยบายที่ตั้งค่าได้ | Optional |
| **High** | แก้ไข/ลบ IT Asset, เปลี่ยน Role/Permission ของผู้ใช้, แก้ไข System Settings, เปลี่ยน KB ระดับ Admin | **บังคับ Human Approval + Before/After Diff** | **แนะนำบังคับ** |
| **Critical** | เริ่มสแกน **Nmap / OWASP ZAP** บนระบบจริง, เปลี่ยน Security Policy / Authorized Scan Scope, Deploy Production | **บังคับ Human Approval + Scope Validation + Before/After Diff** | **บังคับ** |

---

## 4. กลไก Cryptographic Payload Binding (ป้องกันการสับเปลี่ยนคำสั่ง)

1. **Canonical Serialization:**
   ```json
   {
     "tool_name": "security.run_nmap_scan",
     "target": "10.10.20.0/24",
     "scan_scope_id": 3,
     "arguments": ["-sV", "-T3", "--top-ports", "100"],
     "requested_by_id": 12
   }
   ```
   จัดเรียง key ตามตัวอักษร (`json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)`)
2. **SHA-256 Digest:** `payload_sha256 = sha256(canonical_payload_json)`
3. **Single-Use Nonce:** เมื่อเปลี่ยนเป็น `Approved` Backend สร้าง random 256-bit `approval_nonce` และเก็บ `SHA-256(nonce)` ลงฐานข้อมูล
4. **Atomic Verification ตอน Execute:**
   - อ่าน `approval_requests` ด้วย `SELECT ... FOR UPDATE`
   - ตรวจสอบ `approval_status == 'Approved'` และ `NOW() < expires_at`
   - คำนวณ `sha256(execution_canonical_payload)` แล้วเทียบแบบ constant-time (`hmac.compare_digest`) กับ `payload_sha256`
   - หากไม่ตรง → บล็อกทันที, เปลี่ยน/บันทึก `audit_logs` (`outcome = 'denied'`), แจ้งให้ขออนุมัติใหม่
   - อัปเดตสถานะเป็น `Executing` และ consume nonce ก่อนลงมือเรียก Tool จริง

---

## 5. ข้อกำหนดหน้า Human Approval Center UI

หน้า `/approvals` ต้องโดดเด่นและเข้าถึงง่ายจากทุกหน้า (Sidebar Badge แสดงจำนวน `Pending`):
- ตัวกรองตามสถานะ (ครบทั้ง 8 สถานะ) และระดับความเสี่ยง (`Critical`, `High`, `Medium`, `Low`)
- แสดงรายละเอียดครบทั้ง 12 ข้อจาก PDF: ผู้ร้องขอ, Agent, คำสั่ง (`payload`), เหตุผล, ความเสี่ยง, ผลกระทบ, **Before / After Diff View** (สำหรับงานแก้ไขข้อมูล), เวลาหมดอายุ TTL countdown, ปุ่ม **Approve / Reject / Request Revision**, และ Timeline ประวัติ (`approval_history`)
- แสดง `payload_sha256` (short prefix + tooltip full hash) เพื่อให้ Project Owner มั่นใจว่าข้อมูลที่อนุมัติไม่ถูกเปลี่ยนแปลง
