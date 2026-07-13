# Credit Pulse V2 — منصة استبيانات قطاع الائتمان
### البنك الأهلي المصري | National Bank of Egypt

> **كل الـ 5 مراحل + إصلاحات ما بعد النشر مكتملة**: Database+Auth+Departments+QuestionBank (P1)، Survey Builder+Employee Portal (P2)،
> Analytics+Dashboard (P3)، Export Center (P4)، AI Center (P5)، إصلاحات حقيقية + Gemini بدل OpenAI (P6).
> راجع `PHASE_1_REPORT.md` إلى `PHASE_6_REPORT.md` لتفاصيل كل مرحلة والقرارات الهندسية وراءها.

---

## 🚀 Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Copy the environment template and fill in a real SECRET_KEY
cp .env.example .env

# 3. Create the database tables + a default super admin + demo departments
python scripts/seed_initial_data.py

# 4. Run
python run.py
```

Open **http://127.0.0.1:5000** for the employee portal,
and **http://127.0.0.1:5000/admin/login** for the admin panel.

**Default login created by the seed script:**
`admin` / `CreditPulse2024` — **change this password immediately** via
"تغيير كلمة المرور" in the sidebar after your first login.

---

## ✅ Try the full survey flow (Phase 2)

1. Log in as admin → **بنك الأسئلة** → add a few questions (any types).
2. **إدارة الاستبيانات** → Create Survey → you land on the builder page.
3. Add a section, then "إضافة أسئلة" to pull questions from the bank into it.
4. Click **نشر (Publish)**.
5. Open `http://127.0.0.1:5000` in a new tab (or incognito) — you should
   see the survey on the welcome page. Go through it as an employee and
   submit.
6. Back in admin, try **نسخة جديدة للتعديل (New version)** on the now-
   published survey — confirm the original is untouched and the new
   DRAFT copy is what you're editing.
7. Open **لوحة التحليلات (Analytics)** in the sidebar - check Total
   Responses / Overall Score / Department breakdown / Question analysis
   / Comments all match what you'd expect from the response(s) you just
   submitted. Set an "employee count" on a department (Departments page)
   first if you want to see a real Participation Rate instead of N/A.
8. Open **مركز التصدير (Export Center)** → pick your survey → Export
   Excel and Export PDF → download both and open them in real
   Excel/a PDF reader. This is the one thing the sandbox genuinely
   couldn't test (no openpyxl/reportlab available there) - please check
   the charts render, formatting looks right, and file size/speed are
   reasonable.
9. Open **مركز الذكاء الاصطناعي (AI Center)** → **إعدادات الذكاء الاصطناعي**
   (Super Admin) → add a free Gemini API key from
   https://aistudio.google.com/apikey directly in the UI (no .env
   editing needed) → run each analysis type on a survey with some
   responses → check the AI's actual output quality (this genuinely
   can't be judged without a real key). Try **اسأل Credit Pulse AI** too.
   PDF exports are English-only for now (see `app/export/fonts/README.md`
   for the known Arabic font limitation, and `PHASE_6_REPORT.md` for why
   PDF was switched to always-English).

---

## 📦 Migrating data from the old (V1) project

If you have a running copy of the original `credit_pulse.db` with real
survey responses in it:

```bash
python scripts/migrate_legacy_data.py /path/to/old/instance/credit_pulse.db
```

This copies departments, surveys, sections, questions, responses and
answers into the new schema. It's safe to run only once — running it a
second time is a no-op (it checks a completion marker it writes to
`audit_logs`), so it will never duplicate data. It prints before/after
row counts so you can confirm nothing was lost.

---

## 🗂️ What's in this delivery

- `app/` — the modular Flask app (blueprints, models, services)
- `legacy/` — **the entire original project, untouched**, kept for
  reference until migration is fully validated (per the "don't delete
  anything" instruction)
- `scripts/` — database seeding + legacy data migration
- `templates/`, `static/` — mostly unchanged visual design; new admin
  screens (Departments, Question Bank, Admin Users, Survey Builder,
  Analytics Dashboard, Export Center, AI Center) follow the same
  design system

See `PHASE_1_REPORT.md` through `PHASE_6_REPORT.md` for the full
breakdown of what was built, how it was tested, and what's
intentionally deferred beyond this project.

---

## 🔐 Moving to PostgreSQL later

Nothing in the code needs to change. Just set `DATABASE_URL` in `.env`:

```
DATABASE_URL=postgresql://user:password@host:5432/credit_pulse
```

and run `flask db upgrade` (Flask-Migrate) once migrations exist for
your target schema.
