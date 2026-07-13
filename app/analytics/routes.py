"""
Credit Pulse V2 - Analytics presentation layer.

IMPORTANT (per Phase 3 requirement #1/#2): this file only orchestrates -
it calls into scoring.py / department_metrics.py / question_analysis.py /
trend_analysis.py and hands their already-computed results straight to
render_template(). No averages, percentages, or aggregation happen here
or in the templates - if a number appears on screen, it was computed in
one of those four modules.
"""
from flask import Blueprint, render_template, request, abort

from app.auth.decorators import admin_required
from app.models import Survey, Question
from app.surveys.services import get_current_published_survey, list_all_surveys
from app.analytics.kpi import (
    RATING_SCALE_MIN, RATING_SCALE_MAX, overall_survey_score, participation_rate,
    department_breakdown, question_breakdown, comments_summary,
    compare_surveys, question_trend, comparable_surveys,
)
from utils.translations import get_lang, t, get_all_translations

analytics_bp = Blueprint('analytics', __name__, url_prefix='/admin/analytics')


@analytics_bp.route('/')
@admin_required
def index():
    lang = get_lang()
    current = get_current_published_survey()
    if current:
        return survey_dashboard(current.id)
    surveys = list_all_surveys()
    tr = get_all_translations()
    return render_template('admin/analytics_picker.html', lang=lang, tr=tr, t=t, surveys=surveys)


@analytics_bp.route('/<int:survey_id>')
@admin_required
def survey_dashboard(survey_id):
    lang = get_lang()
    tr = get_all_translations()
    survey = Survey.query.get_or_404(survey_id)

    total_responses = len(survey.responses)
    overall_score_5, overall_score_pct = overall_survey_score(survey)
    dept_stats = department_breakdown(survey)
    question_stats = question_breakdown(survey)
    comments = comments_summary(survey)

    total_eligible = sum((d['employee_count'] or 0) for d in dept_stats if d['employee_count'])
    overall_participation = participation_rate(total_responses, total_eligible) if total_eligible else None

    all_surveys = list_all_surveys()

    return render_template(
        'admin/analytics_dashboard.html', lang=lang, tr=tr, t=t,
        survey=survey, all_surveys=all_surveys,
        total_responses=total_responses,
        overall_score_5=overall_score_5, overall_score_pct=overall_score_pct,
        overall_participation=overall_participation,
        dept_stats=dept_stats, question_stats=question_stats, comments=comments,
        rating_scale_min=RATING_SCALE_MIN, rating_scale_max=RATING_SCALE_MAX,
    )


@analytics_bp.route('/compare')
@admin_required
def compare_picker():
    lang = get_lang()
    tr = get_all_translations()
    surveys = comparable_surveys()
    survey_a_id = request.args.get('survey_a', type=int)
    survey_b_id = request.args.get('survey_b', type=int)

    comparison = None
    if survey_a_id and survey_b_id and survey_a_id != survey_b_id:
        survey_a = Survey.query.get(survey_a_id)
        survey_b = Survey.query.get(survey_b_id)
        if not survey_a or not survey_b:
            abort(404)
        comparison = compare_surveys(survey_a, survey_b)

    return render_template(
        'admin/analytics_compare.html', lang=lang, tr=tr, t=t,
        surveys=surveys, comparison=comparison,
        survey_a_id=survey_a_id, survey_b_id=survey_b_id,
    )


@analytics_bp.route('/question/<int:question_id>/trend')
@admin_required
def question_trend_view(question_id):
    lang = get_lang()
    tr = get_all_translations()
    question = Question.query.get_or_404(question_id)
    points = question_trend(question_id)
    return render_template('admin/analytics_question_trend.html', lang=lang, tr=tr, t=t,
                            question=question, points=points)
