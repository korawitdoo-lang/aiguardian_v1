# Backup & Recovery Runbook (PostgreSQL 16 + ChromaDB)
## STD AI GUARDIAN V2.0

| พารามิเตอร์ | เป้าหมายที่แนะนำ (SLA) |
| :--- | :--- |
| **RPO (Data Loss Tolerance)** | ≤ 24 ชั่วโมง (Daily Automated Backup; แนะนำเพิ่ม WAL/hourly ใน Production) |
| **RTO (Recovery Time Objective)** | ≤ 2 ชั่วโมง |
| **Encryption** | เข้ารหัสไฟล์สำรองก่อนจัดเก็บนอกเซิร์ฟเวอร์ (เช่น AES-256 / BitLocker / KMS) |
| **Retention** | Daily 14 วัน · Weekly 8 สัปดาห์ · Monthly 12 เดือน |

---

## 1. การสำรองข้อมูล PostgreSQL 16

ใช้สคริปต์ [backup_postgres.ps1](../infra/scripts/backup_postgres.ps1) (ไม่พิมพ์รหัสผ่านลง log และสร้างไฟล์ `.sha256` ตรวจสอบความสมบูรณ์อัตโนมัติ):

```powershell
# ตัวอย่างโหมด Demo
.\infra\scripts\backup_postgres.ps1 -EnvFile ".env.demo" -ComposeOverlay "infra/docker-compose.demo.yml" -OutDir "backups\demo"

# ตัวอย่างโหมด Production (ต้องได้รับอนุมัติจาก Project Owner)
.\infra\scripts\backup_postgres.ps1 -EnvFile ".env.prod" -ComposeOverlay "infra/docker-compose.prod.yml" -OutDir "backups\prod"
```

## 2. การสำรองข้อมูล ChromaDB & Metadata

- หยุดเขียนข้อมูลชั่วคราวหรือสร้าง snapshot ของ Docker volume `std_guardian_prod_chroma_data` (เก็บแยกจาก `std_guardian_demo_chroma_data`)
- บันทึกไฟล์ checksum `SHA-256` คู่กับไฟล์สำรองทุกครั้ง

## 3. การกู้คืนข้อมูล (Restore Procedure — ทดสอบใน Demo ก่อนเสมอ!)

1. ตรวจสอบ checksum ก่อนกู้คืน:
   ```powershell
   Get-FileHash backups\prod\<file>.dump -Algorithm SHA256
   Get-Content backups\prod\<file>.dump.sha256
   ```
2. กู้คืนลง PostgreSQL:
   ```powershell
   Get-Content -Raw -Encoding Byte backups\demo\<file>.dump | `
     docker-compose --env-file .env.demo -f infra/docker-compose.yml -f infra/docker-compose.demo.yml `
     exec -T postgres pg_restore -U guardian_app -d std_guardian_demo --clean --if-exists
   ```
3. รัน `alembic current` และ `GET /api/v1/health/ready` เพื่อยืนยัน schema และความพร้อมใช้งาน
4. รัน `GET /api/v1/admin/audit-logs/verify-chain` เพื่อยืนยันว่า Audit Log Hash Chain ยังสมบูรณ์หลังกู้คืน
5. บันทึกผลการซ้อมกู้คืน (วันที่, ผู้ทดสอบ, เวลาที่ใช้, ผลตรวจ Hash Chain) ลงบันทึกการปฏิบัติงาน IT

## 4. ข้อห้ามสำคัญ
- **ห้าม** นำไฟล์ Backup ของ Production ไป restore ทับหรือเก็บปะปนในสภาพแวดล้อม Demo/Dev โดยไม่ได้รับอนุมัติจาก Project Owner
- **ห้าม** เก็บไฟล์ `.env.prod` หรือคีย์ `FIELD_ENCRYPTION_KEY` ไว้ในโฟลเดอร์เดียวกับไฟล์ backup (ต้องเก็บแยกใน Secret Vault เพราะหากสูญหายจะถอดรหัส `mfa_secret_enc` และ secret settings ไม่ได้)
