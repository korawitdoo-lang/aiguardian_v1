# User Manual — STD AI GUARDIAN V2.0

คู่มือการใช้งานแพลตฟอร์ม **STD AI GUARDIAN V2.0** สำหรับผู้บริหาร, Project Owner, ทีม Security, ทีม IT และพนักงานทั่วไป

> **หลักการสำคัญ:** AI ทำหน้าที่วิเคราะห์ เสนอแนวทาง และดำเนินงานที่ได้รับอนุญาตเท่านั้น — **Project Owner เป็นผู้มีอำนาจอนุมัติขั้นสุดท้ายเสมอ**

---

## 1. การเข้าสู่ระบบและความปลอดภัยบัญชี

1. เปิดเว็บแอปพลิเคชัน (`/login`)
2. กรอกอีเมลองค์กรและรหัสผ่าน
   - หากกรอกรหัสผ่านผิดเกิน **5 ครั้ง** ระบบจะล็อกบัญชีชั่วคราว (15 นาที)
   - รองรับการสลับภาษา **TH / EN** และ **Light / Dark Mode** ที่แถบด้านบนขวา
3. *(แนะนำสำหรับ `project_owner` และ `security_admin`)* เปิดใช้งาน **TOTP MFA** ผ่าน API `/api/v1/auth/mfa/setup` และ `/enable` เพื่อป้องกันการอนุมัติโดยไม่ได้รับอนุญาต
4. เมื่อเลิกใช้งานให้กด **ออกจากระบบ (Sign Out)** เพื่อยกเลิก server-side session ทันที

---

## 2. สิทธิ์การใช้งานตามบทบาท (6 Roles)

| บทบาท | สิ่งที่ทำได้หลัก |
| :--- | :--- |
| **`project_owner`** | อำนาจอนุมัติสูงสุด: Approve / Reject / Revision Required, เปิด Authorized Scan Scope, ตั้งค่าระบบ และดูทุกหน้า |
| **`security_admin`** | ดูแล Security Center, วิเคราะห์ Events, นำเข้าผลสแกน, เสนอขออนุมัติสแกน |
| **`it_admin`** | จัดการ Users (ห้ามตั้ง/แก้ไข `project_owner`), IT Assets, Tickets, KB และรายงาน |
| **`it_technician`** | จัดการ Tickets, ตรวจสอบทรัพย์สิน/QR และค้นหา KB |
| **`employee`** | แจ้งปัญหาผ่าน Chatbot/Helpdesk, ติดตาม Ticket **ของตนเองเท่านั้น** และค้นหา KB ระดับสาธารณะ |
| **`auditor`** | อ่านอย่างเดียว (Read-Only): ตรวจสอบ Audit Log, Verify Hash Chain, Approval History และรายงาน |

---

## 3. คู่มือใช้งานโมดูลหลัก (18 หน้าจอ)

### 3.1 Main Dashboard (`/dashboard`)
แสดง KPI 10 ตัวจากฐานข้อมูลจริง: `Total IT Assets`, `Open Tickets`, `Resolved Tickets`, `Security Alerts`, `Critical Vulnerabilities`, `Active Agents`, `Pending Approvals`, `Completed Agent Tasks`, `Failed Agent Tasks` และ `System Health` พร้อมการ์ดทางลัดไปยัง **Human Approval Center**

### 3.2 AI Chatbot (`/chat`) & AI Orchestrator (`/orchestrator`)
- พิมพ์คำถามหรือคำสั่งได้ทั้ง **ภาษาไทยและอังกฤษ** เช่น:
  - *"VPN ที่สาขาเข้าไม่ได้ ช่วยสร้าง ticket ให้หน่อย"* → **IT Operations Agent** จำแนกหมวดและสร้าง Ticket ลงฐานข้อมูล
  - *"ตรวจสอบ QR-DEMO-001"* → ค้นหาข้อมูลทรัพย์สิน IT
  - *"ขอคู่มือ reset vpn"* → ค้นหา KB ผ่าน **RAG ที่กรอง ACL ตามสิทธิ์ผู้ใช้**
  - *"ช่วยวิเคราะห์ security event ล่าสุด"* → **Security Agent** สรุปเหตุการณ์แบบ read-only
  - *"ช่วยสแกน nmap เป้าหมาย 10.10.20.10"* → สร้างคำขออนุมัติ `Pending` ระดับ `Critical` (ไม่สแกนจริงจนกว่า Project Owner จะอนุมัติ)
- คำสั่งที่พยายาม **Prompt Injection** หรือ **ข้ามการอนุมัติ** จะถูกบล็อกและบันทึกลง Audit Log ทันที

### 3.3 IT Helpdesk, Assets & QR Scanner (`/helpdesk`, `/assets`, `/qr-scanner`)
- สร้างและติดตาม Ticket (พนักงานทั่วไปเห็นได้เฉพาะของตนเอง)
- ค้นหาทรัพย์สินจาก Asset ID, Serial Number, IP หรือ QR Code
- หน้า **QR Scanner** เปิดกล้องผ่าน Browser Camera API หรือกรอกรหัส QR/Asset ID เพื่อ lookup ได้ทันที

### 3.4 Security Center & Vulnerability Results (`/security`, `/security/vulnerabilities`)
- ดูรายการ Security Events จำแนก `Critical / High / Medium / Low`
- นำเข้าไฟล์ผลสแกน Nmap XML ได้ (ระบบป้องกัน XXE และให้คะแนนความเสี่ยงพอร์ตอัตโนมัติ)
- การสแกนเป้าหมายจริงต้องมี **Authorized Scan Scope** ที่ Project Owner อนุมัติแล้ว และผ่านคำขอ `Pending → Approved` พร้อม single-use nonce

### 3.5 Human Approval Center (`/approvals`) — *เมนูเด่นพร้อม Badge สีส้ม*
1. ตรวจสอบรายการคำขอตามตัวกรองครบ 8 สถานะ (`Pending`, `Approved`, `Rejected`, `Revision Required`, `Executing`, `Completed`, `Failed`, `Expired`)
2. ตรวจรายละเอียดสำคัญ: ผู้ร้องขอ, Agent, Tool, **Canonical Command Payload**, **`payload_sha256`**, เหตุผล, ผลกระทบ และ **Before/After Diff**
3. เฉพาะ **`project_owner`** เท่านั้นที่กด **อนุมัติ (Approve)**, **ขอแก้ไข (Revision)** หรือ **ปฏิเสธ (Reject — บังคับระบุเหตุผล)** ได้
   - หากรายละเอียดคำสั่งถูกเปลี่ยนแปลงหลังอนุมัติ Backend จะปฏิเสธการ Execute ทันทีและต้องขออนุมัติใหม่

### 3.6 Knowledge Base (`/knowledge-base`) & Reports (`/reports`)
- เอกสาร KB ทุกชิ้นถูกกำกับ `min_role_code` และ `department_scope` — พนักงานทั่วไปจะไม่เห็นและค้นไม่พบเอกสารระดับ Security/Admin
- ดาวน์โหลดรายงาน CSV (UTF-8 BOM รองรับภาษาไทยใน Excel) ที่ป้องกัน Formula Injection เรียบร้อยแล้ว

### 3.7 Administration (`/admin/users`, `/admin/roles`, `/admin/audit-logs`, `/admin/settings`)
- หน้า **Audit Log** มีปุ่ม **“ตรวจสอบ Hash Chain”** เพื่อยืนยันว่าบันทึกไม่ถูกแก้ไขย้อนหลัง
- หน้า **System Settings** จะ mask ค่า Secret (`sk-...****`) เสมอ ไม่แสดงค่าจริงบนหน้าจอ
