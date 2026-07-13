"""
Credit Pulse V2 - AI Center admin blueprint.
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import current_user

from app.auth.decorators import admin_required, super_admin_required
from app.models import Survey, AIAnalysisType, AISettings, AuditAction
from app.surveys.services import list_all_surveys
from app.ai import gemini_service as ai_service
from app.ai.crypto_utils import encrypt_value, decrypt_value, mask_value
from app.ai.analyzer import run_analysis, ask_question, list_analysis_history, list_chat_history, AnalysisError
from app.auth.services import log_action
from app.extensions import db
from utils.translations import get_lang, t, get_all_translations

ai_bp = Blueprint('ai', __name__, url_prefix='/admin/ai')


@ai_bp.route('/settings', methods=['GET', 'POST'])
@super_admin_required
def settings():
    lang = get_lang()
    tr = get_all_translations()
    ai_settings = ai_service.get_settings()

    if request.method == 'POST':
        new_key = request.form.get('api_key', '').strip()
        model_name = request.form.get('model_name', '').strip()

        if not ai_settings:
            ai_settings = AISettings(id=1, provider='gemini')
            db.session.add(ai_settings)

        if new_key:  # blank means "leave the existing key unchanged"
            ai_settings.api_key_encrypted = encrypt_value(new_key)
        ai_settings.model_name = model_name or None
        ai_settings.updated_by = current_user.id
        db.session.commit()

        log_action(AuditAction.UPDATE, 'AISettings', entity_id=ai_settings.id,
                   details='API key updated' if new_key else 'Model updated (key unchanged)')
        flash('تم حفظ إعدادات الذكاء الاصطناعي' if lang == 'ar' else 'AI settings saved', 'success')
        return redirect(url_for('ai.settings'))

    masked_key = None
    if ai_settings and ai_settings.api_key_encrypted:
        decrypted = decrypt_value(ai_settings.api_key_encrypted)
        masked_key = mask_value(decrypted) if decrypted else '(saved, but undecryptable with the current SECRET_KEY)'

    return render_template('admin/ai_settings.html', lang=lang, tr=tr, t=t,
                            ai_settings=ai_settings, masked_key=masked_key,
                            default_model=ai_service.DEFAULT_MODEL,
                            ai_configured=ai_service.is_configured())


@ai_bp.route('/')
@admin_required
def index():
    lang = get_lang()
    tr = get_all_translations()
    surveys = list_all_surveys()
    recent = list_analysis_history(limit=15)
    return render_template('admin/ai_center.html', lang=lang, tr=tr, t=t,
                            surveys=surveys, survey=None, recent=recent,
                            ai_configured=ai_service.is_configured(),
                            analysis_types=AIAnalysisType.ALL)


@ai_bp.route('/<int:survey_id>')
@admin_required
def survey_ai(survey_id):
    lang = get_lang()
    tr = get_all_translations()
    survey = Survey.query.get_or_404(survey_id)
    surveys = list_all_surveys()
    history = list_analysis_history(survey_id=survey_id)
    return render_template('admin/ai_center.html', lang=lang, tr=tr, t=t,
                            surveys=surveys, survey=survey, recent=history,
                            ai_configured=ai_service.is_configured(),
                            analysis_types=AIAnalysisType.ALL)


@ai_bp.route('/<int:survey_id>/analyze/<analysis_type>', methods=['POST'])
@admin_required
def analyze(survey_id, analysis_type):
    lang = get_lang()
    survey = Survey.query.get_or_404(survey_id)
    compare_survey = None
    if analysis_type == AIAnalysisType.SURVEY_COMPARISON:
        compare_id = request.form.get('compare_survey_id', type=int)
        compare_survey = Survey.query.get(compare_id) if compare_id else None

    try:
        run_analysis(survey, analysis_type, lang=lang, requested_by=current_user, compare_survey=compare_survey)
        flash('تم تنفيذ التحليل بنجاح' if lang == 'ar' else 'Analysis completed successfully', 'success')
    except AnalysisError as exc:
        flash((f'فشل التحليل: {exc}' if lang == 'ar' else f'Analysis failed: {exc}'), 'error')
    return redirect(url_for('ai.survey_ai', survey_id=survey.id))


@ai_bp.route('/chat', methods=['GET', 'POST'])
@admin_required
def chat():
    lang = get_lang()
    tr = get_all_translations()
    survey_id = request.values.get('survey_id', type=int)
    survey = Survey.query.get(survey_id) if survey_id else None
    surveys = list_all_surveys()

    if request.method == 'POST':
        question = request.form.get('question', '').strip()
        if question:
            try:
                ask_question(question, survey=survey, lang=lang, admin=current_user)
            except AnalysisError as exc:
                flash((f'فشل السؤال: {exc}' if lang == 'ar' else f'Question failed: {exc}'), 'error')
        return redirect(url_for('ai.chat', survey_id=survey_id) if survey_id else url_for('ai.chat'))

    history = list_chat_history(survey_id=survey_id)
    return render_template('admin/ai_chat.html', lang=lang, tr=tr, t=t,
                            survey=survey, surveys=surveys, history=history,
                            ai_configured=ai_service.is_configured())


@ai_bp.route('/history')
@admin_required
def history():
    lang = get_lang()
    tr = get_all_translations()
    records = list_analysis_history(limit=200)
    return render_template('admin/ai_history.html', lang=lang, tr=tr, t=t, records=records)
