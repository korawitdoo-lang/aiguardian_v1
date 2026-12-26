# Database Design & Entity Relationship Diagram (ERD)
## STD AI GUARDIAN V2.0 (PostgreSQL 16 — `UTF8`)

> **ADR (2026-12-21):** Project Owner อนุมัติเปลี่ยนฐานข้อมูลหลักจาก MySQL 8.x เป็น **PostgreSQL 16** (รองรับการบริหารจัดการผ่าน pgAdmin, Transactional DDL, `JSONB` และการต่อยอด `pgvector` ในอนาคต)

| ข้อมูลเอกสาร | รายละเอียด |
| :--- | :--- |
| **รหัสเอกสาร** | `STD-GUARDIAN-DB-V2.0` |
| **เวอร์ชัน** | `1.0 (Phase 1 Draft — Pending Project Owner Approval)` |
| **อ้างอิง** | [PROJECT PROMPT.pdf](../PROJECT%20PROMPT.pdf) (Section 4), [SRS.md](SRS.md) |

---

## 1. Entity Relationship Diagram (ERD)

```mermaid
erDiagram
    ROLES ||--o{ USERS : assigns
    ROLES ||--o{ ROLE_PERMISSIONS : grants
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : mapped_in
    USERS ||--o{ USER_SESSIONS : holds
    USERS ||--o{ IT_ASSETS : responsible_for
    USERS ||--o{ IT_TICKETS : requests
    USERS ||--o{ IT_TICKETS : assigned_to
    USERS ||--o{ CHAT_SESSIONS : owns
    CHAT_SESSIONS ||--o{ CHAT_MESSAGES : contains
    CHAT_SESSIONS ||--o{ AGENT_EXECUTIONS : triggers
    AGENT_EXECUTIONS ||--o{ TOOL_INVOCATIONS : calls
    AGENT_EXECUTIONS ||--o{ APPROVAL_REQUESTS : proposes
    USERS ||--o{ APPROVAL_REQUESTS : requests_approval
    USERS ||--o{ APPROVAL_REQUESTS : decides
    APPROVAL_REQUESTS ||--o{ APPROVAL_HISTORY : logs
    IT_ASSETS ||--o{ SECURITY_EVENTS : target_of
    AUTHORIZED_SCAN_SCOPES ||--o{ SECURITY_EVENTS : authorizes
    APPROVAL_REQUESTS ||--o| AUTHORIZED_SCAN_SCOPES : approves_scan
    USERS ||--o{ KB_DOCUMENTS : uploads
    KB_DOCUMENTS ||--o{ KB_CHUNKS_META : splits_into
    USERS ||--o{ AUDIT_LOGS : actor_of
    USERS ||--o{ SYSTEM_SETTINGS : updates

    ROLES {
        bigint id PK
        varchar code UK
        varchar name
        text description
        boolean is_system
    }

    PERMISSIONS {
        bigint id PK
        varchar code UK
        varchar category
        text description
    }

    ROLE_PERMISSIONS {
        bigint role_id PK,FK
        bigint permission_id PK,FK
    }

    USERS {
        bigint id PK
        varchar employee_id UK
        varchar employee_name
        varchar department
        varchar position
        varchar email UK
        varchar password_hash
        bigint role_id FK
        enum account_status
        boolean mfa_enabled
        text mfa_secret_enc
        datetime last_login_at
        datetime created_at
        datetime updated_at
    }

    USER_SESSIONS {
        bigint id PK
        bigint user_id FK
        varchar session_token_hash UK
        varchar csrf_token_hash
        varchar ip_address
        varchar user_agent
        boolean is_revoked
        datetime expires_at
        datetime created_at
    }

    IT_ASSETS {
        bigint id PK
        varchar asset_id UK
        varchar asset_name
        varchar asset_type
        varchar brand
        varchar model
        varchar serial_number UK
        varchar ip_address
        varchar mac_address
        varchar department
        bigint responsible_employee_id FK
        enum asset_status
        varchar qr_code UK
        datetime created_at
        datetime updated_at
    }

    IT_TICKETS {
        bigint id PK
        varchar ticket_id UK
        bigint requester_id FK
        varchar department
        varchar problem_category
        text description
        enum priority
        bigint assigned_technician_id FK
        enum status
        text resolution
        datetime created_date
        datetime closed_date
        datetime updated_at
    }

    AUTHORIZED_SCAN_SCOPES {
        bigint id PK
        varchar scope_name
        enum scanner_type
        text target_cidr_or_domain
        text exclusions
        bigint approved_by_id FK
        bigint approval_request_id FK
        boolean is_active
        datetime valid_from
        datetime valid_until
    }

    SECURITY_EVENTS {
        bigint id PK
        varchar event_id UK
        varchar event_type
        varchar source
        varchar target
        bigint target_asset_id FK
        bigint scan_scope_id FK
        enum risk_level
        datetime detection_date
        json scan_result
        text recommended_action
        enum security_status
        datetime created_at
    }

    CHAT_SESSIONS {
        bigint id PK
        varchar session_uuid UK
        bigint user_id FK
        varchar title
        varchar language
        datetime created_at
        datetime updated_at
    }

    CHAT_MESSAGES {
        bigint id PK
        bigint session_id FK
        enum sender_type
        text content
        varchar selected_agent
        json metadata_json
        datetime created_at
    }

    AGENT_EXECUTIONS {
        bigint id PK
        varchar execution_uuid UK
        bigint chat_session_id FK
        bigint triggered_by_id FK
        varchar orchestrator_plan
        varchar selected_agent
        enum status
        enum risk_level
        text summary_output
        text error_message
        datetime started_at
        datetime finished_at
    }

    TOOL_INVOCATIONS {
        bigint id PK
        bigint execution_id FK
        varchar agent_name
        varchar tool_name
        json sanitized_args_json
        boolean permission_passed
        boolean approval_required
        bigint approval_request_id FK
        enum execution_status
        datetime invoked_at
    }

    APPROVAL_REQUESTS {
        bigint id PK
        varchar approval_id UK
        varchar request_id UK
        bigint execution_id FK
        bigint requested_by_id FK
        varchar requested_agent
        text action_description
        json canonical_payload_json
        char payload_sha256
        char approval_nonce_hash
        text rationale
        enum risk_level
        text impact_summary
        json before_state_json
        json after_state_json
        enum approval_status
        bigint approved_by_id FK
        datetime approval_date
        text rejection_reason
        json execution_result_json
        datetime expires_at
        datetime created_at
        datetime updated_at
    }

    APPROVAL_HISTORY {
        bigint id PK
        bigint approval_request_id FK
        bigint actor_id FK
        varchar from_status
        varchar to_status
        text note
        char payload_sha256_snapshot
        datetime created_at
    }

    KB_DOCUMENTS {
        bigint id PK
        varchar doc_uuid UK
        varchar title
        varchar category
        varchar file_name
        varchar file_sha256
        varchar min_role_code
        varchar department_scope
        enum index_status
        bigint uploaded_by_id FK
        datetime created_at
        datetime updated_at
    }

    KB_CHUNKS_META {
        bigint id PK
        bigint document_id FK
        varchar chroma_chunk_id UK
        int chunk_index
        varchar department_scope
        varchar min_role_code
        datetime created_at
    }

    AUDIT_LOGS {
        bigint id PK
        varchar event_uuid UK
        bigint actor_id FK
        varchar actor_role
        varchar actor_agent
        varchar action
        varchar resource_type
        varchar resource_id
        enum outcome
        varchar request_id
        varchar ip_address
        json details_sanitized_json
        char prev_hash
        char record_hash
        datetime created_at
    }

    SYSTEM_SETTINGS {
        bigint id PK
        varchar setting_key UK
        text setting_value_enc
        boolean is_secret
        varchar description
        bigint updated_by_id FK
        datetime updated_at
    }
```

---

## 2. การครอบคลุมข้อมูลนำเข้าจาก PDF Section 4

| กลุ่มข้อมูลใน PDF | ตารางในฐานข้อมูล | หมายเหตุ |
| :--- | :--- | :--- |
| **User Information** (8 ฟิลด์) | `users`, `roles`, `permissions`, `role_permissions` | เก็บ `password_hash` (Argon2id) และ `mfa_secret_enc` (encrypted) แยกชัดเจน ห้ามส่งออกทาง API |
| **IT Asset Information** (12 ฟิลด์) | `it_assets` | เพิ่ม FK `responsible_employee_id` และ UNIQUE indexes บน `asset_id`, `serial_number`, `qr_code` |
| **IT Ticket Information** (11 ฟิลด์) | `it_tickets` | `priority`: `low`, `medium`, `high`, `critical` / `status`: `open`, `in_progress`, `pending_user`, `resolved`, `closed` |
| **Security Information** (9 ฟิลด์) | `security_events`, `authorized_scan_scopes` | `risk_level`: `critical`, `high`, `medium`, `low` / `security_status`: `open`, `investigating`, `remediation_pending`, `mitigated`, `closed`, `false_positive` |
| **Approval Information** (11 ฟิลด์) | `approval_requests`, `approval_history` | เพิ่ม `canonical_payload_json`, `payload_sha256`, `approval_nonce_hash`, `before_state_json`, `after_state_json`, `expires_at` เพื่อบังคับ integrity |
| **ตารางเสริมที่จำเป็นต่อ 18 หน้าจอ** | `user_sessions`, `chat_sessions`, `chat_messages`, `agent_executions`, `tool_invocations`, `kb_documents`, `kb_chunks_meta`, `audit_logs`, `system_settings` | รองรับ Session, Chatbot, Orchestrator, RAG ACL, Audit Trail และ System Health/Settings |

---

## 3. Enum และ Constraints สำคัญ

- **`users.account_status`:** `active`, `inactive`, `locked`, `pending`
- **`it_assets.asset_status`:** `active`, `in_maintenance`, `retired`, `lost`, `disposed`
- **`approval_requests.approval_status` (ตรงกับ PDF Section 5.4 ครบ 8 สถานะ):**
  - `Pending`
  - `Approved`
  - `Rejected`
  - `Revision Required`
  - `Executing`
  - `Completed`
  - `Failed`
  - `Expired`
- **`authorized_scan_scopes.scanner_type`:** `nmap`, `owasp_zap`
- **`audit_logs.outcome`:** `success`, `denied`, `failed`
- **Index แนะนำเพื่อประสิทธิภาพ Dashboard KPI & Audit:**
  - `it_tickets (status, created_date)`, `it_tickets (requester_id, status)`
  - `security_events (risk_level, security_status, detection_date)`
  - `approval_requests (approval_status, risk_level, expires_at)`
  - `agent_executions (selected_agent, status, started_at)`
  - `audit_logs (created_at, action, actor_id)`

---

## 4. ความปลอดภัยของฐานข้อมูลและกลยุทธ์แยก Demo / Production

1. **แยกฐานข้อมูลขาดจากกัน:** `std_guardian_demo` (สำหรับ Demo/Dev) และ `std_guardian_prod` (สำหรับ Production) รันคนละ volume และคนละ credentials
2. **Database User Least Privilege:**
   - `guardian_app`: `SELECT, INSERT, UPDATE, DELETE` เฉพาะตาราง operational (และ **ไม่มีสิทธิ์ `UPDATE` หรือ `DELETE` บน `audit_logs` และ `approval_history`**)
   - `guardian_audit`: `INSERT, SELECT` เฉพาะ `audit_logs` และ `approval_history`
   - Migration ใช้ user แยกเฉพาะตอน Deploy (`guardian_migrator`)
   - รองรับการเชื่อมต่อตรวจสอบผ่าน **pgAdmin** (`127.0.0.1:5433` ในโหมด `demo` เพื่อไม่ชนพอร์ต `5432` ของเครื่องหลัก; ปิดการเปิดพอร์ตภายนอกใน `production`)
3. **Append-Only Hash Chain บน `audit_logs`:** แต่ละเรคคอร์ดเก็บ `prev_hash` และ `record_hash = SHA256(prev_hash + canonical_fields)` เพื่อให้ตรวจจับการดัดแปลงข้อมูลย้อนหลังได้
4. **Encryption at Rest:**
   - ฟิลด์ลับอย่าง `users.mfa_secret_enc` และ `system_settings.setting_value_enc` (เมื่อ `is_secret = true`) เข้ารหัสด้วย application envelope/Fernet key จาก env/Docker secret
   - **ห้ามเก็บ Secret ใน Git หรือบันทึก Password/API Key ลง `audit_logs` หรือ `tool_invocations.sanitized_args_json`**
5. **Migration Tooling:** ใช้ **Alembic** เท่านั้น ห้ามแก้ schema บน Production ด้วยมือโดยไม่ผ่าน Approval ของ Project Owner
