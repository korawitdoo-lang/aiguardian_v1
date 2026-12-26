# System Architecture & Technical Design
## STD AI GUARDIAN V2.0

| ข้อมูลเอกสาร | รายละเอียด |
| :--- | :--- |
| **รหัสเอกสาร** | `STD-GUARDIAN-ARCH-V2.0` |
| **เวอร์ชัน** | `1.0 (Phase 1 Draft — Pending Project Owner Approval)` |
| **อ้างอิง** | [PROJECT PROMPT.pdf](../PROJECT%20PROMPT.pdf), [SRS.md](SRS.md) |

---

## 1. สถาปัตยกรรมภาพรวม (High-Level Architecture)

```mermaid
flowchart TB
    subgraph Browser["Client Tier (Browser)"]
        FE["React + TypeScript + Vite + Tailwind CSS\n18 Enterprise Pages (Light/Dark)"]
        CAM["Browser Camera QR Scanner"]
    end

    subgraph Edge["Edge / Reverse Proxy (Docker: edge_net)"]
        NGX["Nginx Reverse Proxy\nTLS, Security Headers, CSP, Size Limits"]
    end

    subgraph Backend["Application Tier (Docker: app_net / Python 3.12)"]
        API["FastAPI Application (/api/v1)"]
        MW["Security Middleware\nAuth Cookie, CSRF, Rate Limit, Request ID, Audit"]
        RBAC["RBAC & Policy Gatekeeper\n(Backend-Only Enforcement)"]
        GUARD["Prompt Injection Guard &\nPII Redaction Layer"]
        ORCH["AI Orchestrator\n(LangGraph State Machine)"]
        ITOP["IT Operations Agent\n(Helpdesk, Ticket, Asset, QR, KB/RAG, Report)"]
        SECA["Security Agent\n(Events, Vuln, Network, Patch, Risk, Report)"]
        TOOLS["Authorized Tool Registry\n(Double Permission Check)"]
        HITL["Human Approval Service\n(SHA-256 Payload Hash + Single-Use Nonce)"]
    end

    subgraph Data["Data Tier (Docker: data_net - NO public ports in prod)"]
        MYSQL[("MySQL 8.x\n(Relational + Approvals + Audit Log)")]
        CHROMA[("ChromaDB\n(RAG Embeddings + ACL Metadata)")]
    end

    subgraph Exec["Isolated Execution & External APIs"]
        OAI["OpenAI API\n(Backend-Only Egress)"]
        SCAN["Scanner Runner Container\n(Nmap / OWASP ZAP - Allowlist Only)"]
    end

    FE --> NGX
    CAM --> FE
    NGX --> API
    API --> MW
    MW --> RBAC
    RBAC --> GUARD
    GUARD --> ORCH
    ORCH --> ITOP
    ORCH --> SECA
    ORCH --> HITL
    ITOP --> TOOLS
    SECA --> TOOLS
    TOOLS -->|"Layer 1 & Layer 2 AuthZ"| RBAC
    TOOLS --> MYSQL
    TOOLS --> CHROMA
    TOOLS -->|"Requires Approved Scope Token"| SCAN
    HITL --> MYSQL
    MW --> MYSQL
    GUARD --> OAI
```

### หลักการแบ่ง Network Zone ใน Docker
- **`edge_net`:** เปิดเฉพาะพอร์ต HTTPS (443) หรือ dev HTTP ใน localhost เท่านั้น เชื่อม Nginx → Frontend/Backend
- **`app_net`:** Backend สื่อสารกับ MySQL, ChromaDB และ Scanner Runner
- **`data_net`:** **ห้าม Expose พอร์ต MySQL และ ChromaDB ออกสู่ภายนอกใน Production**
- **`scanner_net`:** แยก container `scanner-runner` ออกจากฐานข้อมูลและ Secret ของระบบ (ไม่มีสิทธิ์เข้าถึง MySQL/OpenAI Key)

---

## 2. การแยก Development AI และ Runtime AI (AI Separation)

| มิติ | Development AI (Antigravity IDE) | Runtime AI (STD AI GUARDIAN) |
| :--- | :--- | :--- |
| **สภาพแวดล้อม** | Local Developer Workspace | Inside Backend Docker Container |
| **การเข้าถึง Source Code** | อ่าน/เขียนได้ตามสิทธิ์ Workspace & การอนุมัติ | **ไม่มีสิทธิ์** (Read-only container image) |
| **การเข้าถึง Database** | ใช้ Demo/Local DB สำหรับทดสอบเท่านั้น | MySQL ผ่าน Least-Privilege Tool Registry |
| **OpenAI API Key** | ไม่ใช้ Key ของ Production | Backend env/secret เท่านั้น (ไม่ส่งให้ Browser) |
| **การเปลี่ยน Config / Deploy** | เสนอแนวทางและรอ Project Owner อนุมัติ | **ไม่มีสิทธิ์** แก้ไข System Config |
| **การอนุมัติคำขอ (HITL)** | **ห้ามอนุมัติแทน Project Owner** | **ห้ามเปลี่ยน `Pending` → `Approved`** |

---

## 3. Multi-Agent Workflow (LangGraph State Machine)

```mermaid
sequenceDiagram
    actor User as Employee / IT / Security
    participant UI as AI Chatbot UI
    participant API as FastAPI + Security MW
    participant G as Guardrail & PII Redactor
    participant O as AI Orchestrator (LangGraph)
    participant A as IT Ops / Security Agent
    participant P as Policy Gatekeeper (Backend)
    participant H as Human Approval Center
    actor PO as Project Owner

    User->>UI: ส่งคำสั่ง (TH / EN)
    UI->>API: POST /api/v1/chat/messages (Cookie + CSRF)
    API->>G: ตรวจ Input Length, Rate Limit, Injection Pattern, PII Mask
    G->>O: คำสั่งที่ผ่านการกรอง + User Context (Role/Dept)
    O->>O: Classify Intent + Plan Steps + Select Agent
    O->>A: มอบหมายงานให้ Agent ที่เหมาะสมเท่านั้น
    A->>P: ขอเรียก Tool (Layer 1: Agent + User Permission Check)
    alt Read-only / Low-Risk Tool (อนุญาตตาม RBAC)
        P-->>A: Authorized
        A->>API: เรียก Tool + บันทึก Tool Invocation & Audit Log
        A-->>O: ผลลัพธ์ (ผ่าน Output Sanitization)
        O-->>UI: สรุปผล + แสดง Tool ที่ใช้ + อ้างอิง KB
    else Medium / High / Critical Action (ต้องขออนุมัติ)
        P-->>O: Requires Human Approval
        O->>H: สร้าง Approval Request (canonical payload + SHA-256 + TTL)
        O-->>UI: แจ้งสถานะ Waiting Approval + ลิงก์ไป Approval Center
        PO->>H: ตรวจสอบ Payload, Risk, Impact, Before/After Diff
        PO->>H: Approve / Reject / Request Revision (Backend Verify Role & MFA)
        H->>P: Layer 2 Check: Verify Hash + Single-Use Nonce + RBAC + Scope
        P-->>API: Execute Authorized Action
        API-->>H: อัปเดตสถานะ Completed / Failed + Execution Result + Audit Log
    end
```

---

## 4. โครงสร้าง Modular Monorepo (Planned Structure)

```text
c:\STD AI GUARDIAN\
├── docs\                         # Phase 1 & Phase 9 Documentation
├── infra\
│   ├── docker-compose.yml        # Base stack (mysql, chromadb, backend, frontend)
│   ├── docker-compose.demo.yml   # Demo isolation profile (APP_ENV=demo, mock scanner)
│   ├── docker-compose.prod.yml   # Production hardened profile (no seed, TLS nginx, internal nets)
│   └── nginx\                    # Security headers, CSP, reverse proxy rules
├── backend\                      # Python 3.12 + FastAPI + SQLAlchemy 2 + LangGraph
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── alembic\                  # Database migrations
│   ├── app\
│   │   ├── main.py               # App factory, middleware, router registration
│   │   ├── core\                 # config, database, security, encryption, logging_redaction, exceptions
│   │   ├── middleware\           # request_id, security_headers, csrf, rate_limit, auth_session
│   │   ├── models\               # SQLAlchemy ORM models (see DATABASE_ERD.md)
│   │   ├── schemas\              # Pydantic v2 request/response DTOs
│   │   ├── api\v1\               # Routers (auth, dashboard, chat, orchestrator, it_ops, tickets,
│   │   │                         #          assets, qr, security, vulnerabilities, kb, approvals,
│   │   │                         #          agent_history, reports, users, roles, audit, settings)
│   │   ├── services\             # Domain services + Approval State Machine + PDF/Excel export
│   │   ├── agents\
│   │   │   ├── orchestrator.py   # LangGraph router & planner
│   │   │   ├── it_ops_agent.py   # Helpdesk, Ticket, Asset, QR, KB/RAG, Troubleshooting, Report
│   │   │   ├── security_agent.py # Events, Vulns, Network, Anomaly, Patch, Risk, Report
│   │   │   ├── tool_registry.py  # Least-privilege registry + double-layer permission checks
│   │   │   ├── guardrails.py     # Prompt injection defense & PII masking
│   │   │   └── llm_client.py     # Backend-only OpenAI wrapper
│   │   └── workers\
│   │       └── scanner_adapter.py # Mock / XML-JSON importer / Authorized Nmap & ZAP runner
│   └── tests\                    # pytest: unit, integration, API, RBAC, HITL tampering, injection
├── frontend\                     # React + TypeScript + Vite + Tailwind CSS
│   ├── Dockerfile
│   ├── package.json
│   └── src\
│       ├── components\           # DataTable, KPI Cards, Charts, StatusBadge, ApprovalCard, DiffView
│       ├── layouts\              # EnterpriseSidebar (prominent Approvals badge), Topbar (Theme/User)
│       ├── pages\                # 18 required pages
│       ├── services\             # Typed API client (credentials: 'include' + X-CSRF-Token)
│       ├── stores\               # Auth, theme, UI notifications
│       └── i18n\                 # TH/EN dictionary (Thai-first default)
├── .env.example
├── .gitignore
└── README.md
```

---

## 5. API Contract Overview (`/api/v1`)

| Domain | Endpoints หลัก (ตัวอย่าง) | สิทธิ์ขั้นต่ำ / หมายเหตุ |
| :--- | :--- | :--- |
| **Health** | `GET /health/live`, `GET /health/ready` | Public (ไม่เปิดเผยรายละเอียด sensitive config) |
| **Auth** | `POST /auth/login`, `POST /auth/logout`, `GET /auth/me`, `GET /auth/csrf`, `POST /auth/mfa/verify` | Rate-limited, HttpOnly cookie |
| **Dashboard** | `GET /dashboard/summary`, `GET /dashboard/charts` | Authenticated (ข้อมูลจริงจาก MySQL) |
| **AI Chatbot** | `POST /chat/sessions`, `GET /chat/sessions`, `GET /chat/sessions/{id}/messages`, `POST /chat/sessions/{id}/messages` | Authenticated, PII masking + Injection guard |
| **Orchestrator** | `GET /orchestrator/runs`, `GET /orchestrator/runs/{id}`, `GET /agents/history` | Role-scoped |
| **Tickets / Helpdesk** | `GET /tickets`, `POST /tickets`, `GET /tickets/{id}`, `PATCH /tickets/{id}` | Employee เห็นเฉพาะของตน; IT เห็นตามหน้าที่ |
| **IT Assets & QR** | `GET /assets`, `POST /assets`, `PATCH /assets/{id}`, `DELETE /assets/{id}`, `POST /qr/lookup` | Modify/Delete อาจเข้าสู่ HITL ตาม Risk Matrix |
| **Security & Vulns** | `GET /security/events`, `POST /security/events`, `GET /security/vulnerabilities`, `GET /security/scopes`, `POST /security/scans/request` | Live scan **ต้อง** มี Approved Scope + HITL token |
| **Knowledge Base & RAG** | `GET /kb/documents`, `POST /kb/documents`, `DELETE /kb/documents/{id}`, `POST /kb/search` | ACL metadata filtering บังคับทุก query |
| **Human Approval** | `GET /approvals`, `GET /approvals/{id}`, `POST /approvals/{id}/approve`, `POST /approvals/{id}/reject`, `POST /approvals/{id}/revise` | **Backend verifies `project_owner` role + payload hash + optional MFA** |
| **Reports** | `GET /reports/it`, `GET /reports/security`, `POST /reports/export` (`xlsx`/`pdf`) | Role-scoped, sanitize formula injection in Excel |
| **Admin** | `/admin/users`, `/admin/roles`, `/admin/permissions`, `/admin/audit-logs`, `/admin/settings` | Strictly RBAC restricted; secrets masked |

---

## 6. Design System — Corporate Enterprise Premium

| Design Token | Hex Value | CSS Variable | Usage |
| :--- | :--- | :--- | :--- |
| Primary Dark Navy | `#10233F` | `--color-primary` | Sidebar, Brand, Headings (Light) |
| Secondary Emerald | `#159D79` | `--color-secondary` | Healthy, Approved, Completed, Positive CTA |
| Accent Cyan | `#21C6D7` | `--color-accent` | AI Chatbot, Orchestrator Flow, Active Indicators |
| Light Background | `#F4F7FA` | `--color-bg-light` | Main workspace background (Light Mode) |
| Surface | `#FFFFFF` | `--color-surface` | Cards, Tables, Modals (Light Mode) |
| Dark Background | `#0B1424` | `--color-bg-dark` | Main workspace background (Dark Mode) |
| Danger | `#DC3545` | `--color-danger` | Critical, Failed, Rejected, Security Alert |
| Warning | `#F0A43A` | `--color-warning` | Pending Approval, Medium Risk, Revision Required |

### หลักการ UX/UI สำคัญ
- **Human Approval Center** แสดงเป็นเมนูเด่นใน Sidebar พร้อม badge จำนวนคำขอ `Pending` และมี Quick Action Card บน Main Dashboard
- รองรับ **Light / Dark Mode** พร้อมบันทึกค่า preference ของผู้ใช้
- ใช้ชุดไอคอนสม่ำเสมอ (`lucide-react`), ตารางข้อมูลค้นหา/เรียง/แบ่งหน้าได้, กราฟเชิงโต้ตอบ (`recharts`), และรองรับหน้าจอ Responsive ทุกขนาด
- แสดง **Environment Banner (`DEMO MODE`)** ชัดเจนเมื่อทำงานบน `APP_ENV=demo` เพื่อกันสับสนกับข้อมูลจริง

---

## 7. Baseline Technology Decisions (Recommended Versions)

| Layer | เทคโนโลยีที่เลือก | เหตุผล |
| :--- | :--- | :--- |
| **Runtime Python** | **Python 3.12 (Docker)** | หลีกเลี่ยงปัญหา prebuilt wheel ของ ChromaDB/AI packages บน Python 3.14 local |
| **Backend Framework** | FastAPI + SQLAlchemy 2.x + Alembic + Pydantic v2 | Performance สูง, OpenAPI schema ชัดเจน, strict input validation |
| **Agent Orchestration** | LangGraph | รองรับ state machine, conditional routing, pause/resume รอ Human Approval (`interrupt`) |
| **Relational DB** | **PostgreSQL 16** (`psycopg` v3) *(เปลี่ยนจาก MySQL ตามอนุมัติ Project Owner 2026-12-21)* | Transactional DDL, ACID สำหรับ Approval State Machine, `JSONB`, pgAdmin และต่อยอด `pgvector` |
| **Vector DB** | ChromaDB | รองรับ metadata filtering (ACL) สำหรับ RAG และรันแยก container ได้ง่าย |
| **Frontend** | React 18/19 + TypeScript + Vite + Tailwind CSS | Modular, type-safe, พัฒนาและบำรุงรักษาง่าย |
| **Password Hashing** | Argon2id (`argon2-cffi`) | มาตรฐาน OWASP ปัจจุบัน แข็งแรงต่อ GPU brute-force |
| **Report Export** | `openpyxl` (Excel) + `WeasyPrint` / `ReportLab` (PDF รองรับฟอนต์ไทย) | ต้องฝังฟอนต์ไทย (เช่น Noto Sans Thai / Sarabun) และป้องกัน Excel formula injection |
