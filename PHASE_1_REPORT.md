# Phase 1 Report — Credit Pulse V2

**النطاق:** Database Upgrade + Authentication + Departments + Question Bank
(بدون Survey Engine للموظف، بدون Dashboard تحليلي، بدون Export، بدون AI — دول Phase 2-5)

---

## 🔧 Revision 1 — تعديل معماري بعد المراجعة

بعد المراجعة الأولى، ظهرت نقطة تصميمية جوهرية: `Question.section_id` كان `nullable=False`، يعني كل سؤال **مربوط إجباريًا** باستبيان معين عن طريق الـ Section. عشان أوفّق مع متطلب "بنك أسئلة مستقل"، كنت باعمل استبيان وهمي مخفي (`Question Bank (system)`) بس عشان أدّي الأسئلة مكان تعيش فيه — وده تصميم هش كان هيمنع استخدام نفس السؤال في أكتر من استبيان، وهيضرب دقة الـ Historical Comparison لاحقًا.

**التعديل:**
- `Question` بقى مستقل 100% — من غير أي FK لاستبيان أو Section.
- جدول جديد `survey_questions` (association object) بيربط `(survey_id, question_id, section_id, display_order, weight, is_required)` — ده اللي بيسمح بنفس السؤال يتاستخدم في أكتر من استبيان، وبيدّي كل استخدام خصائصه الخاصة (ترتيب، قسم، إجباري أو لأ) من غير ما يأثر على باقي الاستخدامات.
- `scripts/migrate_legacy_data.py` اتعدّل ليواكب الشكل الجديد (بينشئ Question مستقل + SurveyQuestion للربط بدل ما يحط section_id على السؤال مباشرة).
- ضفت عمود `category` اختياري على `Question` (زي ما طُلب) مع UI حقيقي ليه (حقل في الفورم + عمود في الجدول) — عشان ميبقاش عمود موجود من غير استخدام فعلي.
- `SurveyQuestion` **schema بس دلوقتي**، مش هيتملى فعليًا غير في Phase 2 لما الـ Survey Builder يتبني (ده اللي هيختار الأسئلة من البنك ويحطها في استبيان).

**بخصوص Versioning logic وAlembic (الملاحظتين التانيتين في المراجعة):** موافق إنهم مهمين، لكن معندهمش كود لازم يتغير في Phase 1 نفسه — تفاصيل ليه في قسم "خارج نطاق Phase 1" تحت.

---

## 1) الملفات التي تم إنشاؤها

### Core
```
app/__init__.py            application factory + تسجيل كل الـ blueprints
app/config.py               Dev/Prod/Testing config classes (DATABASE_URL switch)
app/extensions.py           db, login_manager, migrate (instances مشتركة)
```

### Models (كلهم SQLAlchemy ORM)
```
app/models/admin.py         Admin + AdminRole (ADMIN/SUPER_ADMIN)
app/models/department.py    Department (is_active بدل حذف فعلي)
app/models/survey.py        Survey + Section + survey_departments (m2m) + version/parent_survey_id
app/models/question.py      Question (بنك مستقل تمامًا — Revision 1) + QuestionTranslation + QuestionType
app/models/survey_question.py  SurveyQuestion ← Revision 1: الربط الصحيح survey↔question (schema فقط، هيتملى في Phase 2)
app/models/response.py      SurveyResponse + Answer
app/models/audit.py         AuditLog + AuditAction  ← ملاحظة 2
app/models/export.py        ExportJob placeholder    ← ملاحظة 5
app/models/ai.py            AIPrompt/AIAnalysis/AIResult/AIChatHistory placeholders ← ملاحظة 6
app/models/__init__.py       نقطة استيراد موحدة لكل الموديلات
```

### Blueprints
```
app/auth/{routes,services,decorators}.py     login/logout/change-password + admin_required/super_admin_required
app/admin/routes.py                           dashboard (عدادات + آخر العمليات من audit_logs)
app/departments/{routes,services}.py          CRUD كامل + toggle active/inactive
app/questions/{routes,services}.py            بنك الأسئلة: إضافة/تعديل/toggle، AR+EN، كل الأنواع
app/admin_users/routes.py                     Super Admin فقط: إنشاء أدمن جديد + toggle
app/employee/routes.py                        placeholder (index يعرض الإدارات النشطة فقط + set_lang)
```

### Scripts
```
scripts/seed_initial_data.py     ينشئ الجداول + super admin افتراضي + إدارات تجريبية
scripts/migrate_legacy_data.py   ينقل بيانات المشروع القديم (sqlite3 خام) → السكيما الجديدة
```

### Templates جديدة/معدّلة
```
templates/admin/base_admin.html          (معدّل) sidebar جديد بروابط الموديولات الفعلية
templates/admin/dashboard.html           (معدّل) عدادات Phase 1 بدل تحليلات لسه مش موجودة
templates/admin/departments.html         جديد
templates/admin/question_bank.html       جديد
templates/admin/_question_form_fields.html جديد (حقول مشتركة Add/Edit)
templates/admin/admin_users.html         جديد
templates/admin/change_password.html     جديد
```

### إعدادات
```
requirements.txt   (معدّل) + Flask-SQLAlchemy/Flask-Login/Flask-Migrate
.env.example         جديد
.gitignore            جديد
run.py                (معدّل) لاستخدام application factory
```

### ما تم نقله لـ `legacy/` (مش محذوف — ملاحظة 1)
```
legacy/app_old.py, models_old/, routes_old/, init_db_old.py,
legacy/templates_old/ (النسخ القديمة من dashboard/responses/survey_manager/base_admin),
legacy/requirements_old.txt, legacy/run_old.py, legacy/README_v1.md
```

---

## 2) الاختبارات التي تم تنفيذها

⚠️ **حاجة مهمة لازم تعرفها:** الـ sandbox بتاعي هنا مفيهوش اتصال إنترنت، فمقدرتش أعمل `pip install` للمكتبات الحقيقية (Flask-SQLAlchemy, Flask-Login, SQLAlchemy نفسها). عشان كده عملت 4 مستويات فحص، آخر مستوى منهم ببناء نسخة "stub" مبسطة من المكتبات دي **لأغراض الاختبار في الـ sandbox بس** (مش هتتسلمك، مش موجودة في الملفات النهائية):

| # | الفحص | النتيجة |
|---|---|---|
| 1 | `py_compile` على كل ملفات Python (25 ملف) | ✅ كلها بتتكمبايل من غير أخطاء Syntax |
| 2 | Jinja parse على كل الـ templates | ✅ كلها بتتحلل من غير أخطاء |
| 3 | أداة كتبتها بتفحص كل استدعاء `url_for()` في المشروع كله (Python + HTML) وتتأكد إنه بيتوافق مع route حقيقي بنفس الـ parameters | ✅ كل الروابط الفعلية سليمة (لقيت واصلحت مشكلة، شوف قسم 3) |
| 4 | Smoke test حقيقي: شغّلت الـ Flask app فعليًا (بالـ stubs) وضربت الـ 18 route كلهم كـ HTTP requests — كسوبر أدمن، كأدمن عادي، وكـ Anonymous | ✅ 21/21 request نجحت بالسلوك المتوقع (تفاصيل تحت) |

### تفاصيل الـ Smoke Test:
- **Anonymous** يحاول يدخل `/admin/dashboard` → بيتحول (302) لصفحة اللوجين، مش بيشوف أي بيانات. ✅
- **Super Admin** مسجل دخول → كل صفحات الأدمن (Dashboard, Departments, Question Bank, Admin Users) بترجع **200** وبتعرض الـ HTML الصح (اتأكدت من وجود عناصر حقيقية زي "بنك الأسئلة" في الـ HTML، ومفيش أي Traceback متسرب). ✅
- **Admin عادي (مش Super)** يحاول يدخل `/admin/users/` → بيرجع **403** زي ما المفروض، لكن باقي الصفحات (`/admin/departments/`, `/admin/dashboard`) شغالة له عادي. ✅ (يعني الـ Role-Based Access Control شغال صح)
- كل عمليات الـ CRUD (إضافة إدارة، تعديل، toggle، إضافة سؤال، تعديل، toggle، إنشاء أدمن جديد، toggle) اتنفذت من غير Exceptions. ✅
- تغيير كلمة المرور بكلمة صح → 302 (نجاح). ✅

**مهم أوضحه:** الـ Stub مبيحاكيش قاعدة بيانات حقيقية (مفيهوش persistence فعلي)، فالاختبار ده بيثبت إن: الكود بيتنفذ من غير Python errors، الـ routing كله متوصل صح، الـ templates بترندر صح، الـ RBAC (صلاحيات) شغالة صح. لكن **مش بديل** لتشغيلك المشروع فعليًا عندك بـ `pip install -r requirements.txt` والتأكد إن قاعدة البيانات الحقيقية بتقرا/تكتب صح. ده الخطوة اللي لازم تعملها إنت قبل ما نعتبر Phase 1 "شغال بالكامل" رسميًا زي ما احنا متفقين في القواعد.

---

## 3) المشاكل التي تم اكتشافها وحلها

| المشكلة | إزاي اكتشفتها | الحل |
|---|---|---|
| **تعارض `sqlite3` خام مع `Flask-SQLAlchemy`** في المشروع الأصلي | مراجعة يدوية أول ما فتحت المشروع | اتحل بالكامل ببناء طبقة Models جديدة موحدة على SQLAlchemy، والقديم اتنقل لـ `legacy/` |
| رابط تبديل اللغة في `base.html` بيبعت `lang=` لكن الـ route كان مستني `lang_code` | أداة فحص `url_for` (البند 3 فوق) | غيّرت اسم الـ parameter في `employee.set_lang` ليبقى `lang` |
| Flash messages كانت هتتعرض **مرتين** في صفحات الأدمن (base.html بيعرضها لكل الصفحات + كنت حاطط عرض تاني في base_admin.html) | مراجعة يدوية لـ base.html كامل | شلت التكرار من `base_admin.html` |
| سكريبت الـ Migration كان بيمنع التكرار بمقارنة عنوان استبيان **مخمّن** (`'Internal Stakeholder Experience Survey'`) مش موجود فعليًا في الكود القديم | راجعت `utils/seed_demo.py` و`legacy/init_db_old.py` ولقيت العنوان بيتحمل ديناميكيًا من ملف بيانات، مش ثابت | استبدلتها بعلامة (marker) موثوقة 100% في جدول `audit_logs` بيكتبها السكريبت نفسه بعد نجاح أول تشغيل |
| (Stub فقط، مش في كودك) `Column.desc()` غير موجود، و`password_hash` فاضي | Smoke test | صلحتها في أدوات الاختبار بتاعتي، معندهاش علاقة بالكود اللي هتستلمه |

---

## 4) وصف الشاشات الجديدة

- **`/admin/departments`** — جدول بكل الإدارات (نشطة ومعطلة)، زرار "إضافة إدارة" بيفتح Modal لإدخال الاسم بالعربي والإنجليزي، وزرار تعديل لكل صف، وزرار toggle نشط/معطل (بدل حذف).
- **`/admin/questions`** — بنك الأسئلة: جدول بكل سؤال (نص عربي/إنجليزي/نوع/حالة)، Modal إضافة/تعديل بيدعم كل الأنواع الستة (Rating, Single/Multiple Choice, Yes/No, Numeric, Text)، وحقول الخيارات بتظهر بس للأسئلة الاختيارية.
- **`/admin/users`** — Super Admin بس. جدول بكل حسابات الأدمن، الدور، آخر دخول، وزرار toggle (متمنّعش تعطّل حسابك انت بنفسك).
- **`/admin/change-password`** — فورم بسيط بكلمة المرور الحالية + الجديدة + تأكيد.
- **`/admin/dashboard`** — عدادات (إدارات نشطة، أسئلة نشطة، عدد الأدمنز) + جدول "آخر العمليات" مسحوب مباشرة من `audit_logs` (كل عملية إنشاء/تعديل/تفعيل بتتسجل هناك تلقائيًا).

---

## 5) خارج نطاق Phase 1 (متعمّد)

- الاستبيان الفعلي للموظف (`/survey/info` دلوقتي بيوديك يافتة "قريبًا" ويرجعك للرئيسية) — ده Phase 2.
- `templates/admin/responses.html` و`survey_manager.html` القديمة **باقية زي ما هي بالظبط لسه، مش متوصلة بأي route** — هتتبنى من جديد في Phase 2/3.
- **Survey Versioning logic**: `Survey.version` و`parent_survey_id` موجودين في الـ Schema بس، **ومفيش أي كود دلوقتي بيمنع تعديل استبيان منشور أو بيعمل Clone تلقائي**. ده متعمّد: مفيش Survey Builder UI في Phase 1 أصلاً يقدر "يعدّل" استبيان منشور، فمفيش حاجة تتفعّل عليها القاعدة دي لسه. هيبقى أول حاجة أبنيها في Phase 2 — `SurveyService.create_new_version()` هيبقى هو المسار **الوحيد** المسموح بيه لتعديل أسئلة استبيان منشور (Clone بدل تعديل مباشر).
- **Alembic migrations حقيقية** (`flask db init/migrate/upgrade`): البنية التحتية جاهزة (`Flask-Migrate` متسجل في `app/extensions.py` و`create_app()`)، بس مقدرتش أشغّل `flask db migrate` بنفسي هنا لأنه محتاج اتصال حقيقي بقاعدة بيانات عشان يعمل auto-generate للفرق بين الموديلات والسكيما الفعلية — ومفيش عندي إنترنت/مكتبات حقيقية في الـ sandbox. لما تشغّل المشروع عندك أول مرة، شغّل:
  ```bash
  flask db init
  flask db migrate -m "initial schema with independent question bank"
  flask db upgrade
  ```
  وبعد كده أي تعديل سكيما تاني (زي أي حاجة في Phase 2) هيبقى `flask db migrate` + `flask db upgrade` بس.
- **pytest / Flask test client حقيقي**: مش موجود لسه (اللي عملته أنا static checks + smoke test بـ stubs، مش pytest حقيقي). مش عائق لـ Phase 2، لكن هيبقى مهم قبل أي نشر Production فعلي — ممكن نضيفه كـ جزء من Phase 6 (Enterprise improvements) أو أبكر لو حبيت.

---

## الخطوة الجاية

محتاجينك تعمل عندك:
```bash
pip install -r requirements.txt
cp .env.example .env      # واحط SECRET_KEY حقيقي
python scripts/seed_initial_data.py
python run.py
```
وتتأكد إن كل حاجة شغالة زي ما هو متوقع (Login، إضافة إدارة، إضافة سؤال، إلخ)، ولو عندك نسخة قديمة من الداتابيز فيها بيانات حقيقية، تجرب `scripts/migrate_legacy_data.py` عليها وتبعتلي الـ Output بتاع الـ row counts.

**مش هبدأ Phase 2 (Survey Engine) غير بعد ما تأكدلي إن Phase 1 شغال عندك 100%** زي ما اتفقنا.
