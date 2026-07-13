"""
Credit Pulse V2 - General admin blueprint.

Phase 1 only ships a simple counts + recent-activity dashboard. The full
analytics dashboard (current survey results, department breakdown,
historical comparison) is Phase 3 - rebuilding it now would be wasted
work since Phase 2 (Survey Engine) hasn't even created real survey data
to analyze yet.
"""
from flask import Blueprint, render_template

from app.auth.decorators import admin_required
from app.models import Department, Question, Admin, AuditLog, Survey
from app.surveys.services import get_current_published_survey
from utils.translations import get_lang, t, get_all_translations

admin_bp = Blueprint('admin', __name__)


@admin_bp.route('/admin/dashboard')
@admin_required
def dashboard():
    lang = get_lang()
    tr = get_all_translations()

    active_departments_count = Department.query.filter_by(is_active=True).count()
    active_questions_count = Question.query.filter_by(is_active=True).count()
    admins_count = Admin.query.filter_by(is_active=True).count()
    surveys_count = Survey.query.count()
    current_survey = get_current_published_survey()
    recent_logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(10).all()

    return render_template(
        'admin/dashboard.html',
        lang=lang, tr=tr, t=t,
        active_departments_count=active_departments_count,
        active_questions_count=active_questions_count,
        admins_count=admins_count,
        surveys_count=surveys_count,
        current_survey=current_survey,
        recent_logs=recent_logs,
    )
