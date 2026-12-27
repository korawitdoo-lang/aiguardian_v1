# Deployment Guide: GitHub + Railway + Vercel
## STD AI GUARDIAN V2.0

---

## 1. นำโค้ดขึ้น GitHub (แนะนำ Private Repository)

1. ตรวจสอบให้แน่ใจว่า `.env`, `*.zip`, `node_modules/`, `.venv/`, และ `backups/` ไม่ติดเข้า Git (ถูกตั้งค่าไว้ใน [`.gitignore`](../.gitignore) แล้ว)
2. ตรวจสอบสถานะและสร้าง Commit แรก (หากต้องการไม่ push ไฟล์ PDF/DOCX องค์กร ให้ย้ายออกหรือใส่ใน `.gitignore` ก่อน):
   ```powershell
   git status
   git add .
   git commit -m "feat: STD AI GUARDIAN V2.0 production-ready baseline"
   git remote add origin https://github.com/<your-org>/<your-repo>.git
   git push -u origin main
   ```

---

## 2. Deploy Backend + PostgreSQL บน Railway

1. สร้าง Project ใหม่บน Railway แล้วเพิ่ม **PostgreSQL** service
2. เพิ่ม service ใหม่จาก **GitHub Repo** โดยตั้ง:
   - **Root Directory:** `backend`
   - ระบบจะใช้ [`backend/Dockerfile`](../backend/Dockerfile) และ [`backend/railway.json`](../backend/railway.json) อัตโนมัติ (รองรับ `$PORT` และ healthcheck `/api/v1/health/live`)
3. ตั้งค่า **Variables** ใน Railway Backend service:
   - `APP_ENV=production`
   - `DEBUG=false`
   - `SESSION_COOKIE_SECURE=true`
   - `SESSION_COOKIE_SAMESITE=lax`
   - `DATABASE_URL=${{Postgres.DATABASE_URL}}` *(ระบบแปลง `postgres://` / `postgresql://` → `postgresql+psycopg://` ให้อัตโนมัติ)*
   - `SESSION_SECRET_KEY=<random 64 hex chars>`
   - `CSRF_SECRET_KEY=<random 64 hex chars>`
   - `FIELD_ENCRYPTION_KEY=<Fernet key>`
   - `FRONTEND_ORIGIN=https://<your-app>.vercel.app`
   - `SCANNER_MODE=import_only`
   - `FORWARDED_ALLOW_IPS=*` *(เพื่อให้ Uvicorn อ่าน IP จริงจาก Railway edge proxy สำหรับ rate limiter)*
   - `ENFORCE_TRUSTED_HOSTS=false` *(หรือตั้ง `true` พร้อม `TRUSTED_HOSTS=<your-backend>.up.railway.app,localhost,127.0.0.1`)*
   - `OPENAI_API_KEY=<optional — เฉพาะกรณีต้องการเปิดคำถามทั่วไปภายนอก>`
4. หลัง Deploy ผ่าน ให้รัน Migration และสร้างบัญชี `project_owner` คนแรก (ผ่าน Railway Shell / CLI):
   ```bash
   alembic upgrade head
   ADMIN_EMAIL=owner@stdproduction.co.th ADMIN_PASSWORD=<strong-password-10+> python -m app.scripts.create_admin
   ```
   > **ห้าม** รัน `seed_demo` บน Production (สคริปต์ถูกบล็อกอัตโนมัติเมื่อ `APP_ENV=production`)

---

## 3. Deploy Frontend บน Vercel

1. แก้ไขค่า destination ใน [`vercel.json`](../vercel.json) และ [`frontend/vercel.json`](../frontend/vercel.json) จาก `replace-with-your-railway-domain.up.railway.app` เป็นโดเมนจริงของ Railway Backend
2. นำเข้า GitHub Repo บน Vercel โดยตั้ง:
   - **Root Directory:** `frontend`
   - **Framework Preset:** `Vite`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
3. Vercel จะ proxy `/api/v1/*` ไปยัง Railway แบบ **Same-Origin** ทำให้ **HttpOnly Session Cookie + CSRF Token** ทำงานสมบูรณ์ทุกเบราว์เซอร์
4. นำ URL จริงของ Vercel (`https://<your-app>.vercel.app`) ไปใส่ใน `FRONTEND_ORIGIN` บน Railway แล้ว redeploy Backend
