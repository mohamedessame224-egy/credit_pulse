"""
Credit Pulse V2 - Survey Builder admin blueprint.
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash

from app.auth.decorators import admin_required
from app.models import Survey, Section, SurveyQuestion, Question, Department
from app.surveys.services import (
    create_survey, update_survey_details, add_section, attach_question, detach_question,
    publish_survey, close_survey, archive_survey, create_new_version,
    list_all_surveys, get_all_survey_sections_with_questions, SurveyNotEditableError,
)
from utils.translations import get_lang, t, get_all_translations

surveys_bp = Blueprint('surveys', __name__, url_prefix='/admin/surveys')


@surveys_bp.route('/')
@admin_required
def list_surveys():
    lang = get_lang()
    tr = get_all_translations()
    surveys = list_all_surveys()
    return render_template('admin/surveys.html', lang=lang, tr=tr, t=t,
                            surveys=surveys, departments=Department.query.filter_by(is_active=True).all())


@surveys_bp.route('/create', methods=['POST'])
@admin_required
def create():
    lang = get_lang()
    title_ar = request.form.get('title_ar', '').strip()
    title_en = request.form.get('title_en', '').strip()
    if not title_ar or not title_en:
        flash('عنوان الاستبيان بالعربي والإنجليزي مطلوب' if lang == 'ar'
              else 'Survey title is required in both languages', 'error')
        return redirect(url_for('surveys.list_surveys'))

    survey = create_survey(
        title_ar=title_ar, title_en=title_en,
        description_ar=request.form.get('description_ar', ''),
        description_en=request.form.get('description_en', ''),
        estimated_minutes=request.form.get('estimated_minutes', type=int) or 10,
        is_anonymous_allowed=request.form.get('is_anonymous_allowed') == 'on',
        department_ids=[int(x) for x in request.form.getlist('department_ids')],
    )
    flash('تم إنشاء الاستبيان كمسودة. الآن أضف الأقسام والأسئلة' if lang == 'ar'
          else 'Survey created as a draft. Now add sections and questions', 'success')
    return redirect(url_for('surveys.builder', survey_id=survey.id))


@surveys_bp.route('/<int:survey_id>/builder')
@admin_required
def builder(survey_id):
    lang = get_lang()
    tr = get_all_translations()
    survey = Survey.query.get_or_404(survey_id)
    sections_with_questions = get_all_survey_sections_with_questions(survey)

    attached_question_ids = {sq.question_id for sq in survey.survey_questions}
    available_questions = Question.query.filter_by(is_active=True).order_by(Question.created_at).all()
    available_questions = [q for q in available_questions if q.id not in attached_question_ids]

    return render_template(
        'admin/survey_builder.html', lang=lang, tr=tr, t=t,
        survey=survey, sections_with_questions=sections_with_questions,
        available_questions=available_questions,
        departments=Department.query.filter_by(is_active=True).all(),
    )


@surveys_bp.route('/<int:survey_id>/edit', methods=['POST'])
@admin_required
def edit(survey_id):
    lang = get_lang()
    survey = Survey.query.get_or_404(survey_id)
    try:
        update_survey_details(
            survey,
            title_ar=request.form.get('title_ar', ''), title_en=request.form.get('title_en', ''),
            description_ar=request.form.get('description_ar', ''),
            description_en=request.form.get('description_en', ''),
            estimated_minutes=request.form.get('estimated_minutes', type=int) or 10,
            is_anonymous_allowed=request.form.get('is_anonymous_allowed') == 'on',
            department_ids=[int(x) for x in request.form.getlist('department_ids')],
        )
        flash('تم حفظ التعديلات' if lang == 'ar' else 'Changes saved', 'success')
    except SurveyNotEditableError:
        flash('لا يمكن تعديل استبيان منشور مباشرة - أنشئ نسخة جديدة أولاً' if lang == 'ar'
              else 'A published survey cannot be edited directly - create a new version first', 'error')
    return redirect(url_for('surveys.builder', survey_id=survey.id))


@surveys_bp.route('/<int:survey_id>/sections/create', methods=['POST'])
@admin_required
def create_section(survey_id):
    lang = get_lang()
    survey = Survey.query.get_or_404(survey_id)
    title_ar = request.form.get('title_ar', '').strip()
    title_en = request.form.get('title_en', '').strip()
    try:
        if not title_ar or not title_en:
            raise ValueError('missing title')
        add_section(survey, title_ar, title_en)
        flash('تم إضافة القسم' if lang == 'ar' else 'Section added', 'success')
    except SurveyNotEditableError:
        flash('لا يمكن تعديل استبيان منشور مباشرة' if lang == 'ar'
              else 'A published survey cannot be edited directly', 'error')
    except ValueError:
        flash('اسم القسم بالعربي والإنجليزي مطلوب' if lang == 'ar'
              else 'Section title is required in both languages', 'error')
    return redirect(url_for('surveys.builder', survey_id=survey.id))


@surveys_bp.route('/<int:survey_id>/questions/attach', methods=['POST'])
@admin_required
def attach_questions(survey_id):
    lang = get_lang()
    survey = Survey.query.get_or_404(survey_id)
    section = Section.query.get_or_404(request.form.get('section_id', type=int))
    question_ids = [int(x) for x in request.form.getlist('question_ids')]

    try:
        if section.survey_id != survey.id:
            raise ValueError('section does not belong to this survey')
        if not question_ids:
            flash('اختر سؤال واحد على الأقل' if lang == 'ar' else 'Select at least one question', 'error')
        else:
            for qid in question_ids:
                question = Question.query.get(qid)
                if question:
                    attach_question(survey, question, section)
            flash('تم إضافة الأسئلة للاستبيان' if lang == 'ar' else 'Questions added to the survey', 'success')
    except SurveyNotEditableError:
        flash('لا يمكن تعديل استبيان منشور مباشرة' if lang == 'ar'
              else 'A published survey cannot be edited directly', 'error')
    except ValueError:
        flash('حدث خطأ غير متوقع' if lang == 'ar' else 'Something went wrong', 'error')
    return redirect(url_for('surveys.builder', survey_id=survey.id))


@surveys_bp.route('/<int:survey_id>/questions/<int:sq_id>/detach', methods=['POST'])
@admin_required
def detach(survey_id, sq_id):
    lang = get_lang()
    survey = Survey.query.get_or_404(survey_id)
    sq = SurveyQuestion.query.get_or_404(sq_id)
    try:
        detach_question(survey, sq)
        flash('تم إزالة السؤال من الاستبيان' if lang == 'ar' else 'Question removed from the survey', 'success')
    except SurveyNotEditableError:
        flash('لا يمكن تعديل استبيان منشور مباشرة' if lang == 'ar'
              else 'A published survey cannot be edited directly', 'error')
    except ValueError:
        flash('حدث خطأ غير متوقع' if lang == 'ar' else 'Something went wrong', 'error')
    return redirect(url_for('surveys.builder', survey_id=survey.id))


@surveys_bp.route('/<int:survey_id>/publish', methods=['POST'])
@admin_required
def publish(survey_id):
    lang = get_lang()
    survey = Survey.query.get_or_404(survey_id)
    try:
        publish_survey(survey)
        flash('تم نشر الاستبيان - أصبح متاحًا الآن للموظفين' if lang == 'ar'
              else 'Survey published - it is now available to employees', 'success')
    except (SurveyNotEditableError, ValueError) as e:
        flash(str(e), 'error')
    return redirect(url_for('surveys.builder', survey_id=survey.id))


@surveys_bp.route('/<int:survey_id>/close', methods=['POST'])
@admin_required
def close(survey_id):
    lang = get_lang()
    survey = Survey.query.get_or_404(survey_id)
    try:
        close_survey(survey)
        flash('تم إغلاق الاستبيان' if lang == 'ar' else 'Survey closed', 'success')
    except ValueError as e:
        flash(str(e), 'error')
    return redirect(url_for('surveys.builder', survey_id=survey.id))


@surveys_bp.route('/<int:survey_id>/archive', methods=['POST'])
@admin_required
def archive(survey_id):
    lang = get_lang()
    survey = Survey.query.get_or_404(survey_id)
    try:
        archive_survey(survey)
        flash('تمت أرشفة الاستبيان' if lang == 'ar' else 'Survey archived', 'success')
    except ValueError as e:
        flash(str(e), 'error')
    return redirect(url_for('surveys.list_surveys'))


@surveys_bp.route('/<int:survey_id>/new-version', methods=['POST'])
@admin_required
def new_version(survey_id):
    lang = get_lang()
    survey = Survey.query.get_or_404(survey_id)
    try:
        clone = create_new_version(survey)
        flash(f'تم إنشاء نسخة جديدة (v{clone.version}) - عدّل فيها بحرية، النسخة المنشورة لم تتأثر' if lang == 'ar'
              else f'New version created (v{clone.version}) - edit it freely, the published version is untouched',
              'success')
        return redirect(url_for('surveys.builder', survey_id=clone.id))
    except ValueError as e:
        flash(str(e), 'error')
        return redirect(url_for('surveys.builder', survey_id=survey.id))
