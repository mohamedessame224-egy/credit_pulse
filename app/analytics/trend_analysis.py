"""
Credit Pulse V2 - Analytics: historical comparison + per-question trend.

This is exactly what the Phase 1 Question Bank fix was for: because the
same bank Question can now be attached to many different Survey rows
(instead of being duplicated per-survey), comparing "the same question"
across surveys is a simple question_id match - no fuzzy text matching
needed.

Comparison only covers question types with one clear, comparable number
(RATING avg, NUMERIC avg, YES_NO % yes). Choice/text questions don't
have a single "higher is better" number, so they're intentionally left
out of trend/comparison - a distribution-diff view for those is a
reasonable future enhancement, not part of Phase 3.
"""
from app.models import QuestionType, Survey, SurveyQuestion, SurveyStatus
from app.analytics.scoring import average_rating, rating_to_percentage, collect_answers_by_question


def _comparable_score(survey, question, answers_by_question=None):
    """Single float for questions where 'higher/lower' has a clear
    meaning, else None."""
    by_q = answers_by_question if answers_by_question is not None else collect_answers_by_question(survey)
    answers = by_q.get(question.id, [])

    if question.question_type == QuestionType.RATING:
        avg, _ = average_rating(answers)
        return avg

    if question.question_type == QuestionType.NUMERIC:
        numbers = []
        for a in answers:
            try:
                numbers.append(float(a.answer_value))
            except (TypeError, ValueError):
                continue
        return round(sum(numbers) / len(numbers), 2) if numbers else None

    if question.question_type == QuestionType.YES_NO:
        values = [a.answer_value for a in answers if a.answer_value]
        if not values:
            return None
        yes_count = sum(1 for v in values if v == 'yes')
        return round(yes_count / len(values) * 100, 1)

    return None


def compare_surveys(survey_a, survey_b):
    """survey_a = baseline (older/"before"), survey_b = comparison
    (newer/"after"). Returns overall-score delta plus a per-question
    breakdown for every question present in both surveys."""
    answers_a = collect_answers_by_question(survey_a)
    answers_b = collect_answers_by_question(survey_b)

    questions_a = {sq.question_id: sq.question for sq in survey_a.survey_questions if sq.question}
    questions_b = {sq.question_id: sq.question for sq in survey_b.survey_questions if sq.question}
    common_ids = set(questions_a) & set(questions_b)

    per_question = []
    for qid in common_ids:
        question = questions_a[qid]
        score_a = _comparable_score(survey_a, question, answers_a)
        score_b = _comparable_score(survey_b, question, answers_b)
        if score_a is None or score_b is None:
            continue
        delta = round(score_b - score_a, 2)
        pct_change = round(delta / score_a * 100, 1) if score_a else None
        per_question.append({
            'question_id': qid, 'text_ar': question.text('ar'), 'text_en': question.text('en'),
            'question_type': question.question_type,
            'score_a': score_a, 'score_b': score_b, 'delta': delta, 'pct_change': pct_change,
        })
    per_question.sort(key=lambda r: r['delta'])

    rating_answers_a = [a for lst in answers_a.values() for a in lst
                         if a.question and a.question.question_type == QuestionType.RATING]
    rating_answers_b = [a for lst in answers_b.values() for a in lst
                         if a.question and a.question.question_type == QuestionType.RATING]
    overall_a, _ = average_rating(rating_answers_a)
    overall_b, _ = average_rating(rating_answers_b)
    overall_delta = round(overall_b - overall_a, 2) if (overall_a is not None and overall_b is not None) else None
    overall_pct_change = (round(overall_delta / overall_a * 100, 1)
                           if (overall_delta is not None and overall_a) else None)

    return {
        'survey_a': {'id': survey_a.id, 'title_ar': survey_a.title_ar, 'title_en': survey_a.title_en,
                     'overall_score_5': overall_a, 'overall_score_pct': rating_to_percentage(overall_a)},
        'survey_b': {'id': survey_b.id, 'title_ar': survey_b.title_ar, 'title_en': survey_b.title_en,
                     'overall_score_5': overall_b, 'overall_score_pct': rating_to_percentage(overall_b)},
        'overall_delta': overall_delta,
        'overall_pct_change': overall_pct_change,
        'questions': per_question,
    }


def question_trend(question_id):
    """Every survey that used this bank question, oldest first, with
    its score in each - the data behind a trend line chart."""
    links = SurveyQuestion.query.filter_by(question_id=question_id).all()
    points = []
    for link in links:
        survey = link.survey
        if not survey or survey.status not in (SurveyStatus.PUBLISHED, SurveyStatus.CLOSED):
            continue
        question = link.question
        score = _comparable_score(survey, question)
        if score is None:
            continue
        points.append({
            'survey_id': survey.id, 'title_ar': survey.title_ar, 'title_en': survey.title_en,
            'version': survey.version,
            'date': (survey.published_at or survey.created_at),
            'score': score,
        })
    points.sort(key=lambda p: p['date'] or 0)
    return points


def comparable_surveys(exclude_survey_id=None):
    """Surveys with response data worth comparing against (PUBLISHED or
    CLOSED - a DRAFT has no responses yet, ARCHIVED is intentionally
    excluded from active comparison UI to keep the picker relevant)."""
    query = Survey.query.filter(Survey.status.in_([SurveyStatus.PUBLISHED, SurveyStatus.CLOSED]))
    surveys = query.all()
    if exclude_survey_id is not None:
        surveys = [s for s in surveys if s.id != exclude_survey_id]
    surveys.sort(key=lambda s: s.created_at or 0, reverse=True)
    return surveys
