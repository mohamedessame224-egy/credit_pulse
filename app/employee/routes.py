"""
Credit Pulse V2 - Employee portal: the real survey-taking flow.

State machine: index -> info (pick dept + anonymous/identified) -> survey
(one section per page, answers accumulate in the session) -> thanks.

In-progress answers live in `session['progress']` (not the database) so
an abandoned survey never creates a half-written SurveyResponse row -
the DB row is only created at the very end, on final submit.
"""
from flask import Blueprint, render_template, session, request, redirect, url_for, flash

from app.extensions import db
from app.models import SurveyResponse, Answer, QuestionType
from app.departments.services import list_active_departments
from app.surveys.services import get_current_published_survey, get_survey_sections_with_questions
from utils.translations import get_lang, t, get_all_translations

employee_bp = Blueprint('employee', __name__)


@employee_bp.route('/')
def index():
    lang = get_lang()
    tr = get_all_translations()
    departments = list_active_departments()
    survey = get_current_published_survey()
    return render_template('employee/welcome.html', lang=lang, tr=tr, t=t,
                            departments=departments, survey=survey)


@employee_bp.route('/survey/info', methods=['GET', 'POST'])
def info():
    lang = get_lang()
    tr = get_all_translations()
    survey = get_current_published_survey()
    if not survey:
        flash('لا يوجد استبيان متاح حاليًا' if lang == 'ar' else 'No survey is currently available', 'error')
        return redirect(url_for('employee.index'))

    departments = list_active_departments()

    if request.method == 'POST':
        dept_id = request.form.get('department_id', type=int)
        dept = next((d for d in departments if d.id == dept_id), None)
        if not dept:
            flash('يجب اختيار إدارة صحيحة' if lang == 'ar' else 'You must select a valid department', 'error')
        elif not survey.is_open_for(dept.id):
            flash('هذا الاستبيان غير متاح لإدارتك' if lang == 'ar'
                  else 'This survey is not available for your department', 'error')
        else:
            is_anonymous = bool(survey.is_anonymous_allowed and request.form.get('anonymous') == 'on')
            session['progress'] = {
                'survey_id': survey.id,
                'department_id': dept.id,
                'is_anonymous': is_anonymous,
                'employee_name': None if is_anonymous else (request.form.get('name', '').strip() or None),
                'employee_id': None if is_anonymous else (request.form.get('employee_id', '').strip() or None),
                'section_idx': 0,
                'answers': {},
            }
            return redirect(url_for('employee.survey'))

    return render_template('employee/info.html', lang=lang, tr=tr, t=t,
                            departments=departments, survey=survey)


def _load_progress_or_none():
    progress = session.get('progress')
    if not progress:
        return None, None, None
    survey = get_current_published_survey()
    if not survey or survey.id != progress.get('survey_id'):
        # Survey got closed/changed while they were mid-survey.
        session.pop('progress', None)
        return None, None, None
    sections_with_qs = get_survey_sections_with_questions(survey)
    return progress, survey, sections_with_qs


@employee_bp.route('/survey/take', methods=['GET', 'POST'])
def survey():
    lang = get_lang()
    tr = get_all_translations()
    progress, survey_obj, sections_with_qs = _load_progress_or_none()

    if not progress or not sections_with_qs:
        if progress is None:
            flash('برجاء البدء من صفحة البيانات أولاً' if lang == 'ar'
                  else 'Please start from the info page first', 'error')
        return redirect(url_for('employee.info') if get_current_published_survey() else url_for('employee.index'))

    total_sections = len(sections_with_qs)
    idx = max(0, min(progress.get('section_idx', 0), total_sections - 1))
    section, section_questions = sections_with_qs[idx]
    answers = progress.get('answers', {})

    if request.method == 'POST':
        missing_required = []
        for sq in section_questions:
            q = sq.question
            field = f'q_{q.id}'
            if q.question_type == QuestionType.MULTIPLE_CHOICE:
                vals = request.form.getlist(field)
                if vals:
                    answers[str(q.id)] = vals
                else:
                    answers.pop(str(q.id), None)
                if sq.is_required and not vals:
                    missing_required.append(q.id)
            else:
                val = request.form.get(field, '').strip()
                if val:
                    answers[str(q.id)] = val
                else:
                    answers.pop(str(q.id), None)
                if sq.is_required and not val:
                    missing_required.append(q.id)

        progress['answers'] = answers

        if missing_required:
            flash(tr.get('survey_required_msg') or
                  ('برجاء إكمال كل الأسئلة الإجبارية' if lang == 'ar' else 'Please complete all required questions'),
                  'error')
            session['progress'] = progress
            session.modified = True
            return redirect(url_for('employee.survey'))

        if 'prev' in request.form:
            progress['section_idx'] = max(0, idx - 1)
            session['progress'] = progress
            session.modified = True
            return redirect(url_for('employee.survey'))

        if 'next' in request.form:
            progress['section_idx'] = min(total_sections - 1, idx + 1)
            session['progress'] = progress
            session.modified = True
            return redirect(url_for('employee.survey'))

        if 'submit' in request.form:
            all_missing_idx = None
            for i, (sec, sqs) in enumerate(sections_with_qs):
                for sq in sqs:
                    if sq.is_required and str(sq.question_id) not in answers:
                        all_missing_idx = i
                        break
                if all_missing_idx is not None:
                    break

            if all_missing_idx is not None:
                flash('في أسئلة إجبارية لم تتم الإجابة عليها' if lang == 'ar'
                      else 'Some required questions were left unanswered', 'error')
                progress['section_idx'] = all_missing_idx
                session['progress'] = progress
                session.modified = True
                return redirect(url_for('employee.survey'))

            if survey_obj.status != 'PUBLISHED':
                session.pop('progress', None)
                flash('لم يعد هذا الاستبيان متاحًا' if lang == 'ar' else 'This survey is no longer available', 'error')
                return redirect(url_for('employee.index'))

            response = SurveyResponse(
                survey_id=survey_obj.id,
                department_id=progress['department_id'],
                is_anonymous=progress.get('is_anonymous', False),
                employee_name=progress.get('employee_name'),
                employee_id=progress.get('employee_id'),
                ip_address=request.remote_addr,
            )
            db.session.add(response)
            db.session.flush()
            for qid_str, val in answers.items():
                if isinstance(val, list):
                    db.session.add(Answer(response_id=response.id, question_id=int(qid_str), answer_values=val))
                else:
                    db.session.add(Answer(response_id=response.id, question_id=int(qid_str), answer_value=val))
            db.session.commit()

            session.pop('progress', None)
            return redirect(url_for('employee.thanks'))

        # Unknown submit - just re-render current section.
        session['progress'] = progress
        session.modified = True
        return redirect(url_for('employee.survey'))

    progress_pct = round((idx + 1) / total_sections * 100)
    all_section_titles = [sec.title(lang) for sec, _ in sections_with_qs]

    return render_template(
        'employee/survey.html', lang=lang, tr=tr, t=t,
        section=section, section_questions=section_questions,
        section_idx=idx, total_sections=total_sections, progress_pct=progress_pct,
        all_section_titles=all_section_titles, saved_answers=answers,
    )


@employee_bp.route('/survey/thanks')
def thanks():
    lang = get_lang()
    tr = get_all_translations()
    return render_template('employee/thanks.html', lang=lang, tr=tr, t=t)


@employee_bp.route('/set-language/<lang>')
def set_lang(lang):
    if lang in ('ar', 'en'):
        session['lang'] = lang
    return redirect(request.referrer or url_for('employee.index'))
