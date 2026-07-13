"""
Credit Pulse V2 - Question Bank admin blueprint.
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash

from app.auth.decorators import admin_required
from app.models import Question, QuestionType
from app.questions.services import create_question, update_question, set_active, list_bank_questions
from utils.translations import get_lang, t, get_all_translations

questions_bp = Blueprint('questions', __name__, url_prefix='/admin/questions')


def _parse_options(raw):
    """Options come from the form as one-per-line text -> list[str]."""
    if not raw:
        return None
    return [line.strip() for line in raw.splitlines() if line.strip()]


@questions_bp.route('/')
@admin_required
def list_questions():
    lang = get_lang()
    tr = get_all_translations()
    questions = list_bank_questions()
    return render_template('admin/question_bank.html', lang=lang, tr=tr, t=t,
                            questions=questions, question_types=QuestionType.ALL,
                            choice_types=QuestionType.CHOICE_TYPES)


@questions_bp.route('/create', methods=['POST'])
@admin_required
def create():
    lang = get_lang()
    qtype = request.form.get('question_type')
    text_ar = request.form.get('text_ar', '').strip()
    text_en = request.form.get('text_en', '').strip()
    is_required = request.form.get('is_required') == 'on'
    category = request.form.get('category', '').strip()
    options_ar = _parse_options(request.form.get('options_ar', ''))
    options_en = _parse_options(request.form.get('options_en', ''))

    if qtype not in QuestionType.ALL or not text_ar or not text_en:
        flash('بيانات السؤال غير مكتملة' if lang == 'ar' else 'Question data is incomplete', 'error')
    elif qtype in QuestionType.CHOICE_TYPES and (not options_ar or not options_en):
        flash('الأسئلة الاختيارية تحتاج خيارات بالعربي والإنجليزي' if lang == 'ar'
              else 'Choice questions need options in both languages', 'error')
    else:
        create_question(qtype, text_ar, text_en, options_ar, options_en, is_required, category)
        flash('تم إضافة السؤال' if lang == 'ar' else 'Question added', 'success')
    return redirect(url_for('questions.list_questions'))


@questions_bp.route('/<int:question_id>/edit', methods=['POST'])
@admin_required
def edit(question_id):
    lang = get_lang()
    question = Question.query.get_or_404(question_id)
    qtype = request.form.get('question_type')
    text_ar = request.form.get('text_ar', '').strip()
    text_en = request.form.get('text_en', '').strip()
    is_required = request.form.get('is_required') == 'on'
    category = request.form.get('category', '').strip()
    options_ar = _parse_options(request.form.get('options_ar', ''))
    options_en = _parse_options(request.form.get('options_en', ''))

    if qtype not in QuestionType.ALL or not text_ar or not text_en:
        flash('بيانات السؤال غير مكتملة' if lang == 'ar' else 'Question data is incomplete', 'error')
    elif qtype in QuestionType.CHOICE_TYPES and (not options_ar or not options_en):
        flash('الأسئلة الاختيارية تحتاج خيارات بالعربي والإنجليزي' if lang == 'ar'
              else 'Choice questions need options in both languages', 'error')
    else:
        update_question(question, qtype, text_ar, text_en, options_ar, options_en, is_required, category)
        flash('تم تحديث السؤال' if lang == 'ar' else 'Question updated', 'success')
    return redirect(url_for('questions.list_questions'))


@questions_bp.route('/<int:question_id>/toggle', methods=['POST'])
@admin_required
def toggle(question_id):
    lang = get_lang()
    question = Question.query.get_or_404(question_id)
    set_active(question, not question.is_active)
    flash(('تم تعطيل السؤال' if question.is_active is False else 'تم تفعيل السؤال') if lang == 'ar'
          else ('Question deactivated' if not question.is_active else 'Question activated'), 'success')
    return redirect(url_for('questions.list_questions'))
