"""
Credit Pulse V2 - Analytics: unified export/AI context builder.

Found during Phase 4 review: excel_builder.py and pdf_builder.py had
independently written the exact same 2 lines to compute total eligible
headcount + participation rate. That's the real, concrete sign this
needed a single assembly point rather than "the analytics layer is
enough" - the analytics FUNCTIONS were properly separated already, but
nothing composed them into one shared bundle, so each consumer quietly
re-composed it themselves.

build_export_context() is that single assembly point. Excel, PDF, and
(Phase 5) the AI Center should all call this once and then only format/
present what it returns - never re-derive any of these numbers.
"""
from datetime import datetime, timezone

from app.models import Survey
from app.analytics.kpi import (
    overall_survey_score, participation_rate, department_breakdown,
    question_breakdown, comments_summary, compare_surveys,
)


def build_export_context(survey, lang='ar'):
    """Returns a plain dict - JSON-serializable except for the
    'generated_at' datetime - with every number Export/AI could need
    for this survey. Nothing in here is computed; every value is a
    direct pass-through from app.analytics.kpi."""
    total_responses = len(survey.responses)
    overall_score_5, overall_score_pct = overall_survey_score(survey)
    dept_stats = department_breakdown(survey)
    question_stats = question_breakdown(survey)
    comment_stats = comments_summary(survey)

    total_eligible = sum((d['employee_count'] or 0) for d in dept_stats if d['employee_count'])
    overall_participation = participation_rate(total_responses, total_eligible) if total_eligible else None

    parent_survey = Survey.query.get(survey.parent_survey_id) if survey.parent_survey_id else None
    trend_comparison = compare_surveys(parent_survey, survey) if parent_survey else None

    return {
        'survey': {
            'id': survey.id, 'title_ar': survey.title_ar, 'title_en': survey.title_en,
            'version': survey.version, 'status': survey.status,
            'parent_survey_id': survey.parent_survey_id,
        },
        'executive_summary': {
            'total_responses': total_responses,
            'overall_score_5': overall_score_5,
            'overall_score_pct': overall_score_pct,
            'overall_participation': overall_participation,
        },
        'departments': dept_stats,
        'questions': question_stats,
        'comments': comment_stats,
        'trend_comparison': trend_comparison,
        'generated_at': datetime.now(timezone.utc),
    }
