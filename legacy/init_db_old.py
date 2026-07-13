"""
Credit Pulse - Database Initialization (plain sqlite3)
"""
import sqlite3, os, json
from werkzeug.security import generate_password_hash

DATABASE = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'instance', 'credit_pulse.db')
SURVEY_TXT_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'sample_survey.txt')


def parse_survey_txt(path):
    """
    يقرأ ملف الاستبيان النصي (data/sample_survey.txt) ويحوّله إلى قائمة أقسام:
    [ (section_ar, section_en, [ (q_ar, q_en, type, opts_ar_json, opts_en_json, required), ... ] ), ... ]

    الصيغة المتوقعة لكل سؤال:
        SECTION: <English section title>
        SECTION_AR: <Arabic section title>

        QUESTION: <English question text>
        QUESTION_AR: <Arabic question text>
        TYPE: rating | single_choice | multiple_choice | text
        OPTIONS: Option1|Option2|Option3        (فقط لو single/multiple choice)
        OPTIONS_AR: خيار1|خيار2|خيار3
        REQUIRED: yes | no                       (اختياري، الافتراضي yes)
    """
    if not os.path.exists(path):
        return None

    with open(path, 'r', encoding='utf-8') as f:
        lines = [ln.rstrip('\n') for ln in f]

    sections = []          # [[title_en, title_ar, [questions]], ...]
    current_section = None
    current_q = None

    def flush_question():
        nonlocal current_q
        if current_q and current_section and (current_q.get('q_ar') or current_q.get('q_en')):
            q_ar = current_q.get('q_ar') or current_q.get('q_en', '')
            q_en = current_q.get('q_en') or current_q.get('q_ar', '')
            opts_ar = current_q.get('opts_ar')
            opts_en = current_q.get('opts_en')
            current_section[2].append((
                q_ar, q_en,
                current_q.get('type', 'text'),
                json.dumps(opts_ar, ensure_ascii=False) if opts_ar else None,
                json.dumps(opts_en) if opts_en else None,
                current_q.get('required', True),
            ))
        current_q = None

    for raw in lines:
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        upper = line.upper()

        if upper.startswith('SECTION_AR:'):
            if current_section:
                current_section[1] = line.split(':', 1)[1].strip()

        elif upper.startswith('SECTION:'):
            flush_question()
            title_en = line.split(':', 1)[1].strip()
            current_section = [title_en, title_en, []]   # title_ar يتحدّث لاحقًا لو وُجد SECTION_AR
            sections.append(current_section)

        elif upper.startswith('QUESTION_AR:'):
            if current_q is None:
                current_q = {}
            current_q['q_ar'] = line.split(':', 1)[1].strip()

        elif upper.startswith('QUESTION:'):
            flush_question()
            current_q = {'q_en': line.split(':', 1)[1].strip()}

        elif upper.startswith('TYPE:') and current_q is not None:
            current_q['type'] = line.split(':', 1)[1].strip()

        elif upper.startswith('OPTIONS_AR:') and current_q is not None:
            val = line.split(':', 1)[1].strip()
            current_q['opts_ar'] = [o.strip() for o in val.split('|') if o.strip()]

        elif upper.startswith('OPTIONS:') and current_q is not None:
            val = line.split(':', 1)[1].strip()
            current_q['opts_en'] = [o.strip() for o in val.split('|') if o.strip()]

        elif upper.startswith('REQUIRED:') and current_q is not None:
            val = line.split(':', 1)[1].strip().lower()
            current_q['required'] = val != 'no'

    flush_question()

    final = [(s[1], s[0], s[2]) for s in sections if s[2]]
    return final if final else None


SCHEMA = """
CREATE TABLE IF NOT EXISTS admins (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    name_ar TEXT DEFAULT 'مدير النظام',
    name_en TEXT DEFAULT 'System Administrator'
);

CREATE TABLE IF NOT EXISTS departments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name_ar TEXT NOT NULL,
    name_en TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS surveys (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title_ar TEXT NOT NULL,
    title_en TEXT NOT NULL,
    description_ar TEXT,
    description_en TEXT,
    is_active INTEGER DEFAULT 1,
    estimated_minutes INTEGER DEFAULT 10
);

CREATE TABLE IF NOT EXISTS sections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    survey_id INTEGER NOT NULL,
    title_ar TEXT NOT NULL,
    title_en TEXT NOT NULL,
    order_num INTEGER DEFAULT 0,
    FOREIGN KEY(survey_id) REFERENCES surveys(id)
);

CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    section_id INTEGER NOT NULL,
    text_ar TEXT NOT NULL,
    text_en TEXT NOT NULL,
    question_type TEXT NOT NULL,
    options_ar TEXT,
    options_en TEXT,
    is_required INTEGER DEFAULT 1,
    order_num INTEGER DEFAULT 0,
    FOREIGN KEY(section_id) REFERENCES sections(id)
);

CREATE TABLE IF NOT EXISTS survey_responses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    survey_id INTEGER NOT NULL,
    department_id INTEGER,
    employee_name TEXT,
    employee_id TEXT,
    is_anonymous INTEGER DEFAULT 0,
    submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    ip_address TEXT,
    FOREIGN KEY(survey_id) REFERENCES surveys(id),
    FOREIGN KEY(department_id) REFERENCES departments(id)
);

CREATE TABLE IF NOT EXISTS answers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    response_id INTEGER NOT NULL,
    question_id INTEGER NOT NULL,
    answer_value TEXT,
    answer_values TEXT,
    FOREIGN KEY(response_id) REFERENCES survey_responses(id),
    FOREIGN KEY(question_id) REFERENCES questions(id)
);
"""

DEPARTMENTS = [
    ('قطاع العقود والضمانات', 'Contract and guarantees'),
    ('قطاع تنفيذ الائتمان', 'Executions'),
    ('تنفيذ القروض المشتركه', 'Syndicated loans'),
    ('المتابعة الائتمانية', 'Follow up'),
    ('مركزية الضمانات', 'Collateral centeralization'),
]


def initialize_db():
    os.makedirs(os.path.dirname(DATABASE), exist_ok=True)
    con = sqlite3.connect(DATABASE)
    con.executescript(SCHEMA)

    # Admin
    if not con.execute("SELECT id FROM admins LIMIT 1").fetchone():
        pw = generate_password_hash('CreditPulse2024')
        con.execute("INSERT INTO admins (username,password_hash) VALUES (?,?)", ('admin', pw))
        print("  [OK] Default admin: admin / CreditPulse2024")

    # Departments
    if not con.execute("SELECT id FROM departments LIMIT 1").fetchone():
        con.executemany("INSERT INTO departments (name_ar,name_en) VALUES (?,?)", DEPARTMENTS)
        print("  [OK] 10 departments created")

    # Survey
    if not con.execute("SELECT id FROM surveys LIMIT 1").fetchone():
        cur = con.execute("""INSERT INTO surveys (title_ar,title_en,description_ar,description_en,estimated_minutes)
            VALUES (?,?,?,?,?)""", (
            'استبيان قياس وتحسين تجربة أصحاب المصلحة الداخليين',
            'Internal Stakeholder Experience Survey',
            'يهدف هذا الاستبيان إلى قياس رضا أصحاب المصلحة الداخليين عن خدمات إدارة العقود والضمانات وتحديد مجالات التحسين.',
            'This survey aims to measure internal stakeholder satisfaction with the Contracts and Guarantees Department services and identify improvement areas.',
            10,
        ))
        sid = cur.lastrowid

        # 🟢 أولاً: نحاول القراءة من ملف data/sample_survey.txt
        parsed = parse_survey_txt(SURVEY_TXT_PATH)

        if parsed:
            sections_data = parsed
            print(f"  [OK] Survey loaded from sample_survey.txt ({len(parsed)} sections)")
        else:
            # 🟡 ثانياً: التراجع للأسئلة الافتراضية الجديدة في حال عدم وجود الملف النصي
            sections_data = [
                ('أولاً: سرعة تقديم الخدمة', 'First: Service Speed', [
                    ('ما مدى رضاك عن سرعة الاستجابة للطلبات والاستفسارات؟', 'How satisfied are you with the response speed to requests and inquiries?', 'single_choice',
                     json.dumps(['راضٍ جدًا', 'راضٍ', 'غير راضٍ', 'غير راضٍ إطلاقًا'], ensure_ascii=False),
                     json.dumps(['Very Satisfied', 'Satisfied', 'Not Satisfied', 'Not Satisfied at All']), True),
                    ('ما مدى رضاك عن الوقت المستغرق لإنجاز الطلبات؟', 'How satisfied are you with the time taken to complete requests?', 'single_choice',
                     json.dumps(['راضٍ جدًا', 'راضٍ', 'غير راضٍ', 'غير راضٍ إطلاقًا'], ensure_ascii=False),
                     json.dumps(['Very Satisfied', 'Satisfied', 'Not Satisfied', 'Not Satisfied at All']), True),
                    ('ما مدى التزام الإدارة بالمدد الزمنية المتفق عليها؟', "How satisfied are you with the department's adherence to agreed timelines?", 'single_choice',
                     json.dumps(['راضٍ جدًا', 'راضٍ', 'غير راضٍ', 'غير راضٍ إطلاقًا'], ensure_ascii=False),
                     json.dumps(['Very Satisfied', 'Satisfied', 'Not Satisfied', 'Not Satisfied at All']), True),
                    ('ما مدى سرعة متابعة الطلبات القائمة حتى الانتهاء منها؟', 'How satisfied are you with the speed of following up on pending requests until completion?', 'single_choice',
                     json.dumps(['راضٍ جدًا', 'راضٍ', 'غير راضٍ', 'غير راضٍ إطلاقًا'], ensure_ascii=False),
                     json.dumps(['Very Satisfied', 'Satisfied', 'Not Satisfied', 'Not Satisfied at All']), True),
                    ('ما مدى رضاك عن سرعة التعامل مع الحالات العاجلة؟', 'How satisfied are you with the speed of handling urgent cases?', 'single_choice',
                     json.dumps(['راضٍ جدًا', 'راضٍ', 'غير راضٍ', 'غير راضٍ إطلاقًا'], ensure_ascii=False),
                     json.dumps(['Very Satisfied', 'Satisfied', 'Not Satisfied', 'Not Satisfied at All']), True),
                ]),
                ('ثانياً: جودة الخدمة المقدمة', 'Second: Quality of Service Provided', [
                    ('ما مدى رضاك عن جودة الخدمات المقدمة من الإدارة？', 'How satisfied are you with the quality of services provided by the department?', 'single_choice',
                     json.dumps(['راضٍ جدًا', 'راضٍ', 'غير راضٍ', 'غير راضٍ إطلاقًا'], ensure_ascii=False),
                     json.dumps(['Very Satisfied', 'Satisfied', 'Not Satisfied', 'Not Satisfied at All']), True),
                    ('ما مدى رضاك عن دقة المخرجات والوثائق الصادرة؟', 'How satisfied are you with the accuracy of outputs and issued documents?', 'single_choice',
                     json.dumps(['راضٍ جدًا', 'راضٍ', 'غير راضٍ', 'غير راضٍ إطلاقًا'], ensure_ascii=False),
                     json.dumps(['Very Satisfied', 'Satisfied', 'Not Satisfied', 'Not Satisfied at All']), True),
                    ('ما مدى رضاك عن مستوى المراجعة وتقليل الأخطاء؟', 'How satisfied are you with the review level and error reduction?', 'single_choice',
                     json.dumps(['راضٍ جدًا', 'راضٍ', 'غير راضٍ', 'غير راضٍ إطلاقًا'], ensure_ascii=False),
                     json.dumps(['Very Satisfied', 'Satisfied', 'Not Satisfied', 'Not Satisfied at All']), True),
                    ('ما مدى وضوح الإجراءات والمتطلبات المطلوبة؟', 'How satisfied are you with the clarity of procedures and requirements?', 'single_choice',
                     json.dumps(['راضٍ جدًا', 'راضٍ', 'غير راضٍ', 'غير راضٍ إطلاقًا'], ensure_ascii=False),
                     json.dumps(['Very Satisfied', 'Satisfied', 'Not Satisfied', 'Not Satisfied at All']), True),
                    ('ما مدى رضاك عن كفاءة الحلول المقدمة للمشكلات أو الاستفسارات؟', 'How satisfied are you with the efficiency of solutions provided for problems or inquiries?', 'single_choice',
                     json.dumps(['راضٍ جدًا', 'راضٍ', 'غير راضٍ', 'غير راضٍ إطلاقًا'], ensure_ascii=False),
                     json.dumps(['Very Satisfied', 'Satisfied', 'Not Satisfied', 'Not Satisfied at All']), True),
                ]),
                ('ثالثاً: سهولة التواصل والتعاون', 'Third: Ease of Communication and Cooperation', [
                    ('ما مدى سهولة التواصل مع مسؤولي الإدارة؟', 'How satisfied are you with the ease of communication with department officials?', 'single_choice',
                     json.dumps(['راضٍ جدًا', 'راضٍ', 'غير راضٍ', 'غير راضٍ إطلاقًا'], ensure_ascii=False),
                     json.dumps(['Very Satisfied', 'Satisfied', 'Not Satisfied', 'Not Satisfied at All']), True),
                    ('ما مدى وضوح قنوات التواصل المستخدمة؟', 'How satisfied are you with the clarity of communication channels used?', 'single_choice',
                     json.dumps(['راضٍ جدًا', 'راضٍ', 'غير راضٍ', 'غير راضٍ إطلاقًا'], ensure_ascii=False),
                     json.dumps(['Very Satisfied', 'Satisfied', 'Not Satisfied', 'Not Satisfied at All']), True),
                    ('ما مدى رضاك عن التعاون والاستجابة أثناء تنفيذ الأعمال المشتركة؟', 'How satisfied are you with cooperation and responsiveness during joint work execution?', 'single_choice',
                     json.dumps(['راضٍ جدًا', 'راضٍ', 'غير راضٍ', 'غير راضٍ إطلاقًا'], ensure_ascii=False),
                     json.dumps(['Very Satisfied', 'Satisfied', 'Not Satisfied', 'Not Satisfied at All']), True),
                    ('ما مدى رضاك عن مستوى الاحترافية في التعامل؟', 'How satisfied are you with the level of professionalism in dealing?', 'single_choice',
                     json.dumps(['راضٍ جدًا', 'راضٍ', 'غير راضٍ', 'غير راضٍ إطلاقًا'], ensure_ascii=False),
                     json.dumps(['Very Satisfied', 'Satisfied', 'Not Satisfied', 'Not Satisfied at All']), True),
                    ('ما مدى رضاك عن المتابعة الدورية لحالة الطلبات؟', 'How satisfied are you with the periodic follow-up on request status?', 'single_choice',
                     json.dumps(['راضٍ جدًا', 'راضٍ', 'غير راضٍ', 'غير راضٍ إطلاقًا'], ensure_ascii=False),
                     json.dumps(['Very Satisfied', 'Satisfied', 'Not Satisfied', 'Not Satisfied at All']), True),
                ]),
                ('رابعاً: الكفاءة التشغيلية والقيمة المضافة', 'Fourth: Operational Efficiency and Added Value', [
                    ('ما مدى مساهمة الإدارة في تسهيل إنجاز الأعمال الخاصة بقطاعكم؟', "How satisfied are you with the department's contribution to facilitating your sector's work?", 'single_choice',
                     json.dumps(['راضٍ جدًا', 'راضٍ', 'غير راضٍ', 'غير راضٍ إطلاقًا'], ensure_ascii=False),
                     json.dumps(['Very Satisfied', 'Satisfied', 'Not Satisfied', 'Not Satisfied at All']), True),
                    ('ما مدى رضاك عن مرونة الإدارة في التعامل مع المتطلبات المختلفة؟', "How satisfied are you with the department's flexibility in dealing with different requirements?", 'single_choice',
                     json.dumps(['راضٍ جدًا', 'راضٍ', 'غير راضٍ', 'غير راضٍ إطلاقًا'], ensure_ascii=False),
                     json.dumps(['Very Satisfied', 'Satisfied', 'Not Satisfied', 'Not Satisfied at All']), True),
                    ('ما مدى ثقتك في المعلومات أو المخرجات الصادرة عن الإدارة؟', 'How satisfied are you with your trust in the information or outputs issued by the department?', 'single_choice',
                     json.dumps(['راضٍ جدًا', 'راضٍ', 'غير راضٍ', 'غير راضٍ إطلاقًا'], ensure_ascii=False),
                     json.dumps(['Very Satisfied', 'Satisfied', 'Not Satisfied', 'Not Satisfied at All']), True),
                    ('ما مدى رضاك عن مستوى التنسيق بين إدارة العقود والضمانات وباقي الإدارات؟', 'How satisfied are you with the coordination level between the Contracts and Guarantees Department and other departments?', 'single_choice',
                     json.dumps(['راضٍ جدًا', 'راضٍ', 'غير راضٍ', 'غير راضٍ إطلاقًا'], ensure_ascii=False),
                     json.dumps(['Very Satisfied', 'Satisfied', 'Not Satisfied', 'Not Satisfied at All']), True),
                    ('بشكل عام، ما مدى رضاك عن تجربتك مع إدارة العقود والضمانات؟', 'Overall, how satisfied are you with your experience with the Contracts and Guarantees Department?', 'single_choice',
                     json.dumps(['راضٍ جدًا', 'راضٍ', 'غير راضٍ', 'غير راضٍ إطلاقًا'], ensure_ascii=False),
                     json.dumps(['Very Satisfied', 'Satisfied', 'Not Satisfied', 'Not Satisfied at All']), True),
                ]),
                ('خامساً: أسئلة مفتوحة', 'Fifth: Open Questions', [
                    ('من وجهة نظرك، ما أهم التحديات أو المشكلات التي تحتاج إدارة العقود والضمانات إلى العمل على تحسينها؟', 'From your perspective, what are the main challenges or issues that the Contracts and Guarantees Department needs to work on improving?', 'text', None, None, False),
                    ('ما المقترحات أو الأفكار التي ترى أنها ستسهم في تحسين جودة الخدمة وسرعة الإنجاز والتعاون بين الإدارات؟', 'What suggestions or ideas do you think will contribute to improving service quality, completion speed, and inter-departmental cooperation?', 'text', None, None, False),
                ])
            ]
            print("  [OK] Sample survey loaded from default (TXT file not found or empty)")

        for s_idx, (s_ar, s_en, qs) in enumerate(sections_data, 1):
            scur = con.execute("INSERT INTO sections (survey_id,title_ar,title_en,order_num) VALUES (?,?,?,?)",
                               (sid, s_ar, s_en, s_idx))
            sec_id = scur.lastrowid
            for q_idx, q_tuple in enumerate(qs, 1):
                q_ar, q_en, qtype, opts_ar, opts_en, required = q_tuple
                con.execute("""INSERT INTO questions
                    (section_id,text_ar,text_en,question_type,options_ar,options_en,is_required,order_num)
                    VALUES (?,?,?,?,?,?,?,?)""",
                    (sec_id, q_ar, q_en, qtype, opts_ar, opts_en, 1 if required else 0, q_idx))

        total_q = sum(len(qs) for _, _, qs in sections_data)
        print(f"  [OK] Survey created: {len(sections_data)} sections, {total_q} questions")

    con.commit()
    con.close()


if __name__ == '__main__':
    initialize_db()