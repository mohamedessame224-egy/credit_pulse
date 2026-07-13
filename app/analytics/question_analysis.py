"""
Credit Pulse V2 - Analytics: per-question breakdown + free-text comments.

Pure functions - same rules as scoring.py. The exact stats computed
depend on question_type, since a "distribution" means something
different for each (1-5 histogram for rating, option counts for
choice, min/max/avg for numeric, raw list for text).
"""
from app.models import QuestionType
from app.analytics.scoring import (
    average_rating, rating_to_percentage, RATING_SCALE_MIN, RATING_SCALE_MAX,
    collect_answers_by_question,
)


def question_breakdown(survey):
    """One entry per active question actually attached to this survey."""
    answers_by_question = collect_answers_by_question(survey)
    results = []

    for sq in survey.survey_questions:
        question = sq.question
        if not question or not question.is_active:
            continue
        answers = answers_by_question.get(question.id, [])

        entry = {
            'question_id': question.id,
            'text_ar': question.text('ar'),
            'text_en': question.text('en'),
            'question_type': question.question_type,
            'category': question.category,
            'response_count': len(answers),
        }

        if question.question_type == QuestionType.RATING:
            avg, rated_count = average_rating(answers)
            distribution = {v: 0 for v in range(RATING_SCALE_MIN, RATING_SCALE_MAX + 1)}
            for a in answers:
                try:
                    v = int(round(float(a.answer_value)))
                except (TypeError, ValueError):
                    continue
                if v in distribution:
                    distribution[v] += 1
            entry.update(avg_score_5=avg, avg_score_pct=rating_to_percentage(avg),
                         distribution=distribution)

        elif question.question_type in (QuestionType.SINGLE_CHOICE, QuestionType.YES_NO):
            counts = {}
            for a in answers:
                if a.answer_value:
                    counts[a.answer_value] = counts.get(a.answer_value, 0) + 1
            total = sum(counts.values())
            entry['distribution'] = [
                {'option': option, 'count': count, 'pct': round(count / total * 100, 1) if total else 0}
                for option, count in counts.items()
            ]

        elif question.question_type == QuestionType.MULTIPLE_CHOICE:
            counts = {}
            respondent_count = 0
            for a in answers:
                values = a.answer_values or []
                if values:
                    respondent_count += 1
                for v in values:
                    counts[v] = counts.get(v, 0) + 1
            entry['distribution'] = [
                {'option': option, 'count': count,
                 'pct': round(count / respondent_count * 100, 1) if respondent_count else 0}
                for option, count in counts.items()
            ]
            entry['respondent_count'] = respondent_count

        elif question.question_type == QuestionType.NUMERIC:
            numbers = []
            for a in answers:
                try:
                    numbers.append(float(a.answer_value))
                except (TypeError, ValueError):
                    continue
            entry.update(
                avg=round(sum(numbers) / len(numbers), 2) if numbers else None,
                min=min(numbers) if numbers else None,
                max=max(numbers) if numbers else None,
            )

        elif question.question_type == QuestionType.TEXT:
            comments = [a.answer_value for a in answers if a.answer_value and a.answer_value.strip()]
            entry['comment_count'] = len(comments)

        results.append(entry)

    return results


def comments_summary(survey):
    """Every free-text answer, grouped by the question that asked for
    it. This is a raw list, not an AI summary - summarizing meaning is
    the AI Center's job in Phase 5, which will call this function as
    its raw input rather than re-querying the database itself."""
    answers_by_question = collect_answers_by_question(survey)
    out = []
    for sq in survey.survey_questions:
        question = sq.question
        if not question or question.question_type != QuestionType.TEXT:
            continue
        comments = [
            a.answer_value.strip() for a in answers_by_question.get(question.id, [])
            if a.answer_value and a.answer_value.strip()
        ]
        if comments:
            out.append({
                'question_id': question.id,
                'text_ar': question.text('ar'), 'text_en': question.text('en'),
                'count': len(comments), 'comments': comments,
            })
    return out
