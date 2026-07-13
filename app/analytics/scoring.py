"""
Credit Pulse V2 - Analytics: core scoring primitives.

Pure functions only: no Flask, no templates, no db writes. Every
function here takes plain SQLAlchemy objects (or plain lists of them)
and returns plain dict/float/int - so the exact same functions can be
called from the admin dashboard (Phase 3), the Excel exporter
(Phase 4), and the AI analyzer (Phase 5) without duplicating a single
formula in three places.

Rating scale is fixed at 1-5 today (matches the employee-facing UI
built in Phase 2). Kept as module constants - not a database-driven
"question type registry" - because there is no second scale in use yet;
see the Phase 3 kickoff discussion for why that abstraction is deferred
until a real second scale (e.g. NPS) is actually needed. If/when that
happens, only these two constants (and the two spots that read them)
need to change.
"""
from app.models import QuestionType

RATING_SCALE_MIN = 1
RATING_SCALE_MAX = 5


def rating_to_percentage(rating_avg):
    """1-5 average -> 0-100 percentage. None stays None (no data, not zero)."""
    if rating_avg is None:
        return None
    span = RATING_SCALE_MAX - RATING_SCALE_MIN
    return round((rating_avg - RATING_SCALE_MIN) / span * 100, 1) if span else None


def average_rating(answers):
    """answers: iterable of Answer objects already known to belong to
    RATING questions. Returns (avg_1_to_5, count) - count is how many
    numeric values actually went into the average, so callers can show
    'no data yet' distinctly from a genuine low score."""
    values = []
    for a in answers:
        if a.answer_value is None:
            continue
        try:
            values.append(float(a.answer_value))
        except (TypeError, ValueError):
            continue
    if not values:
        return None, 0
    return round(sum(values) / len(values), 2), len(values)


def participation_rate(response_count, eligible_employee_count):
    """None (not 0%) when we don't have real headcount data to divide
    by - a 0% would be actively misleading, implying nobody responded
    out of a known population when really the population is just
    unknown."""
    if not eligible_employee_count or eligible_employee_count <= 0:
        return None
    return round(response_count / eligible_employee_count * 100, 1)


def rating_answers_for(answers_query_results):
    """Filter a flat list of Answer objects down to only those whose
    question is a RATING question. Kept as a tiny shared helper so
    department_metrics.py and question_analysis.py filter identically."""
    return [a for a in answers_query_results
            if a.question and a.question.question_type == QuestionType.RATING]


def collect_answers_by_question(survey):
    """Single pass over every response's answers -> {question_id: [Answer, ...]}.
    Shared by question_analysis.py and trend_analysis.py so both walk
    the same response set the same way instead of each re-querying."""
    by_question = {}
    for response in survey.responses:
        for answer in response.answers:
            by_question.setdefault(answer.question_id, []).append(answer)
    return by_question


def overall_survey_score(survey):
    """(avg_1_to_5, avg_pct) across every RATING answer in the survey,
    regardless of which question asked it.

    This used to live inline in app/analytics/routes.py as a private
    helper - moved here after the Phase 3 review correctly pointed out
    that ANY real aggregation (not just re-composing two already-
    computed numbers, which is what the routes.py version was
    documented as but wasn't actually limited to) belongs in the
    Analytics Layer, not the presentation layer, so Export/AI can call
    the exact same function instead of re-deriving it."""
    answers_by_q = collect_answers_by_question(survey)
    rating_answers = [a for lst in answers_by_q.values() for a in lst
                       if a.question and a.question.question_type == QuestionType.RATING]
    avg, _count = average_rating(rating_answers)
    return avg, rating_to_percentage(avg)
