"""
Credit Pulse V2 - Analytics: unified import surface.

Per the Phase 3 review: Dashboard, Excel Export (Phase 4), and AI Center
(Phase 5) should all pull KPI data from ONE place instead of reaching
into four separate files. This module doesn't compute anything itself -
it's a thin re-export, not renamed wrapper functions - so there's never
two names for the same calculation to keep in sync.

    from app.analytics.kpi import overall_survey_score, department_breakdown, ...

is the only import line any presentation/export/AI code should need for
survey analytics.
"""
from app.analytics.scoring import (  # noqa: F401
    RATING_SCALE_MIN, RATING_SCALE_MAX,
    average_rating, rating_to_percentage, participation_rate,
    overall_survey_score, collect_answers_by_question,
)
from app.analytics.department_metrics import department_breakdown  # noqa: F401
from app.analytics.question_analysis import question_breakdown, comments_summary  # noqa: F401
from app.analytics.trend_analysis import compare_surveys, question_trend, comparable_surveys  # noqa: F401

__all__ = [
    'RATING_SCALE_MIN', 'RATING_SCALE_MAX',
    'average_rating', 'rating_to_percentage', 'participation_rate',
    'overall_survey_score', 'collect_answers_by_question',
    'department_breakdown',
    'question_breakdown', 'comments_summary',
    'compare_surveys', 'question_trend', 'comparable_surveys',
]
