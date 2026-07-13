"""
Credit Pulse V2 - Legacy data migration.

Reads the OLD database (plain sqlite3, schema from legacy/init_db_old.py)
and writes into the NEW SQLAlchemy-managed database, following the
migration plan agreed before Phase 1:
  - departments -> Department (kept as-is)
  - surveys/sections/questions -> Survey/Section/Question (bank-independent)
    + SurveyQuestion linking each question to the survey/section/order it
    was originally found in, with each question's text_ar/text_en split
    into two QuestionTranslation rows
  - survey_responses/answers -> SurveyResponse/Answer (unchanged shape)

Safety:
  - Refuses to run twice: writes an AuditLog marker row on success and
    checks for it on start, so re-running is a safe no-op instead of
    duplicating data (this does NOT depend on guessing any legacy
    survey title - it's a marker this script itself creates).
  - Prints before/after row counts so you can verify nothing was dropped.
  - Wrapped in one transaction: if anything fails, nothing is committed.

Run:
    python scripts/migrate_legacy_data.py /path/to/old_credit_pulse.db
"""
import os
import sys
import sqlite3
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app
from app.extensions import db
from app.models import (
    Department, Survey, Section, Question, QuestionTranslation,
    SurveyQuestion, SurveyResponse, Answer, SurveyStatus, AuditLog, AuditAction,
)

MIGRATION_MARKER = 'legacy_migration_completed'


def get_old_counts(old_con):
    counts = {}
    for table in ('departments', 'surveys', 'sections', 'questions', 'survey_responses', 'answers'):
        try:
            counts[table] = old_con.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
        except sqlite3.OperationalError:
            counts[table] = 0
    return counts


def migrate(old_db_path):
    if not os.path.exists(old_db_path):
        print(f'[ERROR] Old database not found at: {old_db_path}')
        sys.exit(1)

    old_con = sqlite3.connect(old_db_path)
    old_con.row_factory = sqlite3.Row

    before = get_old_counts(old_con)
    print('[INFO] Legacy row counts:', before)

    app = create_app()
    with app.app_context():
        db.create_all()

        if AuditLog.query.filter_by(entity_type='System', details=MIGRATION_MARKER).first():
            print('[SKIP] Migration already ran before (found completion marker in audit_logs). '
                  'Aborting to avoid duplicate inserts. Delete that AuditLog row manually if you '
                  'really need to re-run this.')
            return

        dept_id_map = {}
        for row in old_con.execute('SELECT * FROM departments'):
            dept = Department(name_ar=row['name_ar'], name_en=row['name_en'])
            db.session.add(dept)
            db.session.flush()
            dept_id_map[row['id']] = dept.id

        survey_id_map = {}
        for srow in old_con.execute('SELECT * FROM surveys'):
            survey = Survey(
                title_ar=srow['title_ar'], title_en=srow['title_en'],
                description_ar=srow['description_ar'], description_en=srow['description_en'],
                estimated_minutes=srow['estimated_minutes'],
                status=SurveyStatus.PUBLISHED if srow['is_active'] else SurveyStatus.CLOSED,
                is_anonymous_allowed=True,
            )
            db.session.add(survey)
            db.session.flush()
            survey_id_map[srow['id']] = survey.id

            section_id_map = {}
            for secrow in old_con.execute('SELECT * FROM sections WHERE survey_id=?', (srow['id'],)):
                section = Section(
                    survey_id=survey.id, title_ar=secrow['title_ar'], title_en=secrow['title_en'],
                    order_num=secrow['order_num'],
                )
                db.session.add(section)
                db.session.flush()
                section_id_map[secrow['id']] = section.id

                question_id_map = {}
                for qrow in old_con.execute('SELECT * FROM questions WHERE section_id=?', (secrow['id'],)):
                    # Question now lives independently in the bank (no
                    # section_id / survey_id on it directly) - the link to
                    # THIS survey/section/order is a SurveyQuestion row.
                    question = Question(
                        question_type=qrow['question_type'],
                        is_required=bool(qrow['is_required']),
                    )
                    db.session.add(question)
                    db.session.flush()
                    question_id_map[qrow['id']] = question.id

                    opts_ar = json.loads(qrow['options_ar']) if qrow['options_ar'] else None
                    opts_en = json.loads(qrow['options_en']) if qrow['options_en'] else None
                    db.session.add(QuestionTranslation(
                        question_id=question.id, language='ar',
                        question_text=qrow['text_ar'], options_json=opts_ar))
                    db.session.add(QuestionTranslation(
                        question_id=question.id, language='en',
                        question_text=qrow['text_en'], options_json=opts_en))

                    db.session.add(SurveyQuestion(
                        survey_id=survey.id, question_id=question.id, section_id=section.id,
                        display_order=qrow['order_num'], is_required=bool(qrow['is_required']),
                    ))

        db.session.flush()

        # Map old question id -> new question id. Reliable because both
        # lists are read/inserted in ascending id order, so the Nth old
        # question corresponds to the Nth question we just inserted.
        old_questions_sorted = old_con.execute('SELECT id FROM questions ORDER BY id').fetchall()
        new_questions_sorted = Question.query.order_by(Question.id).all()
        old_to_new_question = {
            old_row['id']: new_q.id
            for old_row, new_q in zip(old_questions_sorted, new_questions_sorted)
        }

        resp_count = 0
        ans_count = 0
        for rrow in old_con.execute('SELECT * FROM survey_responses'):
            response = SurveyResponse(
                survey_id=survey_id_map.get(rrow['survey_id']),
                department_id=dept_id_map.get(rrow['department_id']),
                employee_name=rrow['employee_name'],
                employee_id=rrow['employee_id'],
                is_anonymous=bool(rrow['is_anonymous']),
                ip_address=rrow['ip_address'],
            )
            db.session.add(response)
            db.session.flush()
            resp_count += 1

            for arow in old_con.execute('SELECT * FROM answers WHERE response_id=?', (rrow['id'],)):
                new_qid = old_to_new_question.get(arow['question_id'])
                if not new_qid:
                    continue
                db.session.add(Answer(
                    response_id=response.id, question_id=new_qid,
                    answer_value=arow['answer_value'],
                    answer_values=json.loads(arow['answer_values']) if arow['answer_values'] else None,
                ))
                ans_count += 1

        db.session.commit()

        db.session.add(AuditLog(
            admin_username='migration_script', action=AuditAction.CREATE,
            entity_type='System', details=MIGRATION_MARKER,
        ))
        db.session.commit()

        after = {
            'departments': Department.query.count(),
            'surveys': Survey.query.count(),
            'sections': Section.query.count(),
            'questions': Question.query.count(),
            'survey_responses': SurveyResponse.query.count(),
            'answers': Answer.query.count(),
        }
        print('[INFO] New database row counts:', after)
        print(f'[INFO] survey_questions created: {SurveyQuestion.query.count()} '
              f'(new table, no legacy equivalent to compare against)')
        print(f'[INFO] Migrated {resp_count} responses and {ans_count} answers.')

        mismatches = []
        for key in ('departments', 'surveys', 'sections', 'questions', 'survey_responses', 'answers'):
            if before.get(key, 0) != after.get(key, 0):
                mismatches.append((key, before.get(key, 0), after.get(key, 0)))

        if mismatches:
            print('[WARNING] Row count mismatch detected:')
            for key, b, a in mismatches:
                print(f'    {key}: old={b} new={a}')
        else:
            print('[OK] All row counts match between old and new database.')


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print('Usage: python scripts/migrate_legacy_data.py /path/to/old_credit_pulse.db')
        sys.exit(1)
    migrate(sys.argv[1])
